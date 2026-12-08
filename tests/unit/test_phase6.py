"""Phase 6 (ADR 0020): degradation model, risk-aware placement, maintenance in idle slots, and
recovery over uncertain repair times."""

from pathlib import Path

import pytest
from builders import asg, at, evolve, make_activity, make_campus, make_plan, make_problem
from typer.testing import CliRunner

from smartcampus.cli import app
from smartcampus.config.model import config_hash, preset
from smartcampus.domain.entities import Fault, SafetyHold
from smartcampus.domain.problem import ObjectiveOptions, RecoveryProblem
from smartcampus.domain.time import Interval
from smartcampus.generator.scenario import dump_scenario, load_scenario
from smartcampus.impact.derive import derive_recovery
from smartcampus.maintenance.degradation import (
    Asset,
    AssetError,
    read_assets,
    room_risk,
    with_risk,
)
from smartcampus.maintenance.schedule import Job, JobError, read_jobs, schedule_maintenance
from smartcampus.solver.objective import people_cost
from smartcampus.solver.solve import SolverSettings, solve
from smartcampus.uncertainty.repair import exposure, quantile_factor, robust_problem

ROOT = Path(__file__).parents[2]
EXAMPLES = ROOT / "docs" / "examples" / "maintenance"
DEMO = ROOT / "scenarios" / "dev" / "ac-failure.json"
FAST = SolverSettings(stage_seconds=(5, 5, 5, 5, 5, 5))


# --- degradation model ---------------------------------------------------------------------------


def test_older_more_faulty_less_serviced_assets_are_riskier() -> None:
    new = Asset("a", "A1", "ac", age_years=1, life_years=10)
    old = Asset("b", "A1", "ac", age_years=9, life_years=10)
    faulty = Asset("c", "A1", "ac", age_years=9, life_years=10, faults_90d=3)
    neglected = Asset("d", "A1", "ac", age_years=9, life_years=10, days_since_service=730)
    assert new.daily_hazard() < old.daily_hazard() < faulty.daily_hazard()
    assert old.daily_hazard() < neglected.daily_hazard()
    worn_out = Asset("e", "A1", "ac", age_years=100, life_years=1, faults_90d=50)
    assert worn_out.daily_hazard() == 0.5  # capped


def test_room_risk_combines_assets_and_grows_with_the_horizon() -> None:
    assets = [
        Asset("a", "A1", "ac", age_years=9, life_years=10),
        Asset("b", "A1", "power", age_years=20, life_years=25),
        Asset("c", "A2", "projector", age_years=1, life_years=6),
    ]
    week, month = room_risk(assets, 7), room_risk(assets, 30)
    assert week["A1"] > week["A2"] >= 0
    assert month["A1"] > week["A1"]
    single = room_risk(assets[:1], 7)["A1"]
    assert week["A1"] > single


def test_the_example_register_reads_and_sets_room_risk() -> None:
    risk = room_risk(read_assets(EXAMPLES / "assets.csv"))
    campus = with_risk(load_scenario(DEMO).campus, risk)
    assert campus.room("AI-Lab-01").risk == max(risk.values())
    with pytest.raises(AssetError, match="unknown room"):
        with_risk(make_campus(), {"nowhere": 5})


def test_a_bad_asset_register_names_the_line(tmp_path: Path) -> None:
    bad = tmp_path / "assets.csv"
    bad.write_text("id,room,kind,age_years,life_years\na,A1,ac,old,10\n", encoding="utf-8")
    with pytest.raises(AssetError, match=r"assets\.csv:2"):
        read_assets(bad)
    bad.write_text("id,room,kind,age_years,life_years\na,A1,ac,1,0\n", encoding="utf-8")
    with pytest.raises(AssetError, match="life > 0"):
        read_assets(bad)


# --- risk-aware placement ------------------------------------------------------------------------


