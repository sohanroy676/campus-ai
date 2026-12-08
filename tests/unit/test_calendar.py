"""Configurable calendar (Phase 3, ADR 0018): teaching days, hours, slot length, make-up-only days.
The default calendar must answer exactly as the v1.0 module functions do."""

from typing import Any

import pytest
from builders import asg, at, make_activity, make_plan, make_problem
from pydantic import ValidationError

from smartcampus.config.model import CampusConfig, ConfigError, apply_config, config_hash, preset
from smartcampus.coordinator.run import Method, plan_with_method
from smartcampus.domain.entities import Fault
from smartcampus.domain.problem import FallbackOptions, RecoveryProblem
from smartcampus.domain.time import (
    SLOTS_PER_WEEK,
    V1_CALENDAR,
    Calendar,
    Interval,
    inside_teaching_day,
    is_slot_aligned,
    slot_to_minute,
)
from smartcampus.impact.derive import derive_recovery
from smartcampus.rules._shared import makeup_days, valid_starts
from smartcampus.rules.validator import validate
from smartcampus.solver.solve import SolverSettings, solve

FAST = SolverSettings(stage_seconds=(5, 5, 5, 5, 5, 5))
SATURDAY_MAKEUP = Calendar(makeup_only_days=(5,))
HOURLY = Calendar(day_start_min=9 * 60, day_end_min=17 * 60, slot_minutes=60)
TUE_10_11 = Interval(start=at(1, 10), end=at(1, 11))
FRIDAY = Interval(start=at(4, 8), end=at(4, 18))
LECTURE_MAKEUP = FallbackOptions(makeup_kinds=frozenset({"lecture"}))


