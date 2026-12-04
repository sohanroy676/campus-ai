# Evaluation report

405 instances, 2025 runs. Lower is better on every metric.

Code: 69f987087fff; generator version: 1; workers and seed per run are in results.jsonl.

## All instances

**Plan rate**

| method | with a plan | run | rate |
|---|---|---|---|
| greedy | 405 | 405 | 100.0% |
| contract_net | 405 | 405 | 100.0% |
| sequential | 405 | 405 | 100.0% |
| resolve | 405 | 405 | 100.0% |
| joint | 405 | 405 | 100.0% |

**Median (IQR) per metric, on each method's own solved instances**

| method | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|
| greedy | 0 (0 to 1) | 193 (65 to 553) | 0 (0 to 210) | 0 (0 to 0) | 30 (0 to 360) | 2259 (1009 to 9089) |
| contract_net | 0 (0 to 1) | 188 (60 to 540) | 0 (0 to 150) | 0 (0 to 0) | 30 (0 to 300) | 2187 (1009 to 8606) |
| sequential | 1 (0 to 2) | 59 (25 to 165) | 0 (0 to 0) | 0 (0 to 0) | 0 (0 to 60) | 2009 (33 to 6022) |
| resolve | 0 (0 to 0) | 217 (76 to 729) | 300 (60 to 960) | 0 (0 to 0) | 540 (150 to 1650) | 1010 (20 to 5137) |
| joint | 0 (0 to 0) | 86 (39 to 283) | 30 (0 to 360) | 0 (0 to 20) | 150 (0 to 570) | 2026 (1007 to 7010) |

**Time limits and start plan (runs)**

| method | stopped at a time limit | final plan no better than the greedy start plan |
|---|---|---|
| greedy | 0 of 405 | 405 of 405 |
| contract_net | 30 of 405 | 275 of 405 |
| sequential | 62 of 405 | 162 of 405 |
| resolve | 181 of 405 | 152 of 405 |
| joint | 123 of 405 | 61 of 405 |

**Planning time in seconds, median (IQR), solved instances**

| method | stage seconds (tier) | wall time total | start plan | after start plan |
|---|---|---|---|---|
| greedy | - | 1.06188 (0.308284 to 3.5239) | 0 (0 to 0) | 1.06188 (0.308284 to 3.5239) |
| contract_net | 90 (30 to 180) | 3.47661 (0.9471 to 14.3795) | 1.09377 (0.320333 to 3.66119) | 2.18777 (0.502791 to 10.0013) |
| sequential | 90 (30 to 180) | 5.27518 (1.41626 to 21.3328) | 0 (0 to 0) | 5.27518 (1.41626 to 21.3328) |
| resolve | 90 (30 to 180) | 8.98188 (1.89062 to 30.2094) | 1.0467 (0.310799 to 3.57608) | 7.23431 (1.43171 to 23.8911) |
| joint | 90 (30 to 180) | 12.1465 (2.44893 to 44.0401) | 1.05096 (0.309351 to 3.5216) | 10.383 (1.81606 to 39.9857) |

**Primary: joint against sequential, instances both solved (median paired difference, negative favours joint; Holm over C and P)**

| comparison | n | win / tie / loss | cancellations | people_moved |
|---|---|---|---|---|
| joint vs sequential | 405 | 288 / 112 / 5 | 0, wins 49%, p=4.91e-34, Holm p=9.83e-34 (202 differ) | 0, wins 32%, p=0.000189, Holm p=0.000189 (287 differ) |

