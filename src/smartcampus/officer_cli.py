"""Officer commands: incident, event, replan, approve, reject, whatif, inbox, fairness, config
(ADR 0013, 0015).

The event log (`--db`) and the inbox log (`--inbox`) live side by side; `incident` starts both
afresh, the other commands continue them. Every command takes `--config` (a .toml or .json file,
or a preset name; default the v1.0 preset).
"""

from pathlib import Path
from typing import Annotated

import typer

from smartcampus.config.model import (
    CampusConfig,
    ConfigError,
    config_hash,
    load_config,
)
from smartcampus.coordinator.followups import FollowupError, load_followups
from smartcampus.coordinator.review import (
    Outcome,
    StaleProposalError,
    alternatives,
    approve,
    current_problem,
    escalate,
    lock_classes,
    log_event,
    open_incident,
    propose,
    reject,
    what_if,
)
from smartcampus.coordinator.run import Method
from smartcampus.domain.events import Event
from smartcampus.domain.time import format_minute
from smartcampus.generator.scenario import ScenarioError, load_scenario
from smartcampus.inbox.model import Notice
from smartcampus.inbox.notifier import deliveries
from smartcampus.inbox.store import AlreadyDecidedError, InboxStore, UnknownProposalError
from smartcampus.reporting.cost_card import cost_card, format_cost_card
from smartcampus.reporting.fairness import fairness_report, format_fairness
from smartcampus.rules.validator import PlanInvalidError
from smartcampus.sim.state import InvalidEventError
from smartcampus.sim.store import EventStore
from smartcampus.solver.solve import InfeasibleInputError, NoSolutionError

officer = typer.Typer()

DbOption = Annotated[Path, typer.Option(help="Event log (SQLite).")]
InboxOption = Annotated[Path, typer.Option(help="Inbox log (SQLite): notices and proposals.")]
LockOption = Annotated[
    list[str] | None,
    typer.Option(help="Keep this class at its current room and time (repeat for more)."),
]
ConfigOption = Annotated[
    str | None,
    typer.Option(help="Campus configuration: a .toml/.json file or a preset name (v1.0)."),
]
DEFAULT_DB = Path("var/campus.db")
DEFAULT_INBOX = Path("var/inbox.db")


def _fail(command: str, code: int, error: Exception | str) -> typer.Exit:
    typer.echo(f"smartcampus {command}: {error}", err=True)
    return typer.Exit(code=code)


def _config(command: str, source: str | None) -> CampusConfig:
    try:
        return load_config(source)
    except ConfigError as error:
        raise _fail(command, 2, error) from error


def _show_outcome(outcome: Outcome) -> None:
    v = outcome.values
    typer.echo(
        f"Plan: C {v.cancellations}  P {v.people_moved}  D {v.delay}  K {v.cost}  "
        f"S {v.start_shift}  T {v.tie_break}"
    )
    for line in format_cost_card(cost_card(outcome.problem, outcome.planned.plan)):
        typer.echo(line)
    if outcome.applied:
        typer.echo("Applied (no approval trigger fired).")
    elif outcome.proposal_id is not None:
        fired = ", ".join(t.value for t in outcome.triggers)
        typer.echo(f"Waiting for approval as proposal {outcome.proposal_id} ({fired}).")
    _show_notices(outcome.notices)


def _show_notices(notices: tuple[Notice, ...] | list[Notice]) -> None:
    if not notices:
        return
    typer.echo(f"Notices ({len(notices)}):")
    for n in notices:
        to = ", ".join(n.recipients)
        typer.echo(f"  [{n.severity}] {format_minute(n.at_min)} to {to}: {n.subject}")


@officer.command()
def incident(
    scenario: Annotated[Path, typer.Argument(help="Scenario JSON file.")],
    method: Annotated[Method, typer.Option(help="Recovery method.")] = Method.JOINT,
    config: ConfigOption = None,
    db: DbOption = DEFAULT_DB,
    inbox: InboxOption = DEFAULT_INBOX,
    lock: LockOption = None,
) -> None:
    """Start an incident: log the scenario's disruptions, notify, and propose a plan.

    The plan is applied at once if it fires no approval trigger; otherwise it waits for
    `approve` or `reject`. Earlier logs at --db and --inbox are replaced.

    Exit codes: 0 done; 1 no plan exists; 2 bad scenario, config or options; 3 internal error.
    """
    cfg = _config("incident", config)
    try:
        problem = load_scenario(scenario)
        with EventStore.create_fresh(db) as store, InboxStore.create_fresh(inbox) as box:
            current = lock_classes(open_incident(problem, store, box, cfg), lock or [])
            outcome = propose(current, store, box, method, cfg)
    except (ScenarioError, InvalidEventError, ValueError) as error:
        raise _fail("incident", 2, error) from error
    except (InfeasibleInputError, NoSolutionError) as error:
        raise _fail("incident", 1, f"no plan: {error}") from error
    except PlanInvalidError as error:
        raise _fail("incident", 3, f"internal error: {error}") from error
    typer.echo(f"Config: {cfg.name} ({config_hash(cfg)[:12]})")
    _show_outcome(outcome)


