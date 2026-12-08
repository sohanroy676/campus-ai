"""Importers (Phase 3, ADR 0018): CSV, iCal and ITC 2019 into scenarios at rest, with every
data-quality problem reported at once and nothing written when the data has errors."""

import shutil
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from smartcampus.cli import app
from smartcampus.domain.entities import Fault
from smartcampus.domain.time import MINUTES_PER_DAY, Calendar, Interval
from smartcampus.generator.scenario import load_scenario
from smartcampus.impact.derive import derive_recovery
from smartcampus.importer.build import DataImportError
from smartcampus.importer.csv_files import import_csv
from smartcampus.importer.ical import import_ical, read_events
from smartcampus.importer.itc2019 import SHARED_BUILDING, load_itc2019
from smartcampus.rules.validator import validate
from smartcampus.solver.solve import SolverSettings, solve

EXAMPLE = Path(__file__).parents[2] / "docs" / "examples" / "import"
FAST = SolverSettings(stage_seconds=(5, 5, 5, 5, 5, 5))


def at(day: int, hour: int, minute: int = 0) -> int:
    return day * MINUTES_PER_DAY + hour * 60 + minute


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """A writable copy of the example campus."""
    target = tmp_path / "campus"
    shutil.copytree(EXAMPLE, target)
    return target


def errors_of(run: object) -> list[str]:
    with pytest.raises(DataImportError) as caught:
        assert callable(run)
        run()
    return caught.value.report.errors


# --- CSV -----------------------------------------------------------------------------------------


def test_the_example_csv_campus_imports_cleanly() -> None:
    problem, report = import_csv(EXAMPLE)
    assert report.errors == [] and report.warnings == []
    assert len(problem.activities) == 8
    assert problem.calendar is None  # the v1.0 calendar
    assert problem.movable_activity_ids == frozenset()
    lab = problem.activity("os-lab-tue-2a")
    assert lab.faculty_ids == ("f-iyer", "f-khan")
    assert lab.required_equipment == {"workstation": 60}
    assert lab.start_min == at(1, 10) and lab.duration_min == 120
    assert problem.activity("ml-thu-4").allowed_room_types == frozenset({"seminar", "lecture"})
    assert problem.cohort("ece-3").step_free_required and problem.cohort("cse-4").year == 4
    assert problem.campus.travel_minutes("Main", "Annex") == 6


def test_an_imported_campus_recovers_from_a_disruption() -> None:
    problem, _ = import_csv(EXAMPLE)
    tuesday = Interval(start=at(1, 8), end=at(1, 18))
    disrupted = derive_recovery(
        problem.model_copy(
            update={"faults": (Fault(id="ac", room_id="CL-1", kind="ac", interval=tuesday),)}
        )
    )
    assert disrupted.movable_activity_ids >= {"os-lab-tue-2a", "os-lab-tue-2b"}
    plan = solve(disrupted, FAST).plan
    assert validate(disrupted, plan) == []
    # CL-2 has 40 workstations: the 55-strong 2B lab cannot fit; the 2A lab of 60 neither.
    assert plan.cancelled == frozenset({"os-lab-tue-2a", "os-lab-tue-2b"})


def test_missing_walks_are_assumed_with_a_warning(folder: Path) -> None:
    (folder / "walks.csv").unlink()
    problem, report = import_csv(folder, default_walk=7)
    assert problem.campus.travel_minutes("Main", "Annex") == 7
    assert report.warnings == [
        "1 building pair(s) have no walking time; 7 minutes assumed (first: Annex-Main)"
    ]


