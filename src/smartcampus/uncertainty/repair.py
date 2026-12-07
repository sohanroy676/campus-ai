"""Recovery over uncertain repair times (Phase 6, ADR 0020).

A fault's interval is the facilities estimate. The real repair may take longer or shorter: we
model its length as lognormal with the estimate as median, `exp(N(0, spread))` times the
estimate. Two uses:

- `exposure`: for a finished plan, sample repair lengths and count the classes the plan puts
  into a room that would still be closed (they would need a second re-plan, a cascade). The
  count uses the rule validator on the sampled problem, so "still closed" means exactly what R2
  means; no rule is written here.
- `robust_problem`: plan against the `quantile` of each repair length instead of its median, so
  fewer classes are hit again if the repair overruns, at the price of moving more now.

The spread is an assumption (no repair-time data yet); `docs/phase6.md` shows how to set it.
"""

import math
import random
import statistics
from dataclasses import dataclass

from smartcampus.domain.entities import Fault
from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import Interval
from smartcampus.impact.derive import derive_recovery
from smartcampus.rules.base import RuleId
from smartcampus.rules.validator import validate

DEFAULT_SPREAD = 0.5  # sigma of log(repair length / estimate); assumed, not fitted
DEFAULT_SAMPLES = 200


def _stretched(problem: RecoveryProblem, fault: Fault, factor: float) -> Fault:
    """The fault with its length scaled by `factor`, kept inside the week and at least a minute."""
    length = fault.interval.end - fault.interval.start
    end = fault.interval.start + max(1, round(length * factor))
    end = min(end, problem.cal.week_end_min)
    end = max(end, fault.interval.start + 1)
    return fault.model_copy(update={"interval": Interval(start=fault.interval.start, end=end)})


def quantile_factor(quantile: float, spread: float = DEFAULT_SPREAD) -> float:
    """How much longer than the estimate the repair is at this quantile."""
    if not 0 < quantile < 1:
        raise ValueError("quantile must lie strictly between 0 and 1")
    return math.exp(spread * statistics.NormalDist().inv_cdf(quantile))


def robust_problem(
    problem: RecoveryProblem, quantile: float, spread: float = DEFAULT_SPREAD
) -> RecoveryProblem:
    """The problem with every repair (not maintenance) stretched to `quantile` and the window
    and movable classes derived again. A quantile of 0.5 gives the problem back unchanged."""
    if quantile == 0.5:
        return problem
    factor = quantile_factor(quantile, spread)
    faults = tuple(
        f if f.kind == "maintenance" else _stretched(problem, f, factor) for f in problem.faults
    )
    return derive_recovery(problem.model_copy(update={"faults": faults}))


@dataclass(frozen=True)
class Exposure:
    """How a plan fares over sampled repair lengths."""

    samples: int
    mean_hit: float  # classes per sample placed in a room that is still closed
    p_any_hit: float  # share of samples in which at least one class is hit
    worst_hit: int


def exposure(
    problem: RecoveryProblem,
    plan: Plan,
    samples: int = DEFAULT_SAMPLES,
    seed: int = 1,
    spread: float = DEFAULT_SPREAD,
    estimates: tuple[Fault, ...] | None = None,
) -> Exposure:
    """Sample repair lengths and count the plan's classes that would land in a closed room.

    `estimates` are the faults as facilities estimated them (default: the problem's own); pass
    the original ones when `problem` is a robust problem, so both plans face the same samples.
    Only classes in a disrupted room count (R2), so a plan is not blamed for anything else.
    """
    if samples < 1:
        raise ValueError("at least one sample is needed")
    rng = random.Random(seed)
    base = problem.faults if estimates is None else estimates
    disrupted = {f.room_id for f in base if f.kind != "maintenance"}
    hits: list[int] = []
    for _ in range(samples):
        faults = tuple(
            f
            if f.kind == "maintenance"
            else _stretched(problem, f, math.exp(rng.gauss(0.0, spread)))
            for f in base
        )
        sampled = problem.model_copy(update={"faults": faults})
        hit = {
            a
            for v in validate(sampled, plan)
            if v.rule is RuleId.R2 and set(v.room_ids) & disrupted
            for a in v.activity_ids
        }
        hits.append(len(hit))
    return Exposure(
        samples=samples,
        mean_hit=sum(hits) / samples,
        p_any_hit=sum(h > 0 for h in hits) / samples,
        worst_hit=max(hits),
    )