**Secondary: the other comparisons, instances both solved (median paired difference, negative favours joint; Holm over the whole secondary family, this table and the next)**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 405 | 344 / 55 / 6 | 0, wins 39%, p=1.12e-28, Holm p=3.82e-27 (158 differ) | -49, wins 67%, p=4.94e-19, Holm p=1.19e-17 (345 differ) | 0, wins 17%, p=3.91e-12, Holm p=6.26e-11 (224 differ) | 0, wins 5%, p=5.87e-10, Holm p=8.22e-09 (98 differ) | 30, wins 11%, p=4.91e-24, Holm p=1.47e-22 (264 differ) | -7, wins 54%, p=4.46e-05, Holm p=0.000357 (346 differ) |
| joint vs contract_net | 405 | 333 / 60 / 12 | 0, wins 34%, p=7.34e-24, Holm p=2.05e-22 (144 differ) | -46, wins 65%, p=5.96e-16, Holm p=1.19e-14 (341 differ) | 0, wins 12%, p=3.11e-19, Holm p=8.1e-18 (223 differ) | 0, wins 5%, p=6.77e-10, Holm p=8.22e-09 (98 differ) | 30, wins 10%, p=1.18e-27, Holm p=3.79e-26 (262 differ) | -7, wins 54%, p=4.49e-05, Holm p=0.000357 (341 differ) |
| joint vs sequential | 405 | 288 / 112 / 5 | (primary) | (primary) | 0, wins 2%, p=1.02e-32, Holm p=3.86e-31 (209 differ) | 0, wins 2%, p=4.98e-15, Holm p=8.96e-14 (105 differ) | 90, wins 2%, p=5.19e-44, Holm p=2.18e-42 (272 differ) | 0, wins 33%, p=0.61, Holm p=1 (291 differ) |
| joint vs resolve | 405 | 361 / 29 / 15 | 0, wins 0%, p=0.00489, Holm p=0.0196 (10 differ) | -98, wins 78%, p=9.75e-51, Holm p=4.29e-49 (322 differ) | -120, wins 69%, p=1.35e-31, Holm p=4.86e-30 (323 differ) | 0, wins 0%, p=5.51e-18, Holm p=1.21e-16 (99 differ) | -240, wins 78%, p=3.63e-37, Holm p=1.45e-35 (359 differ) | 958, wins 25%, p=3.34e-09, Holm p=3.34e-08 (353 differ) |

**Secondary sensitivity: all instances, no-plan scored as cancel-everything and counted as a loss**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 405 | 344 / 55 / 6 | 0, wins 39%, p=1.12e-28, Holm p=3.82e-27 (158 differ) | -49, wins 67%, p=4.94e-19, Holm p=1.19e-17 (345 differ) | 0, wins 17%, p=3.91e-12, Holm p=6.26e-11 (224 differ) | 0, wins 5%, p=5.87e-10, Holm p=8.22e-09 (98 differ) | 30, wins 11%, p=4.91e-24, Holm p=1.47e-22 (264 differ) | -7, wins 54%, p=4.46e-05, Holm p=0.000357 (346 differ) |
| joint vs contract_net | 405 | 333 / 60 / 12 | 0, wins 34%, p=7.34e-24, Holm p=2.05e-22 (144 differ) | -46, wins 65%, p=5.96e-16, Holm p=1.19e-14 (341 differ) | 0, wins 12%, p=3.11e-19, Holm p=8.1e-18 (223 differ) | 0, wins 5%, p=6.77e-10, Holm p=8.22e-09 (98 differ) | 30, wins 10%, p=1.18e-27, Holm p=3.79e-26 (262 differ) | -7, wins 54%, p=4.49e-05, Holm p=0.000357 (341 differ) |
| joint vs sequential | 405 | 288 / 112 / 5 | (primary) | (primary) | 0, wins 2%, p=1.02e-32, Holm p=3.86e-31 (209 differ) | 0, wins 2%, p=4.98e-15, Holm p=8.96e-14 (105 differ) | 90, wins 2%, p=5.19e-44, Holm p=2.18e-42 (272 differ) | 0, wins 33%, p=0.61, Holm p=1 (291 differ) |
| joint vs resolve | 405 | 361 / 29 / 15 | 0, wins 0%, p=0.00489, Holm p=0.0196 (10 differ) | -98, wins 78%, p=9.75e-51, Holm p=4.29e-49 (322 differ) | -120, wins 69%, p=1.35e-31, Holm p=4.86e-30 (323 differ) | 0, wins 0%, p=5.51e-18, Holm p=1.21e-16 (99 differ) | -240, wins 78%, p=3.63e-37, Holm p=1.45e-35 (359 differ) | 958, wins 25%, p=3.34e-09, Holm p=3.34e-08 (353 differ) |

## Size small

**Plan rate**

| method | with a plan | run | rate |
|---|---|---|---|
| greedy | 135 | 135 | 100.0% |
| contract_net | 135 | 135 | 100.0% |
| sequential | 135 | 135 | 100.0% |
| resolve | 135 | 135 | 100.0% |
| joint | 135 | 135 | 100.0% |

**Median (IQR) per metric, on each method's own solved instances**

