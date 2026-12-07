"""Campus configuration: one validated, versioned file per campus (ADR 0013).

The configuration sets weights, thresholds and routing only. It never adds or removes a hard rule
(those live in `rules/`), so a configuration cannot make the planner accept an invalid plan.
The `v1.0` preset turns every Phase 1 option off and reproduces the v1.0 plans exactly.
"""

import hashlib
import json
import tomllib
from importlib import resources
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, ValidationError, field_validator

from smartcampus.domain.base import FrozenModel
from smartcampus.domain.problem import (
    MAX_CANCEL_WEIGHT,
    MAX_PEOPLE_MULTIPLIER,
    PRIORITY_TIERS,
    ExamInfo,
    ExamOptions,
    FallbackOptions,
    ObjectiveOptions,
    RecoveryProblem,
    check_tier_weights,
)
from smartcampus.domain.time import Calendar
from smartcampus.energy.model import EnergyPolicy

MAX_CONFIG_BYTES = 200_000
PRESETS = ("v1.0", "standard", "india")

type TriggerName = Literal[
    "cancellation", "people_moved", "cross_building", "late_change", "safety_hold"
]
TRIGGER_NAMES: tuple[TriggerName, ...] = (
    "cancellation",
    "people_moved",
    "cross_building",
    "late_change",
    "safety_hold",
)

type Severity = Literal["info", "warning", "critical"]
type NoticeKind = Literal[
    "disruption",  # a fault, a hold or a repair overrun was logged
    "plan_pending",  # a plan waits for an officer's approval
    "plan_applied",  # a plan was applied (directly or after approval)
    "plan_rejected",
    "plan_stale",  # a pending plan was overtaken by a later event
    "class_changed",  # to the cohort and faculty of one changed or cancelled class
    "escalation",  # a pending plan was not decided in time
]
NOTICE_KINDS: tuple[NoticeKind, ...] = (
    "disruption",
    "plan_pending",
    "plan_applied",
    "plan_rejected",
    "plan_stale",
    "class_changed",
    "escalation",
)


class ApprovalPolicy(FrozenModel):
    """Which approval triggers apply (spec section 6) and their thresholds."""

    enabled: frozenset[TriggerName] = frozenset(TRIGGER_NAMES)
    max_people_moved: int = Field(default=100, ge=0)
    late_change_min: int = Field(default=30, ge=0)
    # Strict approval for exams (ADR 0019): any moved, cancelled or online exam needs sign-off.
    exam_changes: bool = True


class Route(FrozenModel):
    """Who hears about one kind of notice, and how urgently.

    Roles are plain names ("officer", "facilities", ...). The special role "people" stands for the
    cohort and faculty of the class a `class_changed` notice is about.
    """

    roles: tuple[str, ...]
    severity: Severity

    @field_validator("roles")
    @classmethod
    def _roles_are_names(cls, roles: tuple[str, ...]) -> tuple[str, ...]:
        if any(not r or not r.replace("_", "").replace("-", "").isalnum() for r in roles):
            raise ValueError("roles are short names of letters, digits, '-' and '_'")
        return roles


def _default_routes() -> dict[NoticeKind, Route]:
    return {
        "disruption": Route(roles=("officer", "facilities"), severity="warning"),
        "plan_pending": Route(roles=("officer",), severity="warning"),
        "plan_applied": Route(roles=("officer",), severity="info"),
        "plan_rejected": Route(roles=("officer",), severity="info"),
        "plan_stale": Route(roles=("officer",), severity="info"),
        "class_changed": Route(roles=("people",), severity="info"),
        "escalation": Route(roles=("department_head", "officer"), severity="critical"),
    }


class NotificationPolicy(FrozenModel):
    routes: dict[NoticeKind, Route] = Field(default_factory=_default_routes)
    digest_min: int = Field(default=60, ge=0)  # info notices to one role are grouped per window
    escalate_after_min: int = Field(default=30, gt=0)  # a pending plan undecided this long

    @field_validator("routes")
    @classmethod
    def _every_kind_routed(cls, routes: dict[NoticeKind, Route]) -> dict[NoticeKind, Route]:
        missing = [k for k in NOTICE_KINDS if k not in routes]
        if missing:
            raise ValueError(f"no route for: {', '.join(missing)}")
        return routes


def _check_tier(tier: int) -> int:
    if not 0 <= tier < PRIORITY_TIERS:
        raise ValueError(f"a priority tier is 0 to {PRIORITY_TIERS - 1}")
    return tier


class PriorityOverride(FrozenModel):
    """An officer's decision to give one class another tier; who and why are kept with it, and
    the configuration hash stored with each plan ties the plan to it."""

    activity_id: str = Field(min_length=1)
    tier: int
    by: str = Field(min_length=1, max_length=80)
    reason: str = Field(min_length=1, max_length=400)

    @field_validator("tier")
    @classmethod
    def _tier(cls, tier: int) -> int:
        return _check_tier(tier)


