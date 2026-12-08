"""The lexicographic objective (docs/model-spec.md section 4): C, P, D, K, S, T.

Per-placement costs are plain functions used twice: `evaluate` scores a finished plan, and
`stage_expressions` turns the same costs into CP-SAT linear expressions over the decision variables.
"""

from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass

from ortools.sat.python import cp_model

from smartcampus.domain.entities import Activity, EquipmentPool
from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.rules._shared import (
    Placement,
    known_moves,
    move_minutes,
    plan_online,
    plan_placements,
)
from smartcampus.rules.variables import DecisionVars

REPEAT_MOVE_PENALTY = 50
LATE_CHANGE_MIN = 30
CROSS_BUILDING_MOVE_COST = 20
BUILDING_CHANGE_PENALTY = 1000
# The fallback ladder's order also in stage T (ADR 0016), so methods that skip stage P (re-solve,
# sequential's later passes) still prefer in person in the window, then make-up, then online.
MAKEUP_TIE_BREAK = 5000
ONLINE_TIE_BREAK = 10000


@dataclass(frozen=True, order=True)
class StageValues:
    """Stage values in solving order; comparing two of them is the lexicographic comparison."""

    cancellations: int
    people_moved: int
    delay: int
    cost: int
    start_shift: int
    tie_break: int


def is_changed(activity: Activity, room_id: str, start: int) -> bool:
    return (room_id, start) != (activity.room_id, activity.start_min)


def lateness_factor(problem: RecoveryProblem, activity: Activity) -> int:
    """2 when the change lands less than 30 minutes before the original start."""
    return 2 if activity.start_min - problem.plan_time_min < LATE_CHANGE_MIN else 1


def notice_per_person(problem: RecoveryProblem, activity: Activity, start: int) -> int:
    """Extra stage-P cost per person for a change at this notice (0 unless configured).

    The notice runs from plan time to the earlier of the original and the new start: a class
    moved earlier must be announced before its new start.
    """
    options = problem.objective
    if options is None:
        return 0
    notice = min(activity.start_min, start) - problem.plan_time_min
    return max((b.per_person for b in options.notice_bands if notice < b.within_min), default=0)


def room_risk(problem: RecoveryProblem, room_id: str) -> int:
    """Failure risk of the room in percent (0 when the degradation model gave none)."""
    return problem.campus.room(room_id).risk or 0


def leaves_course_rooms(problem: RecoveryProblem, activity: Activity, room_id: str) -> bool:
    return room_id not in problem.course_rooms(activity)


def priority_tier(problem: RecoveryProblem, activity: Activity) -> int:
    """0 normal, 1 high, 2 critical; always 0 unless priority is configured."""
    options = problem.objective
    if options is None or not options.priority_active:
        return 0
    return options.tier(activity.id)


def cancel_weight(problem: RecoveryProblem, activity: Activity) -> int:
    """How many times cancelling this class counts in stage C (1 unless priority is configured)."""
    options = problem.objective
    if options is None or not options.priority_active:
        return 1
    return options.cancel_weights[options.tier(activity.id)]


def handling_order(problem: RecoveryProblem) -> list[Activity]:
    """Movable classes in the order the one-at-a-time methods (greedy, contract-net) take them:
    higher priority tier first, then original start, then id. Without priority: start, id."""
    return sorted(
        (problem.activity(a) for a in problem.movable_activity_ids),
        key=lambda a: (-priority_tier(problem, a), a.start_min, a.id),
    )


def prior_term_moves(problem: RecoveryProblem, cohort_id: str) -> int:
    """Earlier moves of a cohort this term, this week's included."""
    return problem.prior_moves_this_term.get(cohort_id, 0) + problem.prior_moves_this_week.get(
        cohort_id, 0
    )


def is_makeup(problem: RecoveryProblem, start: int) -> bool:
    """A start after the window is a make-up slot (fallback ladder step 2, ADR 0016)."""
    return start >= problem.window.end


def people_cost(problem: RecoveryProblem, activity: Activity, room_id: str, start: int) -> int:
    if not is_changed(activity, room_id, start):
        return 0
    fallback = problem.fallback
    extra = fallback.makeup_per_person if fallback and is_makeup(problem, start) else 0
    return _change_cost(problem, activity, room_id, start, extra)


def online_cost(problem: RecoveryProblem, activity: Activity) -> int:
    """Stage-P cost of holding a class online at its original time (fallback ladder step 3)."""
    fallback = problem.fallback
    extra = fallback.online_per_person if fallback is not None else 0
    return _change_cost(problem, activity, None, activity.start_min, extra)


