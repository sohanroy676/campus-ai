# Evaluation report

225 instances, 450 runs. Lower is better on every metric.

Code: fb268a0de223; generator version: 2; workers and seed per run are in results.jsonl.

## All instances

**Plan rate**

| method | with a plan | run | rate |
|---|---|---|---|
| greedy | 225 | 225 | 100.0% |
| joint | 225 | 225 | 100.0% |

**Median (IQR) per metric, on each method's own solved instances**

| method | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|
| greedy | 0 (0 to 3) | 1013 (327 to 2509) | 90 (0 to 960) | 0 (0 to 0) | 90 (0 to 1140) | 6002 (1048 to 14106) |
| joint | 0 (0 to 0) | 544 (176 to 1975) | 210 (0 to 1620) | 0 (0 to 25) | 360 (30 to 2070) | 5069 (1027 to 15091) |

**Time limits and start plan (runs)**

| method | stopped at a time limit | final plan no better than the greedy start plan |
|---|---|---|
| greedy | 0 of 225 | 225 of 225 |
| joint | 95 of 225 | 28 of 225 |

**Planning time in seconds, median (IQR), solved instances**

| method | stage seconds (tier) | wall time total | start plan | after start plan |
|---|---|---|---|---|
| greedy | - | 2.30147 (0.677829 to 12.6377) | 0 (0 to 0) | 2.30147 (0.677829 to 12.6377) |
| joint | 90 (30 to 180) | 29.626 (4.219 to 93.8203) | 2.29598 (0.679043 to 12.6491) | 25.3068 (2.96248 to 78.8068) |

**Secondary: the other comparisons, instances both solved (median paired difference, negative favours joint; Holm over the whole secondary family, this table and the next)**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 225 | 197 / 24 / 4 | 0, wins 40%, p=7.91e-17, Holm p=7.91e-16 (91 differ) | -150, wins 64%, p=9.54e-07, Holm p=5.73e-06 (200 differ) | 0, wins 14%, p=1.57e-13, Holm p=1.26e-12 (141 differ) | 0, wins 10%, p=3.11e-06, Holm p=1.24e-05 (74 differ) | 90, wins 11%, p=2.96e-19, Holm p=3.55e-18 (163 differ) | 0, wins 47%, p=0.265, Holm p=0.531 (198 differ) |

**Secondary sensitivity: all instances, no-plan scored as cancel-everything and counted as a loss**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 225 | 197 / 24 / 4 | 0, wins 40%, p=7.91e-17, Holm p=7.91e-16 (91 differ) | -150, wins 64%, p=9.54e-07, Holm p=5.73e-06 (200 differ) | 0, wins 14%, p=1.57e-13, Holm p=1.26e-12 (141 differ) | 0, wins 10%, p=3.11e-06, Holm p=1.24e-05 (74 differ) | 90, wins 11%, p=2.96e-19, Holm p=3.55e-18 (163 differ) | 0, wins 47%, p=0.265, Holm p=0.531 (198 differ) |

## Size small

**Plan rate**

| method | with a plan | run | rate |
|---|---|---|---|
| greedy | 75 | 75 | 100.0% |
| joint | 75 | 75 | 100.0% |

**Median (IQR) per metric, on each method's own solved instances**

| method | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|
| greedy | 1 (0 to 3) | 512 (159 to 1295) | 150 (0 to 1050) | 0 (0 to 0) | 150 (30 to 1215) | 3011 (1003.5 to 7037.5) |
| joint | 0 (0 to 1) | 348 (154 to 763.5) | 300 (0 to 1395) | 0 (0 to 25) | 390 (60 to 1665) | 2014 (1005 to 8543) |

**Time limits and start plan (runs)**

| method | stopped at a time limit | final plan no better than the greedy start plan |
|---|---|---|
| greedy | 0 of 75 | 75 of 75 |
| joint | 20 of 75 | 11 of 75 |

**Planning time in seconds, median (IQR), solved instances**

| method | stage seconds (tier) | wall time total | start plan | after start plan |
|---|---|---|---|---|
| greedy | - | 0.623567 (0.164668 to 2.19253) | 0 (0 to 0) | 0.623567 (0.164668 to 2.19253) |
| joint | 30 (30 to 30) | 2.44552 (1.41202 to 12.3966) | 0.621585 (0.165827 to 2.19351) | 1.78675 (0.908654 to 10.4805) |

**Secondary: the other comparisons, instances both solved (median paired difference, negative favours joint; Holm over the whole secondary family, this table and the next)**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 75 | 64 / 11 / 0 | 0, wins 48%, p=1.34e-07, Holm p=1.61e-06 (36 differ) | -55, wins 53%, p=0.0463, Holm p=0.185 (63 differ) | 0, wins 24%, p=0.00125, Holm p=0.01 (52 differ) | 0, wins 8%, p=0.00268, Holm p=0.0161 (24 differ) | 60, wins 16%, p=3.99e-06, Holm p=3.99e-05 (56 differ) | 0, wins 36%, p=0.146, Holm p=0.292 (61 differ) |

