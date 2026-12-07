"""The recovery problem a plan is checked against (built by `impact/`; tests build it directly)."""

from functools import cached_property
from itertools import pairwise
from typing import Self

from pydantic import Field, field_validator, model_validator

from smartcampus.domain.base import FrozenModel
from smartcampus.domain.entities import (
    Activity,
    Campus,
    Cohort,
    EquipmentLoan,
    Faculty,
    Fault,
    SafetyHold,
)
from smartcampus.domain.time import V1_CALENDAR, Calendar, Interval


class Provenance(FrozenModel):
    """How a generated scenario was made; with the solver settings it repeats a run exactly."""

    generator_version: str
    seed: int
    size: str
    load: int
    severity: str
    variant: str | None = None  # generator v2: "flat-priority" = the same instance, priority off


class NoticeBand(FrozenModel):
    """A change announced less than `within_min` minutes before the class costs `per_person`
    extra per person in stage P."""

    within_min: int = Field(gt=0)
    per_person: int = Field(ge=0)


PRIORITY_TIERS = 3  # 0 normal, 1 high, 2 critical
MAX_CANCEL_WEIGHT = 100
MAX_PEOPLE_MULTIPLIER = 5


def check_tier_weights(weights: tuple[int, ...], limit: int, what: str) -> tuple[int, ...]:
    if len(weights) != PRIORITY_TIERS:
        raise ValueError(f"{what} needs one value per tier ({PRIORITY_TIERS})")
    if weights[0] != 1:
        raise ValueError(f"{what} of tier 0 must be 1")
    if any(b < a for a, b in pairwise(weights)):
        raise ValueError(f"{what} must not fall from one tier to the next")
    if weights[-1] > limit:
        raise ValueError(f"{what} may be at most {limit}")
    return weights


class ObjectiveOptions(FrozenModel):
    """Optional objective terms (spec section 4). All off reproduces v1.0 exactly.

    Stage P (people moved):
    - `notice_bands`: a short-notice change costs more; the tightest band that holds the notice
      (minutes from plan time to the class's original start) applies.
    - `same_room_per_person`: a changed class that lands in a room no session of its course uses
      costs this much extra per person (a course = one cohort with the same faculty).
    - `fairness_per_person`: a changed class costs this much extra per person for each earlier
      move of its cohort this term (`RecoveryProblem.prior_moves_this_term`), up to `fairness_cap`.
    - `people_multipliers[t]`: the whole stage-P cost of a changed class of tier t is multiplied.

    Stage C (cancellations):
    - `cancel_weights[t]`: cancelling a class of tier t counts this many times. Weights are
      bounded, so saving one high-priority class may cost only a bounded number of others.

    `priority_tiers` maps activity ids to tier 1 or 2 (absent = 0). It is resolved from the
    campus configuration's priority rules (`config/`), never written by hand in `[objective]`.
    """

    notice_bands: tuple[NoticeBand, ...] = ()
    same_room_per_person: int = Field(default=0, ge=0)
    fairness_per_person: int = Field(default=0, ge=0, le=10)
    fairness_cap: int = Field(default=3, ge=1, le=20)
    priority_tiers: dict[str, int] = Field(default_factory=dict)
    cancel_weights: tuple[int, ...] = (1, 1, 1)
    people_multipliers: tuple[int, ...] = (1, 1, 1)
    # Risk-aware placement (Phase 6, ADR 0020): a changed class placed in a room with failure
    # risk r percent costs people x risk_per_person x r / 10 extra (rounded down) in stage P.
    risk_per_person: int = Field(default=0, ge=0, le=10)

    @field_validator("priority_tiers")
    @classmethod
    def _known_tiers(cls, tiers: dict[str, int]) -> dict[str, int]:
        if any(not 1 <= t < PRIORITY_TIERS for t in tiers.values()):
            raise ValueError(f"a tier is 1 to {PRIORITY_TIERS - 1} (0 is left out)")
        return tiers

    @field_validator("cancel_weights")
    @classmethod
    def _cancel_weights(cls, weights: tuple[int, ...]) -> tuple[int, ...]:
        return check_tier_weights(weights, MAX_CANCEL_WEIGHT, "cancel_weights")

    @field_validator("people_multipliers")
    @classmethod
    def _people_multipliers(cls, weights: tuple[int, ...]) -> tuple[int, ...]:
        return check_tier_weights(weights, MAX_PEOPLE_MULTIPLIER, "people_multipliers")

    @property
    def active(self) -> bool:
        return (
            any(b.per_person for b in self.notice_bands)
            or self.same_room_per_person > 0
            or self.fairness_per_person > 0
            or self.risk_per_person > 0
            or self.priority_active
        )

    @property
    def priority_active(self) -> bool:
        flat = (1,) * PRIORITY_TIERS
        weighted = self.cancel_weights != flat or self.people_multipliers != flat
        return bool(self.priority_tiers) and weighted

    def tier(self, activity_id: str) -> int:
        return self.priority_tiers.get(activity_id, 0)