def _change_cost(
    problem: RecoveryProblem, activity: Activity, room_id: str | None, start: int, extra: int
) -> int:
    """People x (lateness + `extra` per person + the optional terms), times the tier multiplier.

    `room_id` matters only for the same-room term; an online class (None) has no room, so it
    never leaves its course's rooms."""
    people = problem.cohort(activity.cohort_id).size + len(activity.faculty_ids)
    cost = people * (lateness_factor(problem, activity) + extra)
    options = problem.objective
    if options is None:
        return cost
    cost += people * notice_per_person(problem, activity, start)
    if (
        options.same_room_per_person
        and room_id is not None
        and leaves_course_rooms(problem, activity, room_id)
    ):
        cost += people * options.same_room_per_person
    if options.fairness_per_person:
        earlier = min(options.fairness_cap, prior_term_moves(problem, activity.cohort_id))
        cost += people * options.fairness_per_person * earlier
    if options.risk_per_person and room_id is not None:
        cost += people * options.risk_per_person * room_risk(problem, room_id) // 10
    if options.priority_active:
        cost *= options.people_multipliers[options.tier(activity.id)]
    return cost


def repeat_moves(problem: RecoveryProblem, cohort_id: str, changed: int) -> int:
    """Moves of a cohort that count as a second or later move this week."""
    if problem.prior_moves_this_week.get(cohort_id, 0) >= 1:
        return changed
    return max(0, changed - 1)


def delay_minutes(activity: Activity, start: int) -> int:
    return max(0, start - activity.start_min)


def shift_minutes(activity: Activity, start: int) -> int:
    """Minutes between the new and the original start, in either direction."""
    return abs(start - activity.start_min)


def changes_building(problem: RecoveryProblem, activity: Activity, room_id: str) -> bool:
    campus = problem.campus
    return campus.room(room_id).building_id != campus.room(activity.room_id).building_id


def room_rank(problem: RecoveryProblem, room_id: str) -> int:
    """Position of the room id among all room ids sorted alphabetically."""
    return sorted(r.id for r in problem.campus.rooms).index(room_id)


def tie_break_cost(problem: RecoveryProblem, activity: Activity, room_id: str, start: int) -> int:
    if not is_changed(activity, room_id, start):
        return 0
    building = BUILDING_CHANGE_PENALTY if changes_building(problem, activity, room_id) else 0
    makeup = MAKEUP_TIE_BREAK if is_makeup(problem, start) else 0
    return building + makeup + room_rank(problem, room_id)


def crosses_buildings(problem: RecoveryProblem, pool: EquipmentPool, room_id: str) -> bool:
    campus = problem.campus
    return campus.room(pool.room_id).building_id != campus.room(room_id).building_id


def move_cost(
    problem: RecoveryProblem, pool: EquipmentPool, units: int, room_id: str | None
) -> int:
    """Stage K cost of one move: staff minutes, plus a surcharge if it lands in another building.

    `room_id` is where the class ends up; None (the class is not placed) means no surcharge.
    """
    cost = move_minutes(pool, units)
    if room_id is not None and crosses_buildings(problem, pool, room_id):
        cost += CROSS_BUILDING_MOVE_COST
    return cost


def evaluate(problem: RecoveryProblem, plan: Plan) -> StageValues:
    """Stage values of a plan that passes the validator (one placement per affected class)."""
    placed = {p.activity.id: p for p in plan_placements(problem, plan)}
    affected = [a for a in problem.activities if a.id in problem.movable_activity_ids]
    cancellations = sum(cancel_weight(problem, a) for a in affected if a.id in plan.cancelled)
    people = delay = start_shift = tie_break = 0
    changed_by_cohort: dict[str, int] = defaultdict(int)
    for activity in affected:
        if (p := placed.get(activity.id)) is None:
            continue
        people += people_cost(problem, activity, p.room.id, p.start)
        delay += delay_minutes(activity, p.start)
        start_shift += shift_minutes(activity, p.start)
        tie_break += tie_break_cost(problem, activity, p.room.id, p.start)
        changed_by_cohort[activity.cohort_id] += is_changed(activity, p.room.id, p.start)
    for activity in plan_online(problem, plan):
        people += online_cost(problem, activity)
        tie_break += ONLINE_TIE_BREAK
        changed_by_cohort[activity.cohort_id] += 1
    people += REPEAT_MOVE_PENALTY * sum(
        repeat_moves(problem, cohort_id, count) for cohort_id, count in changed_by_cohort.items()
    )
    cost = 0
    for m, pool, activity in known_moves(problem, plan):
        p = placed.get(activity.id)
        cost += move_cost(problem, pool, m.units, p.room.id if p is not None else None)
    return StageValues(cancellations, people, delay, cost, start_shift, tie_break)


def _weighted(terms: list[tuple[int, cp_model.IntVar]]) -> cp_model.LinearExprT:
    return cp_model.LinearExpr.weighted_sum([v for _, v in terms], [c for c, _ in terms])


