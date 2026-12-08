"""Import one week of a timetable from an iCalendar (.ics) file (Phase 3, ADR 0018).

Rooms, cohorts, walks and equipment come from the same CSV files as `csv_files.py`; the .ics file
replaces `timetable.csv`. Each VEVENT is one class:
- id: `UID` (required); room: `LOCATION` (a room id); kind: the first `CATEGORIES` value
- cohort: `X-CAMPUS-COHORT`, else the `CN` of an `ATTENDEE` with `CUTYPE=GROUP`
- faculty: `X-CAMPUS-FACULTY` (`;`-separated), else the `CN` of the `ORGANIZER`
- equipment: `X-CAMPUS-EQUIPMENT` (`type:units;...`)
- time: `DTSTART` with `DTEND` or `DURATION`. Local times (with or without `TZID`) are taken as
  campus time; UTC times (`Z`) are converted to `tz`.

A weekly event (`RRULE:FREQ=WEEKLY`) counts for every week; any other event only in the week that
starts on `week_of` (default: the week of the earliest event). No dependency beyond the standard
library: lines are unfolded and parsed as RFC 5545 content lines.
"""

import re
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import MINUTES_PER_DAY, Calendar
from smartcampus.importer.build import ClassRow, DataImportError, QualityReport, build_problem
from smartcampus.importer.csv_files import (
    DEFAULT_WALK_MIN,
    MAX_CSV_BYTES,
    read_campus,
    read_cohorts,
)

DEFAULT_TZ = "Asia/Kolkata"
_DURATION = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:\d+S)?)?$")

type Property = tuple[dict[str, str], str]  # parameters, value


def _unfold(text: str) -> list[str]:
    lines: list[str] = []
    for raw in text.replace("\r\n", "\n").split("\n"):
        if raw.startswith((" ", "\t")) and lines:
            lines[-1] += raw[1:]
        elif raw:
            lines.append(raw)
    return lines


def _content_line(line: str) -> tuple[str, dict[str, str], str]:
    head, _, value = line.partition(":")
    name, *params = head.split(";")
    parsed = {}
    for param in params:
        key, _, val = param.partition("=")
        parsed[key.upper()] = val.strip('"')
    return name.upper(), parsed, value


def _unescape(value: str) -> str:
    return value.replace("\\,", ",").replace("\\;", ";").replace("\\n", " ").replace("\\\\", "\\")


def read_events(text: str) -> list[dict[str, list[Property]]]:
    events: list[dict[str, list[Property]]] = []
    current: dict[str, list[Property]] | None = None
    for line in _unfold(text):
        name, params, value = _content_line(line)
        if name == "BEGIN" and value.upper() == "VEVENT":
            current = {}
        elif name == "END" and value.upper() == "VEVENT" and current is not None:
            events.append(current)
            current = None
        elif current is not None:
            current.setdefault(name, []).append((params, value))
    return events


def _when(prop: Property, tz: ZoneInfo) -> datetime:
    params, value = prop
    if params.get("VALUE") == "DATE" or "T" not in value:
        raise ValueError("an all-day event is not a class")
    utc = value.endswith("Z")
    moment = datetime.strptime(value.rstrip("Z"), "%Y%m%dT%H%M%S")
    if utc:
        moment = moment.replace(tzinfo=ZoneInfo("UTC")).astimezone(tz).replace(tzinfo=None)
    return moment


def _duration(text: str) -> timedelta:
    match = _DURATION.match(text)
    if match is None or not any(match.groups()):
        raise ValueError(text)
    days, hours, minutes = (int(g) if g else 0 for g in match.groups())
    return timedelta(days=days, hours=hours, minutes=minutes)


def _first(event: dict[str, list[Property]], name: str) -> str:
    found = event.get(name)
    return _unescape(found[0][1]).strip() if found else ""


def _cohort(event: dict[str, list[Property]]) -> str:
    if explicit := _first(event, "X-CAMPUS-COHORT"):
        return explicit
    for params, _ in event.get("ATTENDEE", []):
        if params.get("CUTYPE", "").upper() == "GROUP" and params.get("CN"):
            return params["CN"]
    return ""


def _faculty(event: dict[str, list[Property]]) -> tuple[str, ...]:
    if explicit := _first(event, "X-CAMPUS-FACULTY"):
        return tuple(p.strip() for p in explicit.split(";") if p.strip())
    organizer = event.get("ORGANIZER")
    if organizer and organizer[0][0].get("CN"):
        return (organizer[0][0]["CN"],)
    return ()


