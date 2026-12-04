# CPU-variation test (ADR 0012), 2026-12-04

Not a result of the evaluation: a check, run in GitHub Actions from `bench/eval`, of how much the
same instance differs between repeated runs on hosted runners, whose CPU models differ. Each job
ran all five methods on one instance with `num_workers=1`, `random_seed=42`, on its own runner.
Analysis: `scripts/variation.py` over the base64 results printed in the job logs.

## Rule fixed before the test (final plan, Phase 0 step 3)
Wall-clock limits are accepted if at most 1 of the 23 instances differs in C (cancellations) or P
(people moved) for joint or sequential across 6 replicas, no run ends without a plan, and at least
2 CPU models are seen.

## Runs
| set | instances | replicas | runs | CPU models |
|---|---|---|---|---|
| smoke, seeds 201 to 220 (10 small, 8 medium, 2 large) | 20 | 6 | 600 | 7 |
| large load 90 building, seeds 1 to 3 (`scenarios/frozen/`) | 3 | 6 | 90 | 5 |

CPU models seen: AMD EPYC 7763, 9V45, 9V74; Intel Xeon Platinum 8370C, 8573C, 6973P-C, 6975P-C.
No run ended without a plan.

## Smoke set: no variation in the two compared methods
No instance differed in C or P for joint or sequential. Other pairs: re-solve's P differed on 4
instances (re-solve has no P stage, so its P is whatever the first solution found has);
joint produced 2 different plans with the same C and P on `medium-l50-building-s218`; none of
contract-net's differed in C or P.

## Large instances: variation, on one CPU model as well
| instance | method | C over 6 runs | P over 6 runs |
|---|---|---|---|
| large-l90-building-s1 | joint, sequential | same | same |
| large-l90-building-s2 | joint | 0 | 8097 to 8408 (3.8%) |
| large-l90-building-s3 | joint | 4 | 3984 to 5284 (33%) |
| large-l90-building-s3 | sequential | 7 to 8 | 7455 to 7782 |

Every one of these runs stopped at a solver time limit. The spread is not only between CPU models:
three runs on Intel Xeon 6975P-C gave P 4023, 5207 and 4023 on `large-l90-building-s3`.

## Verdict
The rule fails: 2 of 23 instances differ (`large-l90-building-s2` and `-s3`), against at most 1
allowed. The cause is run-to-run timing noise at the time limit on the largest, most loaded
instances, not a particular CPU model.

Decision (ADR 0012 update): keep wall-clock limits and report the variation, rather than switch to
deterministic limits. Deterministic limits would change `solve()` and every frozen result, and
the plan's quality gate for them (no loss of solution quality, identical results across CPUs)
was not tested. The size of the effect is small against the differences being studied: on these
instances joint's C was 0 and 4 against sequential's 6 and 7 to 8, which no replica reverses.
