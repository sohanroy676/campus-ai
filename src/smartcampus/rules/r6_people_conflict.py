"""R6 people_conflict: nobody is in two places at once, and back-to-back travel is short enough.

Two classes with a common cohort or faculty member may not overlap. If one ends exactly when the
other starts, their buildings must be at most 10 minutes apart. A class held online (ADR 0016)
keeps its people busy at its original time, in no building, so only the overlap part applies.
"""

from collections import defaultdict

from ortools.sat.python import cp_model

from smartcampus.domain.entities import Activity
from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.rules._shared import (
    MAX_BACK_TO_BACK_TRAVEL_MIN,
    Placement,
    intervals_overlap,
    placements,
    plan_online,
)
from smartcampus.rules.base import RuleId, Violation
from smartcampus.rules.variables import DecisionVars


def shares_person(first: Placement, second: Placement) -> bool:
    return classes_share_person(first.activity, second.activity)


def classes_share_person(a: Activity, b: Activity) -> bool:
    return a.cohort_id == b.cohort_id or bool(set(a.faculty_ids) & set(b.faculty_ids))


def online_clash(online: Activity, other: Activity, start: int, end: int) -> bool:
    """A class held online at its original time and another class at [start, end) of a shared
    person overlap."""
    return (
        online.id != other.id
        and classes_share_person(online, other)
        and intervals_overlap(online.start_min, online.start_min + online.duration_min, start, end)
    )


def is_too_far(problem: RecoveryProblem, first: Placement, second: Placement) -> bool:
    """Back-to-back in either order with a walk longer than the allowed gap."""
    back_to_back = first.end == second.start or second.end == first.start
    walk = problem.campus.travel_minutes(first.room.building_id, second.room.building_id)
    return back_to_back and walk > MAX_BACK_TO_BACK_TRAVEL_MIN


def check(problem: RecoveryProblem, plan: Plan) -> list[Violation]:
    out: list[Violation] = []
    found = placements(problem, plan)
    # Only placements that share a cohort or faculty member and touch in time can conflict.
    # Per person, sort by start and sweep; pairs are then checked in the order of a loop over all
    # i < j, so the violation list is the same as comparing every pair.
    by_person: dict[str, list[int]] = defaultdict(list)
    for index, placement in enumerate(found):
        a = placement.activity
        for person in (f"cohort:{a.cohort_id}", *(f"faculty:{f}" for f in a.faculty_ids)):
            by_person[person].append(index)
    touching: set[tuple[int, int]] = set()
    for indices in by_person.values():
        indices.sort(key=lambda k: found[k].start)
        for pos, i in enumerate(indices):
            end = found[i].end
            for j in indices[pos + 1 :]:
                if found[j].start > end:
                    break
                touching.add((min(i, j), max(i, j)))
    for i, j in sorted(touching):
        p, q = found[i], found[j]
        ids = tuple(sorted((p.activity.id, q.activity.id)))
        rooms = tuple(sorted({p.room.id, q.room.id}))
        if intervals_overlap(p.start, p.end, q.start, q.end):
            out.append(
                Violation(
                    RuleId.R6, f"{ids[0]} and {ids[1]} share a person and overlap", ids, rooms
                )
            )
        elif is_too_far(problem, p, q):
            out.append(
                Violation(
                    RuleId.R6,
                    f"{ids[0]} and {ids[1]} are back-to-back with more than "
                    f"{MAX_BACK_TO_BACK_TRAVEL_MIN} minutes between buildings",
                    ids,
                    rooms,
                )
            )
    out += _online_violations(plan_online(problem, plan), found)
    return out


def _online_violations(online: list[Activity], found: list[Placement]) -> list[Violation]:
    out: list[Violation] = []
    for i, a in enumerate(online):
        clashes: list[tuple[Activity, tuple[str, ...]]] = [
            (p.activity, (p.room.id,)) for p in found if online_clash(a, p.activity, p.start, p.end)
        ]
        clashes += [
            (b, ())
            for b in online[i + 1 :]
            if online_clash(a, b, b.start_min, b.start_min + b.duration_min)
        ]
        for other, rooms in clashes:
            ids = tuple(sorted((a.id, other.id)))
            out.append(
                Violation(
                    RuleId.R6,
                    f"{a.id} (online) and {other.id} share a person and overlap",
                    ids,
                    rooms,
                )
            )
    return out