| method | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|
| greedy | 1 (0 to 3) | 132 (43.5 to 377.5) | 60 (0 to 390) | 0 (0 to 0) | 120 (0 to 480) | 1034 (1002.5 to 4030.5) |
| contract_net | 1 (0 to 2) | 114 (41.5 to 320.5) | 30 (0 to 225) | 0 (0 to 0) | 120 (0 to 330) | 1020 (530 to 4017.5) |
| sequential | 1 (0 to 3) | 46 (14.5 to 90) | 0 (0 to 0) | 0 (0 to 0) | 0 (0 to 90) | 1005 (3 to 2019) |
| resolve | 0 (0 to 1) | 205 (78.5 to 399) | 390 (105 to 810) | 0 (0 to 0) | 660 (240 to 1485) | 32 (6 to 2024) |
| joint | 0 (0 to 1) | 103 (40 to 216) | 90 (0 to 390) | 0 (0 to 0) | 270 (30 to 585) | 1043 (43.5 to 4010.5) |

**Time limits and start plan (runs)**

| method | stopped at a time limit | final plan no better than the greedy start plan |
|---|---|---|
| greedy | 0 of 135 | 135 of 135 |
| contract_net | 6 of 135 | 71 of 135 |
| sequential | 0 of 135 | 63 of 135 |
| resolve | 38 of 135 | 39 of 135 |
| joint | 31 of 135 | 27 of 135 |

**Planning time in seconds, median (IQR), solved instances**

| method | stage seconds (tier) | wall time total | start plan | after start plan |
|---|---|---|---|---|
| greedy | - | 0.299378 (0.0820226 to 1.19427) | 0 (0 to 0) | 0.299378 (0.0820226 to 1.19427) |
| contract_net | 30 (30 to 30) | 1.2727 (0.321907 to 6.90847) | 0.308569 (0.0848358 to 1.21715) | 0.874324 (0.178371 to 5.26645) |
| sequential | 30 (30 to 30) | 1.04255 (0.558776 to 1.59081) | 0 (0 to 0) | 1.04255 (0.558776 to 1.59081) |
| resolve | 30 (30 to 30) | 1.20423 (0.54039 to 3.89748) | 0.29778 (0.0814897 to 1.18541) | 0.714897 (0.311724 to 2.70307) |
| joint | 30 (30 to 30) | 1.52794 (0.646823 to 6.38233) | 0.299811 (0.0821217 to 1.17848) | 0.977221 (0.448855 to 5.22513) |

**Primary: joint against sequential, instances both solved (median paired difference, negative favours joint; Holm over C and P)**

| comparison | n | win / tie / loss | cancellations | people_moved |
|---|---|---|---|---|
| joint vs sequential | 135 | 103 / 32 / 0 | -1, wins 61%, p=8.73e-16, Holm p=1.75e-15 (82 differ) | 47, wins 16%, p=3.26e-12, Holm p=3.26e-12 (100 differ) |

**Secondary: the other comparisons, instances both solved (median paired difference, negative favours joint; Holm over the whole secondary family, this table and the next)**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 135 | 108 / 27 / 0 | -1, wins 54%, p=4.48e-14, Holm p=1.61e-12 (73 differ) | -9, wins 52%, p=0.000552, Holm p=0.00773 (105 differ) | 0, wins 24%, p=0.0152, Holm p=0.152 (87 differ) | 0, wins 5%, p=0.000443, Holm p=0.00709 (29 differ) | 30, wins 14%, p=2.74e-08, Holm p=7.12e-07 (96 differ) | 0, wins 42%, p=0.741, Holm p=1 (106 differ) |
| joint vs contract_net | 135 | 103 / 32 / 0 | 0, wins 49%, p=2.35e-13, Holm p=7.98e-12 (66 differ) | 0, wins 49%, p=0.0177, Holm p=0.152 (101 differ) | 0, wins 16%, p=1.73e-06, Holm p=3.45e-05 (85 differ) | 0, wins 5%, p=0.000806, Holm p=0.00967 (29 differ) | 90, wins 10%, p=5.49e-11, Holm p=1.54e-09 (93 differ) | 0, wins 40%, p=0.984, Holm p=1 (101 differ) |
| joint vs sequential | 135 | 103 / 32 / 0 | (primary) | (primary) | 60, wins 3%, p=6.57e-13, Holm p=2.1e-11 (81 differ) | 0, wins 4%, p=0.000107, Holm p=0.00192 (31 differ) | 180, wins 2%, p=2.75e-16, Holm p=1.1e-14 (97 differ) | 14, wins 17%, p=6.65e-08, Holm p=1.6e-06 (101 differ) |
| joint vs resolve | 135 | 116 / 15 / 4 | 0, wins 0%, p=0.18, Holm p=1 (2 differ) | -74, wins 73%, p=1.75e-16, Holm p=7.33e-15 (100 differ) | -150, wins 69%, p=9.18e-15, Holm p=3.49e-13 (104 differ) | 0, wins 0%, p=1.14e-06, Holm p=2.5e-05 (31 differ) | -240, wins 81%, p=1.47e-17, Holm p=6.46e-16 (116 differ) | 992, wins 13%, p=4.17e-12, Holm p=1.25e-10 (108 differ) |

