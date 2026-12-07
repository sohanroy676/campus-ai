"""Week-wide room reassignment with class times fixed (Phase 5, ADR 0014, ADR 0021).

Looking ahead at next week's timetable, move whole days of classes out of a wasteful HVAC zone
into rooms of other zones at the same times, so that zone can stay off that day. Times never
change, only rooms. Every candidate is checked with the shared rule validator (no rule logic
here), and a change is kept only if it lowers the campus's energy target. At most
`EnergyPolicy.max_moves` classes move, so the churn stays small and can be announced a week ahead.
"""

from dataclasses import dataclass

from smartcampus.domain.entities import Activity
from smartcampus.domain.plan import Assignment, Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import Interval
from smartcampus.energy.model import EnergyEstimate, EnergyPolicy, estimate
from smartcampus.rules.validator import validate


@dataclass(frozen=True)
class Reassignment:
    plan: Plan  # every class, at its own time, in its (possibly new) room
    moved: tuple[tuple[str, str, str], ...]  # (class, from room, to room)
    before: EnergyEstimate
    after: EnergyEstimate


class ReassignError(Exception):
    """The timetable cannot be reassigned (it already breaks a hard rule)."""


def timetable_estimate(
    policy: EnergyPolicy, problem: RecoveryProblem, rooms: dict[str, str] | None = None
) -> EnergyEstimate:
    """Energy of the week with each class in `rooms[class]` (default: its planned room)."""
    rooms = rooms or {}
    return estimate(
        policy,
        [
            (rooms.get(a.id, a.room_id), a.start_min, a.start_min + a.duration_min)
            for a in problem.activities
        ],
    )


def _week_problem(problem: RecoveryProblem) -> RecoveryProblem:
    """Every class movable over the whole week, as of the start of the week."""
    cal = problem.cal
    return problem.model_copy(
        update={
            "movable_activity_ids": frozenset(a.id for a in problem.activities),
            "window": Interval(start=cal.day_start(cal.days[0]), end=cal.end_of_day(cal.days[-1])),
            "plan_time_min": 0,
            "faults": (),
            "holds": (),
            "loans": (),
        }
    )


def _plan(problem: RecoveryProblem, rooms: dict[str, str]) -> Plan:
    return Plan(
        based_on_version=0,
        assignments=tuple(
            Assignment(activity_id=a.id, room_id=rooms[a.id], start_min=a.start_min)
            for a in problem.activities
        ),
        cancelled=frozenset(),
        moves=(),
    )


def reassign_rooms(problem: RecoveryProblem, policy: EnergyPolicy) -> Reassignment:
    """Greedy consolidation of conditioning runs; deterministic (runs, classes and rooms in a
    fixed order). Faults and holds are ignored: this plans a normal week ahead, not a recovery."""
    week = _week_problem(problem)
    rooms = {a.id: a.room_id for a in problem.activities}
    broken = validate(week, _plan(week, rooms))
    if broken:
        raise ReassignError(
            f"the timetable already breaks {broken[0].rule.value}: {broken[0].message}"
        )
    zone_of = policy.zone_of()
    capacity = {r.id: r.capacity for r in problem.campus.rooms}
    original = {a.id: a.room_id for a in problem.activities}
    before = current = timetable_estimate(policy, problem, rooms)
    for zone, classes in _runs(policy, problem, rooms):
        targets = sorted(
            (r for r, z in zone_of.items() if z != zone and r in capacity),
            key=lambda r: (capacity[r], r),
        )
        trial = _empty_run(week, rooms, classes, targets)
        if trial is None or sum(trial[c] != original[c] for c in trial) > policy.max_moves:
            continue
        after = timetable_estimate(policy, problem, trial)
        if after.score(policy.target) < current.score(policy.target):
            rooms, current = trial, after
    changes = tuple(
        (a.id, a.room_id, rooms[a.id]) for a in problem.activities if rooms[a.id] != a.room_id
    )
    return Reassignment(_plan(week, rooms), changes, before, current)


def _empty_run(
    week: RecoveryProblem, rooms: dict[str, str], classes: list[Activity], targets: list[str]
) -> dict[str, str] | None:
    """Rooms with every class of the run moved to a valid target, or None if one cannot move."""
    trial = dict(rooms)
    for activity in classes:
        for room in targets:
            trial[activity.id] = room
            if not validate(week, _plan(week, trial)):
                break
        else:
            return None
    return trial


def _runs(
    policy: EnergyPolicy, problem: RecoveryProblem, rooms: dict[str, str]
) -> list[tuple[str, list[Activity]]]:
    """The classes of each conditioning run of each zone (classes whose conditioned spans touch),
    shortest runs first: there the lead time is the largest share of the energy."""
    zone_of = policy.zone_of()
    lead = {z.id: z.lead_min for z in policy.zones}
    by_zone: dict[str, list[Activity]] = {}
    for a in sorted(problem.activities, key=lambda a: (a.start_min, a.id)):
        if rooms[a.id] in zone_of:
            by_zone.setdefault(zone_of[rooms[a.id]], []).append(a)
    runs: list[tuple[int, str, int, list[Activity]]] = []
    for zone, classes in sorted(by_zone.items()):
        current: list[Activity] = []
        end = 0
        for a in classes:
            if current and a.start_min - end > lead[zone]:
                runs.append((end - current[0].start_min, zone, current[0].start_min, current))
                current = []
            end = (
                max(end, a.start_min + a.duration_min) if current else a.start_min + a.duration_min
            )
            current.append(a)
        if current:
            runs.append((end - current[0].start_min, zone, current[0].start_min, current))
    return [(zone, classes) for _, zone, _, classes in sorted(runs, key=lambda r: r[:3])]
