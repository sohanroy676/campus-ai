"""The fairness report counts moves and cancellations per cohort from the applied plans."""

from pathlib import Path

from builders import asg, at, evolve, make_activity, make_plan, make_problem
from typer.testing import CliRunner

from smartcampus.cli import app
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.reporting.fairness import fairness_report, format_fairness
from smartcampus.sim.state import SimState

ROOT = Path(__file__).parents[2]
DEMO = ROOT / "scenarios" / "dev" / "ac-failure.json"


def three_classes() -> RecoveryProblem:
    return evolve(
        make_problem(
            activities=(
                make_activity(),
                make_activity(id="act2", faculty_ids=("f2",), start_min=at(1, 12)),
                make_activity(id="act3", cohort_id="c2", faculty_ids=("f2",), room_id="B1"),
            ),
            movable_activity_ids=frozenset({"act1", "act2", "act3"}),
        ),
        prior_moves_this_term={"c2": 4},
    )


def test_moves_cancellations_and_term_history_per_cohort() -> None:
    first = make_plan(
        asg("act1", "A2", at(1, 10)), asg("act2", "A1", at(1, 12)), cancelled=("act3",)
    )
    second = make_plan(asg("act1", "A2", at(1, 10)), asg("act2", "A2", at(1, 13)))
    report = fairness_report(three_classes(), SimState(applied_plans=(first, second)))
    rows = {r.cohort_id: r for r in report.cohorts}
    assert (rows["c1"].moves_this_week, rows["c1"].cancelled_this_week) == (2, 0)  # act1, act2
    assert (rows["c2"].moves_this_week, rows["c2"].cancelled_this_week) == (0, 1)
    assert rows["c2"].moves_this_term == 4
    assert [r.cohort_id for r in report.cohorts] == ["c2", "c1"]  # most moved this term first
    assert report.total_moves_this_week == 2
    assert report.most_moved_share == 1.0


def test_a_cancelled_class_is_not_counted_again_later() -> None:
    plan = make_plan(cancelled=("act3",))
    report = fairness_report(three_classes(), SimState(applied_plans=(plan, plan)))
    assert {r.cohort_id: r.cancelled_this_week for r in report.cohorts}["c2"] == 1


def test_nothing_applied_gives_an_empty_week() -> None:
    report = fairness_report(three_classes(), SimState())
    assert report.total_moves_this_week == 0
    assert report.most_moved_share == 0.0
    assert "Moves this week: 0" in format_fairness(report)


def test_the_cli_reads_the_event_log(tmp_path: Path) -> None:
    runner = CliRunner()
    args = ["--db", str(tmp_path / "c.db"), "--inbox", str(tmp_path / "i.db")]
    assert runner.invoke(app, ["incident", str(DEMO), "--method", "greedy", *args]).exit_code == 0
    shown = runner.invoke(app, ["fairness", str(DEMO), "--db", str(tmp_path / "c.db")])
    assert shown.exit_code == 0, shown.output
    assert "Moves this week:" in shown.output
    missing = runner.invoke(app, ["fairness", str(DEMO), "--db", str(tmp_path / "none.db")])
    assert missing.exit_code == 2