**Secondary sensitivity: all instances, no-plan scored as cancel-everything and counted as a loss**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 135 | 108 / 27 / 0 | -1, wins 54%, p=4.48e-14, Holm p=1.61e-12 (73 differ) | -9, wins 52%, p=0.000552, Holm p=0.00773 (105 differ) | 0, wins 24%, p=0.0152, Holm p=0.152 (87 differ) | 0, wins 5%, p=0.000443, Holm p=0.00709 (29 differ) | 30, wins 14%, p=2.74e-08, Holm p=7.12e-07 (96 differ) | 0, wins 42%, p=0.741, Holm p=1 (106 differ) |
| joint vs contract_net | 135 | 103 / 32 / 0 | 0, wins 49%, p=2.35e-13, Holm p=7.98e-12 (66 differ) | 0, wins 49%, p=0.0177, Holm p=0.152 (101 differ) | 0, wins 16%, p=1.73e-06, Holm p=3.45e-05 (85 differ) | 0, wins 5%, p=0.000806, Holm p=0.00967 (29 differ) | 90, wins 10%, p=5.49e-11, Holm p=1.54e-09 (93 differ) | 0, wins 40%, p=0.984, Holm p=1 (101 differ) |
| joint vs sequential | 135 | 103 / 32 / 0 | (primary) | (primary) | 60, wins 3%, p=6.57e-13, Holm p=2.1e-11 (81 differ) | 0, wins 4%, p=0.000107, Holm p=0.00192 (31 differ) | 180, wins 2%, p=2.75e-16, Holm p=1.1e-14 (97 differ) | 14, wins 17%, p=6.65e-08, Holm p=1.6e-06 (101 differ) |
| joint vs resolve | 135 | 116 / 15 / 4 | 0, wins 0%, p=0.18, Holm p=1 (2 differ) | -74, wins 73%, p=1.75e-16, Holm p=7.33e-15 (100 differ) | -150, wins 69%, p=9.18e-15, Holm p=3.49e-13 (104 differ) | 0, wins 0%, p=1.14e-06, Holm p=2.5e-05 (31 differ) | -240, wins 81%, p=1.47e-17, Holm p=6.46e-16 (116 differ) | 992, wins 13%, p=4.17e-12, Holm p=1.25e-10 (108 differ) |

## Size medium

**Plan rate**

| method | with a plan | run | rate |
|---|---|---|---|
| greedy | 135 | 135 | 100.0% |
| contract_net | 135 | 135 | 100.0% |
| sequential | 135 | 135 | 100.0% |
| resolve | 135 | 135 | 100.0% |
| joint | 135 | 135 | 100.0% |

**Median (IQR) per metric, on each method's own solved instances**

| method | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|
| greedy | 0 (0 to 1) | 257 (82 to 699) | 30 (0 to 135) | 0 (0 to 0) | 30 (0 to 330) | 4063 (1017 to 13149.5) |
| contract_net | 0 (0 to 1) | 276 (74.5 to 680) | 0 (0 to 120) | 0 (0 to 0) | 60 (0 to 300) | 4063 (1017.5 to 12690.5) |
| sequential | 0 (0 to 1) | 76 (29 to 238) | 0 (0 to 0) | 0 (0 to 0) | 0 (0 to 60) | 2039 (519 to 8085.5) |
| resolve | 0 (0 to 0) | 298 (83 to 972) | 390 (60 to 1035) | 0 (0 to 0) | 690 (150 to 2100) | 1045 (19.5 to 8253) |
| joint | 0 (0 to 0) | 86 (40.5 to 361) | 30 (0 to 375) | 0 (0 to 10) | 150 (0 to 675) | 2041 (1014.5 to 11142.5) |

