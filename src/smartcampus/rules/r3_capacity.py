"""R3 capacity: room.capacity >= cohort.size (x the seating factor for an exam, ADR 0019)."""

from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.rules._shared import Placement, exam_info, placements, required_seats
from smartcampus.rules.base import RuleId, Violation
from smartcampus.rules.variables import DecisionVars


def is_too_small(problem: RecoveryProblem, placement: Placement) -> bool:
    return placement.room.capacity < required_seats(problem, placement.activity)


def _message(problem: RecoveryProblem, p: Placement) -> str:
    cohort = p.activity.cohort_id
    if exam_info(problem, p.activity) is None:
        return f"room {p.room.id} seats {p.room.capacity} but cohort {cohort} has " + str(
            problem.cohort(cohort).size
        )
    seats = required_seats(problem, p.activity)
    return f"room {p.room.id} seats {p.room.capacity} but exam {p.activity.id} needs {seats}"


def check(problem: RecoveryProblem, plan: Plan) -> list[Violation]:
    return [
        Violation(RuleId.R3, _message(problem, p), (p.activity.id,), (p.room.id,))
        for p in placements(problem, plan)
        if is_too_small(problem, p)
    ]


def post(ctx: DecisionVars) -> None:
    for option in ctx.all_options():
        if is_too_small(ctx.problem, option):
            ctx.forbid(option, RuleId.R3)
