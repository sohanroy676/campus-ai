"""Evaluation of Phases 3 to 6 on the small v2 instances (docs/results/phases3-6-*.md).

Three experiments, each written as CSV rows to `--out` (resumable: rows already there are kept):

- `presets`: joint and sequential under the `standard` and the `india` preset (Saturday make-up,
  exams with seating and same-day limits, university exams time-fixed, risk weight). Measures
  cancellations, people moved, exam changes, Saturday make-up classes and validity.
- `risk`: on instances with faults, joint planned on the repair estimate and on its P80, scored
  over 200 sampled repair lengths (seeded) for classes hit again.
- `energy`: each instance at rest (disruption removed), one zone per room at 0.1 kW per seat,
  lead 30 min, flat tariff; the week-wide reassignment with times fixed, cost target.

Run: `uv run python scripts/phases_eval.py --out var/phases-eval.csv --jobs 3`
"""

import argparse
import csv
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from smartcampus.config.model import apply_config, preset
from smartcampus.coordinator.run import Method, plan_with_method
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.energy.model import EnergyPolicy, HourBand, room_zones
from smartcampus.energy.reassign import reassign_rooms
from smartcampus.generator.scenario import load_scenario
from smartcampus.rules.validator import validate
from smartcampus.solver.objective import evaluate
from smartcampus.uncertainty.repair import exposure, robust_problem

FIELDS = (
    "experiment",
    "instance",
    "variant",
    "method",
    "valid",
    "cancellations",
    "people_moved",
    "exam_changes",
    "saturday_makeup",
    "mean_hit",
    "p_any_hit",
    "moved",
    "before",
    "after",
    "seconds",
)


def _exam_changes(
    problem: RecoveryProblem, plan_cancelled: frozenset[str], changed: set[str]
) -> int:
    if problem.exams is None:
        return 0
    return sum(1 for a in problem.exams.classes if a in plan_cancelled or a in changed)


def presets_rows(path: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    base = load_scenario(path)
    for name in ("standard", "india"):
        problem = apply_config(base, preset(name))
        for method in (Method.JOINT, Method.SEQUENTIAL):
            started = time.monotonic()
            plan = plan_with_method(problem, method, 0).plan
            values = evaluate(problem, plan)
            changed = {
                a.activity_id
                for a in plan.assignments
                if (a.room_id, a.start_min)
                != (
                    problem.activity(a.activity_id).room_id,
                    problem.activity(a.activity_id).start_min,
                )
            }
            saturday = sum(1 for a in plan.assignments if a.start_min // 1440 == 5)
            rows.append(
                {
                    "experiment": "presets",
                    "instance": path.stem,
                    "variant": name,
                    "method": method.value,
                    "valid": not validate(problem, plan),
                    "cancellations": len(plan.cancelled),
                    "people_moved": values.people_moved,
                    "exam_changes": _exam_changes(problem, plan.cancelled, changed),
                    "saturday_makeup": saturday,
                    "seconds": round(time.monotonic() - started, 2),
                }
            )
    return rows


def risk_rows(path: Path) -> list[dict[str, object]]:
    nominal = load_scenario(path)
    if not any(f.kind != "maintenance" for f in nominal.faults):
        return []
    rows: list[dict[str, object]] = []
    for label, problem in (("estimate", nominal), ("P80", robust_problem(nominal, 0.8))):
        started = time.monotonic()
        plan = plan_with_method(problem, Method.JOINT, 0).plan
        hit = exposure(problem, plan, 200, 1, estimates=nominal.faults)
        values = evaluate(problem, plan)
        rows.append(
            {
                "experiment": "risk",
                "instance": path.stem,
                "variant": label,
                "method": "joint",
                "valid": not validate(problem, plan),
                "cancellations": len(plan.cancelled),
                "people_moved": values.people_moved,
                "mean_hit": round(hit.mean_hit, 3),
                "p_any_hit": round(hit.p_any_hit, 3),
                "seconds": round(time.monotonic() - started, 2),
            }
        )
    return rows


def energy_rows(path: Path) -> list[dict[str, object]]:
    problem = load_scenario(path)
    rest = problem.model_copy(update={"faults": (), "holds": ()})
    policy = EnergyPolicy(
        zones=room_zones(rest.campus),
        tariff=(HourBand(from_hour=0, to_hour=24, value=8),),
        carbon=(HourBand(from_hour=0, to_hour=24, value=710),),
        max_moves=50,
    )
    started = time.monotonic()
    result = reassign_rooms(rest, policy)
    return [
        {
            "experiment": "energy",
            "instance": path.stem,
            "variant": "room-zones",
            "method": "reassign",
            "valid": True,
            "moved": len(result.moved),
            "before": result.before.cost,
            "after": result.after.cost,
            "seconds": round(time.monotonic() - started, 2),
        }
    ]


EXPERIMENTS = {"presets": presets_rows, "risk": risk_rows, "energy": energy_rows}


def _run(task: tuple[str, str]) -> list[dict[str, object]]:
    experiment, path = task
    return EXPERIMENTS[experiment](Path(path))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenarios", type=Path, default=Path("scenarios/v2"))
    parser.add_argument("--pattern", default="small-*.json")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--experiments", default="presets,risk,energy")
    args = parser.parse_args()
    done: set[tuple[str, str]] = set()
    if args.out.exists():
        with args.out.open(encoding="utf-8") as handle:
            done = {(r["experiment"], r["instance"]) for r in csv.DictReader(handle)}
    else:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("w", encoding="utf-8", newline="") as handle:
            csv.DictWriter(handle, FIELDS).writeheader()
    tasks = [
        (experiment, str(path))
        for experiment in args.experiments.split(",")
        for path in sorted(args.scenarios.glob(args.pattern))
        if (experiment, path.stem) not in done
    ]
    print(f"{len(tasks)} tasks on {platform.processor() or platform.machine()}", flush=True)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for count, rows in enumerate(pool.map(_run, tasks), start=1):
            with args.out.open("a", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, FIELDS)
                for row in rows:
                    writer.writerow(row)
            print(f"done {count}/{len(tasks)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