class PriorityPolicy(FrozenModel):
    """Priority presets (ADR 0015): a class's tier is the higher of its kind's and its cohort's
    year's tier, unless an officer override names it. Tiers weigh cancellations (stage C) and
    scale the people-moved cost (stage P); with the default flat weights priority is off."""

    by_kind: dict[str, int] = Field(default_factory=dict)
    by_year: dict[int, int] = Field(default_factory=dict)
    overrides: tuple[PriorityOverride, ...] = ()
    cancel_weights: tuple[int, ...] = (1, 1, 1)
    people_multipliers: tuple[int, ...] = (1, 1, 1)

    @field_validator("by_kind", "by_year")
    @classmethod
    def _tiers(cls, tiers: dict[Any, int]) -> dict[Any, int]:
        for tier in tiers.values():
            _check_tier(tier)
        return tiers

    @field_validator("overrides")
    @classmethod
    def _one_override_per_class(
        cls, overrides: tuple[PriorityOverride, ...]
    ) -> tuple[PriorityOverride, ...]:
        ids = [o.activity_id for o in overrides]
        if len(ids) != len(set(ids)):
            raise ValueError("more than one override for the same class")
        return overrides

    @field_validator("cancel_weights")
    @classmethod
    def _cancel_weights(cls, weights: tuple[int, ...]) -> tuple[int, ...]:
        return check_tier_weights(weights, MAX_CANCEL_WEIGHT, "cancel_weights")

    @field_validator("people_multipliers")
    @classmethod
    def _people_multipliers(cls, weights: tuple[int, ...]) -> tuple[int, ...]:
        return check_tier_weights(weights, MAX_PEOPLE_MULTIPLIER, "people_multipliers")

    def tiers_for(self, problem: RecoveryProblem) -> dict[str, int]:
        """Tier per class of `problem`, tier 0 left out."""
        overrides = {o.activity_id: o.tier for o in self.overrides}
        out = {}
        for activity in problem.activities:
            if activity.id in overrides:
                tier = overrides[activity.id]
            else:
                year = problem.cohort(activity.cohort_id).year
                tier = max(
                    self.by_kind.get(activity.kind, 0) if activity.kind is not None else 0,
                    self.by_year.get(year, 0) if year is not None else 0,
                )
            if tier:
                out[activity.id] = tier
        return out


class ExamKind(FrozenModel):
    """Exam settings for one kind of class (`Activity.kind`), e.g. `internal_test`."""

    exam_type: str = Field(default="internal", min_length=1, max_length=40)
    seats_per_student: int = Field(default=1, ge=1, le=3)  # 2 = alternate seating
    students_per_invigilator: int = Field(default=30, ge=1)


