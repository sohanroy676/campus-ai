"""Generator version 2 additions (ADR 0017): what Phase 2 needs in a scenario.

- Kinds of class (`lab` for lab rooms; `lecture`, `tutorial` or `internal_test` otherwise) and a
  year of study per cohort, so priority presets have something to key on.
- A term move history per cohort (`prior_moves_this_term`), for the fairness term.
- Two disruptions common in India: a building `power_cut` in which generator-backed rooms stay
  usable, and a `heatwave` that takes out the air conditioning of several rooms across campus.
- The v2 objective and fallback ladder (`V2_CONFIG`), resolved into the scenario, so every method
  scores the same objective and the file alone repeats a run.

Only version 2 calls this module, with its own random stream, so version 1 output is unchanged.
"""

import random
from typing import Any, Final

from smartcampus.config.model import CampusConfig, PriorityPolicy, apply_config
from smartcampus.domain.entities import Activity, Campus, Cohort, Fault, SafetyHold
from smartcampus.domain.problem import (
    FallbackOptions,
    NoticeBand,
    ObjectiveOptions,
    RecoveryProblem,
)
from smartcampus.domain.time import (
    MINUTES_PER_DAY,
    SLOT_MINUTES,
    Interval,
    end_of_teaching_day,
)

PLAN_LEAD_MIN: Final = 120  # the disruption is known two hours before it starts
V2_ONLY_SEVERITIES: Final = ("power_cut", "heatwave")
V2_VARIANTS: Final = ("flat-priority",)
BACKED_SHARE: Final = 0.25  # rooms per building on generator backup in a power cut
HEATWAVE_SHARE: Final = 0.2  # rooms across campus whose AC fails in a heatwave
TERM_HISTORY: Final = (0, 0, 0, 1, 1, 2, 3, 4)  # earlier moves this term, drawn per cohort

# The objective of every v2 scenario; `config/presets/standard.toml` holds the same settings
# (tests/unit/test_synth_v2.py checks it). Changing it needs a new generator version.
V2_CONFIG: Final = CampusConfig(
    name="generator-v2",
    objective=ObjectiveOptions(
        notice_bands=(
            NoticeBand(within_min=1440, per_person=1),
            NoticeBand(within_min=120, per_person=2),
        ),
        fairness_per_person=1,
        fairness_cap=3,
    ),
    priority=PriorityPolicy(
        by_kind={"internal_test": 2, "lab": 1, "practical": 1},
        by_year={4: 1},
        cancel_weights=(1, 3, 10),
        people_multipliers=(1, 2, 3),
    ),
    fallback=FallbackOptions(
        makeup_kinds=frozenset({"lecture", "tutorial"}), makeup_days=1, makeup_per_person=2
    ),
)


def _kind(rng: random.Random, activity: Activity) -> str:
    if "lab" in activity.allowed_room_types:
        return "lab"
    roll = rng.random()
    if roll < 0.08:
        return "internal_test"
    return "tutorial" if roll < 0.33 else "lecture"


def v2_people_and_kinds(
    rng: random.Random, cohorts: tuple[Cohort, ...], activities: tuple[Activity, ...]
) -> tuple[tuple[Cohort, ...], tuple[Activity, ...], dict[str, Any]]:
    """Years, kinds and the term history; returns extra problem fields as the last item."""
    cohorts = tuple(c.model_copy(update={"year": rng.randint(1, 4)}) for c in cohorts)
    activities = tuple(a.model_copy(update={"kind": _kind(rng, a)}) for a in activities)
    history = {c.id: n for c in cohorts if (n := rng.choice(TERM_HISTORY))}
    return cohorts, activities, {"prior_moves_this_term": history}


def v2_disruption(
    rng: random.Random, campus: Campus, activities: tuple[Activity, ...], severity: str
) -> tuple[tuple[Fault, ...], tuple[SafetyHold, ...], int]:
    """A power cut or a heatwave that starts when a chosen class does."""
    target = rng.choice(activities)
    day = target.start_min // MINUTES_PER_DAY
    length = rng.choice((4, 6, 8)) * SLOT_MINUTES
    interval = Interval(
        start=target.start_min, end=min(target.start_min + length, end_of_teaching_day(day))
    )
    plan_time = max(0, interval.start - PLAN_LEAD_MIN)
    target_room = campus.room(target.room_id)
    if severity == "power_cut":
        others = [
            r
            for r in campus.rooms
            if r.building_id == target_room.building_id and r.id != target_room.id
        ]
        backed = set(r.id for r in rng.sample(others, max(1, round(BACKED_SHARE * len(others)))))
        hit = [target_room, *(r for r in others if r.id not in backed)]
        kind = "power_outage"
    else:
        others = [r for r in campus.rooms if r.id != target_room.id]
        hit = [target_room, *rng.sample(others, round(HEATWAVE_SHARE * len(others)))]
        kind = "ac_failure"
    faults = tuple(
        Fault(id=f"fault-{i + 1:02d}", room_id=r.id, kind=kind, interval=interval)
        for i, r in enumerate(sorted(hit, key=lambda r: r.id))
    )
    return faults, (), plan_time


def v2_objective(problem: RecoveryProblem, variant: str | None = None) -> RecoveryProblem:
    """The problem with the v2 objective and fallback ladder resolved into it.

    Variant "flat-priority" keeps everything but the priority weights, which are all 1."""
    config = V2_CONFIG
    if variant == "flat-priority":
        config = config.model_copy(update={"priority": PriorityPolicy()})
    return apply_config(problem, config)