@officer.command()
def event(
    scenario: Annotated[Path, typer.Argument(help="The incident's scenario JSON file.")],
    events: Annotated[Path, typer.Argument(help="JSON list of later disruption events.")],
    method: Annotated[Method, typer.Option(help="Recovery method.")] = Method.JOINT,
    config: ConfigOption = None,
    db: DbOption = DEFAULT_DB,
    inbox: InboxOption = DEFAULT_INBOX,
) -> None:
    """Log later events (e.g. a repair overrun) and propose a new plan.

    Pending proposals become stale. Exit codes as for `incident`.
    """
    cfg = _config("event", config)
    try:
        problem = load_scenario(scenario)
        later = load_followups(events)
        if not later:
            raise ValueError(f"{events}: no events")
        with EventStore(db) as store, InboxStore(inbox) as box:
            if store.version == 0:
                raise ValueError(f"{db}: no incident logged; run `smartcampus incident` first")
            for e in later:
                current = log_event(e, problem, store, box, cfg)
            outcome = propose(current, store, box, method, cfg)
    except (ScenarioError, FollowupError, InvalidEventError, ValueError) as error:
        raise _fail("event", 2, error) from error
    except (InfeasibleInputError, NoSolutionError) as error:
        raise _fail("event", 1, f"no plan: {error}") from error
    except PlanInvalidError as error:
        raise _fail("event", 3, f"internal error: {error}") from error
    _show_outcome(outcome)


@officer.command()
def replan(
    scenario: Annotated[Path, typer.Argument(help="The incident's scenario JSON file.")],
    method: Annotated[
        list[Method] | None,
        typer.Option(help="Recovery method; repeat (up to 3) to get alternatives side by side."),
    ] = None,
    config: ConfigOption = None,
    db: DbOption = DEFAULT_DB,
    inbox: InboxOption = DEFAULT_INBOX,
    lock: LockOption = None,
) -> None:
    """Propose another plan for the log as it stands (e.g. after a rejection, with another
    method or configuration). Approving one proposal makes the others stale.

    Exit codes as for `incident`.
    """
    cfg = _config("replan", config)
    try:
        problem = load_scenario(scenario)
        with EventStore(db) as store, InboxStore(inbox) as box:
            if store.version == 0:
                raise ValueError(f"{db}: no incident logged; run `smartcampus incident` first")
            current = lock_classes(current_problem(problem, store, cfg), lock or [])
            outcomes = alternatives(current, store, box, method or [Method.JOINT], cfg)
    except (ScenarioError, InvalidEventError, ValueError) as error:
        raise _fail("replan", 2, error) from error
    except (InfeasibleInputError, NoSolutionError) as error:
        raise _fail("replan", 1, f"no plan: {error}") from error
    except PlanInvalidError as error:
        raise _fail("replan", 3, f"internal error: {error}") from error
    if len(outcomes) > 1:
        typer.echo(f"{len(outcomes)} alternatives; approving one makes the others stale.")
    for chosen, outcome in outcomes:
        typer.echo(f"[{chosen.value}]")
        _show_outcome(outcome)


@officer.command(name="approve")
def approve_(
    proposal: Annotated[int, typer.Argument(help="Proposal number.")],
    by: Annotated[str, typer.Option(help="Name of the approving officer.")],
    config: ConfigOption = None,
    db: DbOption = DEFAULT_DB,
    inbox: InboxOption = DEFAULT_INBOX,
) -> None:
    """Approve a pending plan and apply it to the event log.

    Exit codes: 0 applied; 1 stale or already decided; 2 unknown proposal or bad options;
    3 internal error (the stored plan broke a hard rule).
    """
    cfg = _config("approve", config)
    try:
        with EventStore(db) as store, InboxStore(inbox) as box:
            sent = approve(proposal, store, box, cfg, by)
    except (StaleProposalError, AlreadyDecidedError) as error:
        raise _fail("approve", 1, error) from error
    except (UnknownProposalError, InvalidEventError, ValueError) as error:
        raise _fail("approve", 2, error) from error
    except PlanInvalidError as error:
        raise _fail("approve", 3, f"internal error: {error}") from error
    typer.echo(f"Proposal {proposal} approved by {by} and applied.")
    _show_notices(sent)


@officer.command(name="reject")
def reject_(
    proposal: Annotated[int, typer.Argument(help="Proposal number.")],
    by: Annotated[str, typer.Option(help="Name of the rejecting officer.")],
    reason: Annotated[str, typer.Option(help="Why the plan is rejected.")],
    config: ConfigOption = None,
    db: DbOption = DEFAULT_DB,
    inbox: InboxOption = DEFAULT_INBOX,
) -> None:
    """Reject a pending plan. The event log is not changed.

    Exit codes: 0 rejected; 1 already decided; 2 unknown proposal or bad options.
    """
    cfg = _config("reject", config)
    try:
        with EventStore(db) as store, InboxStore(inbox) as box:
            sent = reject(proposal, box, cfg, by, reason, store.state.now_min)
    except AlreadyDecidedError as error:
        raise _fail("reject", 1, error) from error
    except (UnknownProposalError, InvalidEventError, ValueError) as error:
        raise _fail("reject", 2, error) from error
    typer.echo(f"Proposal {proposal} rejected by {by}.")
    _show_notices(sent)