**Time limits and start plan (runs)**

| method | stopped at a time limit | final plan no better than the greedy start plan |
|---|---|---|
| greedy | 0 of 135 | 135 of 135 |
| contract_net | 12 of 135 | 94 of 135 |
| sequential | 28 of 135 | 51 of 135 |
| resolve | 68 of 135 | 48 of 135 |
| joint | 42 of 135 | 15 of 135 |

**Planning time in seconds, median (IQR), solved instances**

| method | stage seconds (tier) | wall time total | start plan | after start plan |
|---|---|---|---|---|
| greedy | - | 0.994804 (0.471563 to 4.50273) | 0 (0 to 0) | 0.994804 (0.471563 to 4.50273) |
| contract_net | 90 (90 to 90) | 3.47661 (1.03716 to 22.5192) | 1.09377 (0.499457 to 4.60144) | 2.22705 (0.534189 to 14.1948) |
| sequential | 90 (90 to 90) | 8.21911 (2.66658 to 16.283) | 0 (0 to 0) | 8.21911 (2.66658 to 16.283) |
| resolve | 90 (90 to 90) | 11.8371 (3.79348 to 21.4032) | 0.979774 (0.464007 to 4.51261) | 9.9863 (2.64805 to 16.9083) |
| joint | 90 (90 to 90) | 13.4639 (3.6865 to 54.8699) | 1.02075 (0.460524 to 4.48002) | 12.1852 (2.85586 to 44.7036) |

**Primary: joint against sequential, instances both solved (median paired difference, negative favours joint; Holm over C and P)**

| comparison | n | win / tie / loss | cancellations | people_moved |
|---|---|---|---|---|
| joint vs sequential | 135 | 98 / 36 / 1 | 0, wins 48%, p=1.36e-12, Holm p=2.72e-12 (66 differ) | 0, wins 34%, p=0.106, Holm p=0.106 (96 differ) |

**Secondary: the other comparisons, instances both solved (median paired difference, negative favours joint; Holm over the whole secondary family, this table and the next)**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 135 | 120 / 15 / 0 | 0, wins 39%, p=1.29e-10, Holm p=4.12e-09 (52 differ) | -59, wins 71%, p=1.99e-07, Holm p=4.77e-06 (118 differ) | 0, wins 18%, p=3.29e-06, Holm p=5.92e-05 (79 differ) | 0, wins 7%, p=0.00164, Holm p=0.0197 (37 differ) | 30, wins 13%, p=1.35e-09, Holm p=4.06e-08 (92 differ) | -18, wins 59%, p=0.00991, Holm p=0.0748 (119 differ) |
| joint vs contract_net | 135 | 118 / 15 / 2 | 0, wins 33%, p=6.42e-09, Holm p=1.8e-07 (47 differ) | -59, wins 68%, p=1.15e-06, Holm p=2.29e-05 (118 differ) | 0, wins 15%, p=1.35e-08, Holm p=3.51e-07 (81 differ) | 0, wins 7%, p=0.000965, Holm p=0.0135 (37 differ) | 30, wins 11%, p=1.13e-10, Holm p=3.84e-09 (92 differ) | -18, wins 59%, p=0.00936, Holm p=0.0748 (119 differ) |
| joint vs sequential | 135 | 98 / 36 / 1 | (primary) | (primary) | 0, wins 2%, p=1.07e-11, Holm p=3.86e-10 (69 differ) | 0, wins 4%, p=1.58e-05, Holm p=0.000252 (37 differ) | 60, wins 2%, p=5.09e-16, Holm p=2.14e-14 (92 differ) | 0, wins 36%, p=0.78, Holm p=1 (99 differ) |
| joint vs resolve | 135 | 123 / 6 / 6 | 0, wins 0%, p=0.0679, Holm p=0.272 (4 differ) | -136, wins 81%, p=2.36e-18, Holm p=1.04e-16 (112 differ) | -210, wins 76%, p=4.64e-13, Holm p=1.76e-11 (115 differ) | 0, wins 0%, p=5.32e-07, Holm p=1.17e-05 (33 differ) | -420, wins 81%, p=1.91e-14, Holm p=7.65e-13 (123 differ) | 977, wins 27%, p=0.00625, Holm p=0.0625 (120 differ) |

