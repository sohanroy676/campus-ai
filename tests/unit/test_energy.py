"""Energy (Phase 5, ADR 0021): estimates, waste, targets and week-wide room reassignment with
times fixed. Simulated estimates only."""

from pathlib import Path

import pytest
from builders import at, make_activity, make_campus, make_problem
from pydantic import ValidationError
from typer.testing import CliRunner

from smartcampus.cli import app
from smartcampus.config.model import config_hash, load_config, preset
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.energy.model import (
    EnergyPolicy,
    HourBand,
    Zone,
    building_zones,
    estimate,
    room_zones,
)
from smartcampus.energy.reassign import (
    ReassignError,
    _week_problem,
    reassign_rooms,
    timetable_estimate,
)
from smartcampus.generator.scenario import load_scenario
from smartcampus.rules.validator import validate

ROOT = Path(__file__).parents[2]
DEMO = ROOT / "scenarios" / "dev" / "ac-failure.json"
DEMO_ENERGY = ROOT / "docs" / "examples" / "energy" / "campus.toml"
FLAT = (HourBand(from_hour=0, to_hour=24, value=10),)


def policy(**fields: object) -> EnergyPolicy:
    base: dict[str, object] = {
        "zones": (Zone(id="z1", rooms=("A1",), kw=6.0, lead_min=30),),
        "tariff": FLAT,
        "carbon": (HourBand(from_hour=0, to_hour=24, value=500),),
    }
    return EnergyPolicy.model_validate({**base, **fields})


# --- estimates -----------------------------------------------------------------------------------


def test_a_class_costs_its_hour_plus_the_lead_time() -> None:
    e = estimate(policy(), [("A1", at(1, 10), at(1, 11))])
    assert e.kwh == pytest.approx(6.0 * 1.5)  # 30 min lead + 60 min class
    assert e.cost == pytest.approx(90.0)
    assert e.carbon_kg == pytest.approx(4.5)
    assert e.peak_kw == 6.0
    (use,) = e.zones
    assert (use.conditioned_min, use.occupied_min, use.waste_min) == (90, 60, 30)


def test_a_short_gap_keeps_the_zone_on_and_a_long_one_does_not() -> None:
    short = estimate(policy(), [("A1", at(1, 10), at(1, 11)), ("A1", at(1, 11, 30), at(1, 12))])
    assert short.zones[0].conditioned_min == 30 + 120  # lead, then on through the gap
    long = estimate(policy(), [("A1", at(1, 10), at(1, 11)), ("A1", at(1, 13), at(1, 14))])
    assert long.zones[0].conditioned_min == 2 * 90


def test_rooms_outside_every_zone_use_nothing_and_the_tariff_follows_the_hour() -> None:
    assert estimate(policy(), [("B1", at(1, 10), at(1, 11))]).kwh == 0
    banded = policy(
        tariff=(
            HourBand(from_hour=0, to_hour=18, value=1),
            HourBand(from_hour=18, to_hour=24, value=100),
        )
    )
    day = estimate(banded, [("A1", at(1, 16), at(1, 17))])
    evening = estimate(banded, [("A1", at(1, 18, 30), at(1, 19, 30))])
    assert evening.cost > 50 * day.cost


def test_peak_adds_zones_on_at_the_same_time() -> None:
    two = policy(
        zones=(
            Zone(id="z1", rooms=("A1",), kw=6.0, lead_min=0),
            Zone(id="z2", rooms=("A2",), kw=4.0, lead_min=0),
        )
    )
    together = estimate(two, [("A1", at(1, 10), at(1, 11)), ("A2", at(1, 10), at(1, 11))])
    apart = estimate(two, [("A1", at(1, 10), at(1, 11)), ("A2", at(1, 12), at(1, 13))])
    assert (together.peak_kw, apart.peak_kw) == (10.0, 6.0)
    assert together.kwh == apart.kwh


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"tariff": (HourBand(from_hour=0, to_hour=12, value=1),)}, "cover every hour"),
        (
            {"zones": (Zone(id="a", rooms=("A1",), kw=1), Zone(id="b", rooms=("A1",), kw=1))},
            "at most one zone",
        ),
        ({"target": "comfort"}, "target"),
    ],
)
def test_bad_energy_settings_are_refused(fields: dict[str, object], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        policy(**fields)


def test_zone_helpers_cover_every_room() -> None:
    campus = make_campus()
    assert {r for z in building_zones(campus) for r in z.rooms} == {"A1", "A2", "B1"}
    assert [z.id for z in room_zones(campus)] == ["A1", "A2", "B1"]


# --- reassignment --------------------------------------------------------------------------------


def demo() -> tuple[RecoveryProblem, EnergyPolicy]:
    problem = load_scenario(DEMO)
    return problem, load_config(DEMO_ENERGY).energy


def test_reassignment_keeps_times_obeys_every_rule_and_lowers_the_target() -> None:
    problem, energy = demo()
    result = reassign_rooms(problem, energy)
    assert result.moved == (("data-lecture", "Lec-A1", "Lec-B1"),)
    assert result.after.cost < result.before.cost
    starts = {a.id: a.start_min for a in problem.activities}
    assert all(asg.start_min == starts[asg.activity_id] for asg in result.plan.assignments)
    week = _week_problem(problem)
    assert validate(week, result.plan) == []


def test_reassignment_respects_the_move_cap_and_is_deterministic() -> None:
    problem, energy = demo()
    capped = energy.model_copy(update={"max_moves": 0})
    assert reassign_rooms(problem, capped).moved == ()
    assert reassign_rooms(problem, energy) == reassign_rooms(problem, energy)


def test_a_timetable_that_already_breaks_a_rule_is_refused() -> None:
    clash = make_activity(id="act2", cohort_id="c2", faculty_ids=("f2",))  # same room and time
    problem = make_problem(activities=(make_activity(), clash))
    with pytest.raises(ReassignError, match="R2"):
        reassign_rooms(problem, policy())


def test_the_estimate_of_an_untouched_timetable_matches_its_reassignment_start() -> None:
    problem, energy = demo()
    assert reassign_rooms(problem, energy).before == timetable_estimate(energy, problem)


# --- CLI and configuration -----------------------------------------------------------------------


def test_the_energy_command_shows_waste_and_a_reassignment() -> None:
    result = CliRunner().invoke(
        app, ["energy", str(DEMO), "--config", str(DEMO_ENERGY), "--reassign", "--target", "carbon"]
    )
    assert result.exit_code == 0, result.output
    assert "not metered" in result.output and "waste" in result.output
    assert "data-lecture: Lec-A1 -> Lec-B1" in result.output


def test_the_energy_command_needs_zones() -> None:
    result = CliRunner().invoke(app, ["energy", str(DEMO), "--config", "v1.0"])
    assert result.exit_code == 2
    assert "no [energy] zones" in result.output


def test_the_v1_preset_hash_ignores_the_default_energy_settings() -> None:
    v1 = preset("v1.0")
    assert config_hash(v1) == config_hash(v1.model_copy(update={"energy": EnergyPolicy()}))
    assert config_hash(v1.model_copy(update={"energy": policy()})) != config_hash(v1)
