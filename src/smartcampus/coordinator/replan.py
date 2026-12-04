"""The problem to re-plan after a later event: the timetable as the applied plans left it.

Rules (docs/adr/0008-approval-and-replanning-base.md):
- Classes an applied plan held online keep their room and start in the timetable, count as moved,
  and are recoverable again if they have not started (ADR 0016).
- Applied plans are folded into the activities: moved classes sit in their new room and start, and
  classes an approved plan cancelled are gone for good.
- Plan time is the log's clock. Cohorts moved by earlier plans count as moved already this week,
  so the existing repeat-move cost applies.
- A class an earlier plan moved or lent equipment to, and that has not started, is recoverable
  again (the window grows to hold it): its equipment moves are not part of the new problem, so the
  new plan must provide them. A class that has already started keeps its room and start, and its
  equipment is taken as delivered (`required_equipment` is cleared). The units lent to it stay away
  from their source until the class ends plus the return trip: each such move becomes an
  `EquipmentLoan` that R4 counts against the source's stock.
"""

from collections import Counter

from smartcampus.domain.entities import Activity, EquipmentLoan
from smartcampus.domain.plan import EquipmentMove
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import Interval, day_of, end_of_teaching_day
from smartcampus.impact.derive import derive_recovery
from smartcampus.rules._shared import lent_until
from smartcampus.sim.state import SimState


def replan_problem(base: RecoveryProblem, state: SimState) -> RecoveryProblem:
    """`base` as it stands after `state`, with window and movable set derived again."""
    activities: dict[str, Activity] = {a.id: a for a in base.activities}
    moved: Counter[str] = Counter()
    touched: set[str] = set()
    # The moves of the last plan that placed each class (every plan places all its movable ones).
    current_moves: dict[str, tuple[EquipmentMove, ...]] = {}
    for plan in state.applied_plans:
        for asg in plan.assignments:
            current_moves[asg.activity_id] = tuple(
                m for m in plan.moves if m.activity_id == asg.activity_id
            )
        for activity_id in plan.cancelled:
            activities.pop(activity_id, None)
        for asg in plan.assignments:
            current = activities.get(asg.activity_id)
            if current is None or (asg.room_id, asg.start_min) == (
                current.room_id,
                current.start_min,
            ):
                continue
            moved[current.cohort_id] += 1
            touched.add(current.id)
            activities[current.id] = current.model_copy(
                update={"room_id": asg.room_id, "start_min": asg.start_min}
            )
        touched |= {m.activity_id for m in plan.moves if m.activity_id in activities}
        for activity_id in sorted(plan.online & activities.keys()):
            # held online at its original time: its room and start stay, it counts as a move,
            # and if it has not started it is recoverable again (ADR 0016)
            moved[activities[activity_id].cohort_id] += 1
            touched.add(activity_id)

    touched &= activities.keys()  # a class a later plan cancelled is gone
    now = state.now_min
    loans = list(base.loans)
    for activity_id in sorted(touched):
        activity = activities[activity_id]
        if activity.start_min >= now:
            continue
        if activity.required_equipment:
            activities[activity_id] = activity.model_copy(update={"required_equipment": {}})
        class_end = activity.start_min + activity.duration_min
        for m in current_moves.get(activity_id, ()):
            pool = base.campus.pool(m.pool_id)
            back = lent_until(m.start_min, class_end, pool, m.units)
            if back > now:
                loans.append(
                    EquipmentLoan(
                        pool_id=m.pool_id,
                        units=m.units,
                        interval=Interval(start=max(m.start_min, now), end=back),
                    )
                )

    prior = {cohort: base.prior_moves_this_week.get(cohort, 0) + n for cohort, n in moved.items()}
    rebuilt = RecoveryProblem.model_validate(
        {
            **dict(base),
            "activities": tuple(activities.values()),
            "faults": state.faults,
            "holds": state.holds,
            "loans": tuple(loans),
            "plan_time_min": now,
            "prior_moves_this_week": {**base.prior_moves_this_week, **prior},
            "movable_activity_ids": frozenset(),
        }
    )
    derived = derive_recovery(rebuilt)

    again = {a for a in touched if activities[a].start_min >= now}
    if not again:
        return derived
    spans = [activities[a] for a in again]
    window = Interval(
        start=min(derived.window.start, *(a.start_min for a in spans)),
        end=max(
            derived.window.end,
            *(end_of_teaching_day(day_of(a.start_min + a.duration_min - 1)) for a in spans),
        ),
    )
    return RecoveryProblem.model_validate(
        {
            **dict(derived),
            "window": window,
            "movable_activity_ids": derived.movable_activity_ids | again,
        }
    )
