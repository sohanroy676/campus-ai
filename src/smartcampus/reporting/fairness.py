"""Fairness report: how the burden of changes is spread over cohorts (ADR 0015).

A cohort's moves are the classes of it that an applied plan put in another room or at another
time; its cancellations are its classes an applied plan cancelled. The term total adds the moves
earlier this term that the scenario carries (`prior_moves_this_term`). Read-only: it reads the
applied plans and writes nothing.
"""

from dataclasses import dataclass

from smartcampus.domain.problem import RecoveryProblem
from smartcampus.sim.state import SimState


@dataclass(frozen=True)
class CohortBurden:
    cohort_id: str
    size: int
    moves_this_week: int
    cancelled_this_week: int
    moves_earlier_this_term: int

    @property
    def moves_this_term(self) -> int:
        return self.moves_earlier_this_term + self.moves_this_week


@dataclass(frozen=True)
class FairnessReport:
    cohorts: tuple[CohortBurden, ...]  # most moved this term first, then by id

    @property
    def total_moves_this_week(self) -> int:
        return sum(c.moves_this_week for c in self.cohorts)

    @property
    def most_moved_share(self) -> float:
        """Share of this week's moves borne by the most-moved tenth of cohorts (at least one).

        0 when nothing moved. Near 0.1 means moves are spread evenly; near 1 means a few cohorts
        carry them all."""
        total = self.total_moves_this_week
        if total == 0:
            return 0.0
        by_week = sorted((c.moves_this_week for c in self.cohorts), reverse=True)
        top = max(1, len(by_week) // 10)
        return sum(by_week[:top]) / total


def fairness_report(base: RecoveryProblem, state: SimState) -> FairnessReport:
    """Per cohort of `base`: moves and cancellations from the applied plans in `state`."""
    where = {a.id: (a.room_id, a.start_min) for a in base.activities}
    cohort_of = {a.id: a.cohort_id for a in base.activities}
    moves = dict.fromkeys(cohort_of.values(), 0)
    cancelled = dict.fromkeys(cohort_of.values(), 0)
    gone: set[str] = set()
    for plan in state.applied_plans:
        for activity_id in sorted(plan.cancelled - gone):
            if activity_id in cohort_of:
                cancelled[cohort_of[activity_id]] += 1
                gone.add(activity_id)
        for asg in plan.assignments:
            if asg.activity_id not in where or asg.activity_id in gone:
                continue
            if (asg.room_id, asg.start_min) != where[asg.activity_id]:
                moves[cohort_of[asg.activity_id]] += 1
                where[asg.activity_id] = (asg.room_id, asg.start_min)
    rows = [
        CohortBurden(
            cohort_id=c.id,
            size=c.size,
            moves_this_week=moves.get(c.id, 0),
            cancelled_this_week=cancelled.get(c.id, 0),
            moves_earlier_this_term=base.prior_moves_this_term.get(c.id, 0),
        )
        for c in base.cohorts
    ]
    rows.sort(key=lambda r: (-r.moves_this_term, -r.moves_this_week, r.cohort_id))
    return FairnessReport(tuple(rows))


def format_fairness(report: FairnessReport, limit: int = 15) -> str:
    lines = [
        f"Moves this week: {report.total_moves_this_week}; "
        f"share on the most-moved tenth of cohorts: {report.most_moved_share:.0%}",
        f"{'cohort':<16}{'size':>6}{'week':>6}{'cancelled':>11}{'term':>6}",
    ]
    for row in report.cohorts[:limit]:
        lines.append(
            f"{row.cohort_id:<16}{row.size:>6}{row.moves_this_week:>6}"
            f"{row.cancelled_this_week:>11}{row.moves_this_term:>6}"
        )
    if len(report.cohorts) > limit:
        lines.append(f"... and {len(report.cohorts) - limit} more cohorts")
    return "\n".join(lines)
