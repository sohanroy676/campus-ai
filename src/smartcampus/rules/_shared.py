"""Predicates and constants used by both the rule checks and the CP-SAT encodings.

Each rule's meaning is written once here or in its own module; `check` and `post` both call it.
"""

from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property
from typing import overload

from ortools.sat.python import cp_model

from smartcampus.domain.entities import Activity, EquipmentPool, Room
from smartcampus.domain.plan import EquipmentMove, Plan
from smartcampus.domain.problem import ExamInfo, RecoveryProblem
from smartcampus.domain.time import V1_CALENDAR, Interval, day_of

SETUP_BUFFER_MIN = 15
MAX_BACK_TO_BACK_TRAVEL_MIN = 10
WEEK_END_MIN = V1_CALENDAR.week_end_min  # v1.0 calendar; rules use `week_end_min(problem)`


@dataclass(frozen=True)
class Placement:
    """An activity held in a room from `start`. `var` is the CP-SAT literal, None for a constant."""

    activity: Activity
    room: Room
    start: int
    var: cp_model.IntVar | None = None

    @cached_property
    def end(self) -> int:
        return self.start + self.activity.duration_min

    @cached_property
    def slots(self) -> range:
        """Slot keys the placement covers. Starts lie on a slot grid that divides the day, so
        `minute // slot length` numbers the slots of the week without gaps or overlaps."""
        first = self.start // self.activity.slot_length
        return range(first, first + self.activity.duration_slots)


def intervals_overlap(start1: int, end1: int, start2: int, end2: int) -> bool:
    return start1 < end2 and start2 < end1


def exam_info(problem: RecoveryProblem, activity: Activity) -> ExamInfo | None:
    """The class's exam settings, or None if it is not an exam (ADR 0019)."""
    exams = problem.exams
    return None if exams is None else exams.classes.get(activity.id)


def required_seats(problem: RecoveryProblem, activity: Activity) -> int:
    """Seats the class needs: its cohort, times the exam seating factor for an exam."""
    size = problem.cohort(activity.cohort_id).size
    exam = exam_info(problem, activity)
    return size if exam is None else size * exam.seats_per_student


def makeup_eligible(problem: RecoveryProblem, activity: Activity) -> bool:
    """May this class move to a make-up slot after the window (fallback ladder step 2)?"""
    fallback = problem.fallback
    return fallback is not None and activity.kind in fallback.makeup_kinds


def online_eligible(problem: RecoveryProblem, activity: Activity) -> bool:
    """May this class be held online at its original time (fallback ladder step 3)?"""
    fallback = problem.fallback
    return (
        fallback is not None
        and activity.kind in fallback.online_kinds
        and not activity.required_equipment
        and exam_info(problem, activity) is None  # an exam is never held online
    )


def week_end_min(problem: RecoveryProblem) -> int:
    """Moves and classes end by midnight after the calendar's last open day."""
    return problem.cal.week_end_min


def makeup_days(problem: RecoveryProblem) -> tuple[int, ...]:
    """The make-up days: the next `makeup_days` open days after the window's last day, within
    the week. Open days include the calendar's make-up-only days (e.g. Saturday)."""
    fallback = problem.fallback
    if fallback is None:
        return ()
    return problem.cal.days_after(day_of(problem.window.end - 1), fallback.makeup_days)


def valid_starts(problem: RecoveryProblem, activity: Activity) -> list[int]:
    """Slot starts at which `activity` fits inside one teaching day and inside the window, or in
    one of the make-up days if it may take a make-up slot. A time-fixed exam keeps its start."""
    cal, window = problem.cal, problem.window
    exam = exam_info(problem, activity)
    if exam is not None and exam.time_fixed:
        start = activity.start_min
        inside = window.start <= start and start + activity.duration_min <= window.end
        return [start] if inside else []
    starts = []
    for minute in cal.slot_starts():
        interval = Interval(start=minute, end=minute + activity.duration_min)
        if window.start <= minute and interval.end <= window.end and cal.inside_day(interval):
            starts.append(minute)
    if makeup_eligible(problem, activity):
        days = makeup_days(problem)
        for minute in cal.slot_starts(days):
            interval = Interval(start=minute, end=minute + activity.duration_min)
            if cal.inside_day(interval, days):
                starts.append(minute)
    return sorted(set(starts))


_last_fixed: tuple[RecoveryProblem, list[Placement]] | None = None


def fixed_placements(problem: RecoveryProblem) -> list[Placement]:
    """Activities outside the recovery set stay where they were originally planned.

    The list depends only on the problem (immutable), and a check asks for it again for every plan
    it validates, so the last problem's list is kept (compared by identity). Callers must not
    modify the returned list.
    """
    global _last_fixed
    if _last_fixed is not None and _last_fixed[0] is problem:
        return _last_fixed[1]
    built = [
        Placement(a, problem.campus.room(a.room_id), a.start_min)
        for a in problem.activities
        if a.id not in problem.movable_activity_ids
    ]
    _last_fixed = (problem, built)
    return built


def plan_placements(problem: RecoveryProblem, plan: Plan) -> list[Placement]:
    """Plan assignments of affected activities in known rooms (R1 reports the rest)."""
    rooms = {r.id for r in problem.campus.rooms}
    return [
        Placement(
            problem.activity(asg.activity_id), problem.campus.room(asg.room_id), asg.start_min
        )
        for asg in plan.assignments
        if asg.activity_id in problem.movable_activity_ids and asg.room_id in rooms
    ]