def risky_problem(risk_per_person: int) -> RecoveryProblem:
    """act1 must leave A1 (closed 10:00-11:00); A2 is risky, B1 is safe but in another building."""
    campus = make_campus()
    rooms = tuple(evolve(r, risk=80) if r.id == "A2" else r for r in campus.rooms)
    return make_problem(
        campus=evolve(campus, rooms=rooms),
        activities=(make_activity(allowed_room_types=frozenset({"lecture"})),),
        faults=(
            Fault(
                id="ac", room_id="A1", kind="ac", interval=Interval(start=at(1, 10), end=at(1, 11))
            ),
        ),
        objective=ObjectiveOptions(risk_per_person=risk_per_person) if risk_per_person else None,
    )


def test_a_risky_room_costs_more_only_when_the_weight_is_set() -> None:
    plain, risky = risky_problem(0), risky_problem(1)
    act = plain.activity("act1")
    assert people_cost(plain, act, "A2", at(1, 10)) == people_cost(plain, act, "B1", at(1, 10))
    # 26 people x 1 x 80% / 10 = 208 extra in A2
    extra = people_cost(risky, act, "A2", at(1, 10)) - people_cost(risky, act, "B1", at(1, 10))
    assert extra == 26 * 80 // 10


def test_the_solver_avoids_the_risky_room_when_asked() -> None:
    assert solve(risky_problem(0), FAST).plan.assignments == (asg("act1", "A2", at(1, 10)),)
    assert solve(risky_problem(1), FAST).plan.assignments == (asg("act1", "B1", at(1, 10)),)


def test_the_v1_preset_hash_ignores_the_default_risk_weight() -> None:
    v1 = preset("v1.0")
    changed = v1.model_copy(
        update={"objective": v1.objective.model_copy(update={"risk_per_person": 1})}
    )
    assert config_hash(changed) != config_hash(v1)
    assert config_hash(v1) == "179b0b11" + config_hash(v1)[8:]  # still the pinned v1.0 hash


def test_scenario_json_leaves_out_a_zero_risk_weight_and_keeps_a_set_one() -> None:
    path = ROOT / "scenarios" / "v2" / "small-l50-room-s1.json"
    problem = load_scenario(path)
    assert problem.objective is not None and problem.objective.risk_per_person == 0
    assert dump_scenario(problem) == path.read_text(encoding="utf-8")  # v2 file unchanged
    weighted = problem.model_copy(
        update={"objective": problem.objective.model_copy(update={"risk_per_person": 2})}
    )
    text = dump_scenario(weighted)
    assert '"risk_per_person": 2' in text
    assert dump_scenario(problem.model_validate_json(text)) == text


# --- maintenance in idle slots -------------------------------------------------------------------


def test_jobs_go_into_idle_slots_and_never_touch_a_class() -> None:
    problem = load_scenario(DEMO)
    jobs = read_jobs(EXAMPLES / "jobs.csv")
    plan = schedule_maintenance(problem, jobs)
    assert plan.unscheduled == ()
    assert len(plan.scheduled) == 3
    with_jobs = derive_recovery(
        problem.model_copy(update={"faults": problem.faults + plan.faults()})
    )
    assert with_jobs.movable_activity_ids == derive_recovery(problem).movable_activity_ids


def test_riskier_rooms_go_first_and_crews_limit_parallel_jobs() -> None:
    campus = make_campus()
    rooms = tuple(evolve(r, risk=50) if r.id == "B1" else r for r in campus.rooms)
    problem = make_problem(
        campus=evolve(campus, rooms=rooms), activities=(), movable_activity_ids=frozenset()
    )
    jobs = [Job("a", "A2", 60, 4), Job("b", "B1", 60, 4)]
    one_crew = schedule_maintenance(problem, jobs, crews=1)
    assert [(s.job.id, s.start) for s in one_crew.scheduled] == [("b", at(1, 8)), ("a", at(1, 9))]
    two = schedule_maintenance(problem, jobs, crews=2)
    assert {s.start for s in two.scheduled} == {at(1, 8)}


