"""Merge the results of evaluation shards (one GitHub Actions job each) into one results file.

Each shard directory holds the `manifest.json` and `results.jsonl` that `run_eval` wrote. A shard
that was cancelled and dispatched again leaves two attempts for the same instances; an instance is
taken whole from one attempt (the latest one in which it is complete), never put together from
two, and incomplete instances are dropped and listed. Shards must share one commit and the same
Python and library versions; the CPU and OS may differ, and the CPU is kept on every record.
"""

import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from smartcampus.eval.harness import RESULTS_FILE, read_results
from smartcampus.eval.manifest import MANIFEST_FILE, Manifest
from smartcampus.eval.metrics import RunRecord

MERGE_FILE = "merge.json"
METHOD_ORDER = ("greedy", "contract_net", "sequential", "resolve", "joint")


class MergeError(ValueError):
    """The shards cannot be reported as one evaluation."""


@dataclass(frozen=True)
class Attempt:
    path: Path
    manifest: Manifest
    records: tuple[RunRecord, ...]


@dataclass(frozen=True)
class Merged:
    records: tuple[RunRecord, ...]
    attempts: tuple[Attempt, ...]
    used: dict[str, str]  # instance -> path of the attempt it was taken from
    dropped: dict[str, tuple[str, ...]]  # attempt path -> incomplete instances left out


def find_attempts(paths: Sequence[Path]) -> list[Path]:
    """Directories holding a manifest: each given path, or the ones below it (artifact folders)."""
    found: list[Path] = []
    for path in paths:
        if (path / MANIFEST_FILE).is_file():
            found.append(path)
            continue
        below = sorted(p.parent for p in path.rglob(MANIFEST_FILE))
        if not below:
            raise MergeError(f"{path}: no {MANIFEST_FILE} in it or below it")
        found.extend(below)
    if len(set(found)) != len(found):
        raise MergeError("the same shard directory was given twice")
    return found


def load_attempt(path: Path) -> Attempt:
    manifest = Manifest.from_json((path / MANIFEST_FILE).read_text(encoding="utf-8"))
    records = tuple(read_results(path / RESULTS_FILE))
    for r in records:
        if r.commit != manifest.commit:
            raise MergeError(
                f"{path}: a record of {r.instance} {r.method} names commit {r.commit[:12]!r}, "
                f"the manifest {manifest.commit[:12]!r}"
            )
    return Attempt(path, manifest, records)


def _check_same_code(attempts: Sequence[Attempt]) -> None:
    commits = {a.manifest.commit for a in attempts}
    if len(commits) != 1:
        raise MergeError(f"shards come from {len(commits)} commits: {sorted(commits)}")
    commit = commits.pop()
    if commit.endswith("+dirty") or commit in ("", "unknown"):
        raise MergeError(f"commit {commit!r} is not a clean commit; run from a clean checkout")
    versions = {
        (e.python, e.ortools, e.numpy, e.scipy) for e in (a.manifest.environment for a in attempts)
    }
    if len(versions) != 1:
        raise MergeError(
            f"shards used {len(versions)} sets of Python, OR-Tools, NumPy and SciPy versions: "
            f"{sorted(versions)}"
        )


def _complete(records: Sequence[RunRecord], methods: Sequence[str], where: Path) -> set[str]:
    """Instances with exactly one record for every wanted method; a duplicate is an error."""
    counts = Counter((r.instance, r.method) for r in records)
    twice = [key for key, n in counts.items() if n > 1]
    if twice:
        raise MergeError(f"{where}: {len(twice)} duplicate record(s), e.g. {twice[0]}")
    instances = {r.instance for r in records}
    return {i for i in instances if all((i, m) in counts for m in methods)}


def merge(paths: Sequence[Path], methods: Sequence[str], expect: int | None = None) -> Merged:
    """One record per (instance, method) over all shards; see the module docstring for the rules.

    `expect` is the number of records the merged set must hold (e.g. 405 x 5 = 2025).
    """
    if not methods:
        raise MergeError("no methods given")
    attempts = [load_attempt(p) for p in find_attempts(paths)]
    _check_same_code(attempts)
    complete = {a.path: _complete(a.records, methods, a.path) for a in attempts}
    used: dict[str, Attempt] = {}
    for attempt in sorted(attempts, key=lambda a: a.manifest.started):
        for instance in complete[attempt.path]:
            earlier = used.get(instance)
            if earlier is not None and earlier.manifest.started == attempt.manifest.started:
                raise MergeError(
                    f"{instance} is complete in {earlier.path} and {attempt.path}, which started "
                    "at the same time; cannot tell which attempt is the later one"
                )
            used[instance] = attempt  # later attempts replace earlier ones
    dropped = {
        str(a.path): tuple(sorted({r.instance for r in a.records} - complete[a.path]))
        for a in attempts
    }
    rank = {m: i for i, m in enumerate(METHOD_ORDER)}
    wanted = set(methods)
    records = sorted(
        (
            r
            for instance, attempt in used.items()
            for r in attempt.records
            if r.instance == instance and r.method in wanted
        ),
        key=lambda r: (r.instance, rank.get(r.method, len(rank)), r.method),
    )
    if expect is not None and len(records) != expect:
        missing = [d for d in dropped.values() if d]
        raise MergeError(
            f"{len(records)} records from {len(used)} complete instances, expected {expect}"
            + (f"; incomplete instances were dropped: {missing}" if missing else "")
        )
    return Merged(
        records=tuple(records),
        attempts=tuple(attempts),
        used={i: str(a.path) for i, a in sorted(used.items())},
        dropped={k: v for k, v in dropped.items() if v},
    )


def merge_summary(merged: Merged) -> str:
    """`merge.json`: which attempt each instance came from, and the machine of each attempt."""
    taken = Counter(merged.used.values())
    attempts = [
        {
            "path": str(a.path),
            "commit": a.manifest.commit,
            "started": a.manifest.started,
            "cpu": a.manifest.environment.cpu,
            "os": a.manifest.environment.os,
            "instances_used": taken.get(str(a.path), 0),
            "instances_dropped": list(merged.dropped.get(str(a.path), ())),
        }
        for a in merged.attempts
    ]
    data = {"records": len(merged.records), "instances": merged.used, "attempts": attempts}
    return json.dumps(data, indent=2, sort_keys=True) + "\n"