class ExamPolicy(FrozenModel):
    """Exams as movable classes (Phase 4, ADR 0019). Empty `kinds`: no class is an exam.

    "Who controls it": exams of a type in `time_fixed_types` keep their time (the campus may change
    only the room); by default university exams.
    """

    kinds: dict[str, ExamKind] = Field(default_factory=dict)
    time_fixed_types: frozenset[str] = frozenset({"university"})
    max_per_cohort_day: int = Field(default=1, ge=1, le=4)
    invigilators_available: int | None = Field(default=None, ge=0)

    def options_for(self, problem: RecoveryProblem) -> ExamOptions | None:
        classes = {}
        for activity in problem.activities:
            kind = self.kinds.get(activity.kind) if activity.kind is not None else None
            if kind is None:
                continue
            size = problem.cohort(activity.cohort_id).size
            classes[activity.id] = ExamInfo(
                exam_type=kind.exam_type,
                seats_per_student=kind.seats_per_student,
                invigilators=-(-size // kind.students_per_invigilator),
                time_fixed=kind.exam_type in self.time_fixed_types,
            )
        if not classes:
            return None
        return ExamOptions(
            classes=classes,
            max_per_cohort_day=self.max_per_cohort_day,
            invigilators_available=self.invigilators_available,
        )


class CampusConfig(FrozenModel):
    schema_version: Literal[1] = 1
    name: str = Field(min_length=1, max_length=80)
    objective: ObjectiveOptions = ObjectiveOptions()
    priority: PriorityPolicy = PriorityPolicy()
    fallback: FallbackOptions = FallbackOptions()  # ladder steps 2 and 3, off by default
    calendar: Calendar = Calendar()  # teaching days, hours, slots (ADR 0018); default = v1.0
    exams: ExamPolicy = ExamPolicy()  # exams as movable classes (ADR 0019); none by default
    energy: EnergyPolicy = EnergyPolicy()  # HVAC zones, tariff, target (ADR 0021); off by default
    approval: ApprovalPolicy = ApprovalPolicy()
    notifications: NotificationPolicy = NotificationPolicy()

    @field_validator("objective")
    @classmethod
    def _priority_comes_from_its_own_section(cls, objective: ObjectiveOptions) -> ObjectiveOptions:
        default = ObjectiveOptions()
        if (
            objective.priority_tiers
            or objective.cancel_weights != default.cancel_weights
            or objective.people_multipliers != default.people_multipliers
        ):
            raise ValueError("set priority tiers and weights in [priority], not in [objective]")
        return objective


# Settings added after the v1.0 preset's hash was pinned: left out of the hash while they hold
# their defaults, so the v1.0 preset (and any Phase 1 configuration) keeps its hash.
_ADDED_LATER: dict[tuple[str, ...], Any] = {
    ("objective", "fairness_per_person"): 0,
    ("objective", "fairness_cap"): 3,
    ("objective", "priority_tiers"): {},
    ("objective", "cancel_weights"): [1, 1, 1],
    ("objective", "people_multipliers"): [1, 1, 1],
    ("objective", "risk_per_person"): 0,
    ("priority",): PriorityPolicy().model_dump(mode="json"),
    ("fallback",): FallbackOptions().model_dump(mode="json"),
    ("calendar",): Calendar().model_dump(mode="json"),
    ("exams",): ExamPolicy().model_dump(mode="json"),
    ("energy",): EnergyPolicy().model_dump(mode="json"),
    ("approval", "exam_changes"): True,
}


class ConfigError(Exception):
    """The configuration file cannot be read or is not a valid configuration."""


def config_hash(config: CampusConfig) -> str:
    """SHA-256 of the configuration's canonical JSON: same settings, same hash, any file format."""
    data = config.model_dump(mode="json")
    for path, default in _ADDED_LATER.items():
        *parents, key = path
        holder = data
        for part in parents:
            holder = holder[part]
        if holder.get(key) == default:
            del holder[key]
    text = json.dumps(_canonical(data), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canonical(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _canonical(v) for k, v in value.items()}
    if isinstance(value, list):
        items = [_canonical(v) for v in value]
        # sets dump as lists in arbitrary order; plain strings sort, other lists keep their order
        return sorted(items) if all(isinstance(i, str) for i in items) else items
    return value


def preset(name: str) -> CampusConfig:
    """A configuration shipped with the package (`config/presets/<name>.toml`)."""
    if name not in PRESETS:
        raise ConfigError(f"unknown preset {name!r}; known: {', '.join(PRESETS)}")
    text = resources.files("smartcampus.config").joinpath("presets", f"{name}.toml").read_text()
    return _parse(tomllib.loads(text), f"preset {name}")


def load_config(source: Path | str | None) -> CampusConfig:
    """A configuration from a `.toml` or `.json` file, a preset name, or the v1.0 preset (None)."""
    if source is None:
        return preset("v1.0")
    if isinstance(source, str) and source in PRESETS:
        return preset(source)
    path = Path(source)
    try:
        size = path.stat().st_size
        if size > MAX_CONFIG_BYTES:
            raise ConfigError(f"{path}: file is {size} bytes, over the {MAX_CONFIG_BYTES} limit")
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise ConfigError(f"{path}: cannot read file ({error.strerror or error})") from error
    except UnicodeDecodeError as error:
        raise ConfigError(f"{path}: not UTF-8 text") from error
    try:
        if path.suffix == ".toml":
            raw = tomllib.loads(text)
        elif path.suffix == ".json":
            raw = json.loads(text)
        else:
            raise ConfigError(f"{path}: use a .toml or .json file")
    except (tomllib.TOMLDecodeError, json.JSONDecodeError) as error:
        raise ConfigError(f"{path}: cannot parse ({error})") from error
    return _parse(raw, str(path))


def _parse(raw: Any, where: str) -> CampusConfig:
    try:
        return CampusConfig.model_validate(raw)
    except ValidationError as error:
        lines = [
            f"  {'.'.join(str(p) for p in e['loc']) or '<file>'}: {e['msg']}"
            for e in error.errors()[:5]
        ]
        raise ConfigError(f"{where}: not a valid configuration\n" + "\n".join(lines)) from error


def apply_config(problem: RecoveryProblem, config: CampusConfig) -> RecoveryProblem:
    """`problem` with the configuration's objective options and the priority tiers resolved for
    its classes; all off leaves it exactly v1.0."""
    policy = config.priority
    resolved = config.objective.model_copy(
        update={
            "priority_tiers": policy.tiers_for(problem),
            "cancel_weights": policy.cancel_weights,
            "people_multipliers": policy.people_multipliers,
        }
    )
    options = resolved if resolved.active else None
    fallback = config.fallback if config.fallback.active else None
    calendar = None if config.calendar.is_v1 else config.calendar
    exams = config.exams.options_for(problem)
    if (
        options == problem.objective
        and fallback == problem.fallback
        and calendar == problem.calendar
        and exams == problem.exams
    ):
        return problem
    try:
        return RecoveryProblem.model_validate(
            {
                **dict(problem),
                "objective": options,
                "fallback": fallback,
                "calendar": calendar,
                "exams": exams,
            }
        )
    except ValidationError as error:
        first = error.errors()[0]["msg"]
        raise ConfigError(f"the configuration does not fit this scenario: {first}") from error
