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
from smartcampus.domain.problem import ObjectiveOptions, RecoveryProblem

MAX_CONFIG_BYTES = 200_000
PRESETS = ("v1.0",)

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


class CampusConfig(FrozenModel):
    schema_version: Literal[1] = 1
    name: str = Field(min_length=1, max_length=80)
    objective: ObjectiveOptions = ObjectiveOptions()
    approval: ApprovalPolicy = ApprovalPolicy()
    notifications: NotificationPolicy = NotificationPolicy()


class ConfigError(Exception):
    """The configuration file cannot be read or is not a valid configuration."""


def config_hash(config: CampusConfig) -> str:
    """SHA-256 of the configuration's canonical JSON: same settings, same hash, any file format."""
    data = config.model_dump(mode="json")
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
    """`problem` with the configuration's objective options; all off leaves it exactly v1.0."""
    options = config.objective if config.objective.active else None
    if options == problem.objective:
        return problem
    return RecoveryProblem.model_validate({**dict(problem), "objective": options})
