import sqlite3
from pathlib import Path

import pytest
from builders import asg, at, make_plan, make_problem

from smartcampus.config.model import NotificationPolicy, Route
from smartcampus.domain.entities import Fault
from smartcampus.domain.events import FaultOccurred, PlanApplied, RepairOverrun
from smartcampus.domain.time import Interval
from smartcampus.inbox.model import Decision, Notice, Proposal
from smartcampus.inbox.notifier import (
    deliveries,
    due_escalations,
    for_applied,
    for_event,
    for_pending,
)
from smartcampus.inbox.store import AlreadyDecidedError, InboxStore, UnknownProposalError

POLICY = NotificationPolicy()
FAULT = Fault(id="f1", room_id="A1", kind="ac", interval=Interval(start=at(1, 8), end=at(1, 12)))


def notice(at_min: int, severity: str = "info", to: str = "officer", subject: str = "s") -> Notice:
    return Notice.model_validate(
        {
            "at_min": at_min,
            "kind": "plan_applied",
            "severity": severity,
            "recipients": [to],
            "subject": subject,
        }
    )


def proposal(at_min: int = at(1, 8)) -> Proposal:
    return Proposal(
        at_min=at_min,
        method="greedy",
        config_hash="h",
        triggers=("cross_building",),
        plan=make_plan(asg("act1", "B1", at(1, 10))),
        problem=make_problem(),
    )


def test_notices_and_proposals_get_ids_and_read_back_in_order() -> None:
    with InboxStore() as box:
        first = box.add_notice(notice(10))
        second = box.add_notice(notice(20))
        assert (first.id, second.id) == (1, 2)
        assert box.notices() == [first, second]
        p = box.add_proposal(proposal())
        assert box.proposal(p.id or 0) == p
        assert box.pending() == [p]


def test_a_proposal_is_decided_once_and_unknown_ids_are_refused() -> None:
    with InboxStore() as box:
        p = box.add_proposal(proposal())
        assert p.id is not None
        box.decide(Decision(proposal_id=p.id, decision="rejected", by="A", at_min=0))
        assert box.decision(p.id) == "rejected"
        assert box.pending() == []
        with pytest.raises(AlreadyDecidedError, match="already rejected"):
            box.decide(Decision(proposal_id=p.id, decision="approved", by="B", at_min=0))
        with pytest.raises(UnknownProposalError):
            box.proposal(99)
        with pytest.raises(UnknownProposalError):
            box.decide(Decision(proposal_id=99, decision="approved", by="B", at_min=0))


def test_the_inbox_is_append_only(tmp_path: Path) -> None:
    path = tmp_path / "inbox.db"
    with InboxStore(path) as box:
        box.add_notice(notice(10))
        box.add_proposal(proposal())
    conn = sqlite3.connect(path)
    for sql in (
        "UPDATE notices SET at_min = 0",
        "DELETE FROM notices",
        "DELETE FROM proposals",
        "UPDATE proposals SET at_min = 0",
    ):
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute(sql)
    conn.close()
    with InboxStore(path) as box:  # reopening keeps what was written
        assert len(box.notices()) == 1


def test_create_fresh_replaces_an_inbox_but_not_another_file(tmp_path: Path) -> None:
    path = tmp_path / "inbox.db"
    with InboxStore(path) as box:
        box.add_notice(notice(10))
    with InboxStore.create_fresh(path) as box:
        assert box.notices() == []
    other = tmp_path / "notes.txt"
    other.write_text("keep me")
    with pytest.raises(ValueError, match="not an inbox"):
        InboxStore.create_fresh(other)
    assert other.read_text() == "keep me"


def test_a_fault_and_an_overrun_go_to_officer_and_facilities() -> None:
    [fault] = for_event(FaultOccurred(version=0, at_min=at(1, 8), fault=FAULT), POLICY)
    assert fault.kind == "disruption" and fault.severity == "warning"
    assert fault.recipients == ("officer", "facilities")
    assert "A1" in fault.subject
    [overrun] = for_event(
        RepairOverrun(version=1, at_min=at(1, 9), fault_id="f1", new_end_min=at(1, 14)), POLICY
    )
    assert "Tue 14:00" in overrun.subject
    assert for_event(PlanApplied(version=2, at_min=at(1, 9), plan=make_plan()), POLICY) == []


def test_an_applied_plan_tells_the_cohort_and_faculty_of_each_changed_class() -> None:
    problem = make_problem()
    out = for_applied(problem, make_plan(asg("act1", "B1", at(1, 11))), at(1, 8), POLICY)
    assert [n.kind for n in out] == ["plan_applied", "class_changed"]
    assert out[1].recipients == ("cohort:c1", "faculty:f1")
    assert out[1].subject == "act1 moves to B1 at Tue 11:00"
    cancelled = for_applied(problem, make_plan(cancelled=("act1",)), at(1, 8), POLICY)
    assert "cancelled" in cancelled[1].subject
    unchanged = for_applied(problem, make_plan(asg("act1", "A1", at(1, 10))), at(1, 8), POLICY)
    assert [n.kind for n in unchanged] == ["plan_applied"]


def test_routing_comes_from_the_policy_and_an_empty_route_sends_nothing() -> None:
    routes = dict(POLICY.routes)
    routes["class_changed"] = Route(roles=("people", "officer", "people"), severity="warning")
    routes["plan_pending"] = Route(roles=(), severity="warning")
    policy = NotificationPolicy(routes=routes)
    out = for_applied(make_problem(), make_plan(cancelled=("act1",)), at(1, 8), policy)
    assert out[1].recipients == ("cohort:c1", "faculty:f1", "officer")
    assert out[1].severity == "warning"
    assert for_pending(proposal(), policy) == []


def test_info_notices_to_one_recipient_are_digested_per_window() -> None:
    notices = [
        notice(at(1, 8, 5), subject="a"),
        notice(at(1, 8, 50), subject="b"),
        notice(at(1, 9, 10), subject="c"),  # next hour: a window of its own
        notice(at(1, 8, 20), severity="critical", subject="urgent"),
        notice(at(1, 8, 30), to="facilities", subject="alone"),
    ]
    out = deliveries(notices, POLICY)
    shown = [(d.recipient, d.at_min, [n.subject for n in d.notices]) for d in out]
    assert shown == [
        ("officer", at(1, 8, 20), ["urgent"]),
        ("facilities", at(1, 8, 30), ["alone"]),
        ("officer", at(1, 9), ["a", "b"]),
        ("officer", at(1, 9, 10), ["c"]),
    ]
    no_digest = deliveries(notices, NotificationPolicy(digest_min=0))
    assert all(not d.is_digest for d in no_digest) and len(no_digest) == 5


def test_a_pending_proposal_escalates_once_after_the_wait() -> None:
    p = proposal(at(1, 8)).model_copy(update={"id": 7})
    assert due_escalations([p], [], at(1, 8, 29), POLICY) == []
    [esc] = due_escalations([p], [], at(1, 8, 30), POLICY)
    assert esc.severity == "critical" and esc.refs["proposal"] == "7"
    assert esc.recipients == ("department_head", "officer")
    assert due_escalations([p], [esc], at(1, 10), POLICY) == []
