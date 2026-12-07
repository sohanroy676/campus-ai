"""Import a campus and its weekly timetable from a folder of CSV files (Phase 3, ADR 0018).

Files (UTF-8, header row, `#` lines ignored; column names are case-insensitive):
- `rooms.csv`: id, building, type, capacity, step_free
- `cohorts.csv`: id, size, [step_free_required], [year]
- `timetable.csv`: id, cohort, faculty (`;`-separated), day (Mon..Sun), start (HH:MM),
  end (HH:MM) or duration_min, room, [kind], [room_types] (`;`), [equipment] (`type:units;...`)
- `walks.csv` (optional): building_a, building_b, minutes
- `equipment.csv` (optional): id, type, room, units, movable, move_minutes_per_unit

Every problem found is reported at once, with file and line, and nothing is written unless the
data passes (`importer/build.py`). People are cohorts and faculty ids, never named students.
"""

import csv
import io
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from pydantic import ValidationError

from smartcampus.domain.entities import Building, Campus, EquipmentPool, Room, Walk
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import DAY_NAMES, MINUTES_PER_DAY, Calendar
from smartcampus.importer.build import ClassRow, DataImportError, QualityReport, build_problem

MAX_CSV_BYTES = 5_000_000
DEFAULT_WALK_MIN = 10

T = TypeVar("T")


class _Reader:
    """Reads one CSV file into dicts and records problems in the shared report."""

    def __init__(self, folder: Path, report: QualityReport) -> None:
        self.folder, self.report = folder, report

    def rows(
        self, name: str, required: tuple[str, ...], optional: bool = False
    ) -> list[dict[str, str]]:
        path = self.folder / name
        if not path.exists():
            if not optional:
                self.report.errors.append(f"{name}: file is missing")
            return []
        try:
            if path.stat().st_size > MAX_CSV_BYTES:
                self.report.errors.append(f"{name}: over the {MAX_CSV_BYTES}-byte limit")
                return []
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as error:
            self.report.errors.append(f"{name}: cannot read as UTF-8 text ({error})")
            return []
        lines = [line for line in text.splitlines() if not line.lstrip().startswith("#")]
        reader = csv.DictReader(io.StringIO("\n".join(lines)))
        header = [h.strip().lower() for h in reader.fieldnames or []]
        missing = [c for c in required if c not in header]
        if missing:
            self.report.errors.append(f"{name}: missing column(s) {', '.join(missing)}")
            return []
        out = []
        for number, raw in enumerate(reader, start=2):
            row = {
                (k or "").strip().lower(): (v or "").strip()
                for k, v in raw.items()
                if isinstance(v, str) or v is None
            }
            row["_where"] = f"{name}:{number}"
            out.append(row)
        return out

    def value(self, row: dict[str, str], column: str, parse: Callable[[str], T]) -> T | None:
        try:
            return parse(row.get(column, ""))
        except (ValueError, KeyError):
            self.report.errors.append(f"{row['_where']}: bad {column} {row.get(column, '')!r}")
            return None


def _flag(text: str) -> bool:
    lowered = text.lower()
    if lowered in ("yes", "y", "true", "1"):
        return True
    if lowered in ("no", "n", "false", "0", ""):
        return False
    raise ValueError(text)


def _day(text: str) -> int:
    short = text[:3].capitalize()
    if short not in DAY_NAMES:
        raise ValueError(text)
    return DAY_NAMES.index(short)


def _clock(text: str) -> int:
    hours, minutes = text.split(":")
    if not (0 <= int(hours) <= 24 and 0 <= int(minutes) < 60):
        raise ValueError(text)
    return int(hours) * 60 + int(minutes)


def _list(text: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in text.split(";") if part.strip())


def _equipment(text: str) -> tuple[tuple[str, int], ...]:
    pairs = []
    for part in _list(text):
        eq_type, units = part.split(":")
        pairs.append((eq_type.strip(), int(units)))
    return tuple(pairs)


def _nonempty(text: str) -> str:
    if not text:
        raise ValueError(text)
    return text