**Secondary sensitivity: all instances, no-plan scored as cancel-everything and counted as a loss**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 75 | 64 / 11 / 0 | 0, wins 48%, p=1.34e-07, Holm p=1.61e-06 (36 differ) | -55, wins 53%, p=0.0463, Holm p=0.185 (63 differ) | 0, wins 24%, p=0.00125, Holm p=0.01 (52 differ) | 0, wins 8%, p=0.00268, Holm p=0.0161 (24 differ) | 60, wins 16%, p=3.99e-06, Holm p=3.99e-05 (56 differ) | 0, wins 36%, p=0.146, Holm p=0.292 (61 differ) |

## Size medium

**Plan rate**

| method | with a plan | run | rate |
|---|---|---|---|
| greedy | 75 | 75 | 100.0% |
| joint | 75 | 75 | 100.0% |

**Median (IQR) per metric, on each method's own solved instances**

| method | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|
| greedy | 1 (0 to 4) | 1062 (513 to 3347) | 150 (0 to 1335) | 0 (0 to 10) | 180 (0 to 1575) | 6105 (2043.5 to 17847) |
| joint | 0 (0 to 0.5) | 651 (216.5 to 1942) | 150 (0 to 2025) | 0 (0 to 20) | 270 (60 to 2700) | 6041 (1064 to 20212) |

**Time limits and start plan (runs)**

| method | stopped at a time limit | final plan no better than the greedy start plan |
|---|---|---|
| greedy | 0 of 75 | 75 of 75 |
| joint | 36 of 75 | 4 of 75 |

**Planning time in seconds, median (IQR), solved instances**

| method | stage seconds (tier) | wall time total | start plan | after start plan |
|---|---|---|---|---|
| greedy | - | 3.21068 (0.836038 to 20.9666) | 0 (0 to 0) | 3.21068 (0.836038 to 20.9666) |
| joint | 90 (90 to 90) | 38.5662 (8.93751 to 91.6391) | 3.17994 (0.831352 to 20.8785) | 35.1142 (8.32197 to 65.1808) |

**Secondary: the other comparisons, instances both solved (median paired difference, negative favours joint; Holm over the whole secondary family, this table and the next)**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 75 | 71 / 4 / 0 | 0, wins 43%, p=6.76e-07, Holm p=6.76e-06 (32 differ) | -288, wins 80%, p=7.05e-06, Holm p=5.64e-05 (71 differ) | 60, wins 15%, p=1.12e-05, Holm p=6.7e-05 (51 differ) | 0, wins 16%, p=0.0555, Holm p=0.222 (28 differ) | 90, wins 11%, p=2.77e-07, Holm p=3.33e-06 (57 differ) | -5, wins 56%, p=0.966, Holm p=1 (71 differ) |

**Secondary sensitivity: all instances, no-plan scored as cancel-everything and counted as a loss**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 75 | 71 / 4 / 0 | 0, wins 43%, p=6.76e-07, Holm p=6.76e-06 (32 differ) | -288, wins 80%, p=7.05e-06, Holm p=5.64e-05 (71 differ) | 60, wins 15%, p=1.12e-05, Holm p=6.7e-05 (51 differ) | 0, wins 16%, p=0.0555, Holm p=0.222 (28 differ) | 90, wins 11%, p=2.77e-07, Holm p=3.33e-06 (57 differ) | -5, wins 56%, p=0.966, Holm p=1 (71 differ) |

## Size large

**Plan rate**

| method | with a plan | run | rate |
|---|---|---|---|
| greedy | 75 | 75 | 100.0% |
| joint | 75 | 75 | 100.0% |

**Median (IQR) per metric, on each method's own solved instances**

| method | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|
| greedy | 0 (0 to 2) | 1468 (563 to 2913) | 30 (0 to 555) | 0 (0 to 0) | 30 (0 to 585) | 11372 (2707.5 to 23572) |
| joint | 0 (0 to 0) | 815 (224.5 to 3403) | 150 (0 to 1245) | 0 (0 to 25) | 210 (0 to 2190) | 9722 (2051.5 to 28530) |

**Time limits and start plan (runs)**

| method | stopped at a time limit | final plan no better than the greedy start plan |
|---|---|---|
| greedy | 0 of 75 | 75 of 75 |
| joint | 39 of 75 | 13 of 75 |

**Planning time in seconds, median (IQR), solved instances**

