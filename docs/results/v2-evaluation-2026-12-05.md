# v2 evaluation and the Phase 2 gate (2026-12-05)

Phase 2 (ADRs 0015 to 0017) ends at this gate: on the v2 set, do high-priority cancellations fall
against the flat-priority twin at little cost to other classes, and does joint still beat
sequential? Both runs were in GitHub Actions (ADR 0012), 15 jobs each, from branch `bench/v2`.
Results are on synthetic instances only and are not claims about real campuses.

| run | set | methods | records | run id | code |
|---|---|---|---|---|---|
| weighted | `scenarios/v2/` (225) | all five | 1,125 | 47469839213 | `fdce785` |
| flat | `scenarios/v2-flat/` (225) | greedy, joint | 450 | 47487190072 | `fb268a0` |

The flat run is a repeat: the first flat run (47469885584) recorded no tier counts, because
priority is off there. PR #22 counts flat runs by their weighted twin's tiers; planning code is
the same in both commits. Files: [`v2/weighted/`](v2/weighted/) and [`v2/flat/`](v2/flat/)
(`results.jsonl`, `report.md` with the full tables, `merge.json` with shard and CPU per instance).

## Results

- **Every method returned a plan on all 225 instances** in both runs; every plan passed the
  validator.
- **Primary, joint against sequential** (lexicographic C, P, D, K, S, T with priority weights):
  162 wins, 57 ties, 6 losses. Cancellations (weighted C): median paired difference -1, Holm p
  1.8e-19 (120 instances differ). People moved (weighted P): no difference (median 0, Holm p
  0.44). By size: small 59 / 15 / 1, medium 54 / 19 / 2, large 49 / 23 / 3. By severity, joint
  never lost on room or building and lost at most 3 on any other.
- **Plain cancellations per tier** (sum over the 225 instances, classes not weights):

  | method | run | normal (tier 0) | high (tier 1) | critical (tier 2) | total | make-up slots |
  |---|---|---|---|---|---|---|
  | joint | flat | 79 | 108 | 10 | 197 | 108 |
  | joint | weighted | 163 | 60 | 0 | 223 | 92 |
  | greedy | flat | 182 | 265 | 30 | 477 | 40 |
  | greedy | weighted | 348 | 162 | 0 | 510 | 60 |
  | sequential | weighted | 321 | 234 | 1 | 556 | 57 |

- **Priority against flat, joint, paired by instance**: high and critical cancellations fell by
  58 (fewer on 30 instances, more on 2; Wilcoxon p 8e-6); normal cancellations rose by 84 (more
  on 35, fewer on 3; p 1e-6); total cancellations rose by 26 (13%; more on 19, fewer on 8; p
  0.04). Critical cancellations went from 10 to 0. Greedy shows the same trade (high -133,
  normal +166, total +33).
- Online teaching was never used: the v2 objective leaves online off (as the `standard` preset
  does), so the ladder ends at make-up slots.

## The gate

- **High-priority cancellations fall: met.** Joint cancels no critical class and 44% fewer high
  ones than when priority is off.
- **At little cost to other classes: not met as configured.** Each high or critical class saved
  costs about 1.4 normal classes cancelled, so total cancellations rise 13%. This is what the
  weights ask for: with weights 1, 3 and 10, losing up to three normal classes to save one high
  class is a better score. The trade is a campus choice, not a defect; lower weights (for
  example 1, 2, 4) would trade less. Whether a campus wants it is a question for the officer
  interviews (`docs/interviews/`), and the weights should be set from their answers.
- **Joint still beats sequential: met.** 162 / 57 / 6, close to v1.0's 288 / 112 / 5 over 405
  instances, with the same pattern (fewer cancellations, people moved not different).

Phase 2 is accepted with the priority weights marked provisional until the interviews.

## Things to know

- **Re-solve beats joint on cancellations on 16 instances** (Holm p 0.004), and joint loses to
  re-solve lexicographically on 18. Re-solve skips stages P, D and S and gives their time to C;
  joint stopped at a time limit on 90 of 225 runs. Joint still wins 193 of 225 against re-solve.
- Joint hit a stage time limit on 90 of 225 runs. Make-up options add variables;
  the time tiers held (no no-plan), but plans at a limit can vary between CPUs (see the
  `Machines` table in each report and `cpu-variation-2026-12-04.md`).
- v2 numbers are not comparable with v1.0: objective, disruptions and timetables differ.
