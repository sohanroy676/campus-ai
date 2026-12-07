"""Phase 5 and 6 commands: `risk` (uncertain repair times), `room-risk` (degradation model),
`maintain` (maintenance in idle slots), ADR 0020; `energy` (estimates, waste, reassignment),
ADR 0021."""

from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError

from smartcampus.config.model import ConfigError, apply_config, load_config
from smartcampus.coordinator.run import Method, plan_with_method
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import format_minute
from smartcampus.energy.model import EnergyEstimate, EnergyPolicy
from smartcampus.energy.reassign import ReassignError, reassign_rooms, timetable_estimate
from smartcampus.generator.scenario import ScenarioError, load_scenario, save_scenario
from smartcampus.maintenance.degradation import AssetError, read_assets, room_risk, with_risk
from smartcampus.maintenance.schedule import JobError, read_jobs, schedule_maintenance
from smartcampus.solver.objective import evaluate
from smartcampus.uncertainty.repair import DEFAULT_SAMPLES, DEFAULT_SPREAD, exposure, robust_problem

ops = typer.Typer()


def _load(scenario: Path, config: str | None, command: str) -> RecoveryProblem:
    try:
        problem = load_scenario(scenario)
        return problem if config is None else apply_config(problem, load_config(config))
    except (ScenarioError, ConfigError) as error:
        typer.echo(f"smartcampus {command}: {error}", err=True)
        raise typer.Exit(code=2) from error


@ops.command()
def risk(
    scenario: Annotated[Path, typer.Argument(help="Scenario JSON file.")],
    method: Annotated[Method, typer.Option(help="Recovery method.")] = Method.JOINT,
    quantile: Annotated[
        float, typer.Option(help="Plan against this quantile of each repair length.")
    ] = 0.8,
    spread: Annotated[
        float, typer.Option(help="Spread (sigma of the log) of repair lengths.")
    ] = DEFAULT_SPREAD,
    samples: Annotated[int, typer.Option(help="Sampled repair lengths.", min=1)] = DEFAULT_SAMPLES,
    seed: Annotated[int, typer.Option(help="Seed for the samples.")] = 1,
    config: Annotated[str | None, typer.Option(help="Campus configuration or preset.")] = None,
) -> None:
    """Compare the plan for the estimated repair with a plan for a pessimistic repair.

    Exit codes: 0 done; 2 bad scenario file or options.
    """
    if not 0.5 <= quantile < 1 or spread <= 0:
        typer.echo("smartcampus risk: quantile is 0.5 to below 1, spread above 0", err=True)
        raise typer.Exit(code=2)
    nominal = _load(scenario, config, "risk")
    robust = robust_problem(nominal, quantile, spread)
    typer.echo(f"Repair lengths: lognormal, median = estimate, spread {spread}; {samples} samples")
    typer.echo("plan            cancelled  people moved  classes hit again (mean / P(any) / worst)")
    for label, problem in (("estimate", nominal), (f"P{round(quantile * 100)}", robust)):
        plan = plan_with_method(problem, method, 0).plan
        values = evaluate(problem, plan)
        hit = exposure(problem, plan, samples, seed, spread, estimates=nominal.faults)
        typer.echo(
            f"{label:<15} {values.cancellations:>9}  {values.people_moved:>12}  "
            f"{hit.mean_hit:.2f} / {hit.p_any_hit:.0%} / {hit.worst_hit}"
        )


@ops.command("room-risk")
def room_risk_(
    scenario: Annotated[Path, typer.Argument(help="Scenario JSON file.")],
    assets: Annotated[Path, typer.Argument(help="Asset register CSV.")],
    out: Annotated[Path, typer.Option(help="Scenario JSON to write with room risk set.")],
    horizon_days: Annotated[int, typer.Option(help="Risk horizon in days.", min=1)] = 7,
) -> None:
    """Score each room's failure risk from an asset register and write it into the scenario.

    Exit codes: 0 written; 2 bad input.
    """
    problem = _load(scenario, None, "room-risk")
    try:
        risk_by_room = room_risk(read_assets(assets), horizon_days)
        campus = with_risk(problem.campus, risk_by_room)
    except AssetError as error:
        typer.echo(f"smartcampus room-risk: {error}", err=True)
        raise typer.Exit(code=2) from error
    save_scenario(problem.model_copy(update={"campus": campus}), out)
    for room_id, percent in sorted(risk_by_room.items(), key=lambda kv: (-kv[1], kv[0])):
        typer.echo(f"{room_id:<16} {percent:>3}% chance of a failure in {horizon_days} days")
    typer.echo(f"Scenario: {out}")


