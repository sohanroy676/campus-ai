"""Load one week of an ITC 2019 instance and solution as a scenario at rest (Phase 3, ADR 0018).

ITC 2019 (International Timetabling Competition 2019) publishes university course timetabling
instances as XML (`<problem>`: rooms with capacities and travel times, courses with classes) and
solutions (`<solution>`: each class's days, start, weeks and room). Times there are 5-minute slots
from midnight. The data files are not in the repository (`data/itc2019/`, gitignored).

What the loader keeps and what it approximates (ADR 0018):
- One teaching week (`week`, 0-based): every solution class that meets that week, once per day.
- A cohort per ITC class (its students in the solution, else its limit): student-level clashes
  are not kept, so people stay cohorts, never named students. ITC has no instructors: no faculty.
- Rooms are of one type ("general"); ITC room options are not kept. Rooms never named in a travel
  entry share building "itc-main"; every other room is its own building, walking time = the ITC
  travel slots x 5 minutes (0 where none is listed, as in ITC).
- Starts are rounded down and lengths up to the calendar's slots; a class that then breaks a rule
  (for example two classes in one room) is reported by the data-quality check.
- Synthetic equipment (`equipment_seed`): a seeded share of rooms gets a movable pool, and some of
  the classes held there need part of it, so equipment re-planning can be tested on real rooms.
"""

import random
import xml.etree.ElementTree as ET
from pathlib import Path

from smartcampus.domain.entities import Building, Campus, EquipmentPool, Room, Walk
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import MINUTES_PER_DAY, Calendar
from smartcampus.importer.build import ClassRow, DataImportError, QualityReport, build_problem

ITC_SLOT_MIN = 5
MAX_XML_BYTES = 50_000_000
SHARED_BUILDING = "itc-main"
EQUIPMENT_TYPE = "lab_kit"


def _parse(path: Path, root_tag: str, report: QualityReport) -> ET.Element | None:
    try:
        if path.stat().st_size > MAX_XML_BYTES:
            report.errors.append(f"{path.name}: over the {MAX_XML_BYTES}-byte limit")
            return None
        # The files hold no DTD or entities; ElementTree does not fetch external resources.
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as error:
        report.errors.append(f"{path.name}: cannot parse XML ({error})")
        return None
    if root.tag != root_tag:
        report.errors.append(f"{path.name}: expected <{root_tag}>, found <{root.tag}>")
        return None
    return root


def _int(element: ET.Element, attribute: str, report: QualityReport) -> int | None:
    try:
        return int(element.attrib[attribute])
    except (KeyError, ValueError):
        report.errors.append(f"<{element.tag} id={element.get('id')!r}>: bad {attribute}")
        return None


def _campus(problem: ET.Element, report: QualityReport, equipment_seed: int | None) -> Campus:
    rooms: list[tuple[str, int]] = []
    travel: dict[frozenset[str], int] = {}
    for room in problem.iter("room"):
        if room.get("capacity") is None:  # a class's room option, not a room
            continue
        capacity = _int(room, "capacity", report)
        if capacity is None:
            continue
        room_id = f"r{room.attrib['id']}"
        rooms.append((room_id, capacity))
        for entry in room.findall("travel"):
            value = _int(entry, "value", report)
            if value:
                travel[frozenset((room_id, f"r{entry.attrib['room']}"))] = value * ITC_SLOT_MIN
    travelling = sorted({r for pair in travel for r in pair})
    building = {r: (r if r in travelling else SHARED_BUILDING) for r, _ in rooms}
    buildings = sorted(set(building.values()))
    walks = [
        Walk(a=a, b=b, minutes=travel.get(frozenset((a, b)), 0))
        for i, a in enumerate(buildings)
        for b in buildings[i + 1 :]
    ]
    pools = []
    if equipment_seed is not None:
        rng = random.Random(equipment_seed)
        for room_id, _ in rooms:
            if rng.random() < 0.2:
                pools.append(
                    EquipmentPool(
                        id=f"kit-{room_id}",
                        type=EQUIPMENT_TYPE,
                        room_id=room_id,
                        units=rng.randint(2, 6),
                        movable=True,
                        move_minutes_per_unit=rng.choice((2, 5)),
                    )
                )
    return Campus(
        buildings=tuple(Building(id=b) for b in buildings),
        rooms=tuple(
            Room(id=r, building_id=building[r], type="general", capacity=max(c, 1), step_free=True)
            for r, c in rooms
        ),
        pools=tuple(pools),
        walks=tuple(walks),
    )


