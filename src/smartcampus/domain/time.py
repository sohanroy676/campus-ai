"""Slot time model: integer minutes from Monday 00:00, half-open intervals.

The module constants and functions describe the v1.0 calendar (Monday to Friday, 08:00 to 18:00,
30-minute slots). A campus may set its own `Calendar` (Phase 3, ADR 0018); a problem without one
uses `V1_CALENDAR`, which gives exactly the v1.0 answers.
"""

from functools import cached_property
from typing import Self

from pydantic import Field, field_validator, model_validator

from smartcampus.domain.base import FrozenModel

SLOT_MINUTES = 30
MINUTES_PER_DAY = 24 * 60
DAY_START_MIN = 8 * 60
DAY_END_MIN = 18 * 60
SLOTS_PER_DAY = (DAY_END_MIN - DAY_START_MIN) // SLOT_MINUTES
DAYS = 5
SLOTS_PER_WEEK = SLOTS_PER_DAY * DAYS


class Interval(FrozenModel):
    """Half-open interval `[start, end)` in minutes from Monday 00:00."""

    start: int
    end: int

    @model_validator(mode="after")
    def _start_before_end(self) -> Self:
        if self.start < 0 or self.end <= self.start:
            raise ValueError(
                f"interval must satisfy 0 <= start < end, got [{self.start}, {self.end})"
            )
        return self

    def overlaps(self, other: "Interval") -> bool:
        return self.start < other.end and other.start < self.end

    def contains(self, minute: int) -> bool:
        return self.start <= minute < self.end


def day_of(minute: int) -> int:
    return minute // MINUTES_PER_DAY


def day_start(day: int) -> int:
    return day * MINUTES_PER_DAY + DAY_START_MIN


def end_of_teaching_day(day: int) -> int:
    return day * MINUTES_PER_DAY + DAY_END_MIN


def is_slot_aligned(minute: int) -> bool:
    """True if `minute` lies on a slot boundary within the teaching day (end of day included)."""
    in_day = minute % MINUTES_PER_DAY
    return DAY_START_MIN <= in_day <= DAY_END_MIN and (in_day - DAY_START_MIN) % SLOT_MINUTES == 0


def minute_to_slot(minute: int) -> int:
    """Week slot index (0..99) of a slot-aligned start time."""
    day = day_of(minute)
    in_day = minute % MINUTES_PER_DAY
    if not 0 <= day < DAYS or not is_slot_aligned(minute) or in_day == DAY_END_MIN:
        raise ValueError(f"minute {minute} is not the start of a teaching slot")
    return day * SLOTS_PER_DAY + (in_day - DAY_START_MIN) // SLOT_MINUTES


def slot_to_minute(slot: int) -> int:
    if not 0 <= slot < SLOTS_PER_WEEK:
        raise ValueError(f"slot {slot} is outside 0..{SLOTS_PER_WEEK - 1}")
    day, in_day_slot = divmod(slot, SLOTS_PER_DAY)
    return day_start(day) + in_day_slot * SLOT_MINUTES


def inside_teaching_day(interval: Interval) -> bool:
    """True if the interval lies within a single Monday to Friday teaching day."""
    day = day_of(interval.start)
    return (
        0 <= day < DAYS
        and day_start(day) <= interval.start
        and interval.end <= end_of_teaching_day(day)
    )


DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def format_minute(minute: int) -> str:
    """Minutes from Monday 00:00 as e.g. `Tue 10:00`."""
    day, in_day = divmod(minute, MINUTES_PER_DAY)
    return f"{DAY_NAMES[day % 7]} {in_day // 60:02d}:{in_day % 60:02d}"


MAX_DAYS = 7
ALLOWED_SLOT_MINUTES = (15, 20, 30, 45, 60)


def _sorted_days(days: tuple[int, ...]) -> tuple[int, ...]:
    if any(not 0 <= d < MAX_DAYS for d in days):
        raise ValueError("a day is 0 (Monday) to 6 (Sunday)")
    if len(days) != len(set(days)):
        raise ValueError("a day is listed twice")
    return tuple(sorted(days))