@ops.command()
def maintain(
    scenario: Annotated[Path, typer.Argument(help="Scenario JSON file.")],
    jobs: Annotated[
        Path, typer.Argument(help="Maintenance jobs CSV (id, room, minutes, due_day).")
    ],
    crews: Annotated[int, typer.Option(help="Jobs that may run at once.", min=1)] = 1,
    out: Annotated[
        Path | None, typer.Option(help="Write the scenario with the jobs as planned closures.")
    ] = None,
) -> None:
    """Put maintenance jobs into idle slots of their rooms; riskier rooms first.

    Exit codes: 0 every job placed; 1 some job has no idle slot before its due day; 2 bad input.
    """
    problem = _load(scenario, None, "maintain")
    try:
        plan = schedule_maintenance(problem, read_jobs(jobs), crews)
    except JobError as error:
        typer.echo(f"smartcampus maintain: {error}", err=True)
        raise typer.Exit(code=2) from error
    for item in plan.scheduled:
        typer.echo(
            f"{item.job.id:<16} {item.job.room_id:<12} {format_minute(item.start)} "
            f"for {item.job.minutes} min"
        )
    for job in plan.unscheduled:
        typer.echo(f"{job.id:<16} {job.room_id:<12} no idle slot by day {job.due_day}")
    if out is not None:
        save_scenario(problem.model_copy(update={"faults": problem.faults + plan.faults()}), out)
        typer.echo(f"Scenario: {out}")
    if plan.unscheduled:
        raise typer.Exit(code=1)


@ops.command()
def energy(
    scenario: Annotated[Path, typer.Argument(help="Scenario JSON file (the week's timetable).")],
    config: Annotated[str, typer.Option(help="Campus configuration with an [energy] section.")],
    target: Annotated[
        str | None, typer.Option(help="Override the target: cost, carbon or peak.")
    ] = None,
    reassign: Annotated[
        bool, typer.Option(help="Also propose a room reassignment with times fixed.")
    ] = False,
) -> None:
    """Estimate the week's HVAC energy, show the waste per zone, and optionally propose moving
    classes (same times) so wasteful zones can stay off. Simulated estimates only.

    Exit codes: 0 done; 2 bad input or no [energy] zones.
    """
    problem = _load(scenario, None, "energy")
    try:
        policy = load_config(config).energy
        if target is not None:
            policy = EnergyPolicy.model_validate({**policy.model_dump(), "target": target})
    except (ConfigError, ValidationError) as error:
        typer.echo(f"smartcampus energy: {error}", err=True)
        raise typer.Exit(code=2) from error
    if not policy.active:
        typer.echo("smartcampus energy: the configuration has no [energy] zones", err=True)
        raise typer.Exit(code=2)
    week = timetable_estimate(policy, problem)
    typer.echo("Estimate (configured loads, not metered):")
    typer.echo(_format_estimate(week))
    typer.echo("zone             conditioned  occupied  waste (h)")
    for use in week.zones:
        typer.echo(
            f"{use.zone:<16} {use.conditioned_min / 60:>11.1f}  {use.occupied_min / 60:>8.1f}  "
            f"{use.waste_min / 60:>9.1f}"
        )
    if not reassign:
        return
    try:
        result = reassign_rooms(problem, policy)
    except ReassignError as error:
        typer.echo(f"smartcampus energy: {error}", err=True)
        raise typer.Exit(code=2) from error
    typer.echo(f"Reassignment for target {policy.target} (times fixed, rule-checked):")
    for activity_id, old, new in result.moved:
        typer.echo(f"  {activity_id}: {old} -> {new}")
    if not result.moved:
        typer.echo("  no change lowers the target")
    typer.echo("After:")
    typer.echo(_format_estimate(result.after))


def _format_estimate(e: EnergyEstimate) -> str:
    return (
        f"  {e.kwh:.1f} kWh, cost {e.cost:.2f}, {e.carbon_kg:.1f} kg CO2, peak {e.peak_kw:.1f} kW"
    )
