"""One evaluation record per (instance, method), stored as one JSON line."""

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any

from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import PRIORITY_TIERS, RecoveryProblem
from smartcampus.generator.synth_v2 import V2_CONFIG
from smartcampus.solver.objective import StageValues, evaluate

METRICS = ("cancellations", "people_moved", "delay", "cost", "start_shift", "tie_break")
PLAN = "plan"
NO_PLAN = "no_plan"


@dataclass(frozen=True)
class RunRecord:
    instance: str  # scenario file stem
    size: str
    load: int
    severity: str
    seed: int
    method: str
    status: str  # PLAN or NO_PLAN
    values: StageValues | None  # None when there is no plan
    imputed: StageValues  # the instance's cancel-everything plan, used when a method has no plan
    seconds: float  # wall time to build the plan, start plan included
    start_plan_seconds: float  # of which the greedy start plan (joint only, else 0)
    reason: str = ""  # why there is no plan
    # What is needed to trace a record to its code and repeat it (empty in older records):
    commit: str = ""  # git commit of the code, "+dirty" if the working tree differed
    generator_version: str = ""  # of the scenario, from its provenance
    stage_seconds: list[float] = field(default_factory=list)  # solver tier; empty for greedy
    num_workers: int = 0  # 0 for methods without solver settings
    random_seed: int = 0
    # Did the method stop at a time limit (a solver stage, or contract-net's re-auction rounds)?
    limit_hit: bool = False
    # Is the final plan no better than the greedy start plan (lexicographic)? Greedy is its own
    # start plan, so it counts; a run without a plan does not.
    start_unimproved: bool = False
    # The CPU model the run used (stages stop at wall-clock limits, so plans can depend on it) and
    # a fingerprint of the plan, to tell whether two runs of one instance made the same plan.
    # Empty in older records and, for the fingerprint, when there is no plan.
    cpu: str = ""
    plan_hash: str = ""
    # Cancelled classes per priority tier (0, 1, 2), raw counts; empty unless the scenario's
    # objective has priority on (generator v2), where stage C is a weighted count.
    cancelled_by_tier: list[int] = field(default_factory=list)
    # Fallback ladder use (ADR 0016): classes moved to a make-up slot and classes held online.
    makeup_classes: int = 0
    online_classes: int = 0

    @property
    def solved(self) -> bool:
        return self.status == PLAN and self.values is not None

    def effective_values(self) -> StageValues:
        """The plan's values, or the cancel-everything values when there is no plan."""
        return self.values if self.values is not None else self.imputed

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)

    @classmethod
    def from_json(cls, line: str) -> "RunRecord":
        data: dict[str, Any] = json.loads(line)
        values = data.pop("values")
        imputed = data.pop("imputed")
        return cls(
            values=StageValues(**values) if values is not None else None,
            imputed=StageValues(**imputed),
            **data,
        )


def plan_fingerprint(plan: Plan) -> str:
    """SHA-256 of what a plan decides: assignments, cancellations and moves, in a fixed order.

    The log version and the status are left out: they say when and how the plan was applied, not
    what it does, so the same decisions give the same fingerprint on any run.
    """
    content: dict[str, object] = {
        "assignments": sorted([a.activity_id, a.room_id, a.start_min] for a in plan.assignments),
        "cancelled": sorted(plan.cancelled),
        "moves": sorted(
            [m.pool_id, m.activity_id, m.units, m.start_min, m.end_min] for m in plan.moves
        ),
    }
    if plan.online:  # left out when empty, so plans without online classes keep their v1 hash
        content["online"] = sorted(plan.online)
    text = json.dumps(content, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def cancelled_by_tier(problem: RecoveryProblem, plan: Plan) -> list[int]:
    """Cancelled movable classes per priority tier; empty when the problem has no tiers.

    A v2 flat-priority instance plans with priority off, but is counted by the tiers its
    priority twin uses (`V2_CONFIG`), so the two runs can be compared tier by tier.
    """
    options = problem.objective
    if options is not None and options.priority_active:
        tiers = dict(options.priority_tiers)
    elif problem.provenance is not None and problem.provenance.variant == "flat-priority":
        tiers = V2_CONFIG.priority.tiers_for(problem)
    else:
        return []
    counts = [0] * PRIORITY_TIERS
    for activity_id in plan.cancelled & problem.movable_activity_ids:
        counts[tiers.get(activity_id, 0)] += 1
    return counts


def makeup_classes(problem: RecoveryProblem, plan: Plan) -> int:
    """Placed movable classes that start after the window (a make-up slot)."""
    return sum(
        a.start_min >= problem.window.end
        for a in plan.assignments
        if a.activity_id in problem.movable_activity_ids
    )


def cancel_everything_values(problem: RecoveryProblem) -> StageValues:
    """Score of cancelling every movable class: what a method without a plan is imputed with."""
    plan = Plan(
        based_on_version=0, assignments=(), cancelled=problem.movable_activity_ids, moves=()
    )
    return evaluate(problem, plan)


def metric(values: StageValues, name: str) -> int:
    return int(getattr(values, name))
