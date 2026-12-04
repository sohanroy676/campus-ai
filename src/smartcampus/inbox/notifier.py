"""Turn what happened into notices, routed by the campus configuration (ADR 0013).

Pure functions: they read events, plans and proposals and return `Notice`s; the caller writes them
to the inbox log. Nothing here changes simulation state or decides anything.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from smartcampus.config.model import NoticeKind, NotificationPolicy
from smartcampus.domain.events import (
    Event,
    FaultOccurred,
    PlanApplied,
    RepairOverrun,
    SafetyHoldPlaced,
)
from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import format_minute
from smartcampus.inbox.model import Notice, Proposal

PEOPLE_ROLE = "people"


def _notice(
    policy: NotificationPolicy,
    kind: NoticeKind,
    at_min: int,
    subject: str,
    body: str = "",
    refs: dict[str, str] | None = None,
    people: tuple[str, ...] = (),
) -> Notice | None:
    """A notice to the kind's roles; "people" becomes `people`. None if nobody is routed."""
    route = policy.routes[kind]
    recipients: list[str] = []
    for role in route.roles:
        for r in people if role == PEOPLE_ROLE else (role,):
            if r not in recipients:
                recipients.append(r)
    if not recipients:
        return None
    return Notice(
        at_min=at_min,
        kind=kind,
        severity=route.severity,
        recipients=tuple(recipients),
        subject=subject,
        body=body,
        refs=refs or {},
    )


def _kept(notices: Iterable[Notice | None]) -> list[Notice]:
    return [n for n in notices if n is not None]


def for_event(event: Event, policy: NotificationPolicy) -> list[Notice]:
    """A disruption notice for a fault, hold or overrun; plans are announced by `for_applied`."""
    refs = {"log_version": str(event.version)}
    match event:
        case FaultOccurred(fault=f):
            subject = f"{f.kind} fault closes {f.room_id}"
            body = f"{f.room_id} closed {_span(f.interval.start, f.interval.end)}."
        case SafetyHoldPlaced(hold=h):
            subject = f"Safety hold on {h.target_kind} {h.target_id}"
            body = f"{h.target_id} unusable {_span(h.interval.start, h.interval.end)}."
        case RepairOverrun(fault_id=fault_id, new_end_min=end):
            subject = f"Repair overrun: fault {fault_id} now lasts until {format_minute(end)}"
            body = "Plans not yet applied are stale; a new plan follows."
        case PlanApplied():
            return []
    return _kept([_notice(policy, "disruption", event.at_min, subject, body, refs)])


def for_pending(proposal: Proposal, policy: NotificationPolicy) -> list[Notice]:
    plan, problem = proposal.plan, proposal.problem
    changed, cancelled = _changes(problem, plan)
    name = "This plan" if proposal.id is None else f"Plan {proposal.id}"
    subject = f"{name} needs approval ({', '.join(proposal.triggers)})"
    body = f"{len(changed)} class(es) changed, {len(cancelled)} cancelled."
    if proposal.id is not None:
        body += (
            f" Approve: smartcampus approve {proposal.id} --by <name>; "
            f"reject: smartcampus reject {proposal.id} --by <name> --reason <text>."
        )
    refs = {"config_hash": proposal.config_hash}
    if proposal.id is not None:
        refs["proposal"] = str(proposal.id)
    return _kept([_notice(policy, "plan_pending", proposal.at_min, subject, body, refs)])


def for_applied(
    problem: RecoveryProblem,
    plan: Plan,
    at_min: int,
    policy: NotificationPolicy,
    proposal_id: int | None = None,
) -> list[Notice]:
    """An officer notice for the plan, then one notice per changed or cancelled class."""
    changed, cancelled = _changes(problem, plan)
    refs = {"based_on_version": str(plan.based_on_version)}
    if proposal_id is not None:
        refs["proposal"] = str(proposal_id)
    out = [
        _notice(
            policy,
            "plan_applied",
            at_min,
            f"Plan applied: {len(changed)} class(es) changed, {len(cancelled)} cancelled",
            f"{len(plan.moves)} equipment move(s).",
            refs,
        )
    ]
    for activity_id, room_id, start in changed:
        activity = problem.activity(activity_id)
        out.append(
            _notice(
                policy,
                "class_changed",
                at_min,
                f"{activity_id} moves to {room_id} at {format_minute(start)}",
                f"Was {activity.room_id} at {format_minute(activity.start_min)}.",
                {**refs, "activity": activity_id},
                _people(problem, activity_id),
            )
        )
    for activity_id in cancelled:
        activity = problem.activity(activity_id)
        out.append(
            _notice(
                policy,
                "class_changed",
                at_min,
                f"{activity_id} at {format_minute(activity.start_min)} is cancelled",
                "No valid room or time was found for it.",
                {**refs, "activity": activity_id},
                _people(problem, activity_id),
            )
        )
    for activity_id in sorted(plan.online & problem.movable_activity_ids):
        activity = problem.activity(activity_id)
        out.append(
            _notice(
                policy,
                "class_changed",
                at_min,
                f"{activity_id} at {format_minute(activity.start_min)} is held online",
                "No room was free for it; the time is unchanged.",
                {**refs, "activity": activity_id},
                _people(problem, activity_id),
            )
        )
    return _kept(out)