def read_ical_rows(
    text: str, report: QualityReport, week_of: date | None = None, tz_name: str = DEFAULT_TZ
) -> list[ClassRow]:
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):
        report.errors.append(f"unknown time zone {tz_name!r}")
        return []
    parsed: list[tuple[dict[str, list[Property]], datetime, datetime, bool, str]] = []
    for number, event in enumerate(read_events(text), start=1):
        uid = _first(event, "UID")
        where = f"event {number}" + (f" ({uid})" if uid else "")
        try:
            start = _when(event["DTSTART"][0], tz)
            if "DTEND" in event:
                end = _when(event["DTEND"][0], tz)
            else:
                end = start + _duration(_first(event, "DURATION"))
        except (KeyError, ValueError) as error:
            report.errors.append(f"{where}: no usable start and end ({error})")
            continue
        weekly = "FREQ=WEEKLY" in _first(event, "RRULE").upper()
        parsed.append((event, start, end, weekly, where))
    if not parsed:
        if not report.errors:
            report.errors.append("the calendar holds no events")
        return []
    if week_of is None:
        earliest = min(start for _, start, _, _, _ in parsed).date()
        week_of = earliest - timedelta(days=earliest.weekday())
    if week_of.weekday() != 0:
        report.errors.append(f"the week must start on a Monday, not {week_of.isoformat()}")
        return []
    week_end = week_of + timedelta(days=7)
    rows: list[ClassRow] = []
    skipped = 0
    for event, start, end, weekly, where in parsed:
        if not weekly and not week_of <= start.date() < week_end:
            skipped += 1
            continue
        if end.date() != start.date() or end <= start:
            report.errors.append(f"{where}: a class must end after it starts, on the same day")
            continue
        uid = _first(event, "UID")
        categories = _first(event, "CATEGORIES")
        try:
            equipment = tuple(
                (eq_type.strip(), int(units))
                for part in _first(event, "X-CAMPUS-EQUIPMENT").split(";")
                if part.strip()
                for eq_type, units in [part.split(":")]
            )
        except ValueError:
            report.errors.append(f"{where}: bad X-CAMPUS-EQUIPMENT")
            continue
        missing = [n for n, v in (("UID", uid), ("LOCATION", _first(event, "LOCATION"))) if not v]
        if not _cohort(event):
            missing.append("cohort")
        if missing:
            report.errors.append(f"{where}: missing {', '.join(missing)}")
            continue
        rows.append(
            ClassRow(
                id=uid,
                cohort_id=_cohort(event),
                faculty_ids=_faculty(event),
                room_id=_first(event, "LOCATION"),
                start_min=start.weekday() * MINUTES_PER_DAY + start.hour * 60 + start.minute,
                duration_min=int((end - start).total_seconds() // 60),
                kind=categories.split(",")[0].strip().lower() or None,
                equipment=equipment,
                where=where,
            )
        )
    if skipped:
        report.warnings.append(
            f"{skipped} one-off event(s) outside the week of {week_of.isoformat()} were left out"
        )
    return rows


def import_ical(
    ics: Path,
    folder: Path,
    calendar: Calendar | None = None,
    week_of: date | None = None,
    tz_name: str = DEFAULT_TZ,
    default_walk: int = DEFAULT_WALK_MIN,
) -> tuple[RecoveryProblem, QualityReport]:
    """Campus CSVs from `folder` plus the classes of one week from `ics`. Raises
    `DataImportError` listing every problem found."""
    report = QualityReport()
    try:
        if ics.stat().st_size > MAX_CSV_BYTES:
            report.errors.append(f"{ics.name}: over the {MAX_CSV_BYTES}-byte limit")
            raise DataImportError(report)
        text = ics.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        report.errors.append(f"{ics.name}: cannot read as UTF-8 text ({error})")
        raise DataImportError(report) from error
    campus = read_campus(folder, report, default_walk)
    sizes, step_free, years = read_cohorts(folder, report)
    rows = read_ical_rows(text, report, week_of, tz_name)
    if campus is None:
        raise DataImportError(report)
    return build_problem(
        campus, sizes, rows, calendar or Calendar(), report, step_free, years
    ), report
