"""CPU-variation check: how much do repeated runs of one instance differ (ADR 0012)?

Usage: uv run python scripts/variation.py <dir with shard result folders> [--max-differ N]

Reads every `results.jsonl` below the directory (one folder per replica job). For each instance,
compares the replicas of joint and sequential on C (cancellations) and P (people moved), and lists
the CPU models seen. The rule fixed before the test: wall-clock limits are accepted if at most
`--max-differ` (default 1) instances differ in C or P for joint or sequential across replicas and
no run ends without a plan.
"""

import sys
from collections import defaultdict
from pathlib import Path

from smartcampus.eval.harness import read_results
from smartcampus.eval.metrics import RunRecord

CHECKED = ("joint", "sequential")


def load(root: Path) -> list[RunRecord]:
    records: list[RunRecord] = []
    for path in sorted(root.rglob("results.jsonl")):
        records.extend(read_results(path))
    return records


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    max_differ = 1
    if "--max-differ" in argv:
        max_differ = int(argv[argv.index("--max-differ") + 1])
        args = [a for a in args if a != str(max_differ)]
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    records = load(Path(args[0]))
    by_key: dict[tuple[str, str], list[RunRecord]] = defaultdict(list)
    for r in records:
        by_key[(r.instance, r.method)].append(r)
    instances = sorted({r.instance for r in records})
    cpus = sorted({r.cpu for r in records})
    print(f"{len(records)} records, {len(instances)} instances, CPU models: {len(cpus)}")
    for cpu in cpus:
        print(f"  {sum(r.cpu == cpu for r in records):5d} runs  {cpu}")
    differ: list[str] = []
    other_differ: list[str] = []
    no_plans = [(r.instance, r.method, r.cpu) for r in records if not r.solved]
    for instance in instances:
        for method in sorted({m for (i, m) in by_key if i == instance}):
            runs = by_key[(instance, method)]
            cp = {(r.values.cancellations, r.values.people_moved) for r in runs if r.values}
            hashes = {r.plan_hash for r in runs}
            if len(cp) > 1 and method in CHECKED:
                differ.append(f"{instance} {method}: (C,P) {sorted(cp)} in {len(runs)} runs")
            elif len(hashes) > 1 or len(cp) > 1:
                other_differ.append(
                    f"{instance} {method}: {len(hashes)} different plans, (C,P) {sorted(cp)}"
                )
    differing = sorted({line.split(" ")[0] for line in differ})
    print(f"\nInstances differing in C or P for {'/'.join(CHECKED)}: {len(differing)}")
    for line in differ:
        print("  " + line)
    print(f"\nOther method/instance pairs with different plans or C/P: {len(other_differ)}")
    for line in other_differ:
        print("  " + line)
    print(f"\nRuns without a plan: {len(no_plans)}")
    for item in no_plans:
        print("  ", item)
    ok = len(differing) <= max_differ and not no_plans and len(cpus) >= 2
    print(
        f"\nVerdict: {'ACCEPT wall-clock limits' if ok else 'NOT ACCEPTED'} "
        f"(differing {len(differing)} of {len(instances)}, allowed {max_differ}; "
        f"no-plans {len(no_plans)}; CPU models {len(cpus)}, need 2)"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