| method | stage seconds (tier) | wall time total | start plan | after start plan |
|---|---|---|---|---|
| greedy | - | 4.73315 (2.21864 to 30.8198) | 0 (0 to 0) | 4.73315 (2.21864 to 30.8198) |
| joint | 180 (180 to 180) | 106.925 (41.4086 to 184.181) | 4.78705 (2.23563 to 30.4247) | 89.367 (39.2715 to 150.646) |

**Secondary: the other comparisons, instances both solved (median paired difference, negative favours joint; Holm over the whole secondary family, this table and the next)**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 75 | 62 / 9 / 4 | 0, wins 31%, p=2.54e-05, Holm p=0.000203 (23 differ) | -141, wins 60%, p=0.0887, Holm p=0.355 (66 differ) | 0, wins 3%, p=5.54e-07, Holm p=5.54e-06 (38 differ) | 0, wins 7%, p=0.00214, Holm p=0.0128 (22 differ) | 150, wins 5%, p=8.66e-09, Holm p=1.04e-07 (50 differ) | 0, wins 48%, p=0.517, Holm p=1 (66 differ) |

**Secondary sensitivity: all instances, no-plan scored as cancel-everything and counted as a loss**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 75 | 62 / 9 / 4 | 0, wins 31%, p=2.54e-05, Holm p=0.000203 (23 differ) | -141, wins 60%, p=0.0887, Holm p=0.355 (66 differ) | 0, wins 3%, p=5.54e-07, Holm p=5.54e-06 (38 differ) | 0, wins 7%, p=0.00214, Holm p=0.0128 (22 differ) | 150, wins 5%, p=8.66e-09, Holm p=1.04e-07 (50 differ) | 0, wins 48%, p=0.517, Holm p=1 (66 differ) |

## Priority and fallback

Totals over each method's solved runs. Stage C above is a weighted count when priority is on; these are plain class counts.

| method | cancelled tier 0 | cancelled tier 1 | cancelled tier 2 | make-up slots | online |
|---|---|---|---|---|---|
| greedy | 182 | 265 | 30 | 40 | 0 |
| joint | 79 | 108 | 10 | 108 | 0 |

## Machines

Runs per CPU model; wall time in seconds is the median over solved runs. Sizes are not spread evenly over CPUs, so compare times within a size.

| CPU | instances | runs | stopped at a time limit | greedy wall time | joint wall time |
|---|---|---|---|---|---|
| AMD EPYC 7763 64-Core Processor | 75 | 150 | 38 | 4.6 | 35.4 |
| AMD EPYC 9V45 96-Core Processor | 15 | 30 | 12 | 6.7 | 105.3 |
| AMD EPYC 9V74 80-Core Processor | 45 | 90 | 18 | 2.3 | 24.1 |
| INTEL(R) XEON(R) PLATINUM 8573C | 45 | 90 | 14 | 1.2 | 21.9 |
| Intel(R) Xeon(R) 6975P-C | 45 | 90 | 13 | 1.6 | 18.4 |

## Threats to validity

- Instances are synthetic and generated by one seeded generator; results say nothing about real campuses.
- Solver stages that hit their time limit return the best solution found, not a proven optimum; time tiers differ by size, so times are only comparable within a size. The limit-hit counts show how often that happened.
- Methods are given equal optimisation seconds per size tier after a shared greedy start plan. Wall time differs: joint costs up to 402 s on large instances against 192 s for greedy, so its gains are bought with roughly twice the compute. Stages stop at wall-clock limits, so plans on the largest instances can depend on CPU speed; every run used one worker and had its machine to itself. Shards ran on GitHub-hosted runners, which may have different CPU models; the Machines section counts runs per CPU model. A separate check ran the smoke instances and three slow large ones six times each: joint and sequential were identical on every smoke instance, but on large load-90 instances that stop at a time limit, people moved (P) varied by up to 33% between runs and sequential's cancellations by 1, also on one CPU model (docs/results/cpu-variation-2026-12-04.md). Differences between methods smaller than that on large instances are within run-to-run noise.
- The primary comparison is joint against sequential on the lexicographic order (win / tie / loss) with paired Wilcoxon tests on C and P, Holm-adjusted over those two. Every other test is secondary and Holm-adjusted as one family (per section); p-values are descriptive and differences of zero are dropped by the test.
- A method without a plan is a solver limit, not a property of the instance; the sensitivity view scores it as the cancel-everything plan and counts it as a loss.
- Re-solve is given the same complete greedy start-plan hint as joint; the hint only guides its search and its objective (no P, D, S stages) is what defines it, so a re-solve that ends no better than the start plan is a search limit, not a different objective.
- Contract-net's wall-clock limit (the size tier's total solver seconds) starts after its initial auction, which equals greedy; on large instances the rounds it completes depend on CPU speed.
