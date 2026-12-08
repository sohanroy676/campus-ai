"""`smartcampus import csv|ical|itc`: turn a campus's own data into a scenario at rest.

Each command prints a data-quality report and writes nothing when the data has errors.
The scenario can then be disrupted with `smartcampus event` or `incident` like any other.
"""

from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Annotated

import typer

from smartcampus.config.model import ConfigError, load_config
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import Calendar
from smartcampus.generator.scenario import save_scenario
from smartcampus.importer.build import DataImportError, QualityReport
from smartcampus.importer.csv_files import DEFAULT_WALK_MIN, import_csv
from smartcampus.importer.ical import DEFAULT_TZ, import_ical
from smartcampus.importer.itc2019 import load_itc2019

importer = typer.Typer(help="Import a campus timetable (CSV, iCal, ITC 2019) as a scenario.")

ConfigOption = Annotated[
    str | None,
    typer.Option(help="Campus configuration (file or preset) whose [calendar] the data uses."),
]
OutOption = Annotated[Path, typer.Option(help="Scenario JSON file to write.")]


def _calendar(config: str | None, command: str) -> Calendar:
    try:
        return load_config(config).calendar
    except ConfigError as error:
        typer.echo(f"smartcampus import {command}: {error}", err=True)
        raise typer.Exit(code=2) from error


def _finish(
    command: str, out: Path, run: Callable[[], tuple[RecoveryProblem, QualityReport]]
) -> None:
    """Run the import, print the report, and write the scenario if the data passed."""
    try:
        problem, report = run()
    except DataImportError as error:
        typer.echo(
            f"smartcampus import {command}: the data has problems; nothing written", err=True
        )
        typer.echo(error.report.text(), err=True)
        raise typer.Exit(code=2) from error
    save_scenario(problem, out)
    typer.echo(report.text())
    typer.echo(
        f"Scenario: {out} ({len(problem.activities)} classes, {len(problem.campus.rooms)} rooms, "
        f"{len(problem.cohorts)} cohorts)"
    )


@importer.command("csv")
def csv_(
    folder: Annotated[Path, typer.Argument(help="Folder with rooms.csv, cohorts.csv, ...")],
    out: OutOption = Path("scenarios/imported.json"),
    config: ConfigOption = None,
    default_walk: Annotated[
        int, typer.Option(help="Walking minutes assumed where walks.csv has no pair.")
    ] = DEFAULT_WALK_MIN,
) -> None:
    """Import rooms, cohorts, walks, equipment and the weekly timetable from CSV files.

    Exit codes: 0 written; 2 the data or the options have problems (all listed).
    """
    cal = _calendar(config, "csv")
    _finish("csv", out, lambda: import_csv(folder, cal, default_walk))


@importer.command("ical")
def ical(
    ics: Annotated[Path, typer.Argument(help="iCalendar file with one VEVENT per class.")],
    campus: Annotated[Path, typer.Option(help="Folder with rooms.csv and cohorts.csv.")],
    out: OutOption = Path("scenarios/imported.json"),
    config: ConfigOption = None,
    week_of: Annotated[
        str | None, typer.Option(help="Monday of the week to import (YYYY-MM-DD).")
    ] = None,
    tz: Annotated[str, typer.Option(help="Campus time zone for UTC times.")] = DEFAULT_TZ,
) -> None:
    """Import one week of classes from an .ics file, with the campus from CSV files.

    Exit codes: 0 written; 2 the data or the options have problems (all listed).
    """
    cal = _calendar(config, "ical")
    try:
        monday = None if week_of is None else date.fromisoformat(week_of)
    except ValueError as error:
        typer.echo(f"smartcampus import ical: bad --week-of {week_of!r}", err=True)
        raise typer.Exit(code=2) from error
    _finish("ical", out, lambda: import_ical(ics, campus, cal, monday, tz))


@importer.command("itc")
def itc(
    problem: Annotated[Path, typer.Argument(help="ITC 2019 problem XML.")],
    solution: Annotated[Path, typer.Argument(help="ITC 2019 solution XML for that problem.")],
    out: OutOption = Path("scenarios/itc.json"),
    week: Annotated[int, typer.Option(help="Teaching week to take, from 0.", min=0)] = 0,
    config: ConfigOption = None,
    equipment_seed: Annotated[
        int | None, typer.Option(help="Seed for synthetic equipment; default none.")
    ] = None,
) -> None:
    """Import one week of an ITC 2019 instance and solution (approximations: ADR 0018).

    Exit codes: 0 written; 2 the data or the options have problems (all listed).
    """
    cal = _calendar(config, "itc")
    _finish("itc", out, lambda: load_itc2019(problem, solution, week, cal, equipment_seed))
