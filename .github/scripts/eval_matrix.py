"""Build the job matrix for the eval workflow: one job per (seed, replica).

Usage: eval_matrix.py <seeds> <pattern> <replicas>
  seeds     comma-separated seeds and ranges, e.g. "1-15" or "201-220" or "2,5,9"
  pattern   scenario file pattern with {seed}, e.g. "*-s{seed}.json"
  replicas  how many times each seed runs (1 for an evaluation, more for a variation test)
Prints {"include": [{"seed": 1, "replica": 1, "pattern": "*-s1.json"}, ...]} on one line.
Standard library only: it runs before the project is installed.
"""

import json
import sys

MAX_JOBS = 256  # GitHub's limit on jobs from one matrix


def parse_seeds(text: str) -> list[int]:
    seeds: list[int] = []
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        low, sep, high = part.partition("-")
        if sep:
            first, last = int(low), int(high)
            if first > last:
                raise ValueError(f"empty seed range {part!r}")
            seeds.extend(range(first, last + 1))
        else:
            seeds.append(int(part))
    if not seeds:
        raise ValueError("no seeds given")
    if len(set(seeds)) != len(seeds):
        raise ValueError(f"a seed is listed twice in {text!r}")
    if any(s < 0 for s in seeds):
        raise ValueError("seeds must not be negative")
    return seeds


def build(seeds_text: str, pattern: str, replicas_text: str) -> dict[str, list[dict[str, object]]]:
    if "{seed}" not in pattern or "/" in pattern or ".." in pattern:
        raise ValueError(f"pattern {pattern!r} must contain {{seed}} and no path separators")
    replicas = int(replicas_text)
    if replicas < 1:
        raise ValueError("replicas must be at least 1")
    seeds = parse_seeds(seeds_text)
    jobs = [
        {"seed": s, "replica": r, "pattern": pattern.replace("{seed}", str(s))}
        for s in seeds
        for r in range(1, replicas + 1)
    ]
    if len(jobs) > MAX_JOBS:
        raise ValueError(f"{len(jobs)} jobs; GitHub allows at most {MAX_JOBS} per matrix")
    return {"include": jobs}


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        matrix = build(argv[1], argv[2], argv[3])
    except ValueError as error:
        print(f"eval_matrix: {error}", file=sys.stderr)
        return 2
    print(json.dumps(matrix, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
