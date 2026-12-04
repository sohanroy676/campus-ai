import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from smartcampus.cli import app
from smartcampus.eval.harness import RESULTS_FILE, read_results
from smartcampus.eval.manifest import MANIFEST_FILE, Environment, Manifest
from smartcampus.eval.merge import MERGE_FILE, MergeError, find_attempts, merge
from smartcampus.eval.metrics import NO_PLAN, PLAN, RunRecord
from smartcampus.eval.report import format_report
from smartcampus.solver.objective import StageValues

METHODS = ["greedy", "joint"]
COMMIT = "a" * 40
CPU_A = "Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz"
CPU_B = "AMD EPYC 7763 64-Core Processor"


def _env(cpu: str = CPU_A, ortools: str = "9.15") -> Environment:
    return Environment(cpu, "Linux", "3.12.12", ortools, "2.0", "1.15")


def _record(instance: str, method: str, *, cpu: str = CPU_A, commit: str = COMMIT, c: int = 0):
    values = StageValues(c, 10, 0, 0, 0, 0)
    return RunRecord(
        instance=instance,
        size="small",
        load=50,
        severity="room",
        seed=1,
        method=method,
        status=PLAN,
        values=values,
        imputed=StageValues(9, 99, 0, 0, 0, 0),
        seconds=1.5,
        start_plan_seconds=0.0,
        commit=commit,
        cpu=cpu,
        plan_hash=f"{instance}-{method}-{c}",
    )


def _shard(
    root: Path,
    name: str,
    records: list[RunRecord],
    *,
    started: str = "2026-12-04T10:00:00+00:00",
    env: Environment | None = None,
    commit: str = COMMIT,
) -> Path:
    path = root / name
    path.mkdir(parents=True)
    manifest = Manifest(commit, env or _env(records[0].cpu if records else CPU_A), started)
    (path / MANIFEST_FILE).write_text(manifest.to_json(), encoding="utf-8")
    (path / RESULTS_FILE).write_text("".join(r.to_json() + "\n" for r in records), encoding="utf-8")
    return path


def _full(instance: str, **kw: object) -> list[RunRecord]:
    return [_record(instance, m, **kw) for m in METHODS]  # type: ignore[arg-type]


def test_shards_merge_into_one_record_per_instance_and_method(tmp_path: Path) -> None:
    _shard(tmp_path, "s1", _full("x-s1") + _full("y-s1"))
    _shard(tmp_path, "s2", _full("x-s2", cpu=CPU_B), env=_env(CPU_B))
    merged = merge([tmp_path], METHODS, expect=6)
    assert [(r.instance, r.method) for r in merged.records] == [
        ("x-s1", "greedy"),
        ("x-s1", "joint"),
        ("x-s2", "greedy"),
        ("x-s2", "joint"),
        ("y-s1", "greedy"),
        ("y-s1", "joint"),
    ]
    assert {r.cpu for r in merged.records} == {CPU_A, CPU_B}  # CPUs may differ
    assert merged.dropped == {}


def test_a_partial_attempt_is_dropped_and_the_retry_is_used_whole(tmp_path: Path) -> None:
    # attempt 1 was cancelled: x complete, y with greedy only
    first = _shard(
        tmp_path,
        "a1",
        [*_full("x", c=1), _record("y", "greedy", c=1)],
        started="2026-12-04T10:00:00+00:00",
    )
    second = _shard(tmp_path, "a2", _full("x", c=2) + _full("y", c=2), started="2026-12-04T11:00")
    merged = merge([first, second], METHODS, expect=4)
    # every instance from the later attempt, none put together from two attempts
    assert {(r.instance, r.values.cancellations) for r in merged.records if r.values} == {
        ("x", 2),
        ("y", 2),
    }
    assert merged.used == {"x": str(second), "y": str(second)}
    assert merged.dropped == {str(first): ("y",)}


def test_an_instance_complete_only_in_the_earlier_attempt_is_kept(tmp_path: Path) -> None:
    first = _shard(tmp_path, "a1", _full("x", c=1), started="2026-12-04T10:00")
    second = _shard(tmp_path, "a2", [_record("x", "greedy", c=2)], started="2026-12-04T11:00")
    merged = merge([first, second], METHODS)
    assert {r.values.cancellations for r in merged.records if r.values} == {1}
    assert merged.dropped == {str(second): ("x",)}


def test_a_missing_method_fails_the_expected_count(tmp_path: Path) -> None:
    _shard(tmp_path, "s1", [*_full("x"), _record("y", "greedy")])
    with pytest.raises(MergeError, match=r"2 records .* expected 4.*'y'"):
        merge([tmp_path], METHODS, expect=4)


def test_mixed_commits_are_refused(tmp_path: Path) -> None:
    _shard(tmp_path, "s1", _full("x"))
    _shard(tmp_path, "s2", _full("y", commit="b" * 40), commit="b" * 40)
    with pytest.raises(MergeError, match="2 commits"):
        merge([tmp_path], METHODS)


