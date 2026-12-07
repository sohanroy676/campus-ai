# Phases 3 to 6 evaluation (2026-12-07)

A check of the features built in Phases 3 to 6 on the 75 small instances of `scenarios/v2/`
(loads 50, 75, 90; room, building, hold, power cut and heatwave faults; 5 seeds each). It is a
feature check, not a replacement for the v1.0 and v2 evaluations: one machine, small instances only,
no repeats.

**Read with care.** No officer or facilities interviews have taken place (the user postponed them
for a long time, 2026-12-07). The priority weights 1/3/10, the India preset's exam settings, the
repair-length spread and the energy figures are Claude's assumptions, not validated by a campus.
Energy numbers are model estimates from seat counts, not meter data, and say nothing about real
savings.

## Setup

- Code: commit 4dd59e1 (Phases 3 to 6; the later 27b1cf9 only changes the run summary text).
  Script `scripts/phases_eval.py`, raw rows in [`phases3-6/phases-eval.csv`](phases3-6/phases-eval.csv).
- Machine: cloud container, Intel Xeon @ 2.30 GHz, 3 jobs at once, `num_workers=1`,
  `random_seed=42`, small tier stage limits. 495 runs; every plan passed the validator (R1 to R9).
- Experiments:
  1. **Presets**: joint and sequential under `standard` (v2 objective) and `india` (standard plus
     Saturday make-up, internal tests and semester-end exams with alternate seating, a same-day
     limit of 1, university exams time-fixed).
  2. **Risk** (60 instances with a fault that has a repair length): joint planned on the repair
     estimate and on its P80 (lognormal, median = estimate, spread 0.5), each scored over 200
     sampled repair lengths for classes hit again by an overrun.
  3. **Energy**: each timetable at rest, one zone per room (0.1 kW per seat, 30 min lead, flat
     tariff), the week-wide room reassignment with times fixed and the cost target.

## 1. Presets

| | cancellations (sum) | people moved (median) | exam changes | Saturday make-up | seconds (median / max) |
|---|---:|---:|---:|---:|---:|
| standard, joint | 69 | 544 | 0 | 0 | 3.3 / 41.9 |
| standard, sequential | 169 | 240 | 0 | 0 | 2.3 / 7.3 |
| india, joint | 53 | 576 | 25 | 30 | 4.0 / 48.5 |
| india, sequential | 134 | 290 | 11 | 29 | 3.4 / 9.7 |

Cancellations by load (joint, standard to india): load 50 3 to 3, load 75 15 to 11, load 90 51 to 39.

- Joint still beats sequential under both presets (cancellations first, then people moved):
  58 / 15 / 2 (win / tie / loss) with `standard`, 56 / 18 / 1 with `india`. Sequential moves fewer
  people because it cancels more.
- The `india` preset cancels 23% fewer classes with joint (69 to 53), mostly through Saturday
  make-up on busy weeks (30 classes). On one instance (`small-l90-room-s13`) it cancels one more
  class than `standard`; the cause was not checked (the exam rules or the time limit are likely).
- Exams were respected on every run: no plan broke R3 seating or R9, and no exam went online.
  25 exam changes under joint would each need approval (`exam_change` trigger).

## 2. Uncertain repairs

| plan on | cancellations (sum) | people moved (median) | classes hit again (mean) | P(any hit) (mean) |
|---|---:|---:|---:|---:|
| repair estimate | 66 | 644 | 1.09 | 43% |
| P80 of the repair | 131 | 916 | 0.20 | 13% |

Planning on P80 cut classes hit again on 38 of 60 instances (never worse) but doubled
cancellations (66 to 131) and moved more people. It is a trade-off for the officer, which is why
`risk --quantile` reports both and the default stays the estimate.

## 3. Energy (estimate only)

| load | instances with moves | moves (median) | estimated cost cut (median / max) |
|---|---:|---:|---:|
| 50 | 25 of 25 | 33 | 8.4% / 12.3% |
| 75 | 24 of 25 | 4 | 0.8% / 1.8% |
| 90 | 4 of 25 | 0 | 0.0% / 0.2% |

Room reassignment only helps when rooms are free: on a busy campus there is no smaller or idle room
to move a class to. Every reassignment passed the validator; times never change.

## Threats to validity

- Small instances only, one machine, one run each; large instances vary between runs (see
  `cpu-variation-2026-12-04.md`).
- Generated data: the exam mix, the room risks and the energy zones are synthetic.
- Assumptions stand in for interviews: priority weights 1/3/10, exam same-day limit 1, repair
  spread 0.5, seat-based power. Any of these may change the numbers.
- No multiplicity correction and no significance tests here; the counts describe these 75 instances.
