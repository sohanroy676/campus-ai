"""R9 exam_limits (ADR 0019): a cohort sits at most `max_per_cohort_day` exams a day (or as many
as the timetable as given already holds that day, if more), and the
exams running at any one time need no more invigilators than are available.

Only exams count (`RecoveryProblem.exams`); a problem without exams has no R9 at all, so its model
is exactly the v1.0 one. Exam seating is part of R3, a time-fixed exam's start part of R1.
"""

from collections import defaultdict

from ortools.sat.python import cp_model

from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import day_of
from smartcampus.rules._shared import Placement, exam_info, placements
from smartcampus.rules.base import RuleId, Violation
from smartcampus.rules.variables import DecisionVars


def _invigilators(problem: RecoveryProblem, placement: Placement) -> int:
    exam = exam_info(problem, placement.activity)
    return 0 if exam is None else exam.invigilators


def day_limits(problem: RecoveryProblem) -> dict[tuple[str, int], int]:
    """Allowed exams per (cohort, day): the configured limit, or the number the timetable as
    given already holds that day if that is more (an existing timetable is never made infeasible
    by the limit; a plan only may not add exams to such a day)."""
    exams = problem.exams
    if exams is None:
        return {}
    given: dict[tuple[str, int], int] = defaultdict(int)
    for activity in problem.activities:
        if activity.id in exams.classes:
            given[(activity.cohort_id, day_of(activity.start_min))] += 1
    return {key: max(count, exams.max_per_cohort_day) for key, count in given.items()}


def _allowed(limits: dict[tuple[str, int], int], key: tuple[str, int], default: int) -> int:
    return limits.get(key, default)


def check(problem: RecoveryProblem, plan: Plan) -> list[Violation]:
    exams = problem.exams
    if exams is None:
        return []
    out: list[Violation] = []
    held = [p for p in placements(problem, plan) if exam_info(problem, p.activity) is not None]
    per_day: dict[tuple[str, int], list[str]] = defaultdict(list)
    for p in held:
        per_day[(p.activity.cohort_id, day_of(p.start))].append(p.activity.id)
    limits = day_limits(problem)
    for (cohort, day), ids in sorted(per_day.items()):
        allowed = _allowed(limits, (cohort, day), exams.max_per_cohort_day)
        if len(ids) > allowed:
            out.append(
                Violation(
                    RuleId.R9,
                    f"cohort {cohort} sits {len(ids)} exams on day {day}, "
                    f"at most {allowed} allowed",
                    tuple(sorted(ids)),
                )
            )
    if exams.invigilators_available is not None:
        need: dict[int, int] = defaultdict(int)
        running: dict[int, list[str]] = defaultdict(list)
        for p in held:
            for slot in p.slots:
                need[slot] += _invigilators(problem, p)
                running[slot].append(p.activity.id)
        reported: set[tuple[str, ...]] = set()
        for slot in sorted(need):
            group = tuple(sorted(running[slot]))
            if need[slot] > exams.invigilators_available and group not in reported:
                reported.add(group)
                out.append(
                    Violation(
                        RuleId.R9,
                        f"exams {', '.join(group)} need {need[slot]} invigilators at once, "
                        f"{exams.invigilators_available} available",
                        group,
                    )
                )
    return out


def post(ctx: DecisionVars) -> None:
    exams = ctx.problem.exams
    if exams is None or RuleId.R9 not in ctx.rule_lit:
        return
    problem = ctx.problem
    # every exam placement: fixed ones (var None) and the options of movable exams
    options = [o for o in ctx.all_options() if exam_info(problem, o.activity) is not None]

    by_day: dict[tuple[str, int], list[Placement]] = defaultdict(list)
    for p in options:
        by_day[(p.activity.cohort_id, day_of(p.start))].append(p)
    limits = day_limits(problem)
    for key, group in by_day.items():
        constant = sum(p.var is None for p in group)
        literals = [p.var for p in group if p.var is not None]
        allowed = _allowed(limits, key, exams.max_per_cohort_day)
        _at_most(ctx, literals, [1] * len(literals), allowed - constant)

    if exams.invigilators_available is None:
        return
    by_slot: dict[int, list[Placement]] = defaultdict(list)
    for p in options:
        if _invigilators(problem, p):
            for slot in p.slots:
                by_slot[slot].append(p)
    for group in by_slot.values():
        constant = sum(_invigilators(problem, p) for p in group if p.var is None)
        chosen = [p for p in group if p.var is not None]
        _at_most(
            ctx,
            [p.var for p in chosen if p.var is not None],
            [_invigilators(problem, p) for p in chosen],
            exams.invigilators_available - constant,
        )


def _at_most(
    ctx: DecisionVars, variables: list[cp_model.IntVar], weights: list[int], limit: int
) -> None:
    """Under R9, sum(weights x variables) <= limit; a negative limit means the fixed classes
    alone break the rule."""
    lit = ctx.rule_lit[RuleId.R9]
    if limit < 0:
        ctx.model.add_bool_or([lit.negated()])
    elif sum(weights) > limit:
        expr = sum(w * v for w, v in zip(weights, variables, strict=True))
        ctx.model.add(expr <= limit).only_enforce_if(lit)
