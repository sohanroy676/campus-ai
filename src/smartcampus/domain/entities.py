"""Campus entities: buildings, rooms, equipment, cohorts, faculty, activities, faults, holds."""

from functools import cached_property
from typing import Literal, Self

from pydantic import Field, model_validator

from smartcampus.domain.base import FrozenModel
from smartcampus.domain.time import ALLOWED_SLOT_MINUTES, MINUTES_PER_DAY, SLOT_MINUTES, Interval


def _require_unique(kind: str, ids: list[str]) -> None:
    if len(ids) != len(set(ids)):
        raise ValueError(f"duplicate {kind} ids")


class Building(FrozenModel):
    id: str


class Walk(FrozenModel):
    """Walking time between two distinct buildings, symmetric."""

    a: str
    b: str
    minutes: int = Field(ge=0)


class Room(FrozenModel):
    id: str
    building_id: str
    type: str
    capacity: int = Field(gt=0)
    step_free: bool
    # Chance in percent that the room fails (AC, power, ...) in the coming week, from the
    # degradation model (Phase 6, ADR 0020). None = unknown, treated as 0 (v1.0, v2).
    risk: int | None = Field(default=None, ge=0, le=100)


class EquipmentPool(FrozenModel):
    """Units of one equipment type that normally sit in one room."""

    id: str
    type: str
    room_id: str
    units: int = Field(gt=0)
    movable: bool
    move_minutes_per_unit: int = Field(ge=0)


class Campus(FrozenModel):
    buildings: tuple[Building, ...]
    rooms: tuple[Room, ...]
    pools: tuple[EquipmentPool, ...] = ()
    walks: tuple[Walk, ...] = ()

    @model_validator(mode="after")
    def _check_references(self) -> Self:
        building_ids = [b.id for b in self.buildings]
        _require_unique("building", building_ids)
        _require_unique("room", [r.id for r in self.rooms])
        _require_unique("equipment pool", [p.id for p in self.pools])
        known_buildings = set(building_ids)
        room_ids = {r.id for r in self.rooms}
        for room in self.rooms:
            if room.building_id not in known_buildings:
                raise ValueError(f"room {room.id} is in unknown building {room.building_id}")
        for pool in self.pools:
            if pool.room_id not in room_ids:
                raise ValueError(f"pool {pool.id} is in unknown room {pool.room_id}")
        pairs = [frozenset((w.a, w.b)) for w in self.walks]
        if any(len(p) != 2 or not p <= known_buildings for p in pairs):
            raise ValueError("walks must join two distinct, known buildings")
        if len(pairs) != len(set(pairs)):
            raise ValueError("duplicate walk between the same two buildings")
        if len(pairs) != len(building_ids) * (len(building_ids) - 1) // 2:
            raise ValueError("walks must give a time for every pair of distinct buildings")
        return self

    @cached_property
    def _rooms_by_id(self) -> dict[str, Room]:
        return {r.id: r for r in self.rooms}

    @cached_property
    def _pools_by_id(self) -> dict[str, EquipmentPool]:
        return {p.id: p for p in self.pools}

    @cached_property
    def _walk_minutes(self) -> dict[frozenset[str], int]:
        return {frozenset((w.a, w.b)): w.minutes for w in self.walks}

    def room(self, room_id: str) -> Room:
        return self._rooms_by_id[room_id]

    def pool(self, pool_id: str) -> EquipmentPool:
        return self._pools_by_id[pool_id]

    def travel_minutes(self, b1: str, b2: str) -> int:
        """Symmetric walking time; zero within one building."""
        if b1 == b2:
            return 0
        return self._walk_minutes[frozenset((b1, b2))]


class Cohort(FrozenModel):
    id: str
    size: int = Field(gt=0)
    step_free_required: bool = False
    year: int | None = Field(default=None, ge=1, le=10)  # year of study; None in v1 scenarios


class Faculty(FrozenModel):
    id: str


class Activity(FrozenModel):
    """A class session. `room_id` and `start_min` are the originally planned assignment."""

    id: str
    cohort_id: str
    faculty_ids: tuple[str, ...]
    duration_slots: int = Field(gt=0)
    allowed_room_types: frozenset[str] = Field(min_length=1)
    required_equipment: dict[str, int] = Field(default_factory=dict)
    room_id: str
    start_min: int
    # What kind of session it is ("lecture", "lab", "tutorial", "internal_test", ...). Priority
    # presets and the fallback ladder key on it. None in v1 scenarios (left out of the JSON).
    kind: str | None = Field(default=None, min_length=1, max_length=40)
    # Slot length of the calendar the class was planned in (ADR 0018); None = 30 minutes (v1.0).
    # The problem checks that it matches its calendar and that the class lies in a teaching day.
    slot_minutes: int | None = None

    @model_validator(mode="after")
    def _check_schedule(self) -> Self:
        if len(self.faculty_ids) != len(set(self.faculty_ids)):
            raise ValueError(f"activity {self.id} lists a faculty member twice")
        if any(n <= 0 for n in self.required_equipment.values()):
            raise ValueError(f"activity {self.id} requires a non-positive equipment count")
        if self.slot_minutes is not None and self.slot_minutes not in ALLOWED_SLOT_MINUTES:
            raise ValueError(f"activity {self.id} has an unknown slot length")
        in_day = self.start_min % MINUTES_PER_DAY
        if (
            self.start_min < 0
            or in_day % self.slot_length
            or in_day + self.duration_min > MINUTES_PER_DAY
        ):
            raise ValueError(f"activity {self.id} is not slot-aligned inside one day")
        return self

    @property
    def slot_length(self) -> int:
        return SLOT_MINUTES if self.slot_minutes is None else self.slot_minutes

    @property
    def duration_min(self) -> int:
        return self.duration_slots * self.slot_length


class Fault(FrozenModel):
    id: str
    room_id: str
    kind: str
    interval: Interval


class SafetyHold(FrozenModel):
    """A room or equipment pool that is unusable for the whole interval."""

    target_kind: Literal["room", "equipment"]
    target_id: str
    interval: Interval


class EquipmentLoan(FrozenModel):
    """Units of a pool still away from their home room during `interval`.

    A re-plan creates one for each move an applied plan made for a class that has already started:
    the class keeps its equipment, and the units come back only after the class and the return trip.
    """

    pool_id: str
    units: int = Field(gt=0)
    interval: Interval