def read_campus(
    folder: Path, report: QualityReport, default_walk: int = DEFAULT_WALK_MIN
) -> Campus | None:
    reader = _Reader(folder, report)
    rooms: list[Room] = []
    for row in reader.rows("rooms.csv", ("id", "building", "type", "capacity", "step_free")):
        capacity = reader.value(row, "capacity", int)
        step_free = reader.value(row, "step_free", _flag)
        if capacity is None or step_free is None:
            continue
        try:
            rooms.append(
                Room(
                    id=_nonempty(row["id"]),
                    building_id=_nonempty(row["building"]),
                    type=_nonempty(row["type"]),
                    capacity=capacity,
                    step_free=step_free,
                )
            )
        except (ValueError, ValidationError):
            report.errors.append(f"{row['_where']}: not a valid room")
    buildings = sorted({r.building_id for r in rooms})
    walks: dict[frozenset[str], int] = {}
    for row in reader.rows("walks.csv", ("building_a", "building_b", "minutes"), optional=True):
        minutes = reader.value(row, "minutes", int)
        pair = frozenset((row["building_a"], row["building_b"]))
        if minutes is None:
            continue
        if len(pair) != 2 or not pair <= set(buildings) or minutes < 0:
            report.errors.append(f"{row['_where']}: a walk joins two known buildings, minutes >= 0")
        elif pair in walks:
            report.errors.append(f"{row['_where']}: second walk between the same buildings")
        else:
            walks[pair] = minutes
    missing = [
        (a, b)
        for i, a in enumerate(buildings)
        for b in buildings[i + 1 :]
        if frozenset((a, b)) not in walks
    ]
    if missing:
        report.warnings.append(
            f"{len(missing)} building pair(s) have no walking time; {default_walk} minutes assumed "
            f"(first: {missing[0][0]}-{missing[0][1]})"
        )
    for a, b in missing:
        walks[frozenset((a, b))] = default_walk
    pools: list[EquipmentPool] = []
    columns = ("id", "type", "room", "units", "movable", "move_minutes_per_unit")
    for row in reader.rows("equipment.csv", columns, optional=True):
        units = reader.value(row, "units", int)
        movable = reader.value(row, "movable", _flag)
        per_unit = reader.value(row, "move_minutes_per_unit", int)
        if units is None or movable is None or per_unit is None:
            continue
        try:
            pools.append(
                EquipmentPool(
                    id=_nonempty(row["id"]),
                    type=_nonempty(row["type"]),
                    room_id=row["room"],
                    units=units,
                    movable=movable,
                    move_minutes_per_unit=per_unit,
                )
            )
        except (ValueError, ValidationError):
            report.errors.append(f"{row['_where']}: not a valid equipment pool")
    if report.errors:
        return None
    try:
        return Campus(
            buildings=tuple(Building(id=b) for b in buildings),
            rooms=tuple(rooms),
            pools=tuple(pools),
            walks=tuple(
                Walk(a=min(pair), b=max(pair), minutes=m)
                for pair, m in sorted(walks.items(), key=lambda kv: sorted(kv[0]))
            ),
        )
    except ValidationError as error:
        report.errors.extend(f"campus: {e['msg']}" for e in error.errors())
        return None


def read_cohorts(
    folder: Path, report: QualityReport
) -> tuple[dict[str, int], frozenset[str], dict[str, int]]:
    reader = _Reader(folder, report)
    sizes: dict[str, int] = {}
    step_free: set[str] = set()
    years: dict[str, int] = {}
    for row in reader.rows("cohorts.csv", ("id", "size")):
        size = reader.value(row, "size", int)
        needs = reader.value(row, "step_free_required", _flag)
        year = reader.value(row, "year", lambda t: int(t) if t else 0)
        cohort = row["id"]
        if size is None or needs is None or year is None:
            continue
        if not cohort or size <= 0:
            report.errors.append(f"{row['_where']}: a cohort needs an id and a size above 0")
        elif cohort in sizes:
            report.errors.append(f"{row['_where']}: cohort {cohort} is listed twice")
        else:
            sizes[cohort] = size
            if needs:
                step_free.add(cohort)
            if year:
                years[cohort] = year
    return sizes, frozenset(step_free), years


def read_timetable(folder: Path, report: QualityReport) -> list[ClassRow]:
    reader = _Reader(folder, report)
    rows = []
    for row in reader.rows("timetable.csv", ("id", "cohort", "faculty", "day", "start", "room")):
        day = reader.value(row, "day", _day)
        start = reader.value(row, "start", _clock)
        if row.get("end"):
            end = reader.value(row, "end", _clock)
            duration = None if end is None or start is None else end - start
        else:
            duration = reader.value(row, "duration_min", int)
        equipment = reader.value(row, "equipment", _equipment)
        if None in (day, start, duration, equipment) or not row["id"]:
            if not row["id"]:
                report.errors.append(f"{row['_where']}: a class needs an id")
            continue
        assert day is not None and start is not None and duration is not None
        assert equipment is not None
        rows.append(
            ClassRow(
                id=row["id"],
                cohort_id=row["cohort"],
                faculty_ids=_list(row["faculty"]),
                room_id=row["room"],
                start_min=day * MINUTES_PER_DAY + start,
                duration_min=duration,
                kind=row.get("kind") or None,
                allowed_room_types=_list(row.get("room_types", "")),
                equipment=equipment,
                where=row["_where"],
            )
        )
    return rows


def import_csv(
    folder: Path, calendar: Calendar | None = None, default_walk: int = DEFAULT_WALK_MIN
) -> tuple[RecoveryProblem, QualityReport]:
    """The folder's campus and timetable as a scenario at rest. Raises `DataImportError`."""
    report = QualityReport()
    campus = read_campus(folder, report, default_walk)
    sizes, step_free, years = read_cohorts(folder, report)
    rows = read_timetable(folder, report)
    if campus is None:
        raise DataImportError(report)
    problem = build_problem(campus, sizes, rows, calendar or Calendar(), report, step_free, years)
    return problem, report