def stage_expressions(ctx: DecisionVars) -> list[cp_model.LinearExprT]:
    """The six stage expressions, in solving order, over the decision variables of `ctx`."""
    return [stage_expression(ctx, stage) for stage in range(len(_BUILDERS))]


def stage_expression(ctx: DecisionVars, stage: int) -> cp_model.LinearExprT:
    """One stage's expression (0 = C ... 5 = T). Only this stage's helper variables are added.

    The solver builds each stage just before minimizing it, so an earlier stage is not slowed down
    by the helper variables of later ones.
    """
    return _BUILDERS[stage](ctx)


def _affected_options(ctx: DecisionVars) -> Iterator[tuple[Activity, Placement]]:
    for activity in ctx.problem.activities:
        if activity.id in ctx.problem.movable_activity_ids:
            for option in ctx.options[activity.id]:
                if option.var is not None:
                    yield activity, option


def _cancellations(ctx: DecisionVars) -> cp_model.LinearExprT:
    problem = ctx.problem
    if problem.objective is None or not problem.objective.priority_active:
        return cp_model.LinearExpr.sum(list(ctx.cancelled.values()))  # the v1.0 expression
    return _weighted(
        [
            (cancel_weight(problem, problem.activity(activity_id)), var)
            for activity_id, var in ctx.cancelled.items()
        ]
    )


def _people(ctx: DecisionVars) -> cp_model.LinearExprT:
    problem, model = ctx.problem, ctx.model
    people: list[tuple[int, cp_model.IntVar]] = []
    changed_by_cohort: dict[str, list[cp_model.IntVar]] = defaultdict(list)
    for activity, option in _affected_options(ctx):
        assert option.var is not None
        room_id, start = option.room.id, option.start
        people.append((people_cost(problem, activity, room_id, start), option.var))
        if is_changed(activity, room_id, start):
            changed_by_cohort[activity.cohort_id].append(option.var)
    for activity_id, var in sorted(ctx.online.items()):
        activity = problem.activity(activity_id)
        people.append((online_cost(problem, activity), var))
        changed_by_cohort[activity.cohort_id].append(var)
    for cohort_id, changed in changed_by_cohort.items():
        if problem.prior_moves_this_week.get(cohort_id, 0) >= 1:
            people.extend((REPEAT_MOVE_PENALTY, var) for var in changed)
        else:
            extra = model.new_int_var(0, len(changed), f"repeats_{cohort_id}")
            model.add_max_equality(extra, [0, cp_model.LinearExpr.sum(changed) - 1])
            people.append((REPEAT_MOVE_PENALTY, extra))
    return _weighted(people)


def _delay(ctx: DecisionVars) -> cp_model.LinearExprT:
    return _weighted(
        [
            (delay_minutes(activity, option.start), option.var)
            for activity, option in _affected_options(ctx)
            if option.var is not None
        ]
    )


def _cost(ctx: DecisionVars) -> cp_model.LinearExprT:
    problem, model = ctx.problem, ctx.model
    cost: list[tuple[int, cp_model.IntVar]] = []
    for (activity_id, pool_id), units in ctx.units.items():
        pool = problem.campus.pool(pool_id)
        moved = ctx.moved[(activity_id, pool_id)]
        minutes = model.new_int_var(
            0, move_minutes(pool, pool.units), f"staff_{activity_id}_{pool_id}"
        )
        model.add(minutes == move_minutes(pool, units)).only_enforce_if(moved)
        model.add(minutes == 0).only_enforce_if(moved.negated())
        cost.append((1, minutes))
        far = [
            o.var
            for o in ctx.options[activity_id]
            if o.var is not None and crosses_buildings(problem, pool, o.room.id)
        ]
        if far:
            lands_far = model.new_bool_var(f"far_{activity_id}_{pool_id}")
            model.add_max_equality(lands_far, far)
            cost.append((CROSS_BUILDING_MOVE_COST, ctx.and_literal(moved, lands_far)))
    return _weighted(cost)


def _start_shift(ctx: DecisionVars) -> cp_model.LinearExprT:
    return _weighted(
        [
            (shift_minutes(activity, option.start), option.var)
            for activity, option in _affected_options(ctx)
            if option.var is not None
        ]
    )


def _tie_break(ctx: DecisionVars) -> cp_model.LinearExprT:
    return _weighted(
        [
            (tie_break_cost(ctx.problem, activity, option.room.id, option.start), option.var)
            for activity, option in _affected_options(ctx)
            if option.var is not None
        ]
        + [(ONLINE_TIE_BREAK, var) for _, var in sorted(ctx.online.items())]
    )


_BUILDERS = (_cancellations, _people, _delay, _cost, _start_shift, _tie_break)
