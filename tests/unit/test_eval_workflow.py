"""The eval workflow's helper scripts and the workflow's own safety settings."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
SCRIPTS = ROOT / ".github" / "scripts"
WORKFLOW = ROOT / ".github" / "workflows" / "eval.yml"


def _matrix(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "eval_matrix.py"), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_fifteen_seed_shards_for_the_405_run() -> None:
    result = _matrix("1-15", "*-s{seed}.json", "1")
    jobs = json.loads(result.stdout)["include"]
    assert [j["seed"] for j in jobs] == list(range(1, 16))
    assert jobs[0] == {"seed": 1, "replica": 1, "pattern": "*-s1.json"}


def test_every_frozen_instance_is_in_exactly_one_seed_shard() -> None:
    frozen = sorted(p.name for p in (ROOT / "scenarios" / "frozen").glob("*.json"))
    covered = [
        p.name for s in range(1, 16) for p in (ROOT / "scenarios" / "frozen").glob(f"*-s{s}.json")
    ]
    assert len(frozen) == 405 and sorted(covered) == frozen


def test_replicas_repeat_each_seed_and_lists_mix_with_ranges() -> None:
    jobs = json.loads(_matrix("201-202,205", "*-s{seed}.json", "3").stdout)["include"]
    assert len(jobs) == 9 and {j["replica"] for j in jobs} == {1, 2, 3}
    assert {j["seed"] for j in jobs} == {201, 202, 205}


@pytest.mark.parametrize(
    ("seeds", "pattern", "replicas"),
    [
        ("", "*-s{seed}.json", "1"),
        ("5-1", "*-s{seed}.json", "1"),
        ("1,1", "*-s{seed}.json", "1"),
        ("1", "*.json", "1"),  # no {seed}: every job would run everything
        ("1", "../*-s{seed}.json", "1"),
        ("1", "*-s{seed}.json", "0"),
        ("1-300", "*-s{seed}.json", "1"),  # over GitHub's 256 jobs
        ("x", "*-s{seed}.json", "1"),
    ],
)
def test_bad_inputs_fail_before_any_runner_starts(seeds: str, pattern: str, replicas: str) -> None:
    result = _matrix(seeds, pattern, replicas)
    assert result.returncode == 2 and result.stdout == ""


def test_a_bundle_printed_into_a_log_reads_back(tmp_path: Path) -> None:
    shard = tmp_path / "eval-s1-r1-a1"
    shard.mkdir()
    (shard / "results.jsonl").write_text('{"a": 1}\n' * 2000, encoding="utf-8")
    (shard / "manifest.json").write_text("{}\n", encoding="utf-8")
    printed = subprocess.run(
        [sys.executable, str(SCRIPTS / "bundle.py"), "print", str(shard), "eval-s1-r1-a1"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    # job logs put a timestamp before every line
    log = tmp_path / "job.log"
    log.write_text(
        "".join(f"2026-12-04T13:00:00.0000000Z {line}\n" for line in printed.splitlines()),
        encoding="utf-8",
    )
    out = tmp_path / "read"
    subprocess.run(
        [sys.executable, str(SCRIPTS / "bundle.py"), "read", str(log), str(out)], check=True
    )
    for name in ("results.jsonl", "manifest.json"):
        assert (out / "eval-s1-r1-a1" / name).read_bytes() == (shard / name).read_bytes()


def test_a_damaged_bundle_is_refused(tmp_path: Path) -> None:
    shard = tmp_path / "s"
    shard.mkdir()
    (shard / "results.jsonl").write_text("x\n", encoding="utf-8")
    printed = subprocess.run(
        [sys.executable, str(SCRIPTS / "bundle.py"), "print", str(shard), "s"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    damaged = printed.replace("B64 H", "B64 J", 1)
    log = tmp_path / "job.log"
    log.write_text(damaged, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "bundle.py"), "read", str(log), str(tmp_path / "o")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1


def test_the_workflow_keeps_results_when_a_job_fails() -> None:
    yaml = pytest.importorskip("yaml")
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    triggers = workflow[True]  # YAML reads the key "on" as true
    # only a push to a bench/* branch that changes the config starts a run: never main
    assert set(triggers) == {"push"}
    assert triggers["push"]["branches"] == ["bench/**"]
    assert triggers["push"]["paths"] == [".github/eval/current.json"]
    shard = workflow["jobs"]["shard"]
    assert shard["strategy"]["fail-fast"] is False
    assert shard["timeout-minutes"] == 345
    steps = {s.get("name", s.get("uses")): s for s in shard["steps"]}
    assert steps["Evaluate"]["timeout-minutes"] == 300
    assert steps["Upload results"]["if"] == "always()"
    assert steps["Print results into the log"]["if"] == "always()"
    assert shard["runs-on"] == "ubuntu-24.04"  # pinned, not ubuntu-latest
    assert "uv sync --frozen" in steps["Python and dependencies"]["run"]
    assert workflow["permissions"] == {"contents": "read"}


def _config(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "eval_config.py"), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_committed_config_is_valid_and_is_a_small_smoke_run() -> None:
    result = _config(str(ROOT / ".github" / "eval" / "current.json"))
    assert result.returncode == 0, result.stderr
    assert "scenarios=scenarios/smoke" in result.stdout and "replicas=1" in result.stdout


@pytest.mark.parametrize(
    "change",
    [
        {"scenarios": "../elsewhere"},
        {"scenarios": "/etc"},
        {"seeds": "1;rm -rf /"},
        {"methods": "all && echo hi"},
        {"expect": "many"},
        {"replicas": 0},
    ],
)
def test_a_bad_config_is_refused_before_any_runner_starts(tmp_path: Path, change: dict) -> None:
    config = json.loads((ROOT / ".github" / "eval" / "current.json").read_text(encoding="utf-8"))
    config.update(change)
    path = tmp_path / "c.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    result = _config(str(path))
    assert result.returncode == 2 and "eval_config" in result.stderr


def test_a_config_with_missing_or_extra_keys_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "c.json"
    path.write_text('{"seeds": "1"}', encoding="utf-8")
    assert _config(str(path)).returncode == 2