def test_every_problem_is_reported_at_once(folder: Path) -> None:
    timetable = folder / "timetable.csv"
    timetable.write_text(
        timetable.read_text(encoding="utf-8")
        + "x1,cse-2a,f-a,Funday,09:00,10:00,LH-101,lecture,,\n"  # bad day
        + "x2,nobody,f-a,Mon,09:00,10:00,NOWHERE,lecture,,\n"  # unknown cohort and room
        + "x3,cse-4,f-b,Mon,09:15,10:15,LH-101,lecture,,\n"  # off the slot grid
        + "x4,cse-4,f-b,Mon,09:00,9:45,LH-101,lecture,,\n"  # not whole slots
        + "x5,cse-4,f-b,Mon,09:00,10:00,LH-101,lecture,,gpu:x\n"  # bad equipment
        + "x1,cse-4,f-b,Tue,09:00,10:00,LH-101,lecture,,\n",  # id used twice
        encoding="utf-8",
    )
    (folder / "cohorts.csv").write_text("id,size\ncse-2a,60\ncse-2a,10\n", encoding="utf-8")
    errors = errors_of(lambda: import_csv(folder))
    joined = "\n".join(errors)
    for expected in (
        "timetable.csv:10: bad day 'Funday'",
        "class x2 is in unknown room NOWHERE",
        "class x2 has unknown cohort nobody",
        "class x3 at Mon 09:15 is not on a slot",
        "class x4 lasts 45 minutes",
        "timetable.csv:14: bad equipment 'gpu:x'",
        "cohorts.csv:3: cohort cse-2a is listed twice",
    ):
        assert expected in joined, expected


def test_a_double_booking_is_reported_as_the_rule_it_breaks(folder: Path) -> None:
    timetable = folder / "timetable.csv"
    timetable.write_text(
        timetable.read_text(encoding="utf-8")
        + "clash,cse-4,f-z,Mon,09:00,10:00,LH-102,lecture,,\n"
        + "crowd,cse-2a,f-z,Wed,09:00,10:00,SR-201,lecture,seminar,\n",
        encoding="utf-8",
    )
    errors = errors_of(lambda: import_csv(folder))
    assert any("breaks R2" in e and "clash" in e and "dsa-mon-2a" in e for e in errors)
    assert any("breaks R3" in e and "crowd" in e for e in errors)


def test_a_missing_file_or_column_is_an_error(folder: Path) -> None:
    (folder / "cohorts.csv").unlink()
    (folder / "rooms.csv").write_text("id,building\nA,B\n", encoding="utf-8")
    errors = errors_of(lambda: import_csv(folder))
    assert "cohorts.csv: file is missing" in errors
    assert "rooms.csv: missing column(s) type, capacity, step_free" in errors


def test_the_calendar_decides_which_times_are_valid(folder: Path) -> None:
    hourly = Calendar(slot_minutes=60)
    errors = errors_of(lambda: import_csv(folder, hourly))
    assert any("ml-thu-4" in e and "90 minutes" in e for e in errors)
    timetable = folder / "timetable.csv"
    lines = timetable.read_text(encoding="utf-8").splitlines()
    timetable.write_text(
        "\n".join(line.replace("12:30", "13:00") for line in lines) + "\n", encoding="utf-8"
    )
    problem, _ = import_csv(folder, hourly)
    assert problem.calendar == hourly
    assert problem.activity("ml-thu-4").slot_minutes == 60


# --- iCal ----------------------------------------------------------------------------------------


def test_the_example_ical_week_imports_with_utc_converted_to_campus_time() -> None:
    problem, report = import_ical(EXAMPLE / "timetable.ics", EXAMPLE)
    assert {a.id for a in problem.activities} == {"dsa-mon-2a", "os-lab-tue-2a", "test-fri-4"}
    lab = problem.activity("os-lab-tue-2a")
    assert lab.start_min == at(1, 10) and lab.duration_min == 120  # 04:30Z = 10:00 IST
    assert lab.cohort_id == "cse-2a" and lab.faculty_ids == ("f-iyer", "f-khan")
    assert problem.activity("dsa-mon-2a").faculty_ids == ("f-rao",)  # from ORGANIZER
    assert problem.activity("test-fri-4").kind == "internal_test"
    assert report.warnings == ["1 one-off event(s) outside the week of 2027-01-11 were left out"]


def test_weekly_events_count_in_any_week_and_one_off_events_only_in_theirs() -> None:
    problem, _ = import_ical(EXAMPLE / "timetable.ics", EXAMPLE, week_of=date(2027, 1, 18))
    assert {a.id for a in problem.activities} == {
        "dsa-mon-2a",
        "os-lab-tue-2a",
        "guest-talk-next-week",
    }


def test_folded_lines_and_escapes_are_read() -> None:
    text = "BEGIN:VEVENT\r\nUID:a\r\nSUMMARY:Long\\, folded\r\n  title\r\nEND:VEVENT\r\n"
    (event,) = read_events(text)
    assert event["SUMMARY"][0][1] == "Long\\, folded title"


