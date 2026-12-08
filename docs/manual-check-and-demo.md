# Manual check and demo guide

One file to check every feature by hand and to give a demo. No knowledge of the project is
needed: copy each command, then compare with "You should see". Every command and result below was
run on the current code. Numbers marked "about" can differ slightly between computers; the others
must match exactly.

## 0. What this project is (30 seconds)

A simulated campus. When something breaks (an AC fails, a building closes, a power cut), the
system proposes a new plan for the affected classes: which room, which time, which equipment. It
changes as little as possible and never breaks a hard rule (no double-booked room or person,
enough seats, right equipment). A timetabling officer approves or rejects each plan. Nothing here
controls a real building, and all data is synthetic.

Words used below:
- **Scenario**: a JSON file describing a campus, its timetable and a disruption.
- **Method**: how a plan is made. `joint` (the main one, one optimizer for everything), `greedy`,
  `sequential`, `resolve`, `contract_net` (the comparison methods).
- **Plan score**: `C` cancelled classes, `P` people moved, `D` delay (minutes), `K` equipment cost,
  `S` start shift (minutes), `T` tie-break. Lower is better, and C matters most, then P, and so on.
- **Approval**: some plans (for example a move to another building) wait for the officer.

## 1. Setup (once, about 5 minutes)

You need: git, Python 3.12, and [uv](https://docs.astral.sh/uv/) (a Python tool runner).

```
git clone https://github.com/sohanroy676/campus-ai.git
cd campus-ai
uv sync --extra api
```

Run every command below from the `campus-ai` folder. Each starts with `uv run smartcampus`.

Notes:
- If you see `warning: The UV_NATIVE_TLS environment variable is deprecated`, ignore it.
- To start the officer steps (section 4) from a clean state, delete the logs first:
  `rm -f var/campus.db var/inbox.db` (Windows: `del var\campus.db var\inbox.db`).
- Files you create go in `var/`, which git ignores.

## 2. Quick health check (about 2 minutes)

```
uv run pytest tests/unit -q
uv run ruff check .
uv run mypy src
```

You should see: `849 passed` (the number grows as tests are added; there must be no failures),
then `All checks passed!` and `Success: no issues found`. The full suite (`uv run pytest`) takes
about 12 minutes and also runs on GitHub for every pull request.

## 3. The core: recover from one disruption

### 3.1 Run one scenario

```
uv run smartcampus run scenarios/dev/ac-failure.json --method joint
```

The story: AI-Lab-01 loses its air conditioning on Tuesday 10:00 to 14:00.

You should see:
- `3 class(es) to recover`
- `ml-lab: AI-Lab-01 Tue 10:00 -> AI-Lab-02 Tue 09:00` (the lab class moves room and time)
- `equipment: 3 x gpu-01 -> ml-lab, carried Tue 08:30 to Tue 09:00` (its GPUs are carried along)
- `cancellations 0 | people moved 26 | delay (min) 0 | cost 30 | start shift (min) 60`
- `Hard rules R1-R9: all satisfied (independent re-check)`

That last line is the key claim: every plan is re-checked by separate code.

### 3.2 Compare the five methods

```
uv run smartcampus compare scenarios/dev/ac-failure.json
```

You should see a table with one row per method. People moved (`P`): joint 26, sequential 26,
resolve 26, greedy 55, contract_net 55. All have 0 cancellations. This shows joint planning moves
fewer people than greedy.

### 3.3 A repair that takes longer than promised

```
uv run smartcampus cascade scenarios/dev/ac-cascade.json --followups scenarios/dev/ac-cascade-overrun.json
```

You should see a first plan, then a new plan after the overrun event. Saved example output:
`docs/results/cascade-demo-2026-10-30.txt`.

### 3.4 Make your own scenario

```
uv run smartcampus generate --size small --load 50 --severity room --seed 1 --out var/gen
```

You should see `Scenario: var/gen/small-l50-room-s1.json (161 classes)`. Then run it with
`uv run smartcampus run var/gen/small-l50-room-s1.json --method joint`. Sizes: small, medium,
large. Severity: room, building, hold. The same seed always gives the same file.

## 4. The officer workflow (about 5 minutes)

First delete old logs: `rm -f var/campus.db var/inbox.db`. Use this scenario in every command:
`scenarios/frozen/small-l75-room-s2.json` (an AC failure on Friday at 10:30, 246 classes).

Step by step:

1. Start the incident. A plan is proposed but needs approval because it moves a class to another
   building.
   ```
   uv run smartcampus incident scenarios/frozen/small-l75-room-s2.json
   ```
   You should see `Plan: C 0  P 38 ...`, a "What it costs" card (`2 classes changed, 38 people`)
   and `Waiting for approval as proposal 1 (cross_building).`
2. Ask what would happen if the repair runs late, without changing anything:
   ```
   uv run smartcampus whatif scenarios/frozen/small-l75-room-s2.json docs/examples/overrun.json --db var/campus.db
   ```
   You should see `What-if (nothing written):` and `4 classes changed, 84 people`.
3. Reject plan 1:
   ```
   uv run smartcampus reject 1 --by "Officer A" --reason "check overrun"
   ```
   You should see `Proposal 1 rejected by Officer A.`
4. Log the overrun and get a new proposal:
   ```
   uv run smartcampus event scenarios/frozen/small-l75-room-s2.json docs/examples/overrun.json
   ```
   You should see `Waiting for approval as proposal 2 (cross_building, late_change).`
5. Approve it:
   ```
   uv run smartcampus approve 2 --by "Officer A"
   ```
   You should see `Proposal 2 approved by Officer A and applied.`
6. See what one student cohort is told:
   ```
   uv run smartcampus inbox --role cohort:coh-005
   ```
   You should see `act-0236 moves to B2-lab-01 at Fri 11:00` and `pending proposals: none`.
7. See how fairly the changes are spread:
   ```
   uv run smartcampus fairness scenarios/frozen/small-l75-room-s2.json
   ```
   You should see `Moves this week: 4` and one row per cohort.

Other officer options (try if time allows):
- Keep a class where it is: add `--lock CLASS_ID` to `incident`, `replan` or `whatif`.
- See several plans side by side: `smartcampus replan SCENARIO --method joint --method greedy`.
- See a campus configuration: `uv run smartcampus config standard` (shows its name, hash and
  whether priority is on). More detail: `docs/phase1.md`.

## 5. Features added in each phase

For each, run the command and compare. Details are in the file named in the heading.

### 5.1 Priority, make-up slots, online fallback (`docs/phase2.md`)

```
uv run smartcampus run scenarios/v2/small-l75-heatwave-s7.json --config standard
```

The story: a heatwave takes out air conditioning across campus. You should see `cancellations 0`,
`people moved 702` (about) and `Hard rules R1-R9: all satisfied`. With `--config standard`,
important classes (labs, final years and so on) are protected first, and a class that cannot fit
may take a make-up slot before it is cancelled.

### 5.2 Your own calendar and your own timetable (`docs/phase3.md`)

Import a timetable from spreadsheets (CSV files):
```
uv run smartcampus import csv docs/examples/import --out var/campus.json
```
You should see `no data-quality problems found` and `Scenario: var/campus.json (8 classes, 6 rooms, 4 cohorts)`.

Import from a calendar file (iCal):
```
uv run smartcampus import ical docs/examples/import/timetable.ics --campus docs/examples/import --out var/ical.json
```
You should see `Scenario: var/ical.json (3 classes, 6 rooms, 4 cohorts)`.

The importer refuses a timetable that already breaks a rule (a double-booked room, an overfull
room) and tells you the file and line.

### 5.3 Exams (`docs/phase4.md`)

```
uv run smartcampus run scenarios/v2/small-l75-room-s6.json --config india
```

The `india` preset has exam rules (seating, at most one exam a day per cohort, invigilators,
university exams keep their time) and Saturday make-up slots. You should see `cancellations 0`
and `Hard rules R1-R9: all satisfied`.

### 5.4 Uncertain repair times (`docs/phase6.md`)

```
uv run smartcampus risk scenarios/v2/small-l75-room-s6.json --quantile 0.8 --samples 50
```

You should see two rows. The plan made on the estimate: 595 people moved and a 60% (about) chance
that a longer repair hits classes again. The plan made on a cautious (80th percentile) repair
length: 739 people moved and 0% chance. The officer chooses.

### 5.5 Which rooms are likely to fail (`docs/phase6.md`)

```
uv run smartcampus room-risk scenarios/dev/ac-failure.json docs/examples/maintenance/assets.csv --out var/with-risk.json
```

You should see a list such as `AI-Lab-01  7% chance of a failure in 7 days`.

### 5.6 Maintenance in idle slots (`docs/phase6.md`)

```
uv run smartcampus maintain scenarios/dev/ac-failure.json docs/examples/maintenance/jobs.csv --crews 1 --out var/with-jobs.json
```

You should see three jobs placed, for example `service-ac-lab01  AI-Lab-01  Tue 14:00 for 90 min`.

### 5.7 Energy advice (`docs/phase5.md`)

```
uv run smartcampus energy scenarios/dev/ac-failure.json --config docs/examples/energy/campus.toml --reassign
```

You should see `78.0 kWh, cost 585.00` before, a zone table, `data-lecture: Lec-A1 -> Lec-B1`,
and `73.7 kWh, cost 552.50` after. These are estimates from configured numbers, not meter data.
The system only advises; it never controls a building.

## 6. The evaluation (how we know joint planning is better)

Quick version, on one small test instance (about 10 seconds):

```
uv run smartcampus eval scenarios/smoke/ --methods greedy,joint --pattern "small-*-s201.json" --out var/evalout
```

You should see `2 run(s); report: var/evalout/report.md` and a plan for greedy and joint. Open
`var/evalout/report.md` to read the tables.

The full results were run on GitHub (they take many hours) and are saved:
- `docs/results/v1.0-evaluation-2026-12-04.md`: 405 instances, 5 methods, every one got a plan.
  Joint against sequential: 288 wins, 112 ties, 5 losses.
- `docs/results/v2-evaluation-2026-12-05.md`: joint 162 wins, 57 ties, 6 losses. Priority removed
  critical cancellations (10 to 0) but cancelled 84 more normal classes.
- `docs/results/phases3-6-evaluation-2026-12-07.md`: checks of the later phases.

All results use synthetic campuses only. They say nothing about a real campus.

## 7. The demo (about 5 minutes, with the dashboard)

Start it:
```
uv run smartcampus demo
```
Open http://127.0.0.1:8000/ in a browser. Stop it with Ctrl+C. (Port busy? add `--port 8080`.)
If the page does not load, use the fallback in section 8.

Script, with what to say:

1. **Show the campus.** "These are rooms, labs and equipment. The GPU pool is in AI-Lab-01. This is
   Tuesday's timetable."
2. **Break something.** The incident form is filled in (AC failure in AI-Lab-01, Tue 10:00 to
   14:00). Click **Inject incident**. AI-Lab-01 turns red and `ml-lab` is outlined.
3. **Watch the agents.** In Agent Activity: "Room agents find rooms that fit, the equipment agent
   books three GPUs, each planner reports, and the rule checker re-checks every plan."
4. **Compare plans.** In Solution Comparison: "Joint moves 26 people. Greedy moves 55." Hover the
   classes-changed cell to show the "what it costs" card. Click the joint row to preview it.
5. **Apply.** Click **Apply** on joint. `ml-lab` shows in AI-Lab-02 at 09:00 and the GPUs are on
   loan. The Inbox panel shows who is notified.
6. **Optional, a cascade.** Switch scenario to `ac-cascade`. Report a repair overrun (reported
   12:00, new end 16:00). The system re-plans from the applied state.
7. **A bigger week.** Switch to `generated-small`: joint moves 38 people, greedy 109.

Closing line: "Every plan passes the same rule checker, the officer decides, nothing touches a real
building, and the results are measured on 2,000+ synthetic runs."

More on the dashboard: `docs/demo.md`.

## 8. If something goes wrong

- `uv: command not found`: install uv from https://docs.astral.sh/uv/ and open a new terminal.
- Wrong Python: the project needs Python 3.12 (uv fetches it itself with `uv sync`).
- Officer steps show old data or an odd error: delete the logs (`rm -f var/campus.db var/inbox.db`)
  and start again from step 1.
- Dashboard will not start: run `uv sync --extra api` again; use another `--port`.
- Demo fallback with no dashboard: run sections 3.1 and 3.2 (30 seconds), then show the saved
  picture `docs/images/demo-dashboard.png`.
- A number differs slightly in sections 5.1, 5.3 or 5.4: the solver stops at time limits, so big
  scenarios can differ a little between computers. Small scenarios in sections 3 and 4 must match
  exactly.

## 9. Where to read more

- `README.md`: overview and architecture.
- `docs/model-spec.md`: the rules R1 to R9 and the objective.
- `docs/adr/`: why each design choice was made.
- `ROADMAP.md`: what is done and what is next (officer and facilities interviews, then a shadow
  pilot with real data).
- `docs/interviews/README.md`: the interview script and review pack for a timetabling officer.