def test_a_job_with_no_idle_slot_before_its_due_day_is_reported() -> None:
    whole_week = Interval(start=at(0, 0), end=at(5, 0))
    problem = make_problem(
        activities=(),
        movable_activity_ids=frozenset(),
        holds=(SafetyHold(target_kind="room", target_id="A1", interval=whole_week),),
    )
    plan = schedule_maintenance(problem, [Job("x", "A1", 30, 4), Job("y", "A2", 30, 0)])
    assert [j.id for j in plan.unscheduled] == ["x", "y"]  # y is due Monday, before plan time
    with pytest.raises(JobError, match="unknown room"):
        schedule_maintenance(problem, [Job("z", "Z9", 30, 4)])


def test_a_bad_job_list_names_the_line(tmp_path: Path) -> None:
    bad = tmp_path / "jobs.csv"
    bad.write_text("id,room,minutes,due_day\nx,A1,0,2\n", encoding="utf-8")
    with pytest.raises(JobError, match=r"jobs\.csv:2"):
        read_jobs(bad)
    bad.write_text("id,room,minutes,due_day\nx,A1,30,2\nx,A2,30,2\n", encoding="utf-8")
    with pytest.raises(JobError, match="used twice"):
        read_jobs(bad)


# --- uncertain repair times ----------------------------------------------------------------------


def overrun_problem() -> RecoveryProblem:
    """A1 closed Tue 10:00-11:00 (estimate); act1 there 10:00-11:00, ex2 in A1 at 11:00 (fixed
    unless the repair overruns)."""
    after = make_activity(id="ex2", cohort_id="c2", faculty_ids=("f2",), start_min=at(1, 11))
    return derive_recovery(
        make_problem(
            activities=(make_activity(), after),
            faults=(
                Fault(
                    id="ac",
                    room_id="A1",
                    kind="ac",
                    interval=Interval(start=at(1, 10), end=at(1, 11)),
                ),
            ),
        )
    )


def test_the_quantile_factor_is_one_at_the_median_and_grows_above_it() -> None:
    assert quantile_factor(0.5) == pytest.approx(1.0)
    assert quantile_factor(0.9) > quantile_factor(0.8) > 1
    with pytest.raises(ValueError):
        quantile_factor(1.0)


def test_a_robust_problem_stretches_repairs_and_moves_more_classes() -> None:
    nominal = overrun_problem()
    assert nominal.movable_activity_ids == {"act1", "ex2"}
    robust = robust_problem(nominal, 0.9)
    (fault,) = robust.faults
    assert fault.interval.end > at(1, 11)
    assert robust.window.end >= nominal.window.end
    assert robust_problem(nominal, 0.5) is nominal


def test_exposure_counts_classes_a_longer_repair_would_hit_again() -> None:
    nominal = overrun_problem()
    stay_after = make_plan(
        asg("act1", "A2", at(1, 10)),
        *([asg("ex2", "A1", at(1, 11))] if "ex2" in nominal.movable_activity_ids else []),
    )
    hit = exposure(nominal, stay_after, samples=200, seed=3)
    assert 0 < hit.p_any_hit < 1  # ex2 is hit whenever the repair runs past 11:00 (about half)
    assert hit.worst_hit == 1
    robust = robust_problem(nominal, 0.95)
    plan = solve(robust, FAST).plan
    safe = exposure(robust, plan, samples=200, seed=3, estimates=nominal.faults)
    assert safe.mean_hit < hit.mean_hit
    assert exposure(nominal, stay_after, samples=200, seed=3) == hit  # seeded


def test_the_risk_command_compares_both_plans() -> None:
    result = CliRunner().invoke(app, ["risk", str(DEMO), "--samples", "20"])
    assert result.exit_code == 0, result.output
    assert "estimate" in result.output and "P80" in result.output
    bad = CliRunner().invoke(app, ["risk", str(DEMO), "--quantile", "0.3"])
    assert bad.exit_code == 2


def test_the_maintain_command_writes_planned_closures(tmp_path: Path) -> None:
    out = tmp_path / "with-jobs.json"
    result = CliRunner().invoke(
        app, ["maintain", str(DEMO), str(EXAMPLES / "jobs.csv"), "--out", str(out)]
    )
    assert result.exit_code == 0, result.output
    kinds = [f.kind for f in load_scenario(out).faults]
    assert kinds.count("maintenance") == 3