def plan_online(problem: RecoveryProblem, plan: Plan) -> list[Activity]:
    """Movable classes the plan holds online, by id (R1 reports unknown or ineligible ones)."""
    return [problem.activity(a) for a in sorted(plan.online & problem.movable_activity_ids)]


def placements(problem: RecoveryProblem, plan: Plan) -> list[Placement]:
    return fixed_placements(problem) + plan_placements(problem, plan)


def room_fault_overlaps(problem: RecoveryProblem, room_id: str, start: int, end: int) -> bool:
    return any(
        f.room_id == room_id and intervals_overlap(start, end, f.interval.start, f.interval.end)
        for f in problem.faults
    )


def room_hold_overlaps(problem: RecoveryProblem, room_id: str, start: int, end: int) -> bool:
    return any(
        h.target_kind == "room"
        and h.target_id == room_id
        and intervals_overlap(start, end, h.interval.start, h.interval.end)
        for h in problem.holds
    )


def room_closures(problem: RecoveryProblem) -> dict[str, list[tuple[int, int]]]:
    """Per room, the [start, end) minutes in which a fault or a room hold closes it.

    A placement hits `room_fault_overlaps` or `room_hold_overlaps` exactly when it overlaps one of
    its room's closures; this lists them once so a check does not scan every fault per placement.
    """
    closures: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for f in problem.faults:
        closures[f.room_id].append((f.interval.start, f.interval.end))
    for h in problem.holds:
        if h.target_kind == "room":
            closures[h.target_id].append((h.interval.start, h.interval.end))
    return closures


def pool_hold_overlaps(problem: RecoveryProblem, pool_id: str, start: int, end: int) -> bool:
    return any(
        h.target_kind == "equipment"
        and h.target_id == pool_id
        and intervals_overlap(start, end, h.interval.start, h.interval.end)
        for h in problem.holds
    )


def earliest_borrow_start(problem: RecoveryProblem, pool_id: str, class_end: int) -> int | None:
    """Earliest minute a move of `pool_id` may start for a class ending at `class_end`.

    A pool on hold cannot be moved while the hold overlaps the borrow, which runs from the move
    start until the class ends. None means no hold gets in the way.
    """
    return max(
        (
            h.interval.end
            for h in problem.holds
            if h.target_kind == "equipment"
            and h.target_id == pool_id
            and h.interval.start < class_end
        ),
        default=None,
    )


def usable_present_units(
    problem: RecoveryProblem, room_id: str, equipment_type: str, start: int, end: int
) -> int:
    """Units of a type sitting in the room whose pool is not on hold during [start, end)."""
    return sum(
        p.units
        for p in problem.campus.pools
        if p.room_id == room_id
        and p.type == equipment_type
        and not pool_hold_overlaps(problem, p.id, start, end)
    )


def remaining_equipment_need(problem: RecoveryProblem, placement: Placement) -> dict[str, int]:
    """Units per type still missing after the usable units already in the room."""
    need = {}
    for eq_type, required in placement.activity.required_equipment.items():
        present = usable_present_units(
            problem, placement.room.id, eq_type, placement.start, placement.end
        )
        if required > present:
            need[eq_type] = required - present
    return need


def counts_as_moved_in(pool: EquipmentPool, equipment_type: str, room_id: str) -> bool:
    """Units moved from this pool count toward `room_id` only if it is a pool of that type
    that normally sits elsewhere."""
    return pool.type == equipment_type and pool.room_id != room_id


@overload
def move_minutes(pool: EquipmentPool, units: int) -> int: ...


@overload
def move_minutes(pool: EquipmentPool, units: cp_model.IntVar) -> cp_model.LinearExpr: ...


def move_minutes(pool: EquipmentPool, units: int | cp_model.IntVar) -> int | cp_model.LinearExpr:
    """Time one mover needs to carry `units` of `pool` plus the setup buffer.

    Works on plain ints (checks) and on CP-SAT variables (encodings) so the formula lives once.
    """
    return units * pool.move_minutes_per_unit + SETUP_BUFFER_MIN


# The return trip takes as long as the outbound move. It only keeps the units unavailable.
return_minutes = move_minutes


def lent_until(move_start: int, class_end: int, pool: EquipmentPool, units: int) -> int:
    """Minute the lent units are back at their source: class end plus the return trip."""
    return max(move_start, class_end + return_minutes(pool, units))


def contention_capacity(problem: RecoveryProblem) -> dict[tuple[str, str], int]:
    """Units in stock per (home room, equipment type)."""
    stock: dict[tuple[str, str], int] = defaultdict(int)
    for pool in problem.campus.pools:
        stock[(pool.room_id, pool.type)] += pool.units
    return dict(stock)


def home_use(problem: RecoveryProblem, placement: Placement) -> dict[str, int]:
    """Units per type a class draws from the stock of its own room."""
    short = remaining_equipment_need(problem, placement)
    return {
        eq_type: required - short.get(eq_type, 0)
        for eq_type, required in placement.activity.required_equipment.items()
        if required > short.get(eq_type, 0)
    }


def known_moves(
    problem: RecoveryProblem, plan: Plan
) -> list[tuple[EquipmentMove, EquipmentPool, Activity]]:
    """Moves whose pool exists and whose activity is an affected one (R4 reports the rest)."""
    pools = {p.id for p in problem.campus.pools}
    return [
        (m, problem.campus.pool(m.pool_id), problem.activity(m.activity_id))
        for m in plan.moves
        if m.pool_id in pools and m.activity_id in problem.movable_activity_ids
    ]
