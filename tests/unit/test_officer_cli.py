"""The officer commands end to end on the AC demo and a small generated scenario."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from smartcampus.cli import app
from smartcampus.domain.events import PlanApplied
from smartcampus.inbox.store import InboxStore
from smartcampus.sim.store import EventStore

ROOT = Path(__file__).parents[2]
DEMO = ROOT / "scenarios" / "dev" / "ac-failure.json"
HOLD = ROOT / "scenarios" / "frozen" / "small-l75-room-s2.json"  # its plan crosses buildings
runner = CliRunner()


def logs(tmp_path: Path) -> list[str]:
    return ["--db", str(tmp_path / "c.db"), "--inbox", str(tmp_path / "i.db")]


def test_incident_applies_a_plan_that_fires_no_trigger(tmp_path: Path) -> None:
    result = runner.invoke(app, ["incident", str(DEMO), "--method", "greedy", *logs(tmp_path)])
    assert result.exit_code == 0, result.output
    assert "Config: v1.0" in result.output and "Applied" in result.output
    with EventStore(tmp_path / "c.db") as store:
        assert len(store.state.applied_plans) == 1


def test_incident_reject_replan_approve_and_inbox(tmp_path: Path) -> None:
    args = logs(tmp_path)
    first = runner.invoke(app, ["incident", str(HOLD), "--method", "greedy", *args])
    assert first.exit_code == 0, first.output
    assert "proposal 1" in first.output
    rejected = runner.invoke(app, ["reject", "1", "--by", "A", "--reason", "no", *args])
    assert rejected.exit_code == 0, rejected.output
    again = runner.invoke(app, ["approve", "1", "--by", "A", *args])
    assert again.exit_code == 1 and "already rejected" in again.output
    second = runner.invoke(app, ["replan", str(HOLD), "--method", "greedy", *args])
    assert "proposal 2" in second.output
    approved = runner.invoke(app, ["approve", "2", "--by", "Officer B", *args])
    assert approved.exit_code == 0, approved.output
    with EventStore(tmp_path / "c.db") as store:
        [applied] = [e for e in store.events() if isinstance(e, PlanApplied)]
    assert applied.approval is not None and applied.approval.by == "Officer B"
    inbox = runner.invoke(app, ["inbox", "--role", "officer", *args])
    assert inbox.exit_code == 0 and "pending proposals: none" in inbox.output
    missing = runner.invoke(app, ["approve", "9", "--by", "A", *args])
    assert missing.exit_code == 2 and "no proposal 9" in missing.output


def test_event_makes_the_pending_plan_stale_and_whatif_writes_nothing(tmp_path: Path) -> None:
    args = logs(tmp_path)
    runner.invoke(app, ["incident", str(HOLD), "--method", "greedy", *args])
    with EventStore(tmp_path / "c.db") as store:
        fault = store.events()[0]
        version = store.version
    end = fault.fault.interval.end + 60  # type: ignore[union-attr]
    later = tmp_path / "later.json"
    later.write_text(
        json.dumps(
            [
                {
                    "type": "repair_overrun",
                    "at_min": fault.at_min + 30,
                    "fault_id": fault.fault.id,  # type: ignore[union-attr]
                    "new_end_min": end,
                }
            ]
        )
    )
    sandbox = runner.invoke(
        app, ["whatif", str(HOLD), str(later), "--method", "greedy", "--db", args[1]]
    )
    assert sandbox.exit_code == 0, sandbox.output
    assert "nothing written" in sandbox.output
    with EventStore(tmp_path / "c.db") as store:
        assert store.version == version
    real = runner.invoke(app, ["event", str(HOLD), str(later), "--method", "greedy", *args])
    assert real.exit_code == 0, real.output
    with InboxStore(tmp_path / "i.db") as box:
        assert box.decision(1) == "stale"


def test_event_and_replan_need_an_incident_first(tmp_path: Path) -> None:
    later = tmp_path / "later.json"
    later.write_text('[{"type": "repair_overrun", "at_min": 5, "fault_id": "f", "new_end_min": 9}]')
    for command in (["event", str(DEMO), str(later)], ["replan", str(DEMO)]):
        result = runner.invoke(app, [*command, *logs(tmp_path)])
        assert result.exit_code == 2 and "run `smartcampus incident` first" in result.output


def test_inbox_refuses_a_time_before_the_log_clock(tmp_path: Path) -> None:
    runner.invoke(app, ["incident", str(DEMO), "--method", "greedy", *logs(tmp_path)])
    result = runner.invoke(app, ["inbox", "--now", "0", *logs(tmp_path)])
    assert result.exit_code == 2 and "before the log's clock" in result.output


@pytest.mark.parametrize("command", ["incident", "config"])
def test_a_bad_config_exits_2(tmp_path: Path, command: str) -> None:
    bad = tmp_path / "bad.toml"
    bad.write_text('name = "x"\n[objective]\nnope = 1\n')
    args = (
        [str(DEMO), "--config", str(bad), *logs(tmp_path)] if command == "incident" else [str(bad)]
    )
    result = runner.invoke(app, [command, *args])
    assert result.exit_code == 2 and "objective.nope" in result.output


def test_config_shows_the_preset_and_its_hash() -> None:
    result = runner.invoke(app, ["config"])
    assert result.exit_code == 0
    assert "name: v1.0" in result.output and "optional objective terms: off" in result.output


def test_run_with_a_config_stores_its_hash_and_without_one_stores_none(tmp_path: Path) -> None:
    db = tmp_path / "c.db"
    for config, expected_none in ((None, True), ("v1.0", False)):
        extra = [] if config is None else ["--config", config]
        result = runner.invoke(
            app, ["run", str(DEMO), "--method", "greedy", "--db", str(db), *extra]
        )
        assert result.exit_code == 0, result.output
        with EventStore(db) as store:
            [applied] = [e for e in store.events() if isinstance(e, PlanApplied)]
        assert (applied.config_hash is None) is expected_none


def _moved(db: Path) -> set[str]:
    with EventStore(db) as store:
        [applied] = [e for e in store.events() if isinstance(e, PlanApplied)]
    return {a.activity_id for a in applied.plan.assignments} | set(applied.plan.cancelled)


def test_a_locked_class_keeps_its_room_and_time(tmp_path: Path) -> None:
    free = runner.invoke(app, ["incident", str(DEMO), "--method", "greedy", *logs(tmp_path)])
    assert free.exit_code == 0, free.output
    assert "net-lab" in _moved(tmp_path / "c.db")  # greedy moves net-lab to make room for ml-lab
    args = ["--method", "greedy", "--lock", "net-lab", *logs(tmp_path)]
    locked = runner.invoke(app, ["incident", str(DEMO), *args])
    assert locked.exit_code == 0, locked.output
    assert "net-lab" not in _moved(tmp_path / "c.db")


@pytest.mark.parametrize(
    ("lock", "reason"),
    [("nope", "no such class"), ("ml-lab", "a disruption hits it")],
)
def test_lock_refuses_a_class_it_cannot_keep(tmp_path: Path, lock: str, reason: str) -> None:
    none = tmp_path / "none.json"
    none.write_text("[]", encoding="utf-8")
    for command in (["incident", str(DEMO)], ["whatif", str(DEMO), str(none)]):
        extra = logs(tmp_path) if command[0] == "incident" else []
        result = runner.invoke(app, [*command, "--method", "greedy", "--lock", lock, *extra])
        assert result.exit_code == 2
        assert reason in result.output


def test_replan_files_alternatives_side_by_side_with_their_cost_cards(tmp_path: Path) -> None:
    args = logs(tmp_path)
    first = runner.invoke(app, ["incident", str(DEMO), "--method", "greedy", *args])
    assert "What it costs:" in first.output
    runner.invoke(app, ["reject", "1", "--by", "A", "--reason", "no", *args])
    methods = ["--method", "greedy", "--method", "joint"]
    result = runner.invoke(app, ["replan", str(DEMO), *methods, *args])
    assert result.exit_code == 0, result.output
    assert result.output.count("What it costs:") == result.output.count("Plan: C")
    assert "[greedy]" in result.output
    too_many = runner.invoke(app, ["replan", str(DEMO), *methods, *methods, *args])
    assert too_many.exit_code == 2 and "1 to 3 methods" in too_many.output
