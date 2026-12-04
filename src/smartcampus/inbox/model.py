"""Records of the inbox log: notices, plans waiting for a decision, and decisions (ADR 0013).

They live in their own log, never in the simulation's event log: a sim event raises the state
version (ADR 0003), so writing a notice there would make every pending plan stale.
"""

from typing import Literal

from pydantic import Field

from smartcampus.config.model import NoticeKind, Severity
from smartcampus.domain.base import FrozenModel
from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import RecoveryProblem


class Notice(FrozenModel):
    """One message to one or more recipients ("officer", "cohort:c1", "faculty:f2", ...)."""

    id: int | None = None  # set by the inbox when it is written
    at_min: int = Field(ge=0)
    kind: NoticeKind
    severity: Severity
    recipients: tuple[str, ...] = Field(min_length=1)
    subject: str
    body: str = ""
    refs: dict[str, str] = Field(default_factory=dict)  # e.g. proposal id, log version, class id


class Proposal(FrozenModel):
    """A valid plan that fired approval triggers and waits for an officer."""

    id: int | None = None  # set by the inbox when it is written
    at_min: int = Field(ge=0)
    method: str
    config_hash: str
    triggers: tuple[str, ...] = Field(min_length=1)
    plan: Plan
    problem: RecoveryProblem  # what the plan was made and checked against


type DecisionKind = Literal["approved", "rejected", "stale"]


class Decision(FrozenModel):
    proposal_id: int
    decision: DecisionKind
    by: str = Field(min_length=1, max_length=80)
    reason: str = Field(default="", max_length=500)
    at_min: int = Field(ge=0)