def for_decision(
    proposal: Proposal,
    kind: NoticeKind,
    at_min: int,
    by: str,
    reason: str,
    policy: NotificationPolicy,
) -> list[Notice]:
    """`plan_rejected` or `plan_stale` for a proposal that will not be applied."""
    word = "rejected" if kind == "plan_rejected" else "stale"
    subject = f"Plan {proposal.id} {word} by {by}"
    refs = {"proposal": str(proposal.id)}
    return _kept([_notice(policy, kind, at_min, subject, reason, refs)])


def due_escalations(
    pending: Iterable[Proposal], sent: Iterable[Notice], now_min: int, policy: NotificationPolicy
) -> list[Notice]:
    """One escalation per pending proposal left undecided for `escalate_after_min` or longer."""
    escalated = {n.refs.get("proposal") for n in sent if n.kind == "escalation"}
    out = []
    for proposal in pending:
        waited = now_min - proposal.at_min
        if waited < policy.escalate_after_min or str(proposal.id) in escalated:
            continue
        out.append(
            _notice(
                policy,
                "escalation",
                now_min,
                f"Plan {proposal.id} undecided for {waited} min",
                f"Needs approval ({', '.join(proposal.triggers)}) before its classes start.",
                {"proposal": str(proposal.id)},
            )
        )
    return _kept(out)


@dataclass(frozen=True)
class Delivery:
    """What one recipient sees: one urgent notice, or a digest of info notices in one window."""

    recipient: str
    at_min: int
    notices: tuple[Notice, ...]

    @property
    def is_digest(self) -> bool:
        return len(self.notices) > 1


def deliveries(notices: Iterable[Notice], policy: NotificationPolicy) -> list[Delivery]:
    """Warning and critical notices go out one by one; info notices to the same recipient are
    grouped per `digest_min` window (0 = no digest), delivered at the window's end."""
    out: list[Delivery] = []
    grouped: dict[tuple[str, int], list[Notice]] = defaultdict(list)
    for notice in notices:
        for recipient in notice.recipients:
            if notice.severity != "info" or policy.digest_min == 0:
                out.append(Delivery(recipient, notice.at_min, (notice,)))
            else:
                grouped[(recipient, notice.at_min // policy.digest_min)].append(notice)
    for (recipient, window), group in grouped.items():
        at_min = (window + 1) * policy.digest_min if len(group) > 1 else group[0].at_min
        out.append(Delivery(recipient, at_min, tuple(group)))
    return sorted(out, key=lambda d: (d.at_min, d.recipient, d.notices[0].id or 0))


def _span(start: int, end: int) -> str:
    return f"from {format_minute(start)} to {format_minute(end)}"


def _changes(problem: RecoveryProblem, plan: Plan) -> tuple[list[tuple[str, str, int]], list[str]]:
    """(class, new room, new start) for each changed affected class, and the cancelled ones."""
    changed = []
    for asg in plan.assignments:
        if asg.activity_id not in problem.movable_activity_ids:
            continue
        activity = problem.activity(asg.activity_id)
        if (asg.room_id, asg.start_min) != (activity.room_id, activity.start_min):
            changed.append((asg.activity_id, asg.room_id, asg.start_min))
    return sorted(changed), sorted(a for a in plan.cancelled if a in problem.movable_activity_ids)


def _people(problem: RecoveryProblem, activity_id: str) -> tuple[str, ...]:
    activity = problem.activity(activity_id)
    return (f"cohort:{activity.cohort_id}", *(f"faculty:{f}" for f in activity.faculty_ids))