**Secondary sensitivity: all instances, no-plan scored as cancel-everything and counted as a loss**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 135 | 120 / 15 / 0 | 0, wins 39%, p=1.29e-10, Holm p=4.12e-09 (52 differ) | -59, wins 71%, p=1.99e-07, Holm p=4.77e-06 (118 differ) | 0, wins 18%, p=3.29e-06, Holm p=5.92e-05 (79 differ) | 0, wins 7%, p=0.00164, Holm p=0.0197 (37 differ) | 30, wins 13%, p=1.35e-09, Holm p=4.06e-08 (92 differ) | -18, wins 59%, p=0.00991, Holm p=0.0748 (119 differ) |
| joint vs contract_net | 135 | 118 / 15 / 2 | 0, wins 33%, p=6.42e-09, Holm p=1.8e-07 (47 differ) | -59, wins 68%, p=1.15e-06, Holm p=2.29e-05 (118 differ) | 0, wins 15%, p=1.35e-08, Holm p=3.51e-07 (81 differ) | 0, wins 7%, p=0.000965, Holm p=0.0135 (37 differ) | 30, wins 11%, p=1.13e-10, Holm p=3.84e-09 (92 differ) | -18, wins 59%, p=0.00936, Holm p=0.0748 (119 differ) |
| joint vs sequential | 135 | 98 / 36 / 1 | (primary) | (primary) | 0, wins 2%, p=1.07e-11, Holm p=3.86e-10 (69 differ) | 0, wins 4%, p=1.58e-05, Holm p=0.000252 (37 differ) | 60, wins 2%, p=5.09e-16, Holm p=2.14e-14 (92 differ) | 0, wins 36%, p=0.78, Holm p=1 (99 differ) |
| joint vs resolve | 135 | 123 / 6 / 6 | 0, wins 0%, p=0.0679, Holm p=0.272 (4 differ) | -136, wins 81%, p=2.36e-18, Holm p=1.04e-16 (112 differ) | -210, wins 76%, p=4.64e-13, Holm p=1.76e-11 (115 differ) | 0, wins 0%, p=5.32e-07, Holm p=1.17e-05 (33 differ) | -420, wins 81%, p=1.91e-14, Holm p=7.65e-13 (123 differ) | 977, wins 27%, p=0.00625, Holm p=0.0625 (120 differ) |

## Size large

**Plan rate**

| method | with a plan | run | rate |
|---|---|---|---|
| greedy | 135 | 135 | 100.0% |
| contract_net | 135 | 135 | 100.0% |
| sequential | 135 | 135 | 100.0% |
| resolve | 135 | 135 | 100.0% |
| joint | 135 | 135 | 100.0% |

**Median (IQR) per metric, on each method's own solved instances**

| method | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|
| greedy | 0 (0 to 1) | 236 (77 to 661.5) | 0 (0 to 90) | 0 (0 to 0) | 0 (0 to 225) | 3152 (1082.5 to 12824) |
| contract_net | 0 (0 to 0.5) | 236 (80.5 to 661.5) | 0 (0 to 60) | 0 (0 to 0) | 0 (0 to 240) | 3180 (1104.5 to 12824) |
| sequential | 0 (0 to 1.5) | 75 (37 to 259.5) | 0 (0 to 0) | 0 (0 to 0) | 0 (0 to 0) | 2062 (1021.5 to 10685) |
| resolve | 0 (0 to 0) | 230 (61.5 to 941.5) | 210 (30 to 840) | 0 (0 to 0) | 330 (90 to 1410) | 1073 (61 to 11591.5) |
| joint | 0 (0 to 0) | 65 (37 to 324.5) | 0 (0 to 210) | 0 (0 to 22.5) | 60 (0 to 480) | 2052 (1031 to 10846.5) |

**Time limits and start plan (runs)**

| method | stopped at a time limit | final plan no better than the greedy start plan |
|---|---|---|
| greedy | 0 of 135 | 135 of 135 |
| contract_net | 12 of 135 | 110 of 135 |
| sequential | 34 of 135 | 48 of 135 |
| resolve | 75 of 135 | 65 of 135 |
| joint | 50 of 135 | 19 of 135 |

**Planning time in seconds, median (IQR), solved instances**

