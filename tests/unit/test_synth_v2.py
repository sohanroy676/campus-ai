"""Generator version 2 (ADR 0017): Phase 2 features, its own stream, v1 untouched."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from smartcampus.config.model import preset
from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.generator.scenario import dump_scenario, load_scenario, save_scenario
from smartcampus.generator.synth import GeneratorError, generate_scenario
from smartcampus.generator.synth_v2 import V2_CONFIG
from smartcampus.rules.validator import validate


def v2(
    severity: str = "room", seed: int = 1, size: str = "small", load: int = 75
) -> RecoveryProblem:
    return generate_scenario(size, load, severity, seed, version="2")


def test_the_standard_preset_holds_the_v2_settings() -> None:
    standard = preset("standard")
    assert standard.objective == V2_CONFIG.objective
    assert standard.priority == V2_CONFIG.priority
    assert standard.fallback == V2_CONFIG.fallback


@pytest.mark.parametrize("severity", ["room", "building", "hold", "power_cut", "heatwave"])
def test_v2_scenarios_carry_kinds_years_history_and_the_v2_objective(severity: str) -> None:
    problem = v2(severity)
    assert problem.provenance is not None and problem.provenance.generator_version == "2"
    assert all(
        a.kind in {"lab", "lecture", "tutorial", "internal_test"} for a in problem.activities
    )
    assert all(a.kind == "lab" for a in problem.activities if "lab" in a.allowed_room_types)
    assert all(c.year in {1, 2, 3, 4} for c in problem.cohorts)
    assert problem.prior_moves_this_term and all(
        n > 0 for n in problem.prior_moves_this_term.values()
    )
    assert problem.objective is not None and problem.objective.priority_active
    assert problem.fallback == V2_CONFIG.fallback
    tiers = problem.objective.priority_tiers
    for a in problem.activities:
        expected = max(
            {"internal_test": 2, "lab": 1}.get(a.kind or "", 0),
            1 if problem.cohort(a.cohort_id).year == 4 else 0,
        )
        assert tiers.get(a.id, 0) == expected
    everything = Plan(based_on_version=0, cancelled=problem.movable_activity_ids)
    assert validate(problem, everything) == []  # always solvable


def test_v2_is_repeatable_and_round_trips_through_its_file(tmp_path: Path) -> None:
    problem = v2("power_cut", seed=3)
    assert dump_scenario(problem) == dump_scenario(v2("power_cut", seed=3))
    path = tmp_path / "s.json"
    save_scenario(problem, path)
    assert load_scenario(path) == problem


def test_a_power_cut_spares_generator_backed_rooms_in_one_building() -> None:
    for seed in range(1, 6):
        problem = v2("power_cut", seed=seed, size="medium")
        hit = {f.room_id for f in problem.faults}
        buildings = {problem.campus.room(r).building_id for r in hit}
        assert len(buildings) == 1
        [building] = buildings
        rooms = {r.id for r in problem.campus.rooms if r.building_id == building}
        assert hit < rooms  # at least one backed room keeps power
        assert {f.kind for f in problem.faults} == {"power_outage"}


def test_a_heatwave_takes_out_rooms_across_campus() -> None:
    problem = v2("heatwave", size="medium")
    assert {f.kind for f in problem.faults} == {"ac_failure"}
    assert len({f.room_id for f in problem.faults}) > 2
    assert len({f.interval for f in problem.faults}) == 1


def test_version_1_refuses_the_new_severities_and_unknown_versions_are_refused() -> None:
    with pytest.raises(GeneratorError, match="severity"):
        generate_scenario("small", 75, "power_cut", 1)
    with pytest.raises(GeneratorError, match="version"):
        generate_scenario("small", 75, "room", 1, version="3")


def test_version_1_output_has_none_of_the_v2_fields() -> None:
    problem = generate_scenario("small", 75, "room", 1)
    assert all(a.kind is None for a in problem.activities)
    text = dump_scenario(problem)
    for field in ("year", "prior_moves_this_term", "objective", "fallback"):
        assert f'"{field}"' not in text


def test_the_flat_priority_variant_is_the_same_instance_with_priority_off() -> None:
    on = v2("heatwave", seed=2)
    flat = generate_scenario("small", 75, "heatwave", 2, version="2", variant="flat-priority")
    assert flat.activities == on.activities and flat.faults == on.faults
    assert flat.movable_activity_ids == on.movable_activity_ids
    assert flat.objective is not None and not flat.objective.priority_active
    assert flat.objective.fairness_per_person == 1 and flat.fallback == on.fallback
    assert flat.provenance is not None and flat.provenance.variant == "flat-priority"
    with pytest.raises(GeneratorError, match="variant"):
        generate_scenario("small", 75, "room", 1, variant="flat-priority")


def test_v2_files_do_not_depend_on_the_string_hash_seed() -> None:
    """Sets dump in hash order unless sorted; the same file must come out of every process."""
    code = (
        "from smartcampus.generator.synth import generate_scenario;"
        "from smartcampus.generator.scenario import dump_scenario;"
        "print(dump_scenario(generate_scenario('small', 50, 'heatwave', 1, version='2')), end='')"
    )
    outputs = {
        subprocess.run(
            [sys.executable, "-c", code],
            env={**os.environ, "PYTHONHASHSEED": str(seed)},
            capture_output=True,
            check=True,
            text=True,
        ).stdout
        for seed in range(8)
    }
    assert len(outputs) == 1


def test_a_flat_priority_run_is_counted_by_its_twins_tiers() -> None:
    from smartcampus.eval.metrics import cancelled_by_tier

    weighted = generate_scenario("small", 90, "building", 11, version="2")
    flat = generate_scenario("small", 90, "building", 11, version="2", variant="flat-priority")
    tiers = weighted.objective.priority_tiers if weighted.objective else {}
    movable = sorted(flat.movable_activity_ids)
    plan = Plan(based_on_version=0, cancelled=frozenset(movable))
    expected = [0, 0, 0]
    for activity_id in movable:
        expected[tiers.get(activity_id, 0)] += 1
    assert sum(expected[1:]) > 0  # the instance has high-priority classes to count
    assert cancelled_by_tier(flat, plan) == expected == cancelled_by_tier(weighted, plan)
    v1 = generate_scenario("small", 90, "building", 11)
    assert cancelled_by_tier(v1, Plan(based_on_version=0)) == []
