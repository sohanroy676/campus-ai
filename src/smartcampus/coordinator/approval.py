"""Approval triggers (docs/model-spec.md section 6). Policy on top of a valid plan, not a hard rule.

A plan that fires any trigger needs a timetabling officer's approval before it is applied.
Which triggers apply and their thresholds come from the campus configuration (`ApprovalPolicy`);
the defaults are the v1.0 triggers.
"""

from enum import StrEnum

from smartcampus.config.model import ApprovalPolicy
from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.solver.objective import changes_building, evaluate, is_changed


class Trigger(StrEnum):
    CANCELLATION = "cancellation"
    PEOPLE_MOVED = "people_moved"
    CROSS_BUILDING = "cross_building"
    LATE_CHANGE = "late_change"
    SAFETY_HOLD = "safety_hold"
    EXAM_CHANGE = "exam_change"  # any change to an exam (ADR 0019); `ApprovalPolicy.exam_changes`


def triggers(
    problem: RecoveryProblem, plan: Plan, policy: ApprovalPolicy | None = None
) -> tuple[Trigger, ...]:
    """The enabled triggers `plan` fires, in a fixed order; empty if it can be applied directly."""
    policy = policy or ApprovalPolicy()
    fired: list[Trigger] = []
    if plan.cancelled or plan.online:  # holding a class online needs the same sign-off
        fired.append(Trigger.CANCELLATION)
    if evaluate(problem, plan).people_moved > policy.max_people_moved:
        fired.append(Trigger.PEOPLE_MOVED)
    changed = [
        (problem.activity(a.activity_id), a.room_id, a.start_min)
        for a in plan.assignments
        if a.activity_id in problem.movable_activity_ids
    ]
    changed = [(act, room, start) for act, room, start in changed if is_changed(act, room, start)]
    if any(changes_building(problem, act, room) for act, room, _ in changed):
        fired.append(Trigger.CROSS_BUILDING)
    # The people must hear of a change before the earlier of the old and the new start.
    first_starts = [min(act.start_min, start) for act, _, start in changed] + [
        problem.activity(a).start_min
        for a in plan.cancelled | plan.online
        if a in problem.movable_activity_ids
    ]
    if any(first - problem.plan_time_min < policy.late_change_min for first in first_starts):
        fired.append(Trigger.LATE_CHANGE)
    if problem.holds:
        fired.append(Trigger.SAFETY_HOLD)
    out = [t for t in fired if t.value in policy.enabled]
    exams = problem.exams
    if policy.exam_changes and exams is not None:
        touched = {act.id for act, _, _ in changed} | (plan.cancelled | plan.online)
        if touched & set(exams.classes):
            out.append(Trigger.EXAM_CHANGE)
    return tuple(out)