NEVER_ONLINE_KINDS = frozenset({"lab", "practical"})


class FallbackOptions(FrozenModel):
    """Steps 2 and 3 of the fallback ladder (ADR 0016). Off (None on the problem) is v1.0.

    The ladder is: re-plan in person inside the window (v1.0), else a make-up slot, else online,
    else cancel. Steps 2 and 3 are not cancellations, so stage C prefers them to cancelling; their
    stage-P surcharges put them after an in-person re-plan.

    - `makeup_kinds`: kinds of class that may move to a make-up slot, which is any free slot on the
      `makeup_days` teaching days after the window (Monday to Friday; Saturday waits for the
      configurable calendar). Costs `makeup_per_person` extra per person in stage P.
    - `online_kinds`: kinds of class that may be held online at their original time, if they need
      no equipment. Never labs or practicals. Costs `online_per_person` extra per person in P.
    """

    makeup_kinds: frozenset[str] = frozenset()
    makeup_days: int = Field(default=1, ge=1, le=4)
    makeup_per_person: int = Field(default=2, ge=0, le=20)
    online_kinds: frozenset[str] = frozenset()
    online_per_person: int = Field(default=4, ge=0, le=20)

    @field_validator("online_kinds")
    @classmethod
    def _never_labs_online(cls, kinds: frozenset[str]) -> frozenset[str]:
        if kinds & NEVER_ONLINE_KINDS:
            raise ValueError(f"{', '.join(sorted(kinds & NEVER_ONLINE_KINDS))} cannot go online")
        return kinds

    @property
    def active(self) -> bool:
        return bool(self.makeup_kinds or self.online_kinds)


class ExamInfo(FrozenModel):
    """How one class is an exam (Phase 4, ADR 0019).

    - `exam_type`: who sets it, e.g. "internal" (the campus) or "university".
    - `seats_per_student`: 2 for alternate seating; rule R3 needs cohort size x this many seats.
    - `invigilators`: staff the exam needs while it runs (rule R9).
    - `time_fixed`: the campus may change the room but not the time ("who controls it"); the
      configuration sets it for university exams by default.
    """

    exam_type: str = Field(min_length=1, max_length=40)
    seats_per_student: int = Field(default=1, ge=1, le=3)
    invigilators: int = Field(default=1, ge=0, le=50)
    time_fixed: bool = False


class ExamOptions(FrozenModel):
    """The exams of a problem and the limits rule R9 enforces. None on the problem: no exams.

    - `classes`: exam settings per activity id (resolved from the configuration's `[exams]`).
    - `max_per_cohort_day`: a cohort sits at most this many exams on one day.
    - `invigilators_available`: staff for all exams at any one time; None = no limit.
    """

    classes: dict[str, ExamInfo] = Field(min_length=1)
    max_per_cohort_day: int = Field(default=1, ge=1, le=4)
    invigilators_available: int | None = Field(default=None, ge=0)