| method | stage seconds (tier) | wall time total | start plan | after start plan |
|---|---|---|---|---|
| greedy | - | 2.38139 (1.04094 to 11.2649) | 0 (0 to 0) | 2.38139 (1.04094 to 11.2649) |
| contract_net | 180 (180 to 180) | 6.62386 (2.21135 to 39.7646) | 2.4007 (1.0476 to 11.5553) | 3.45845 (1.16623 to 23.8365) |
| sequential | 180 (180 to 180) | 25.9245 (8.28761 to 58.3252) | 0 (0 to 0) | 25.9245 (8.28761 to 58.3252) |
| resolve | 180 (180 to 180) | 32.4776 (12.6561 to 81.8493) | 2.41129 (1.02825 to 11.1073) | 28.9908 (10.9067 to 63.5235) |
| joint | 180 (180 to 180) | 40.7097 (13.6224 to 138.688) | 2.37947 (1.02139 to 11.1833) | 38.4524 (11.3587 to 119.654) |

**Primary: joint against sequential, instances both solved (median paired difference, negative favours joint; Holm over C and P)**

| comparison | n | win / tie / loss | cancellations | people_moved |
|---|---|---|---|---|
| joint vs sequential | 135 | 87 / 44 / 4 | 0, wins 38%, p=2.58e-09, Holm p=5.16e-09 (54 differ) | 0, wins 45%, p=0.0205, Holm p=0.0205 (91 differ) |

**Secondary: the other comparisons, instances both solved (median paired difference, negative favours joint; Holm over the whole secondary family, this table and the next)**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 135 | 116 / 13 / 6 | 0, wins 24%, p=3.42e-07, Holm p=7.53e-06 (33 differ) | -67, wins 79%, p=1.29e-10, Holm p=4.9e-09 (122 differ) | 0, wins 8%, p=8.49e-07, Holm p=1.53e-05 (58 differ) | 0, wins 4%, p=6.48e-05, Holm p=0.00104 (32 differ) | 30, wins 6%, p=2.57e-09, Holm p=8.75e-08 (76 differ) | -49, wins 62%, p=0.000365, Holm p=0.00292 (121 differ) |
| joint vs contract_net | 135 | 112 / 13 / 10 | 0, wins 21%, p=6.53e-05, Holm p=0.00104 (31 differ) | -64, wins 79%, p=1.73e-10, Holm p=6.22e-09 (122 differ) | 0, wins 7%, p=6.61e-07, Holm p=1.32e-05 (57 differ) | 0, wins 4%, p=9.22e-05, Holm p=0.00111 (32 differ) | 0, wins 7%, p=3.69e-09, Holm p=1.11e-07 (77 differ) | -67, wins 64%, p=0.000122, Holm p=0.00122 (121 differ) |
| joint vs sequential | 135 | 87 / 44 / 4 | (primary) | (primary) | 0, wins 0%, p=2.23e-11, Holm p=8.93e-10 (59 differ) | 0, wins 0%, p=1.12e-07, Holm p=2.92e-06 (37 differ) | 60, wins 1%, p=3.07e-15, Holm p=1.29e-13 (83 differ) | 0, wins 46%, p=0.000538, Holm p=0.00323 (91 differ) |
| joint vs resolve | 135 | 122 / 8 / 5 | 0, wins 0%, p=0.0656, Holm p=0.262 (4 differ) | -107, wins 81%, p=2.1e-19, Holm p=9.23e-18 (110 differ) | -90, wins 63%, p=7.31e-08, Holm p=2.05e-06 (104 differ) | 0, wins 0%, p=2.45e-07, Holm p=5.87e-06 (35 differ) | -150, wins 72%, p=2.83e-09, Holm p=9.05e-08 (120 differ) | 853, wins 35%, p=0.225, Holm p=0.45 (125 differ) |