@officer.command()
def whatif(
    scenario: Annotated[Path, typer.Argument(help="Scenario JSON file.")],
    events: Annotated[Path, typer.Argument(help="JSON list of hypothetical events.")],
    method: Annotated[Method, typer.Option(help="Recovery method.")] = Method.JOINT,
    config: ConfigOption = None,
    db: Annotated[
        Path | None,
        typer.Option(help="Start from this event log (default: the scenario's own disruptions)."),
    ] = None,
    lock: LockOption = None,
) -> None:
    """Plan as if the events happened, in a sandbox. Nothing is written to any log.

    Exit codes: 0 done; 1 no plan exists; 2 bad files or options; 3 internal error.
    """
    cfg = _config("whatif", config)
    try:
        problem = load_scenario(scenario)
        extra = load_followups(events)
        history: list[Event] = []
        if db is not None:
            if not db.is_file():
                raise ValueError(f"{db}: no such event log")
            with EventStore(db) as store:
                history = store.events()
        outcome = what_if(problem, history, extra, method, cfg, locked=lock or [])
    except (ScenarioError, FollowupError, InvalidEventError, ValueError) as error:
        raise _fail("whatif", 2, error) from error
    except (InfeasibleInputError, NoSolutionError) as error:
        raise _fail("whatif", 1, f"no plan: {error}") from error
    except PlanInvalidError as error:
        raise _fail("whatif", 3, f"internal error: {error}") from error
    typer.echo("What-if (nothing written):")
    _show_outcome(outcome)
    if outcome.triggers:
        typer.echo("Would need approval: " + ", ".join(t.value for t in outcome.triggers))


@officer.command(name="inbox")
def inbox_(
    role: Annotated[str | None, typer.Option(help="Only this recipient (e.g. officer).")] = None,
    now: Annotated[
        int | None,
        typer.Option(help="Minute to check escalations at (default: the event log's clock)."),
    ] = None,
    config: ConfigOption = None,
    db: DbOption = DEFAULT_DB,
    inbox: InboxOption = DEFAULT_INBOX,
) -> None:
    """Send due escalations, then show deliveries (urgent notices and digests) per recipient.

    Exit codes: 0 done; 2 bad options.
    """
    cfg = _config("inbox", config)
    try:
        with EventStore(db) as store, InboxStore(inbox) as box:
            clock = store.state.now_min
            if now is not None and now < clock:
                raise ValueError(f"--now {now} is before the log's clock {clock}")
            escalate(box, clock if now is None else now, cfg)
            notices = box.notices()
            pending = [p.id for p in box.pending()]
    except (InvalidEventError, ValueError) as error:
        raise _fail("inbox", 2, error) from error
    shown = [d for d in deliveries(notices, cfg.notifications) if role in (None, d.recipient)]
    for d in shown:
        head = f"{format_minute(d.at_min)} to {d.recipient}"
        if d.is_digest:
            typer.echo(f"{head}: digest of {len(d.notices)}")
            for n in d.notices:
                typer.echo(f"    - {n.subject}")
        else:
            [n] = d.notices
            typer.echo(f"{head} [{n.severity}]: {n.subject}")
    typer.echo(f"{len(shown)} delivery(ies); pending proposals: {pending or 'none'}")


@officer.command()
def fairness(
    scenario: Annotated[Path, typer.Argument(help="The incident's scenario JSON file.")],
    db: DbOption = DEFAULT_DB,
) -> None:
    """Show how this week's changes are spread over cohorts, with their term totals.

    Exit codes: 0 done; 2 bad files or options.
    """
    try:
        problem = load_scenario(scenario)
        if not db.is_file():
            raise ValueError(f"{db}: no such event log")
        with EventStore(db) as store:
            report = fairness_report(problem, store.state)
    except (ScenarioError, InvalidEventError, ValueError) as error:
        raise _fail("fairness", 2, error) from error
    typer.echo(format_fairness(report))


@officer.command(name="config")
def config_(
    source: Annotated[
        str | None, typer.Argument(help="A .toml/.json file or a preset name (default v1.0).")
    ] = None,
) -> None:
    """Check a configuration and print it with its hash.

    Exit codes: 0 valid; 2 invalid.
    """
    cfg = _config("config", source)
    typer.echo(f"name: {cfg.name}")
    typer.echo(f"hash: {config_hash(cfg)}")
    typer.echo(f"optional objective terms: {'on' if cfg.objective.active else 'off'}")
    flat = cfg.priority.cancel_weights == cfg.priority.people_multipliers == (1, 1, 1)
    typer.echo(f"priority: {'off' if flat else 'on'}")
    typer.echo(cfg.model_dump_json(indent=2))