def post(ctx: DecisionVars) -> None:
    people: dict[str, list[Placement]] = defaultdict(list)
    for option in ctx.all_options():
        a = option.activity
        for person in (f"cohort:{a.cohort_id}", *(f"faculty:{f}" for f in a.faculty_ids)):
            people[person].append(option)
    for options in people.values():
        by_slot: dict[int, list[Placement]] = defaultdict(list)
        for option in options:
            for slot in option.slots:
                by_slot[slot].append(option)
        for group in by_slot.values():
            ctx.at_most_one(group, RuleId.R6)
        _forbid_far_back_to_back(ctx, options)
    _forbid_online_clashes(ctx)


def _forbid_online_clashes(ctx: DecisionVars) -> None:
    """A class held online may not overlap a placement or online class of a shared person."""
    lit = ctx.rule_lit[RuleId.R6]
    online_ids = sorted(ctx.online)
    for i, activity_id in enumerate(online_ids):
        a = ctx.problem.activity(activity_id)
        var = ctx.online[activity_id]
        for option in ctx.all_options():
            if online_clash(a, option.activity, option.start, option.end):
                if option.var is None:
                    ctx.model.add(var == 0).only_enforce_if(lit)
                else:
                    ctx.model.add_bool_or([var.negated(), option.var.negated()]).only_enforce_if(
                        lit
                    )
        for other_id in online_ids[i + 1 :]:
            b = ctx.problem.activity(other_id)
            if online_clash(a, b, b.start_min, b.start_min + b.duration_min):
                ctx.model.add_bool_or(
                    [var.negated(), ctx.online[other_id].negated()]
                ).only_enforce_if(lit)


def _forbid_far_back_to_back(ctx: DecisionVars, options: list[Placement]) -> None:
    """One person: nothing ends in building b at time t while something starts in a far b' at t.

    Same pairs as checking every two options with `is_too_far`, but grouped by (time, building) so
    the model grows with the number of time boundaries, not with the number of option pairs. Each
    group is built from per-class literals that every person of that class shares.
    """
    # time -> building -> class id -> that class's placements ending (or starting) there
    ending: dict[int, dict[str, dict[str, list[Placement]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(list))
    )
    starting: dict[int, dict[str, dict[str, list[Placement]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(list))
    )
    for option in options:
        ending[option.end][option.room.building_id][option.activity.id].append(option)
        starting[option.start][option.room.building_id][option.activity.id].append(option)
    campus = ctx.problem.campus
    for time, ends_by_building in ending.items():
        starts_by_building = starting.get(time)
        if starts_by_building is None:
            continue
        made: dict[tuple[str, str], cp_model.IntVar | None] = {}  # literal per group, made once
        for end_building, ends in ends_by_building.items():
            for start_building, starts in starts_by_building.items():
                if (
                    campus.travel_minutes(end_building, start_building)
                    <= MAX_BACK_TO_BACK_TRAVEL_MIN
                ):
                    continue
                for side, building, group in (
                    ("end", end_building, ends),
                    ("start", start_building, starts),
                ):
                    if (side, building) not in made:
                        made[side, building] = _group_literal(ctx, building, group)
                _forbid_together(ctx, made["end", end_building], made["start", start_building])


def _group_literal(
    ctx: DecisionVars, building: str, by_class: dict[str, list[Placement]]
) -> cp_model.IntVar | None:
    """A literal true whenever some placement in the group happens; None if one is fixed."""
    # A class's placements with one start in one building share a literal across all its people.
    literals = [
        ctx.building_start_literals(class_id)[group[0].start, building]
        for class_id, group in by_class.items()
    ]
    if any(literal is None for literal in literals):
        return None
    if len(literals) == 1:
        return literals[0]
    person = ctx.model.new_bool_var("")
    for literal in literals:
        assert literal is not None
        ctx.model.add_implication(literal, person)
    return person


def _forbid_together(
    ctx: DecisionVars, first: cp_model.IntVar | None, second: cp_model.IntVar | None
) -> None:
    """Under R6, not both literals true; None stands for a literal that is always true."""
    lit = ctx.rule_lit[RuleId.R6]
    if first is None and second is None:
        ctx.model.add_bool_or([lit.negated()])
    elif first is None or second is None:
        (only,) = [v for v in (first, second) if v is not None]
        ctx.model.add(only == 0).only_enforce_if(lit)
    else:
        ctx.model.add_bool_or([first.negated(), second.negated()]).only_enforce_if(lit)
