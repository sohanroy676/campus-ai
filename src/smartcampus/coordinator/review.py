"""The officer's side of recovery: propose, approve, reject, what-if, and the notices for each.

A plan that fires no approval trigger is applied at once. A plan that fires one waits in the
inbox log as a proposal until an officer approves or rejects it; a later event makes it stale.
Every applied plan carries the hash of the configuration it was made under. Nothing here plans
on its own: plans come from `plan_with_method`, validity from the rule library (ADR 0013).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from smartcampus.config.model import (
    CampusConfig,
    NotificationPolicy,
    apply_config,
    config_hash,
)
from smartcampus.coordinator.approval import Trigger, triggers
from smartcampus.coordinator.replan import replan_problem
from smartcampus.coordinator.run import Method, Planned, plan_with_method, seed_disruptions
from smartcampus.domain.events import Approval, Event, PlanApplied
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.impact.derive import assess
from smartcampus.inbox.model import Decision, Notice, Proposal
from smartcampus.inbox.notifier import (
    due_escalations,
    for_applied,
    for_decision,
    for_event,
    for_pending,
)
from smartcampus.inbox.store import AlreadyDecidedError, InboxStore
from smartcampus.rules.validator import assert_valid
from smartcampus.sim.store import EventStore
from smartcampus.solver.objective import StageValues, evaluate
from smartcampus.solver.solve import SolverSettings

SYSTEM = "system"
OFFICER_CHOICE = "officer_choice"  # filed as one of several alternatives, though no trigger fired
MAX_ALTERNATIVES = 3


class StaleProposalError(Exception):
    """The log moved on since the proposal was made; it can no longer be applied."""


@dataclass(frozen=True)
class Outcome:
    problem: RecoveryProblem  # what the plan was made against
    planned: Planned
    triggers: tuple[Trigger, ...]
    values: StageValues
    applied: bool  # False: waiting for approval (or a what-if, which never applies)
    proposal_id: int | None
    notices: tuple[Notice, ...]  # written to the inbox, or for a what-if those it would send


def base_problem(problem: RecoveryProblem) -> RecoveryProblem:
    """The scenario without its disruptions: what every re-plan starts from."""
    return RecoveryProblem.model_validate({**dict(problem), "faults": (), "holds": ()})


def lock_classes(problem: RecoveryProblem, activity_ids: Sequence[str]) -> RecoveryProblem:
    """The problem with these classes kept at their current room and time (an officer's lock).

    Only a class the re-plan may move can be locked, and not one a disruption hits: it cannot
    keep a room that is out of use. Raises `ValueError` naming the class otherwise.
    """
    if not activity_ids:
        return problem
    known = {a.id for a in problem.activities}
    affected = assess(problem).affected
    for activity_id in activity_ids:
        if activity_id not in known:
            raise ValueError(f"cannot lock {activity_id!r}: no such class")
        if activity_id in affected:
            raise ValueError(
                f"cannot lock {activity_id!r}: a disruption hits it, so it cannot keep its room "
                "and time"
            )
        if activity_id not in problem.movable_activity_ids:
            raise ValueError(f"cannot lock {activity_id!r}: this re-plan does not move it anyway")
    movable = problem.movable_activity_ids - frozenset(activity_ids)
    return RecoveryProblem.model_validate({**dict(problem), "movable_activity_ids": movable})


def _send(inbox: InboxStore, notices: Sequence[Notice]) -> tuple[Notice, ...]:
    return tuple(inbox.add_notice(n) for n in notices)


def open_incident(
    problem: RecoveryProblem, store: EventStore, inbox: InboxStore, config: CampusConfig
) -> RecoveryProblem:
    """Log the scenario's disruptions in an empty log, announce them, and return the problem to
    plan against (the scenario's own window and movable set, with the configuration applied)."""
    seed_disruptions(store, problem)
    policy = config.notifications
    _send(inbox, [n for e in store.events() for n in for_event(e, policy)])
    return store.state.problem(apply_config(base_problem(problem), config))


def current_problem(
    problem: RecoveryProblem, store: EventStore, config: CampusConfig
) -> RecoveryProblem:
    """The problem to plan against now: the scenario's own until a plan or a later event changes
    the log, then the re-planning base (ADR 0008)."""
    base = apply_config(base_problem(problem), config)
    seeded = len(problem.faults) + len(problem.holds)
    if store.version == seeded and not store.state.applied_plans:
        return store.state.problem(base)
    return replan_problem(base, store.state)


def log_event(
    event: Event,
    problem: RecoveryProblem,
    store: EventStore,
    inbox: InboxStore,
    config: CampusConfig,
) -> RecoveryProblem:
    """Append a later disruption, mark every pending proposal stale, and return the new problem."""
    logged = event.model_copy(update={"version": store.version})
    store.append(logged)
    policy = config.notifications
    notices = for_event(logged, policy)
    _send(inbox, notices + _stale_all(inbox, logged.at_min, policy))
    return replan_problem(apply_config(base_problem(problem), config), store.state)


def propose(
    current: RecoveryProblem,
    store: EventStore,
    inbox: InboxStore,
    method: Method,
    config: CampusConfig,
    settings: SolverSettings | None = None,
    planned: Planned | None = None,
) -> Outcome:
    """Plan (unless `planned` is given); apply at once if no trigger fires, else file the plan
    as a proposal."""
    if planned is None:
        planned = plan_with_method(current, method, store.version, settings)
    fired = triggers(current, planned.plan, config.approval)
    digest = config_hash(config)
    policy = config.notifications
    values = evaluate(current, planned.plan)
    at_min = store.state.now_min
    if not fired:
        store.append(
            PlanApplied(
                version=store.version,
                at_min=at_min,
                plan=planned.plan,
                approval=Approval(approver="not_needed"),
                config_hash=digest,
            )
        )
        sent = _send(inbox, for_applied(current, planned.plan, at_min, policy))
        return Outcome(current, planned, fired, values, True, None, sent)
    proposal = inbox.add_proposal(
        Proposal(
            at_min=at_min,
            method=method.value,
            config_hash=digest,
            triggers=tuple(t.value for t in fired),
            plan=planned.plan,
            problem=current,
        )
    )
    sent = _send(inbox, for_pending(proposal, policy))
    return Outcome(current, planned, fired, values, False, proposal.id, sent)


def alternatives(
    current: RecoveryProblem,
    store: EventStore,
    inbox: InboxStore,
    methods: Sequence[Method],
    config: CampusConfig,
    settings: SolverSettings | None = None,
) -> tuple[tuple[Method, Outcome], ...]:
    """Plan with each method and file the distinct plans side by side for the officer to choose.

    Plans equal to an earlier one are dropped. With one distinct plan this is `propose`. With
    more, every plan waits as a proposal (a plan that fired no trigger carries `officer_choice`),
    and approving one makes the others stale. At most `MAX_ALTERNATIVES` methods.
    """
    if not 1 <= len(methods) <= MAX_ALTERNATIVES:
        raise ValueError(f"give 1 to {MAX_ALTERNATIVES} methods, got {len(methods)}")
    planned: list[tuple[Method, Planned]] = []
    for method in methods:
        result = plan_with_method(current, method, store.version, settings)
        if all(_decisions(result) != _decisions(p) for _, p in planned):
            planned.append((method, result))
    if len(planned) == 1:
        method, only = planned[0]
        return ((method, propose(current, store, inbox, method, config, planned=only)),)
    digest = config_hash(config)
    policy = config.notifications
    at_min = store.state.now_min
    outcomes: list[tuple[Method, Outcome]] = []
    for method, result in planned:
        fired = triggers(current, result.plan, config.approval)
        proposal = inbox.add_proposal(
            Proposal(
                at_min=at_min,
                method=method.value,
                config_hash=digest,
                triggers=tuple(t.value for t in fired) or (OFFICER_CHOICE,),
                plan=result.plan,
                problem=current,
            )
        )
        sent = _send(inbox, for_pending(proposal, policy))
        values = evaluate(current, result.plan)
        outcomes.append((method, Outcome(current, result, fired, values, False, proposal.id, sent)))
    return tuple(outcomes)


def _decisions(planned: Planned) -> tuple[object, ...]:
    plan = planned.plan
    return (frozenset(plan.assignments), plan.cancelled, plan.online, frozenset(plan.moves))


def approve(
    proposal_id: int,
    store: EventStore,
    inbox: InboxStore,
    config: CampusConfig,
    by: str,
) -> tuple[Notice, ...]:
    """Apply a pending proposal as the officer `by`. Raises `StaleProposalError` (and records the
    proposal as stale) if the log moved on, `AlreadyDecidedError` if it was decided before."""
    proposal = _undecided(inbox, proposal_id)
    at_min = store.state.now_min
    policy = config.notifications
    if proposal.plan.based_on_version != store.version:
        reason = (
            f"made on log version {proposal.plan.based_on_version}, the log is at {store.version}"
        )
        inbox.decide(
            Decision(proposal_id=proposal_id, decision="stale", by=by, reason=reason, at_min=at_min)
        )
        _send(inbox, for_decision(proposal, "plan_stale", at_min, by, reason, policy))
        raise StaleProposalError(f"proposal {proposal_id} is stale: {reason}")
    assert_valid(proposal.problem, proposal.plan)  # the stored plan is checked again
    inbox.decide(Decision(proposal_id=proposal_id, decision="approved", by=by, at_min=at_min))
    store.append(
        PlanApplied(
            version=store.version,
            at_min=at_min,
            plan=proposal.plan,
            approval=Approval(approver="officer", triggers=proposal.triggers, by=by),
            config_hash=proposal.config_hash,
        )
    )
    applied = for_applied(proposal.problem, proposal.plan, at_min, policy, proposal_id)
    return _send(inbox, applied + _stale_all(inbox, at_min, policy))


def reject(
    proposal_id: int,
    inbox: InboxStore,
    config: CampusConfig,
    by: str,
    reason: str,
    at_min: int,
) -> tuple[Notice, ...]:
    """Record the officer's rejection; the plan is never applied and the log is not touched."""
    proposal = _undecided(inbox, proposal_id)
    inbox.decide(
        Decision(proposal_id=proposal_id, decision="rejected", by=by, reason=reason, at_min=at_min)
    )
    return _send(
        inbox,
        for_decision(proposal, "plan_rejected", at_min, by, reason, config.notifications),
    )


def escalate(inbox: InboxStore, now_min: int, config: CampusConfig) -> tuple[Notice, ...]:
    """Send the escalations that are due at `now_min` (each proposal escalates once)."""
    due = due_escalations(inbox.pending(), inbox.notices(), now_min, config.notifications)
    return _send(inbox, due)


def what_if(
    problem: RecoveryProblem,
    history: Sequence[Event],
    extra: Sequence[Event],
    method: Method,
    config: CampusConfig,
    settings: SolverSettings | None = None,
    locked: Sequence[str] = (),
) -> Outcome:
    """Plan as if `extra` happened after `history`, in a throw-away log; nothing is written.

    `history` is the real log (empty: the scenario's own disruptions are used). The notices are
    the ones the plan would send.
    """
    base = apply_config(base_problem(problem), config)
    policy = config.notifications
    with EventStore() as sandbox:
        if history:
            for event in history:
                sandbox.append(event)
        else:
            seed_disruptions(sandbox, problem)
        notices: list[Notice] = []
        for event in extra:
            logged = event.model_copy(update={"version": sandbox.version})
            sandbox.append(logged)
            notices += for_event(logged, policy)
        if extra or sandbox.state.applied_plans:
            current = replan_problem(base, sandbox.state)
        else:
            current = sandbox.state.problem(apply_config(base_problem(problem), config))
        current = lock_classes(current, locked)
        planned = plan_with_method(current, method, sandbox.version, settings)
    fired = triggers(current, planned.plan, config.approval)
    at_min = current.plan_time_min
    if fired:
        draft = Proposal(
            at_min=at_min,
            method=method.value,
            config_hash=config_hash(config),
            triggers=tuple(t.value for t in fired),
            plan=planned.plan,
            problem=current,
        )
        notices += for_pending(draft, policy)
    notices += for_applied(current, planned.plan, at_min, policy)
    values = evaluate(current, planned.plan)
    return Outcome(current, planned, fired, values, False, None, tuple(notices))


def _stale_all(inbox: InboxStore, at_min: int, policy: NotificationPolicy) -> list[Notice]:
    """Mark every pending proposal stale: the log has moved on."""
    notices: list[Notice] = []
    for proposal in inbox.pending():
        assert proposal.id is not None
        reason = "the event log changed before it was decided"
        inbox.decide(
            Decision(
                proposal_id=proposal.id, decision="stale", by=SYSTEM, reason=reason, at_min=at_min
            )
        )
        notices += for_decision(proposal, "plan_stale", at_min, SYSTEM, reason, policy)
    return notices


def _undecided(inbox: InboxStore, proposal_id: int) -> Proposal:
    proposal = inbox.proposal(proposal_id)
    decided = inbox.decision(proposal_id)
    if decided is not None:
        raise AlreadyDecidedError(f"proposal {proposal_id} is already {decided}")
    return proposal