def test_bad_events_are_reported(tmp_path: Path) -> None:
    ics = tmp_path / "bad.ics"
    ics.write_text(
        "BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:allday\nDTSTART;VALUE=DATE:20270111\n"
        "LOCATION:LH-101\nX-CAMPUS-COHORT:cse-4\nEND:VEVENT\n"
        "BEGIN:VEVENT\nDTSTART:20270111T090000\nDURATION:PT1H\nEND:VEVENT\nEND:VCALENDAR\n",
        encoding="utf-8",
    )
    errors = errors_of(lambda: import_ical(ics, EXAMPLE))
    assert any("event 1 (allday): no usable start and end" in e for e in errors)
    assert "event 2: missing UID, LOCATION, cohort" in errors
    with pytest.raises(DataImportError, match="Monday"):
        import_ical(EXAMPLE / "timetable.ics", EXAMPLE, week_of=date(2027, 1, 12))
    with pytest.raises(DataImportError, match="time zone"):
        import_ical(EXAMPLE / "timetable.ics", EXAMPLE, tz_name="Mars/Olympus")


# --- ITC 2019 ------------------------------------------------------------------------------------


def itc(week: int = 0, seed: int | None = None):  # type: ignore[no-untyped-def]
    return load_itc2019(EXAMPLE / "itc-problem.xml", EXAMPLE / "itc-solution.xml", week, None, seed)


def test_an_itc_week_becomes_one_class_per_meeting_day() -> None:
    problem, report = itc()
    assert sorted(a.id for a in problem.activities) == ["c1-d0", "c1-d2", "c2-d4"]
    monday = problem.activity("c1-d0")
    assert monday.start_min == at(0, 9) and monday.duration_min == 120  # 09:00-10:50 widened
    assert problem.cohort("c1").size == 3  # its students in the solution
    assert problem.cohort("c2").size == 25  # no students listed: the class limit
    assert report.warnings == ["2 class(es) did not fall on 30-minute slots and were widened"]
    second, _ = itc(week=1)
    assert sorted(a.id for a in second.activities) == ["c1-d0", "c1-d2", "c3-d1"]


def test_itc_rooms_with_travel_get_their_own_buildings() -> None:
    problem, _ = itc()
    campus = problem.campus
    assert campus.room("r2").building_id == SHARED_BUILDING
    assert campus.travel_minutes("r1", "r3") == 10  # 2 slots of 5 minutes
    assert campus.travel_minutes("r1", SHARED_BUILDING) == 0


def test_synthetic_equipment_is_seeded() -> None:
    first, _ = itc(seed=3)
    again, _ = itc(seed=3)
    assert first == again
    assert itc()[0].campus.pools == ()


def test_itc_errors_are_reported(tmp_path: Path) -> None:
    broken = tmp_path / "broken.xml"
    broken.write_text("<problem><rooms>", encoding="utf-8")
    assert any("cannot parse XML" in e for e in errors_of(lambda: load_itc2019(broken, broken)))
    wrong = tmp_path / "wrong.xml"
    wrong.write_text("<solution/>", encoding="utf-8")
    errors = errors_of(lambda: load_itc2019(wrong, EXAMPLE / "itc-solution.xml"))
    assert "wrong.xml: expected <problem>, found <solution>" in errors
    assert "no class of the solution meets in week 5" in errors_of(lambda: itc(week=5))


# --- CLI -----------------------------------------------------------------------------------------


def test_the_cli_writes_a_loadable_scenario(tmp_path: Path) -> None:
    out = tmp_path / "campus.json"
    result = CliRunner().invoke(app, ["import", "csv", str(EXAMPLE), "--out", str(out)])
    assert result.exit_code == 0, result.output
    assert "8 classes" in result.output
    assert load_scenario(out) == import_csv(EXAMPLE)[0]


def test_the_cli_writes_nothing_when_the_data_has_errors(folder: Path, tmp_path: Path) -> None:
    (folder / "cohorts.csv").unlink()
    out = tmp_path / "campus.json"
    result = CliRunner().invoke(app, ["import", "csv", str(folder), "--out", str(out)])
    assert result.exit_code == 2
    assert "cohorts.csv: file is missing" in result.output
    assert not out.exists()