class Calendar(FrozenModel):
    """Teaching days, hours and slot length of one campus (ADR 0018).

    - `days`: days with regular teaching, 0 = Monday. Re-plans inside the window use only these.
    - `makeup_only_days`: days open only for make-up slots (fallback ladder step 2), e.g. Saturday.
    - `day_start_min`, `day_end_min`: teaching hours, minutes after midnight, the same every day.
    - `slot_minutes`: slot length; starts lie on `day_start_min + k * slot_minutes`.
    """

    days: tuple[int, ...] = Field(default=(0, 1, 2, 3, 4), min_length=1)
    makeup_only_days: tuple[int, ...] = ()
    day_start_min: int = Field(default=DAY_START_MIN, ge=0, lt=MINUTES_PER_DAY)
    day_end_min: int = Field(default=DAY_END_MIN, gt=0, le=MINUTES_PER_DAY)
    slot_minutes: int = SLOT_MINUTES

    @field_validator("days", "makeup_only_days")
    @classmethod
    def _days(cls, days: tuple[int, ...]) -> tuple[int, ...]:
        return _sorted_days(days)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.slot_minutes not in ALLOWED_SLOT_MINUTES:
            raise ValueError(f"slot_minutes must be one of {ALLOWED_SLOT_MINUTES}")
        if self.day_end_min <= self.day_start_min:
            raise ValueError("the teaching day must end after it starts")
        if (self.day_end_min - self.day_start_min) % self.slot_minutes:
            raise ValueError("the teaching day must hold a whole number of slots")
        if self.day_start_min % self.slot_minutes:
            raise ValueError("the teaching day must start on a multiple of the slot length")
        if set(self.days) & set(self.makeup_only_days):
            raise ValueError("a make-up-only day cannot also be a teaching day")
        return self

    @property
    def is_v1(self) -> bool:
        return self == V1_CALENDAR

    @cached_property
    def open_days(self) -> tuple[int, ...]:
        """Teaching days and make-up-only days, in order."""
        return tuple(sorted(self.days + self.makeup_only_days))

    @property
    def slots_per_day(self) -> int:
        return (self.day_end_min - self.day_start_min) // self.slot_minutes

    @property
    def week_end_min(self) -> int:
        """End of the last open day of the week (midnight): moves and starts lie before it."""
        return (self.open_days[-1] + 1) * MINUTES_PER_DAY

    def day_start(self, day: int) -> int:
        return day * MINUTES_PER_DAY + self.day_start_min

    def end_of_day(self, day: int) -> int:
        return day * MINUTES_PER_DAY + self.day_end_min

    def slot_starts(self, days: tuple[int, ...] | None = None) -> list[int]:
        """Every slot start on `days` (default: the teaching days), in order."""
        return [
            self.day_start(day) + k * self.slot_minutes
            for day in (self.days if days is None else days)
            for k in range(self.slots_per_day)
        ]

    def is_slot_start(self, minute: int, days: tuple[int, ...] | None = None) -> bool:
        day, in_day = divmod(minute, MINUTES_PER_DAY)
        return (
            day in (self.days if days is None else days)
            and self.day_start_min <= in_day < self.day_end_min
            and (in_day - self.day_start_min) % self.slot_minutes == 0
        )

    def inside_day(self, interval: Interval, days: tuple[int, ...] | None = None) -> bool:
        """True if the interval lies within the hours of one of `days` (default: teaching days)."""
        day = day_of(interval.start)
        return (
            day in (self.days if days is None else days)
            and self.day_start(day) <= interval.start
            and interval.end <= self.end_of_day(day)
        )

    def days_after(self, day: int, count: int) -> tuple[int, ...]:
        """The next `count` open days after `day` within the week (make-up days)."""
        return tuple(d for d in self.open_days if d > day)[:count]


V1_CALENDAR = Calendar()