# --- the calendar itself -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"days": ()}, "at least 1"),
        ({"days": (0, 7)}, "0 .Monday. to 6"),
        ({"days": (1, 1)}, "listed twice"),
        ({"slot_minutes": 25}, "slot_minutes must be one of"),
        ({"day_start_min": 600, "day_end_min": 600}, "end after it starts"),
        ({"day_start_min": 480, "day_end_min": 1070}, "whole number of slots"),
        ({"day_start_min": 495, "day_end_min": 1035, "slot_minutes": 30}, "multiple of the slot"),
        ({"makeup_only_days": (4,)}, "cannot also be a teaching day"),
    ],
)
def test_a_calendar_refuses_inconsistent_settings(fields: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        Calendar(**fields)


def test_the_default_calendar_is_the_v1_calendar() -> None:
    assert V1_CALENDAR.is_v1
    assert V1_CALENDAR.slot_starts() == [slot_to_minute(s) for s in range(SLOTS_PER_WEEK)]
    assert V1_CALENDAR.week_end_min == 5 * 24 * 60
    for minute in range(0, 7 * 24 * 60, 15):
        interval = Interval(start=minute, end=minute + 60)
        assert V1_CALENDAR.inside_day(interval) == inside_teaching_day(interval)
        in_day = minute % (24 * 60)
        v1_start = is_slot_aligned(minute) and in_day != 18 * 60 and minute < 5 * 24 * 60
        assert V1_CALENDAR.is_slot_start(minute) == v1_start


def test_make_up_only_days_are_open_but_not_teaching_days() -> None:
    assert SATURDAY_MAKEUP.open_days == (0, 1, 2, 3, 4, 5)
    assert SATURDAY_MAKEUP.week_end_min == 6 * 24 * 60
    assert SATURDAY_MAKEUP.days_after(4, 2) == (5,)
    assert SATURDAY_MAKEUP.days_after(5, 1) == ()
    assert not SATURDAY_MAKEUP.is_slot_start(at(5, 9))
    assert SATURDAY_MAKEUP.is_slot_start(at(5, 9), SATURDAY_MAKEUP.open_days)


# --- problems under another calendar -------------------------------------------------------------


def friday_closed(calendar: Calendar | None, fallback: FallbackOptions | None) -> RecoveryProblem:
    """A Friday lecture; every room is closed all Friday, so only a make-up slot can save it."""
    return make_problem(
        activities=(make_activity(kind="lecture", start_min=at(4, 10)),),
        faults=tuple(
            Fault(id=f"f-{r}", room_id=r, kind="power_cut", interval=FRIDAY)
            for r in ("A1", "A2", "B1")
        ),
        window=FRIDAY,
        plan_time_min=at(4, 8),
        fallback=fallback,
        calendar=calendar,
    )


def test_saturday_make_up_saves_a_friday_class_that_v1_must_cancel() -> None:
    v1 = friday_closed(None, LECTURE_MAKEUP)
    assert makeup_days(v1) == ()
    assert solve(v1, FAST).plan.cancelled == frozenset({"act1"})

    saturday = friday_closed(SATURDAY_MAKEUP, LECTURE_MAKEUP)
    assert makeup_days(saturday) == (5,)
    starts = valid_starts(saturday, saturday.activity("act1"))
    assert min(s for s in starts if s >= at(5, 0)) == at(5, 8)
    for method in Method:
        plan = plan_with_method(saturday, method, 0, FAST).plan
        assert validate(saturday, plan) == [], method
        (placed,) = plan.assignments
        assert at(5, 8) <= placed.start_min < at(5, 18), method  # re-solve skips stage S
    assert solve(saturday, FAST).plan.assignments == (asg("act1", "A1", at(5, 8)),)


def test_saturday_is_not_used_without_the_make_up_ladder() -> None:
    problem = friday_closed(SATURDAY_MAKEUP, None)
    assert all(start < at(5, 0) for start in valid_starts(problem, problem.activity("act1")))
    assert solve(problem, FAST).plan.cancelled == frozenset({"act1"})


def test_a_class_on_saturday_needs_a_calendar_that_teaches_on_saturday() -> None:
    saturday_class = make_activity(start_min=at(5, 10))
    with pytest.raises(ValidationError, match="inside a teaching day"):
        make_problem(activities=(saturday_class,))
    with pytest.raises(ValidationError, match="inside a teaching day"):
        make_problem(activities=(saturday_class,), calendar=SATURDAY_MAKEUP)
    six_days = Calendar(days=(0, 1, 2, 3, 4, 5))
    assert make_problem(activities=(saturday_class,), calendar=six_days).cal == six_days


@pytest.mark.parametrize(
    "start",
    [at(1, 17), at(1, 7, 30)],  # ends 18:30; starts before 08:00
)
def test_a_class_outside_the_teaching_hours_is_refused(start: int) -> None:
    with pytest.raises(ValidationError, match="inside a teaching day"):
        make_problem(activities=(make_activity(start_min=start, duration_slots=3),))


def hourly_problem(**fields: Any) -> RecoveryProblem:
    """09:00 to 17:00 in one-hour slots; act1 Tue 10:00-12:00 in A1, which closes 10:00-11:00."""
    activity = make_activity(slot_minutes=60, duration_slots=2)
    base: dict[str, Any] = {
        "activities": (activity,),
        "faults": (
            Fault(
                id="ac", room_id="A1", kind="ac", interval=Interval(start=at(1, 10), end=at(1, 11))
            ),
        ),
        "calendar": HOURLY,
        "window": Interval(start=at(1, 9), end=at(1, 17)),
        "plan_time_min": at(1, 8),
    }
    return make_problem(**{**base, **fields})


def test_slot_length_must_match_the_calendar() -> None:
    with pytest.raises(ValidationError, match="60-minute slots, the calendar 30"):
        hourly_problem(calendar=None)


def test_hourly_slots_give_hourly_starts_and_every_method_plans_on_them() -> None:
    problem = derive_recovery(hourly_problem())
    assert problem.window == Interval(start=at(1, 9), end=at(1, 17))
    starts = valid_starts(problem, problem.activity("act1"))
    assert starts == [at(1, h) for h in range(9, 16)]  # two hours must end by 17:00
    for method in Method:
        plan = plan_with_method(problem, method, 0, FAST).plan
        assert validate(problem, plan) == [], method
        assert not plan.cancelled, method
        assert all(a.start_min in starts for a in plan.assignments), method


def test_a_half_hour_start_is_refused_under_hourly_slots() -> None:
    problem = derive_recovery(hourly_problem())
    plan = make_plan(asg("act1", "A2", at(1, 10, 30)))
    assert [v.rule.value for v in validate(problem, plan)] == ["R1"]


def test_impact_ignores_disruptions_outside_the_teaching_days() -> None:
    sunday = Interval(start=at(6, 9), end=at(6, 12))
    problem = make_problem(
        faults=(Fault(id="sun", room_id="A1", kind="ac", interval=sunday),),
        calendar=SATURDAY_MAKEUP,
    )
    assert derive_recovery(problem).movable_activity_ids == frozenset()


# --- configuration -------------------------------------------------------------------------------


def test_the_v1_preset_hash_ignores_the_default_calendar() -> None:
    v1 = preset("v1.0")
    assert v1.calendar.is_v1
    assert config_hash(v1) == config_hash(v1.model_copy(update={"calendar": Calendar()}))
    changed = v1.model_copy(update={"calendar": SATURDAY_MAKEUP})
    assert config_hash(changed) != config_hash(v1)


def test_the_configuration_sets_the_calendar_and_refuses_one_that_does_not_fit() -> None:
    problem = friday_closed(None, None)
    config = CampusConfig(name="sat", calendar=SATURDAY_MAKEUP, fallback=LECTURE_MAKEUP)
    applied = apply_config(problem, config)
    assert applied.calendar == SATURDAY_MAKEUP
    assert solve(applied, FAST).plan.assignments == (asg("act1", "A1", at(5, 8)),)
    with pytest.raises(ConfigError, match="does not fit"):
        apply_config(problem, CampusConfig(name="hourly", calendar=HOURLY))
    assert apply_config(problem, preset("v1.0")) is problem