class RecoveryProblem(FrozenModel):
    campus: Campus
    cohorts: tuple[Cohort, ...]
    faculty: tuple[Faculty, ...]
    activities: tuple[Activity, ...]
    faults: tuple[Fault, ...] = ()
    holds: tuple[SafetyHold, ...] = ()
    loans: tuple[EquipmentLoan, ...] = ()  # units still out on loan from earlier plans
    movable_activity_ids: frozenset[str]
    window: Interval
    plan_time_min: int = Field(ge=0)
    staff_available: int = Field(default=2, ge=1)
    prior_moves_this_week: dict[str, int] = Field(default_factory=dict)
    # Moves per cohort earlier this term (before this week), for the fairness term; carried from
    # week to week by the caller. Empty in v1 scenarios.
    prior_moves_this_term: dict[str, int] = Field(default_factory=dict)
    provenance: Provenance | None = None  # set by the generator; hand-made scenarios leave it out
    objective: ObjectiveOptions | None = None  # None: the v1.0 objective (no optional terms)
    fallback: FallbackOptions | None = None  # None: no make-up slots and no online (v1.0)
    calendar: Calendar | None = None  # None: Monday to Friday, 08:00 to 18:00, 30 minutes (v1.0)
    exams: ExamOptions | None = None  # None: no class is an exam (v1.0); Phase 4, ADR 0019

    @model_validator(mode="after")
    def _check_references(self) -> Self:
        activity_ids = [a.id for a in self.activities]
        cohort_ids = [c.id for c in self.cohorts]
        faculty_ids = [f.id for f in self.faculty]
        for kind, ids in (
            ("activity", activity_ids),
            ("cohort", cohort_ids),
            ("faculty", faculty_ids),
        ):
            if len(ids) != len(set(ids)):
                raise ValueError(f"duplicate {kind} ids")
        if not self.movable_activity_ids <= set(activity_ids):
            raise ValueError("movable_activity_ids must be activities of the problem")
        room_ids = {r.id for r in self.campus.rooms}
        pool_ids = {p.id for p in self.campus.pools}
        for activity in self.activities:
            if activity.cohort_id not in cohort_ids:
                raise ValueError(f"activity {activity.id} has unknown cohort {activity.cohort_id}")
            if not set(activity.faculty_ids) <= set(faculty_ids):
                raise ValueError(f"activity {activity.id} has unknown faculty")
            if activity.room_id not in room_ids:
                raise ValueError(f"activity {activity.id} is in unknown room {activity.room_id}")
            self._check_in_calendar(activity)
        if any(f.room_id not in room_ids for f in self.faults):
            raise ValueError("fault in unknown room")
        for hold in self.holds:
            known = room_ids if hold.target_kind == "room" else pool_ids
            if hold.target_id not in known:
                raise ValueError(f"hold on unknown {hold.target_kind} {hold.target_id}")
        if any(loan.pool_id not in pool_ids for loan in self.loans):
            raise ValueError("loan of an unknown equipment pool")
        if any(n < 0 for n in self.prior_moves_this_term.values()):
            raise ValueError("prior_moves_this_term must not be negative")
        if self.objective is not None and not set(self.objective.priority_tiers) <= set(
            activity_ids
        ):
            raise ValueError("priority_tiers names an unknown activity")
        if self.exams is not None and not set(self.exams.classes) <= set(activity_ids):
            raise ValueError("exams names an unknown activity")
        return self

    def _check_in_calendar(self, activity: Activity) -> None:
        cal = self.cal
        if activity.slot_length != cal.slot_minutes:
            raise ValueError(
                f"activity {activity.id} uses {activity.slot_length}-minute slots, "
                f"the calendar {cal.slot_minutes}-minute ones"
            )
        span = Interval(start=activity.start_min, end=activity.start_min + activity.duration_min)
        if not cal.is_slot_start(activity.start_min) or not cal.inside_day(span):
            raise ValueError(f"activity {activity.id} is not slot-aligned inside a teaching day")

    @property
    def cal(self) -> Calendar:
        """The campus calendar; the v1.0 one when the problem sets none."""
        return V1_CALENDAR if self.calendar is None else self.calendar

    @cached_property
    def _activities_by_id(self) -> dict[str, Activity]:
        return {a.id: a for a in self.activities}

    @cached_property
    def _cohorts_by_id(self) -> dict[str, Cohort]:
        return {c.id: c for c in self.cohorts}

    def activity(self, activity_id: str) -> Activity:
        return self._activities_by_id[activity_id]

    def cohort(self, cohort_id: str) -> Cohort:
        return self._cohorts_by_id[cohort_id]

    @cached_property
    def _course_rooms(self) -> dict[tuple[str, tuple[str, ...]], frozenset[str]]:
        rooms: dict[tuple[str, tuple[str, ...]], set[str]] = {}
        for a in self.activities:
            rooms.setdefault(course_key(a), set()).add(a.room_id)
        return {key: frozenset(found) for key, found in rooms.items()}

    def course_rooms(self, activity: Activity) -> frozenset[str]:
        """The rooms the sessions of `activity`'s course were planned in."""
        return self._course_rooms[course_key(activity)]


def course_key(activity: Activity) -> tuple[str, tuple[str, ...]]:
    """Sessions of one course: the same cohort taught by the same faculty."""
    return (activity.cohort_id, tuple(sorted(activity.faculty_ids)))
