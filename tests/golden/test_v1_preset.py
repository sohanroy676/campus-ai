"""The Phase 1 gate: the v1.0 configuration preset reproduces the v1.0 evaluation's plans exactly.

For a few small frozen instances on which no method hit a time limit in the v1.0 run (so the
plans are deterministic with `num_workers=1`, `random_seed=42`), every method is run with the
v1.0 preset and its plan fingerprint must equal the `plan_hash` in `docs/results/v1.0/`.
Phase 1 code (configuration, loans, the optional objective terms) must leave these unchanged.
"""

import json
from pathlib import Path

import pytest

from smartcampus.config.model import preset
from smartcampus.coordinator.run import Method, run_scenario
from smartcampus.eval.metrics import plan_fingerprint
from smartcampus.generator.scenario import dump_scenario, load_scenario
from smartcampus.sim.store import EventStore

ROOT = Path(__file__).parents[2]
RESULTS = ROOT / "docs" / "results" / "v1.0" / "results.jsonl"
FROZEN = ROOT / "scenarios" / "frozen"
INSTANCES = (
    "small-l75-hold-s1",
    "small-l50-room-s8",
    "small-l50-hold-s15",
    "small-l90-hold-s13",
    "small-l75-building-s13",
    "small-l75-room-s4",
)


def v1_records() -> dict[tuple[str, str], dict[str, object]]:
    records = {}
    for line in RESULTS.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r["instance"] in INSTANCES:
            records[(r["instance"], r["method"])] = r
    return records


RECORDS = v1_records()


def test_the_chosen_instances_are_deterministic_in_the_v1_run() -> None:
    assert len(RECORDS) == len(INSTANCES) * len(Method)
    assert all(not r["limit_hit"] and r["status"] == "plan" for r in RECORDS.values())


@pytest.mark.parametrize("method", list(Method), ids=lambda m: m.value)
@pytest.mark.parametrize("instance", INSTANCES)
def test_the_v1_preset_reproduces_the_v1_plan(instance: str, method: Method) -> None:
    problem = load_scenario(FROZEN / f"{instance}.json")
    with EventStore() as store:
        result = run_scenario(problem, method, store, config=preset("v1.0"))
    assert plan_fingerprint(result.plan) == RECORDS[(instance, method.value)]["plan_hash"]


def test_phase1_fields_do_not_change_a_v1_scenario_file() -> None:
    """Empty loans and no objective options are left out, so frozen files stay byte for byte."""
    path = FROZEN / f"{INSTANCES[0]}.json"
    assert dump_scenario(load_scenario(path)) == path.read_text(encoding="utf-8")
