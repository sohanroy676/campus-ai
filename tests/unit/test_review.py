"""Propose, approve, reject, replan, what-if: the officer's workflow over the two logs."""

from pathlib import Path

import pytest
from builders import at, evolve, make_activity, make_problem

from smartcampus.config.model import ApprovalPolicy, CampusConfig, config_hash, preset
from smartcampus.coordinator.approval import Trigger
from smartcampus.coordinator.review import (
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
from smartcampus.domain.entities import Fault, SafetyHold
from smartcampus.domain.events import PlanApplied, RepairOverrun
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import Interval
from smartcampus.generator.scenario import load_scenario
from smartcampus.inbox.store import AlreadyDecidedError, InboxStore
from smartcampus.sim.store import EventStore

V1 = preset("v1.0")
FAULT = Fault(id="f1", room_id="A1", kind="ac", interval=Interval(start=at(1, 8), end=at(1, 12)))
# A2 is held too, so the class must leave building A: cross_building and safety_hold fire.
HOLD = SafetyHold(
    target_kind="room", target_id="A2", interval=Interval(start=at(1, 8), end=at(1, 18))
)


def fault_only() -> RecoveryProblem:
    return evolve(make_problem(), faults=(FAULT,))


def needs_approval() -> RecoveryProblem:
    return evolve(make_problem(), faults=(FAULT,), holds=(HOLD,))


def test_a_plan_without_triggers_is_applied_with_the_config_hash() -> None:
    with EventStore() as store, InboxStore() as box:
        current = open_incident(fault_only(), store, box, V1)
        outcome = propose(current, store, box, Method.GREEDY, V1)
        [applied] = [e for e in store.events() if isinstance(e, PlanApplied)]
        kinds = [n.kind for n in box.notices()]
    assert outcome.applied and outcome.proposal_id is None and outcome.triggers == ()
    assert applied.config_hash == config_hash(V1)
    assert applied.approval is not None and applied.approval.approver == "not_needed"
    assert kinds == ["disruption", "plan_applied", "class_changed"]


def test_a_plan_with_triggers_waits_and_the_officer_approves_it() -> None:
    with EventStore() as store, InboxStore() as box:
        current = open_incident(needs_approval(), store, box, V1)
        outcome = propose(current, store, box, Method.GREEDY, V1)
        assert not outcome.applied and outcome.proposal_id == 1
        assert set(outcome.triggers) == {Trigger.CROSS_BUILDING, Trigger.SAFETY_HOLD}
        assert store.state.applied_plans == ()  # nothing applied yet
        approve(1, store, box, V1, by="Officer A")
        [applied] = [e for e in store.events() if isinstance(e, PlanApplied)]
        assert box.decision(1) == "approved"
        with pytest.raises(AlreadyDecidedError):
            approve(1, store, box, V1, by="Officer A")
    assert applied.approval is not None
    assert (applied.approval.approver, applied.approval.by) == ("officer", "Officer A")
    assert set(applied.approval.triggers) == {"cross_building", "safety_hold"}
    assert applied.plan == outcome.planned.plan


def test_a_rejected_plan_never_reaches_the_event_log() -> None:
    with EventStore() as store, InboxStore() as box:
        current = open_incident(needs_approval(), store, box, V1)
        propose(current, store, box, Method.GREEDY, V1)
        version = store.version
        [sent] = reject(1, box, V1, by="Officer A", reason="ask facilities first", at_min=at(1, 8))
        assert store.version == version
        assert box.decision_record(1).reason == "ask facilities first"  # type: ignore[union-attr]
        with pytest.raises(AlreadyDecidedError):
            approve(1, store, box, V1, by="Officer B")
    assert sent.kind == "plan_rejected" and "Officer A" in sent.subject


def test_a_later_event_makes_a_pending_plan_stale_and_it_cannot_be_approved() -> None:
    overrun = RepairOverrun(version=0, at_min=at(1, 9), fault_id="f1", new_end_min=at(1, 15))
    with EventStore() as store, InboxStore() as box:
        problem = needs_approval()
        propose(open_incident(problem, store, box, V1), store, box, Method.GREEDY, V1)
        current = log_event(overrun, problem, store, box, V1)
        assert box.decision(1) == "stale"
        with pytest.raises(AlreadyDecidedError, match="stale"):
            approve(1, store, box, V1, by="Officer A")
        assert current.faults[0].interval.end == at(1, 15)
        assert current.plan_time_min == at(1, 9)
        kinds = [n.kind for n in box.notices()]
    assert kinds.count("plan_stale") == 1 and kinds.count("disruption") == 3


def test_a_proposal_whose_log_moved_on_is_recorded_stale_on_approval() -> None:
    """Two proposals for the same state: approving one makes the other stale."""
    with EventStore() as store, InboxStore() as box:
        problem = needs_approval()
        current = open_incident(problem, store, box, V1)
        propose(current, store, box, Method.GREEDY, V1)
        propose(current_problem(problem, store, V1), store, box, Method.JOINT, V1)
        approve(2, store, box, V1, by="Officer A")
        assert box.decision(1) == "stale"
        assert box.pending() == []
        with pytest.raises(AlreadyDecidedError):
            approve(1, store, box, V1, by="Officer A")


def test_approving_against_a_newer_log_is_refused_as_stale() -> None:
    """A proposal written before an event that bypassed `log_event` is caught by version."""
    with EventStore() as store, InboxStore() as box:
        current = open_incident(needs_approval(), store, box, V1)
        propose(current, store, box, Method.GREEDY, V1)
        store.append(
            RepairOverrun(
                version=store.version, at_min=at(1, 9), fault_id="f1", new_end_min=at(1, 13)
            )
        )
        with pytest.raises(StaleProposalError, match="log is at"):
            approve(1, store, box, V1, by="Officer A")
        assert box.decision(1) == "stale"


def test_escalation_is_sent_once_when_a_plan_waits_too_long() -> None:
    with EventStore() as store, InboxStore() as box:
        current = open_incident(needs_approval(), store, box, V1)
        propose(current, store, box, Method.GREEDY, V1)
        assert escalate(box, at(1, 8, 29), V1) == ()
        [esc] = escalate(box, at(1, 8, 30), V1)
        assert escalate(box, at(1, 9), V1) == ()
    assert esc.kind == "escalation" and esc.refs["proposal"] == "1"


def test_approval_thresholds_and_enabled_triggers_come_from_the_config() -> None:
    quiet = CampusConfig(name="quiet", approval=ApprovalPolicy(enabled=frozenset({"cancellation"})))
    with EventStore() as store, InboxStore() as box:
        current = open_incident(needs_approval(), store, box, quiet)
        outcome = propose(current, store, box, Method.GREEDY, quiet)
    assert outcome.applied and outcome.triggers == ()
    strict = CampusConfig(name="strict", approval=ApprovalPolicy(max_people_moved=0))
    with EventStore() as store, InboxStore() as box:
        current = open_incident(fault_only(), store, box, strict)
        outcome = propose(current, store, box, Method.GREEDY, strict)
    assert outcome.triggers == (Trigger.PEOPLE_MOVED,)


def test_what_if_plans_in_a_sandbox_and_writes_nothing() -> None:
    overrun = RepairOverrun(version=0, at_min=at(1, 9), fault_id="f1", new_end_min=at(1, 15))
    later = make_activity(id="act2", cohort_id="c2", faculty_ids=("f2",), start_min=at(1, 13))
    problem = evolve(make_problem(activities=(make_activity(), later)), faults=(FAULT,))
    with EventStore() as store, InboxStore() as box:
        propose(open_incident(problem, store, box, V1), store, box, Method.GREEDY, V1)
        history = store.events()
        notices = box.notices()
        result = what_if(problem, history, [overrun], Method.GREEDY, V1)
        assert store.events() == history and box.notices() == notices
    assert "act2" in result.problem.movable_activity_ids  # only the overrun reaches act2
    assert not result.applied and result.proposal_id is None
    assert [n.kind for n in result.notices][:2] == ["disruption", "plan_applied"]


def test_what_if_on_the_scenario_alone_matches_a_real_incident() -> None:
    real_store, real_box = EventStore(), InboxStore()
    real = propose(
        open_incident(fault_only(), real_store, real_box, V1),
        real_store,
        real_box,
        Method.GREEDY,
        V1,
    )
    sandbox = what_if(fault_only(), [], [], Method.GREEDY, V1)
    real_store.close()
    real_box.close()
    assert sandbox.planned.plan == real.planned.plan
    assert sandbox.values == real.values


def test_lock_keeps_a_movable_class_out_of_the_re_plan() -> None:
    other = make_activity(id="act2", cohort_id="c2", faculty_ids=("f2",), room_id="A2")
    problem = evolve(
        make_problem(
            activities=(make_activity(), other), movable_activity_ids=frozenset({"act1", "act2"})
        ),
        faults=(FAULT,),
    )
    locked = lock_classes(problem, ["act2"])
    assert locked.movable_activity_ids == {"act1"}
    assert lock_classes(problem, []) is problem
    result = what_if(problem, [], [], Method.JOINT, V1, locked=["act2"])
    assert "act2" not in {a.activity_id for a in result.planned.plan.assignments}
    assert "act2" not in result.planned.plan.cancelled


@pytest.mark.parametrize(
    ("activity_id", "reason"),
    [("ghost", "no such class"), ("act1", "a disruption hits it")],
)
def test_lock_refuses_unknown_and_disrupted_classes(activity_id: str, reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        lock_classes(fault_only(), [activity_id])


def test_lock_refuses_a_class_the_re_plan_would_not_move() -> None:
    fixed = make_activity(id="act2", cohort_id="c2", faculty_ids=("f2",), start_min=at(1, 14))
    problem = evolve(make_problem(activities=(make_activity(), fixed)), faults=(FAULT,))
    with pytest.raises(ValueError, match="does not move it anyway"):
        lock_classes(problem, ["act2"])


def test_alternatives_file_every_distinct_plan_and_approving_one_stales_the_rest() -> None:
    demo = load_scenario(Path(__file__).parents[2] / "scenarios" / "dev" / "ac-failure.json")
    with EventStore() as store, InboxStore() as box:
        current = open_incident(demo, store, box, V1)
        outcomes = alternatives(current, store, box, [Method.GREEDY, Method.JOINT], V1)
        assert [m for m, _ in outcomes] == [Method.GREEDY, Method.JOINT]  # their plans differ
        assert all(not o.applied for _, o in outcomes)
        assert store.state.applied_plans == ()
        ids = [o.proposal_id for _, o in outcomes]
        proposals = [box.proposal(i) for i in ids if i is not None]
        assert all(p.triggers for p in proposals)  # a trigger, or officer_choice
        approve(proposals[1].id or 0, store, box, V1, by="Officer A")
        assert box.decision(proposals[0].id or 0) == "stale"
        [applied] = [e for e in store.events() if isinstance(e, PlanApplied)]
    assert applied.plan == outcomes[1][1].planned.plan


def test_alternatives_drop_a_plan_equal_to_an_earlier_one() -> None:
    with EventStore() as store, InboxStore() as box:
        current = open_incident(fault_only(), store, box, V1)
        [(method, outcome)] = alternatives(current, store, box, [Method.GREEDY] * 2, V1)
    assert method == Method.GREEDY
    assert outcome.applied  # one distinct plan and no trigger: applied as `propose` would


def test_alternatives_need_one_to_three_methods() -> None:
    with EventStore() as store, InboxStore() as box:
        current = open_incident(fault_only(), store, box, V1)
        for methods in ([], [Method.GREEDY] * 4):
            with pytest.raises(ValueError, match="1 to 3 methods"):
                alternatives(current, store, box, methods, V1)
