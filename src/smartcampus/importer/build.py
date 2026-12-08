"""Shared step of every importer: plain rows -> a scenario at rest, with a data-quality report.

Importers (CSV, iCal, ITC 2019) only turn their format into `ClassRow`s and a `Campus`; this module
builds the problem and checks it. The checks reuse the rule library: the timetable as given is
validated as a plan in which every class keeps its place, so a double booking, an overfull room or
a clash shows up as the rule it breaks (never a second copy of the rule here).
"""

from collections import Counter
from dataclasses import dataclass, field

from pydantic import ValidationError

from smartcampus.domain.entities import Activity, Campus, Cohort, Faculty, Room
from smartcampus.domain.plan import Assignment, Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import Calendar, Interval, format_minute
from smartcampus.rules.validator import validate


@dataclass(frozen=True)
class ClassRow:
    """One class session of the week as an importer read it. `where` names its source line."""

    id: str
    cohort_id: str
    faculty_ids: tuple[str, ...]
    room_id: str
    start_min: int  # minutes from Monday 00:00
    duration_min: int
    kind: str | None = None
    allowed_room_types: tuple[str, ...] = ()  # empty: the type of its room
    equipment: tuple[tuple[str, int], ...] = ()
    where: str = ""


@dataclass
class QualityReport:
    """Errors stop the import; warnings are kept with the result."""

    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def text(self) -> str:
        lines = [f"error: {e}" for e in self.errors] + [f"warning: {w}" for w in self.warnings]
        return "\n".join(lines) if lines else "no data-quality problems found"


class DataImportError(Exception):
    """The input cannot be imported; `report` lists every problem found."""

    def __init__(self, report: QualityReport) -> None:
        self.report = report
        super().__init__(report.text())


def build_problem(
    campus: Campus,
    cohorts: dict[str, int],
    rows: list[ClassRow],
    calendar: Calendar,
    report: QualityReport,
    step_free_cohorts: frozenset[str] = frozenset(),
    years: dict[str, int] | None = None,
) -> RecoveryProblem:
    """The week's timetable as a problem at rest (nothing disrupted, nothing movable).

    Raises `DataImportError` with every problem found if any error was recorded.
    """
    rooms = {r.id: r for r in campus.rooms}
    activities: list[Activity] = []
    for class_id, count in Counter(r.id for r in rows).items():
        if count > 1:
            report.errors.append(f"class id {class_id} is used {count} times")
    seen: set[str] = set()
    for row in rows:
        if row.id in seen:
            continue
        seen.add(row.id)
        activity = _activity(row, rooms, cohorts, calendar, report)
        if activity is not None:
            activities.append(activity)
    if report.errors:
        raise DataImportError(report)

    faculty = sorted({f for a in activities for f in a.faculty_ids})
    years = years or {}
    first, last = calendar.days[0], calendar.days[-1]
    plan_time = calendar.day_start(first)
    try:
        problem = RecoveryProblem(
            campus=campus,
            cohorts=tuple(
                Cohort(
                    id=c,
                    size=size,
                    step_free_required=c in step_free_cohorts,
                    year=years.get(c),
                )
                for c, size in sorted(cohorts.items())
            ),
            faculty=tuple(Faculty(id=f) for f in faculty),
            activities=tuple(sorted(activities, key=lambda a: (a.start_min, a.id))),
            movable_activity_ids=frozenset(),
            window=Interval(start=plan_time, end=plan_time + calendar.slot_minutes),
            plan_time_min=plan_time,
            calendar=None if calendar.is_v1 else calendar,
        )
    except ValidationError as error:
        report.errors.extend(str(e["msg"]) for e in error.errors())
        raise DataImportError(report) from error

    _check_with_rules(problem, calendar.day_start(first), calendar.end_of_day(last), report)
    if report.errors:
        raise DataImportError(report)
    return problem


def _activity(
    row: ClassRow,
    rooms: dict[str, Room],
    cohorts: dict[str, int],
    calendar: Calendar,
    report: QualityReport,
) -> Activity | None:
    at = f"{row.where}: " if row.where else ""
    bad = len(report.errors)
    if row.room_id not in rooms:
        report.errors.append(f"{at}class {row.id} is in unknown room {row.room_id}")
    if row.cohort_id not in cohorts:
        report.errors.append(f"{at}class {row.id} has unknown cohort {row.cohort_id}")
    if row.duration_min <= 0 or row.duration_min % calendar.slot_minutes:
        report.errors.append(
            f"{at}class {row.id} lasts {row.duration_min} minutes, "
            f"not a whole number of {calendar.slot_minutes}-minute slots"
        )
    elif not calendar.is_slot_start(row.start_min) or not calendar.inside_day(
        Interval(start=row.start_min, end=row.start_min + row.duration_min)
    ):
        report.errors.append(
            f"{at}class {row.id} at {format_minute(row.start_min)} is not on a slot inside the "
            "teaching days and hours of the calendar"
        )
    if any(units <= 0 for _, units in row.equipment):
        report.errors.append(f"{at}class {row.id} needs a non-positive number of units")
    if len(report.errors) > bad:
        return None
    room = rooms[row.room_id]
    types = frozenset(row.allowed_room_types) or frozenset({room.type})
    return Activity(
        id=row.id,
        cohort_id=row.cohort_id,
        faculty_ids=tuple(dict.fromkeys(row.faculty_ids)),
        duration_slots=row.duration_min // calendar.slot_minutes,
        allowed_room_types=types,
        required_equipment=dict(row.equipment),
        room_id=row.room_id,
        start_min=row.start_min,
        kind=row.kind,
        slot_minutes=None if calendar.slot_minutes == 30 else calendar.slot_minutes,
    )


def _check_with_rules(
    problem: RecoveryProblem, start: int, end: int, report: QualityReport
) -> None:
    """Validate the timetable as given: every class movable over the whole week, kept in place."""
    whole_week = problem.model_copy(
        update={
            "movable_activity_ids": frozenset(a.id for a in problem.activities),
            "window": Interval(start=start, end=end),
            "plan_time_min": 0,
        }
    )
    kept = Plan(
        based_on_version=0,
        assignments=tuple(
            Assignment(activity_id=a.id, room_id=a.room_id, start_min=a.start_min)
            for a in problem.activities
        ),
        cancelled=frozenset(),
        moves=(),
    )
    for violation in validate(whole_week, kept):
        classes = ", ".join(violation.activity_ids)
        report.errors.append(
            f"the timetable as given breaks {violation.rule.value} ({classes}): {violation.message}"
        )
