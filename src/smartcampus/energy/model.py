"""Energy estimates for a week's timetable (Phase 5, ADR 0021). Simulated estimates only.

A campus describes its HVAC zones (rooms, cooling load in kW, conditioning lead time), a tariff
and a carbon intensity by hour of day, and picks a target (cost, carbon or peak). A zone is
conditioned from `lead_min` before its first class of a run until the end of that run; a gap
between classes no longer than the lead time keeps it on (switching off and on again would cost
the lead time anyway). From that we estimate kWh, cost, CO2 and the peak load, and the "waste":
conditioned minutes with no class in the zone.

Nothing here controls a building: it reads the timetable and gives advice. No savings are claimed
without meter data; every number is an estimate from the configured loads.
"""

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from smartcampus.domain.base import FrozenModel
from smartcampus.domain.entities import Campus
from smartcampus.domain.time import MINUTES_PER_DAY

type EnergyTarget = Literal["cost", "carbon", "peak"]


class Zone(FrozenModel):
    id: str = Field(min_length=1, max_length=40)
    rooms: tuple[str, ...] = Field(min_length=1)
    kw: float = Field(gt=0, le=10_000)  # load while conditioned
    lead_min: int = Field(default=30, ge=0, le=240)  # pre-conditioning before a class


class HourBand(FrozenModel):
    """A value for the hours `[from_hour, to_hour)` of every day."""

    from_hour: int = Field(ge=0, le=23)
    to_hour: int = Field(ge=1, le=24)
    value: float = Field(ge=0)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.to_hour <= self.from_hour:
            raise ValueError("a band must end after it starts")
        return self


def _cover_the_day(bands: tuple[HourBand, ...]) -> tuple[HourBand, ...]:
    hours = sorted(h for b in bands for h in range(b.from_hour, b.to_hour))
    if hours and hours != list(range(24)):
        raise ValueError("bands must cover every hour of the day exactly once")
    return tuple(sorted(bands, key=lambda b: b.from_hour))


class EnergyPolicy(FrozenModel):
    """`[energy]` of the campus configuration. No zones: energy estimates are off."""

    target: EnergyTarget = "cost"
    zones: tuple[Zone, ...] = ()
    tariff: tuple[HourBand, ...] = ()  # price per kWh (e.g. rupees)
    carbon: tuple[HourBand, ...] = ()  # grams of CO2 per kWh
    max_moves: int = Field(default=50, ge=0, le=10_000)  # reassignment: classes it may move

    @field_validator("tariff", "carbon")
    @classmethod
    def _bands(cls, bands: tuple[HourBand, ...]) -> tuple[HourBand, ...]:
        return _cover_the_day(bands)

    @model_validator(mode="after")
    def _one_zone_per_room(self) -> Self:
        rooms = [r for z in self.zones for r in z.rooms]
        if len(rooms) != len(set(rooms)):
            raise ValueError("a room belongs to at most one zone")
        if len({z.id for z in self.zones}) != len(self.zones):
            raise ValueError("zone ids must be unique")
        return self

    @property
    def active(self) -> bool:
        return bool(self.zones)

    def zone_of(self) -> dict[str, str]:
        return {room: z.id for z in self.zones for room in z.rooms}


@dataclass(frozen=True)
class ZoneUse:
    zone: str
    conditioned_min: int
    occupied_min: int

    @property
    def waste_min(self) -> int:
        return self.conditioned_min - self.occupied_min


@dataclass(frozen=True)
class EnergyEstimate:
    kwh: float
    cost: float
    carbon_kg: float
    peak_kw: float
    zones: tuple[ZoneUse, ...]

    def score(self, target: EnergyTarget) -> float:
        return {"cost": self.cost, "carbon": self.carbon_kg, "peak": self.peak_kw}[target]


def _merge(intervals: list[tuple[int, int]], gap: int) -> list[tuple[int, int]]:
    """Join intervals that overlap or are at most `gap` apart."""
    merged: list[tuple[int, int]] = []
    for start, end in sorted(intervals):
        if merged and start - merged[-1][1] <= gap:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _band_value(bands: tuple[HourBand, ...], minute: int) -> float:
    hour = (minute % MINUTES_PER_DAY) // 60
    return next((b.value for b in bands if b.from_hour <= hour < b.to_hour), 0.0)


def estimate(policy: EnergyPolicy, rooms_in_use: list[tuple[str, int, int]]) -> EnergyEstimate:
    """Energy of a week in which room `r` is in use over `[start, end)` for each triple."""
    zone_of = policy.zone_of()
    by_zone: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for room, start, end in rooms_in_use:
        if room in zone_of:
            by_zone[zone_of[room]].append((start, end))
    kwh = cost = grams = 0.0
    load: dict[int, float] = defaultdict(float)  # kW per minute (sampled every 5 minutes)
    uses = []
    for zone in policy.zones:
        occupied = _merge(by_zone.get(zone.id, []), 0)
        conditioned = _merge([(s - zone.lead_min, e) for s, e in occupied], zone.lead_min)
        on_min = sum(e - s for s, e in conditioned)
        uses.append(ZoneUse(zone.id, on_min, sum(e - s for s, e in occupied)))
        for start, end in conditioned:
            for minute in range(start, end, 5):
                step = min(5, end - minute) / 60 * zone.kw
                kwh += step
                cost += step * _band_value(policy.tariff, minute)
                grams += step * _band_value(policy.carbon, minute)
                load[minute - minute % 5] += zone.kw
    return EnergyEstimate(
        kwh=round(kwh, 3),
        cost=round(cost, 2),
        carbon_kg=round(grams / 1000, 3),
        peak_kw=max(load.values(), default=0.0),
        zones=tuple(uses),
    )


def building_zones(
    campus: Campus, kw_per_seat: float = 0.1, lead_min: int = 30
) -> tuple[Zone, ...]:
    """One zone per building, its load proportional to its seats: a stand-in when a campus has
    no zone data yet (and for generated campuses in the evaluation)."""
    seats: dict[str, int] = defaultdict(int)
    rooms: dict[str, list[str]] = defaultdict(list)
    for room in campus.rooms:
        seats[room.building_id] += room.capacity
        rooms[room.building_id].append(room.id)
    return tuple(
        Zone(
            id=b,
            rooms=tuple(sorted(rooms[b])),
            kw=round(seats[b] * kw_per_seat, 2),
            lead_min=lead_min,
        )
        for b in sorted(rooms)
    )


def room_zones(campus: Campus, kw_per_seat: float = 0.1, lead_min: int = 30) -> tuple[Zone, ...]:
    """One zone per room (a split AC per room, common in Indian colleges), load by seats."""
    return tuple(
        Zone(id=r.id, rooms=(r.id,), kw=round(r.capacity * kw_per_seat, 2), lead_min=lead_min)
        for r in sorted(campus.rooms, key=lambda r: r.id)
    )