**Secondary sensitivity: all instances, no-plan scored as cancel-everything and counted as a loss**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 135 | 116 / 13 / 6 | 0, wins 24%, p=3.42e-07, Holm p=7.53e-06 (33 differ) | -67, wins 79%, p=1.29e-10, Holm p=4.9e-09 (122 differ) | 0, wins 8%, p=8.49e-07, Holm p=1.53e-05 (58 differ) | 0, wins 4%, p=6.48e-05, Holm p=0.00104 (32 differ) | 30, wins 6%, p=2.57e-09, Holm p=8.75e-08 (76 differ) | -49, wins 62%, p=0.000365, Holm p=0.00292 (121 differ) |
| joint vs contract_net | 135 | 112 / 13 / 10 | 0, wins 21%, p=6.53e-05, Holm p=0.00104 (31 differ) | -64, wins 79%, p=1.73e-10, Holm p=6.22e-09 (122 differ) | 0, wins 7%, p=6.61e-07, Holm p=1.32e-05 (57 differ) | 0, wins 4%, p=9.22e-05, Holm p=0.00111 (32 differ) | 0, wins 7%, p=3.69e-09, Holm p=1.11e-07 (77 differ) | -67, wins 64%, p=0.000122, Holm p=0.00122 (121 differ) |
| joint vs sequential | 135 | 87 / 44 / 4 | (primary) | (primary) | 0, wins 0%, p=2.23e-11, Holm p=8.93e-10 (59 differ) | 0, wins 0%, p=1.12e-07, Holm p=2.92e-06 (37 differ) | 60, wins 1%, p=3.07e-15, Holm p=1.29e-13 (83 differ) | 0, wins 46%, p=0.000538, Holm p=0.00323 (91 differ) |
| joint vs resolve | 135 | 122 / 8 / 5 | 0, wins 0%, p=0.0656, Holm p=0.262 (4 differ) | -107, wins 81%, p=2.1e-19, Holm p=9.23e-18 (110 differ) | -90, wins 63%, p=7.31e-08, Holm p=2.05e-06 (104 differ) | 0, wins 0%, p=2.45e-07, Holm p=5.87e-06 (35 differ) | -150, wins 72%, p=2.83e-09, Holm p=9.05e-08 (120 differ) | 853, wins 35%, p=0.225, Holm p=0.45 (125 differ) |

## Machines

Runs per CPU model; wall time in seconds is the median over solved runs. Sizes are not spread evenly over CPUs, so compare times within a size.

| CPU | instances | runs | stopped at a time limit | greedy wall time | contract_net wall time | sequential wall time | resolve wall time | joint wall time |
|---|---|---|---|---|---|---|---|---|
| AMD EPYC 7763 64-Core Processor | 27 | 135 | 30 | 2.2 | 7.3 | 9.1 | 11.1 | 18.5 |
| AMD EPYC 9V45 96-Core Processor | 81 | 405 | 76 | 0.9 | 2.9 | 6.1 | 8.7 | 10.4 |
| AMD EPYC 9V74 80-Core Processor | 108 | 540 | 112 | 1.1 | 3.5 | 6.9 | 9.5 | 12.1 |
| Intel(R) Xeon(R) 6975P-C | 162 | 810 | 146 | 1.0 | 3.2 | 4.6 | 7.1 | 9.5 |
| Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz | 27 | 135 | 32 | 1.3 | 3.8 | 4.4 | 8.1 | 16.1 |

## Threats to validity

- Instances are synthetic and generated by one seeded generator; results say nothing about real campuses.
- Solver stages that hit their time limit return the best solution found, not a proven optimum; time tiers differ by size, so times are only comparable within a size. The limit-hit counts show how often that happened.
- Methods are given equal optimisation seconds per size tier after a shared greedy start plan. Wall time differs: joint costs up to 402 s on large instances against 192 s for greedy, so its gains are bought with roughly twice the compute. Stages stop at wall-clock limits, so plans on the largest instances can depend on CPU speed; every run used one worker and had its machine to itself. Shards ran on GitHub-hosted runners, which may have different CPU models; the Machines section counts runs per CPU model. A separate check ran the smoke instances and three slow large ones six times each: joint and sequential were identical on every smoke instance, but on large load-90 instances that stop at a time limit, people moved (P) varied by up to 33% between runs and sequential's cancellations by 1, also on one CPU model (docs/results/cpu-variation-2026-12-04.md). Differences between methods smaller than that on large instances are within run-to-run noise.
- The primary comparison is joint against sequential on the lexicographic order (win / tie / loss) with paired Wilcoxon tests on C and P, Holm-adjusted over those two. Every other test is secondary and Holm-adjusted as one family (per section); p-values are descriptive and differences of zero are dropped by the test.
- A method without a plan is a solver limit, not a property of the instance; the sensitivity view scores it as the cancel-everything plan and counts it as a loss.
- Re-solve is given the same complete greedy start-plan hint as joint; the hint only guides its search and its objective (no P, D, S stages) is what defines it, so a re-solve that ends no better than the start plan is a search limit, not a different objective.
- Contract-net's wall-clock limit (the size tier's total solver seconds) starts after its initial auction, which equals greedy; on large instances the rounds it completes depend on CPU speed.