def load_itc2019(
    problem_xml: Path,
    solution_xml: Path,
    week: int = 0,
    calendar: Calendar | None = None,
    equipment_seed: int | None = None,
) -> tuple[RecoveryProblem, QualityReport]:
    """One week of an ITC 2019 timetable. Raises `DataImportError` listing every problem."""
    report = QualityReport()
    cal = calendar or Calendar()
    problem = _parse(problem_xml, "problem", report)
    solution = _parse(solution_xml, "solution", report)
    if problem is None or solution is None:
        raise DataImportError(report)
    campus = _campus(problem, report, equipment_seed)
    limits = {
        f"c{c.attrib['id']}": int(c.get("limit", "0"))
        for c in problem.iter("class")
        if c.get("limit", "").isdigit()
    }
    classes = {c.get("id", ""): c for c in problem.iter("class")}
    pools_by_room = {p.room_id: p for p in campus.pools}
    rng = random.Random(equipment_seed)
    cohorts: dict[str, int] = {}
    rows: list[ClassRow] = []
    rounded = 0
    for placed in solution.iter("class"):
        class_id = f"c{placed.get('id', '')}"
        weeks, days = placed.get("weeks", ""), placed.get("days", "")
        start = _int(placed, "start", report)
        if start is None:
            continue
        if not placed.get("room"):
            continue  # ITC classes without a room (e.g. online) are not timetabled here
        if week >= len(weeks) or weeks[week] != "1":
            continue
        length_slots = _length(classes, placed, report)
        if length_slots is None:
            continue
        students = len(placed.findall("student"))
        cohorts[class_id] = max(students or limits.get(class_id, 1), 1)
        begin = start * ITC_SLOT_MIN
        snapped = (
            cal.day_start_min + (begin - cal.day_start_min) // cal.slot_minutes * cal.slot_minutes
        )
        end = begin + length_slots * ITC_SLOT_MIN
        slots = -(-(end - snapped) // cal.slot_minutes)
        rounded += snapped != begin or (end - begin) % cal.slot_minutes != 0
        room_id = f"r{placed.attrib['room']}"
        pool = pools_by_room.get(room_id)
        need = (
            ((pool.type, rng.randint(1, pool.units)),)
            if pool is not None and rng.random() < 0.5
            else ()
        )
        for day, flag in enumerate(days[:7]):
            if flag == "1":
                rows.append(
                    ClassRow(
                        id=f"{class_id}-d{day}",
                        cohort_id=class_id,
                        faculty_ids=(),
                        room_id=room_id,
                        start_min=day * MINUTES_PER_DAY + snapped,
                        duration_min=slots * cal.slot_minutes,
                        kind="lecture",
                        equipment=need,
                        where=f"solution class {placed.get('id')}",
                    )
                )
    if not rows and not report.errors:
        report.errors.append(f"no class of the solution meets in week {week}")
    if rounded:
        report.warnings.append(
            f"{rounded} class(es) did not fall on {cal.slot_minutes}-minute slots and were widened"
        )
    if report.errors:
        raise DataImportError(report)
    return build_problem(campus, cohorts, rows, cal, report), report


def _length(
    classes: dict[str, ET.Element], placed: ET.Element, report: QualityReport
) -> int | None:
    """Length in ITC slots of the time option the solution chose."""
    found = classes.get(placed.get("id", ""))
    if found is None:
        report.errors.append(f"solution class {placed.get('id')} is not in the problem")
        return None
    for option in found.findall("time"):
        if option.get("start") == placed.get("start") and option.get("days") == placed.get("days"):
            return _int(option, "length", report)
    lengths = {o.get("length") for o in found.findall("time")}
    if len(lengths) == 1 and (only := lengths.pop()) is not None and only.isdigit():
        return int(only)
    report.errors.append(
        f"solution class {placed.get('id')} uses a time the problem does not offer"
    )
    return None
