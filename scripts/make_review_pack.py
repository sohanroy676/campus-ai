"""Write the officer plan-review pack (docs/interviews/plan-review-pack.md).

Five recovery plans from the joint method, each with what happened, what the plan changes, the
"what it costs" card and the approval triggers, followed by the questions to ask. Plans come from
`plan_with_method` like everywhere else; nothing is written to any log.

    uv run python scripts/make_review_pack.py
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path

from smartcampus.config.model import preset
from smartcampus.coordinator.approval import triggers
from smartcampus.coordinator.run import Method, plan_with_method
from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import format_minute
from smartcampus.generator.scenario import load_scenario
from smartcampus.impact.derive import assess
from smartcampus.reporting.cost_card import cost_card, format_cost_card
from smartcampus.solver.objective import is_changed, priority_tier

ROOT = Path(__file__).parents[1]
OUT = ROOT / "docs" / "interviews" / "plan-review-pack.md"
TIERS = ("normal", "high", "critical")


@dataclass(frozen=True)
class Case:
    title: str
    scenario: str  # path from the repository root
    why: str  # what the case shows the officer


CASES = (
    Case(
        "A lab loses its air conditioning",
        "scenarios/dev/ac-failure.json",
        "The demo case: one room out for a morning, labs that need its equipment.",
    ),
    Case(
        "A whole building is closed",
        "scenarios/frozen/small-l50-building-s2.json",
        "Many classes at once; some must change building.",
    ),
    Case(
        "A heatwave takes out air conditioning across campus",
        "scenarios/v2/small-l75-heatwave-s7.json",
        "Generator v2 with the standard preset: priority by kind and year, make-up slots.",
    ),
    Case(
        "A power cut in one building, some rooms on generator backup",
        "scenarios/v2/small-l90-power_cut-s11.json",
        "A busy timetable (load 90) where backed rooms stay usable.",
    ),
    Case(
        "A safety hold on a room for the whole day",
        "scenarios/v2/small-l50-hold-s1.json",
        "A long closure inside a quieter week.",
    ),
)

QUESTIONS = (
    "Would you approve this plan as it is? (yes / yes with changes / no)",
    "What would you change first, and why?",
    "Is anything here not allowed on your campus that the plan does anyway?",
    "Who must hear about these changes, and how early?",
    "Which classes should never move (locked), and which matter most (priority)?",
    "How useful is this plan compared with what you do today? (1 = worse, 5 = much better)",
)


def _commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short=12", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return out.stdout.strip()


def _disruptions(problem: RecoveryProblem) -> list[str]:
    lines = []
    for f in problem.faults:
        start, end = format_minute(f.interval.start), format_minute(f.interval.end)
        lines.append(f"- {f.kind.replace('_', ' ')} in {f.room_id}, {start} to {end[4:]}")
    for h in problem.holds:
        start, end = format_minute(h.interval.start), format_minute(h.interval.end)
        lines.append(f"- safety hold on {h.target_kind} {h.target_id}, {start} to {end[4:]}")
    return lines


def _changes(problem: RecoveryProblem, plan: Plan) -> list[str]:
    placed = {a.activity_id: a for a in plan.assignments}
    rows = []
    for activity_id in sorted(problem.movable_activity_ids):
        a = problem.activity(activity_id)
        people = problem.cohort(a.cohort_id).size + len(a.faculty_ids)
        tier = TIERS[priority_tier(problem, a)]
        before = f"{a.room_id}, {format_minute(a.start_min)}"
        if activity_id in plan.cancelled:
            after = "**cancelled**"
        elif activity_id in plan.online:
            after = "online, same time"
        elif (asg := placed.get(activity_id)) is not None:
            if not is_changed(a, asg.room_id, asg.start_min):
                continue
            after = f"{asg.room_id}, {format_minute(asg.start_min)}"
        else:
            continue
        kind = a.kind or "-"
        rows.append(f"| {a.id} | {kind} | {tier} | {people} | {before} | {after} |")
    return rows


def _case(number: int, case: Case) -> list[str]:
    problem = load_scenario(ROOT / case.scenario)
    planned = plan_with_method(problem, Method.JOINT, 0)
    plan = planned.plan
    fired = triggers(problem, plan, preset("v1.0").approval)
    impact = assess(problem)
    lines = [
        f"## Plan {number}: {case.title}",
        "",
        f"{case.why} Scenario `{case.scenario}`; plan made at "
        f"{format_minute(problem.plan_time_min)}.",
        "",
        "What happened:",
        "",
        *_disruptions(problem),
        "",
        f"Classes hit: {len(impact.affected)}. Classes the plan may move: "
        f"{len(problem.movable_activity_ids)}.",
        "",
    ]
    rows = _changes(problem, plan)
    if rows:
        lines += [
            "| class | kind | priority | people | before | after |",
            "|---|---|---|---|---|---|",
            *rows,
            "",
        ]
    else:
        lines += ["The plan changes no class.", ""]
    if plan.moves:
        lines += ["Equipment carried between rooms:", ""]
        lines += [
            f"- {m.units} unit(s) of `{m.pool_id}` for {m.activity_id}, "
            f"{format_minute(m.start_min)} to {format_minute(m.end_min)[4:]}"
            for m in plan.moves
        ]
        lines.append("")
    card = format_cost_card(cost_card(problem, plan))
    lines += [f"**{card[0]}**", "", *[f"- {line.strip()}" for line in card[1:]], ""]
    needs = ", ".join(t.value.replace("_", " ") for t in fired) or "none (applied at once)"
    lines += [f"Approval needed for: {needs}.", "", "Questions:", ""]
    lines += [f"{i}. {q}" for i, q in enumerate(QUESTIONS, 1)]
    lines += ["", "Notes:", "", "&nbsp;", ""]
    return lines


def main() -> None:
    lines = [
        "# Plan review pack: five recovery plans for a timetabling officer",
        "",
        "Each plan was made by the joint method (one CP-SAT model for rooms, equipment and "
        "timing) on a synthetic campus; every plan passes the hard rules R1 to R8. Times are "
        "simulated weekdays, 08:00 to 18:00 in 30-minute slots. Please read each plan as if it "
        "were proposed for your campus this morning, answer the questions, and say anything that "
        "looks wrong. Record answers in `feedback-template.md`.",
        "",
        f"Generated by `scripts/make_review_pack.py` at commit {_commit()}. Plans under wall-clock "
        "limits can differ slightly between machines.",
        "",
    ]
    for number, case in enumerate(CASES, 1):
        lines += _case(number, case)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