@pytest.mark.parametrize("commit", [COMMIT + "+dirty", "unknown", ""])
def test_a_dirty_or_unknown_commit_is_refused(tmp_path: Path, commit: str) -> None:
    _shard(tmp_path, "s1", _full("x", commit=commit), commit=commit)
    with pytest.raises(MergeError, match="not a clean commit"):
        merge([tmp_path], METHODS)


def test_mixed_library_versions_are_refused(tmp_path: Path) -> None:
    _shard(tmp_path, "s1", _full("x"))
    _shard(tmp_path, "s2", _full("y"), env=_env(ortools="9.16"))
    with pytest.raises(MergeError, match="2 sets of Python"):
        merge([tmp_path], METHODS)


def test_a_record_from_another_commit_than_its_manifest_is_refused(tmp_path: Path) -> None:
    _shard(tmp_path, "s1", [_record("x", "greedy"), _record("x", "joint", commit="c" * 40)])
    with pytest.raises(MergeError, match="names commit"):
        merge([tmp_path], METHODS)


def test_duplicate_records_in_one_attempt_are_refused(tmp_path: Path) -> None:
    _shard(tmp_path, "s1", [*_full("x"), _record("x", "joint")])
    with pytest.raises(MergeError, match="duplicate"):
        merge([tmp_path], METHODS)


def test_two_attempts_with_the_same_start_cannot_be_ordered(tmp_path: Path) -> None:
    _shard(tmp_path, "a1", _full("x"))
    _shard(tmp_path, "a2", _full("x"))
    with pytest.raises(MergeError, match="same time"):
        merge([tmp_path], METHODS)


def test_a_folder_without_shards_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(MergeError, match=r"no manifest\.json"):
        find_attempts([tmp_path])


def test_the_same_shard_twice_is_an_error(tmp_path: Path) -> None:
    shard = _shard(tmp_path, "s1", _full("x"))
    with pytest.raises(MergeError, match="twice"):
        merge([shard, shard], METHODS)


def test_methods_not_asked_for_are_left_out(tmp_path: Path) -> None:
    _shard(tmp_path, "s1", [*_full("x"), _record("x", "resolve")])
    merged = merge([tmp_path], METHODS)
    assert {r.method for r in merged.records} == {"greedy", "joint"}


def test_a_no_plan_record_counts_as_complete(tmp_path: Path) -> None:
    no_plan = RunRecord(
        instance="x",
        size="small",
        load=50,
        severity="room",
        seed=1,
        method="joint",
        status=NO_PLAN,
        values=None,
        imputed=StageValues(9, 99, 0, 0, 0, 0),
        seconds=0.0,
        start_plan_seconds=0.0,
        commit=COMMIT,
        cpu=CPU_A,
    )
    _shard(tmp_path, "s1", [_record("x", "greedy"), no_plan])
    assert len(merge([tmp_path], METHODS, expect=2).records) == 2


def test_the_report_counts_runs_per_cpu(tmp_path: Path) -> None:
    _shard(tmp_path, "s1", _full("x"))
    _shard(tmp_path, "s2", _full("y", cpu=CPU_B), env=_env(CPU_B))
    report = format_report(merge([tmp_path], METHODS).records)
    assert "## Machines" in report
    assert f"| {CPU_A} | 1 | 2 | 0 | 1.5 | 1.5 |" in report
    assert f"| {CPU_B} | 1 | 2 | 0 | 1.5 | 1.5 |" in report


def test_a_report_without_cpus_has_no_machines_section() -> None:
    records = [_record("x", m, cpu="") for m in METHODS]
    assert "## Machines" not in format_report(records)


def test_the_cli_writes_results_report_and_merge_summary(tmp_path: Path) -> None:
    shards = tmp_path / "shards"
    _shard(shards, "s1", _full("x"))
    out = tmp_path / "merged"
    result = CliRunner().invoke(
        app, ["merge", str(shards), "--out", str(out), "--methods", "greedy,joint", "--expect", "2"]
    )
    assert result.exit_code == 0, result.output
    assert len(read_results(out / RESULTS_FILE)) == 2
    assert "## Machines" in (out / "report.md").read_text(encoding="utf-8")
    summary = json.loads((out / MERGE_FILE).read_text(encoding="utf-8"))
    assert summary["records"] == 2 and summary["attempts"][0]["cpu"] == CPU_A
    # a second merge into the same directory is refused, not appended
    again = CliRunner().invoke(app, ["merge", str(shards), "--out", str(out), "--methods", "all"])
    assert again.exit_code == 2


def test_the_cli_exits_1_on_a_wrong_count_and_2_on_a_bad_method(tmp_path: Path) -> None:
    _shard(tmp_path / "shards", "s1", _full("x"))
    shards = str(tmp_path / "shards")
    wrong = CliRunner().invoke(
        app,
        [
            "merge",
            shards,
            "--out",
            str(tmp_path / "o1"),
            "--methods",
            "greedy,joint",
            "--expect",
            "5",
        ],
    )
    assert wrong.exit_code == 1
    bad = CliRunner().invoke(
        app, ["merge", shards, "--out", str(tmp_path / "o2"), "--methods", "x"]
    )
    assert bad.exit_code == 2
