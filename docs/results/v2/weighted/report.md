# Evaluation report

225 instances, 1125 runs. Lower is better on every metric.

Code: fdce7855dee2; generator version: 2; workers and seed per run are in results.jsonl.

## All instances

**Plan rate**

| method | with a plan | run | rate |
|---|---|---|---|
| greedy | 225 | 225 | 100.0% |
| contract_net | 225 | 225 | 100.0% |
| sequential | 225 | 225 | 100.0% |
| resolve | 225 | 225 | 100.0% |
| joint | 225 | 225 | 100.0% |

**Median (IQR) per metric, on each method's own solved instances**

| method | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|
| greedy | 1 (0 to 6) | 1377 (391 to 3477) | 120 (0 to 1200) | 0 (0 to 0) | 180 (0 to 1350) | 6017 (1045 to 15015) |
| contract_net | 0 (0 to 4) | 1274 (374 to 3439) | 60 (0 to 1110) | 0 (0 to 0) | 120 (0 to 1290) | 6067 (1045 to 15136) |
| sequential | 1 (0 to 7) | 586 (184 to 1680) | 0 (0 to 240) | 0 (0 to 0) | 0 (0 to 240) | 3130 (1008 to 13147) |
| resolve | 0 (0 to 0) | 1865 (647 to 5569) | 570 (120 to 2220) | 0 (0 to 0) | 1080 (270 to 3300) | 3049 (42 to 20704) |
| joint | 0 (0 to 1) | 899 (252 to 2680) | 180 (0 to 1710) | 0 (0 to 0) | 330 (30 to 2280) | 5101 (1031 to 16088) |

**Time limits and start plan (runs)**

| method | stopped at a time limit | final plan no better than the greedy start plan |
|---|---|---|
| greedy | 0 of 225 | 225 of 225 |
| contract_net | 47 of 225 | 139 of 225 |
| sequential | 55 of 225 | 105 of 225 |
| resolve | 130 of 225 | 91 of 225 |
| joint | 90 of 225 | 33 of 225 |

**Planning time in seconds, median (IQR), solved instances**

| method | stage seconds (tier) | wall time total | start plan | after start plan |
|---|---|---|---|---|
| greedy | - | 2.18089 (0.551552 to 13.9472) | 0 (0 to 0) | 2.18089 (0.551552 to 13.9472) |
| contract_net | 90 (30 to 180) | 6.47025 (1.53425 to 54.0604) | 2.23258 (0.569839 to 14.6998) | 4.31807 (0.816492 to 40.3521) |
| sequential | 90 (30 to 180) | 10.7156 (2.10536 to 40.2185) | 0 (0 to 0) | 10.7156 (2.10536 to 40.2185) |
| resolve | 90 (30 to 180) | 20.3359 (2.86787 to 55.4477) | 2.20452 (0.554582 to 13.9878) | 15.4513 (1.90334 to 38.9698) |
| joint | 90 (30 to 180) | 28.9325 (3.2318 to 94.0654) | 2.19298 (0.55369 to 13.9414) | 25.6917 (2.56124 to 75.6465) |

**Primary: joint against sequential, instances both solved (median paired difference, negative favours joint; Holm over C and P)**

| comparison | n | win / tie / loss | cancellations | people_moved |
|---|---|---|---|---|
| joint vs sequential | 225 | 162 / 57 / 6 | -1, wins 51%, p=9.14e-20, Holm p=1.83e-19 (120 differ) | 0, wins 38%, p=0.437, Holm p=0.437 (167 differ) |

**Secondary: the other comparisons, instances both solved (median paired difference, negative favours joint; Holm over the whole secondary family, this table and the next)**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 225 | 192 / 25 / 8 | 0, wins 44%, p=6.75e-18, Holm p=2.7e-16 (98 differ) | -141, wins 61%, p=0.000263, Holm p=0.00368 (199 differ) | 0, wins 18%, p=2.98e-10, Holm p=7.75e-09 (140 differ) | 0, wins 9%, p=2.1e-05, Holm p=0.000336 (60 differ) | 60, wins 14%, p=4.91e-16, Holm p=1.77e-14 (167 differ) | -1, wins 50%, p=0.451, Holm p=1 (197 differ) |
| joint vs contract_net | 225 | 185 / 25 / 15 | 0, wins 38%, p=2.64e-14, Holm p=7.92e-13 (94 differ) | -127, wins 60%, p=0.00167, Holm p=0.0167 (198 differ) | 0, wins 14%, p=2.02e-11, Holm p=5.65e-10 (141 differ) | 0, wins 9%, p=1.17e-05, Holm p=0.00021 (60 differ) | 60, wins 16%, p=1.18e-14, Holm p=4.01e-13 (167 differ) | -2, wins 52%, p=0.166, Holm p=1 (196 differ) |
| joint vs sequential | 225 | 162 / 57 / 6 | (primary) | (primary) | 60, wins 5%, p=8.1e-18, Holm p=3.08e-16 (143 differ) | 0, wins 1%, p=1.04e-09, Holm p=2.3e-08 (54 differ) | 210, wins 4%, p=1.41e-21, Holm p=5.93e-20 (163 differ) | 0, wins 36%, p=0.841, Holm p=1 (167 differ) |
| joint vs resolve | 225 | 193 / 14 / 18 | 0, wins 0%, p=0.000355, Holm p=0.00426 (16 differ) | -728, wins 88%, p=4.81e-34, Holm p=2.11e-32 (202 differ) | -90, wins 64%, p=1.88e-09, Holm p=3.75e-08 (186 differ) | 0, wins 0%, p=3.45e-10, Holm p=8.27e-09 (52 differ) | -300, wins 74%, p=2.41e-14, Holm p=7.7e-13 (207 differ) | 7, wins 35%, p=0.487, Holm p=1 (201 differ) |

**Secondary sensitivity: all instances, no-plan scored as cancel-everything and counted as a loss**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 225 | 192 / 25 / 8 | 0, wins 44%, p=6.75e-18, Holm p=2.7e-16 (98 differ) | -141, wins 61%, p=0.000263, Holm p=0.00368 (199 differ) | 0, wins 18%, p=2.98e-10, Holm p=7.75e-09 (140 differ) | 0, wins 9%, p=2.1e-05, Holm p=0.000336 (60 differ) | 60, wins 14%, p=4.91e-16, Holm p=1.77e-14 (167 differ) | -1, wins 50%, p=0.451, Holm p=1 (197 differ) |
| joint vs contract_net | 225 | 185 / 25 / 15 | 0, wins 38%, p=2.64e-14, Holm p=7.92e-13 (94 differ) | -127, wins 60%, p=0.00167, Holm p=0.0167 (198 differ) | 0, wins 14%, p=2.02e-11, Holm p=5.65e-10 (141 differ) | 0, wins 9%, p=1.17e-05, Holm p=0.00021 (60 differ) | 60, wins 16%, p=1.18e-14, Holm p=4.01e-13 (167 differ) | -2, wins 52%, p=0.166, Holm p=1 (196 differ) |
| joint vs sequential | 225 | 162 / 57 / 6 | (primary) | (primary) | 60, wins 5%, p=8.1e-18, Holm p=3.08e-16 (143 differ) | 0, wins 1%, p=1.04e-09, Holm p=2.3e-08 (54 differ) | 210, wins 4%, p=1.41e-21, Holm p=5.93e-20 (163 differ) | 0, wins 36%, p=0.841, Holm p=1 (167 differ) |
| joint vs resolve | 225 | 193 / 14 / 18 | 0, wins 0%, p=0.000355, Holm p=0.00426 (16 differ) | -728, wins 88%, p=4.81e-34, Holm p=2.11e-32 (202 differ) | -90, wins 64%, p=1.88e-09, Holm p=3.75e-08 (186 differ) | 0, wins 0%, p=3.45e-10, Holm p=8.27e-09 (52 differ) | -300, wins 74%, p=2.41e-14, Holm p=7.7e-13 (207 differ) | 7, wins 35%, p=0.487, Holm p=1 (201 differ) |

## Size small

**Plan rate**

| method | with a plan | run | rate |
|---|---|---|---|
| greedy | 75 | 75 | 100.0% |
| contract_net | 75 | 75 | 100.0% |
| sequential | 75 | 75 | 100.0% |
| resolve | 75 | 75 | 100.0% |
| joint | 75 | 75 | 100.0% |

**Median (IQR) per metric, on each method's own solved instances**

| method | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|
| greedy | 2 (0 to 6.5) | 657 (288 to 1613) | 270 (15 to 1215) | 0 (0 to 0) | 300 (30 to 1380) | 3012 (1005 to 7073) |
| contract_net | 1 (0 to 5) | 540 (213 to 1512) | 180 (0 to 990) | 0 (0 to 0) | 180 (30 to 1290) | 3011 (1004 to 7551.5) |
| sequential | 3 (0 to 7) | 240 (126.5 to 408.5) | 0 (0 to 225) | 0 (0 to 0) | 0 (0 to 225) | 1008 (7 to 3014) |
| resolve | 0 (0 to 1) | 1338 (482.5 to 2267.5) | 540 (120 to 1890) | 0 (0 to 0) | 960 (255 to 2670) | 1004 (10 to 5515.5) |
| joint | 0 (0 to 3) | 584 (196 to 1167.5) | 330 (15 to 1755) | 0 (0 to 10) | 420 (60 to 2550) | 2018 (1006 to 9017) |

**Time limits and start plan (runs)**

| method | stopped at a time limit | final plan no better than the greedy start plan |
|---|---|---|
| greedy | 0 of 75 | 75 of 75 |
| contract_net | 12 of 75 | 42 of 75 |
| sequential | 0 of 75 | 39 of 75 |
| resolve | 24 of 75 | 25 of 75 |
| joint | 17 of 75 | 9 of 75 |

**Planning time in seconds, median (IQR), solved instances**

| method | stage seconds (tier) | wall time total | start plan | after start plan |
|---|---|---|---|---|
| greedy | - | 0.566855 (0.164756 to 1.89904) | 0 (0 to 0) | 0.566855 (0.164756 to 1.89904) |
| contract_net | 30 (30 to 30) | 2.28852 (0.453756 to 18.2445) | 0.581156 (0.166757 to 1.93541) | 1.70736 (0.242354 to 15.1861) |
| sequential | 30 (30 to 30) | 1.55996 (0.90727 to 3.00666) | 0 (0 to 0) | 1.55996 (0.90727 to 3.00666) |
| resolve | 30 (30 to 30) | 1.91816 (0.844805 to 5.66641) | 0.566974 (0.165855 to 1.89555) | 1.21275 (0.48994 to 3.55504) |
| joint | 30 (30 to 30) | 2.06055 (1.18526 to 9.30388) | 0.56793 (0.163791 to 1.89892) | 1.40814 (0.770241 to 6.02054) |

**Primary: joint against sequential, instances both solved (median paired difference, negative favours joint; Holm over C and P)**

| comparison | n | win / tie / loss | cancellations | people_moved |
|---|---|---|---|---|
| joint vs sequential | 75 | 59 / 15 / 1 | -1, wins 60%, p=4.32e-09, Holm p=8.63e-09 (46 differ) | 222, wins 20%, p=2.88e-07, Holm p=2.88e-07 (60 differ) |

**Secondary: the other comparisons, instances both solved (median paired difference, negative favours joint; Holm over the whole secondary family, this table and the next)**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 75 | 66 / 9 / 0 | -1, wins 53%, p=3.24e-08, Holm p=1.23e-06 (40 differ) | 0, wins 49%, p=0.739, Holm p=1 (65 differ) | 0, wins 25%, p=0.000501, Holm p=0.00902 (55 differ) | 0, wins 8%, p=0.00604, Holm p=0.0725 (20 differ) | 90, wins 16%, p=1.75e-06, Holm p=5.24e-05 (61 differ) | 0, wins 37%, p=0.0832, Holm p=0.666 (63 differ) |
| joint vs contract_net | 75 | 63 / 11 / 1 | 0, wins 48%, p=1.57e-07, Holm p=5.66e-06 (37 differ) | 0, wins 45%, p=0.689, Holm p=1 (62 differ) | 30, wins 16%, p=1.34e-05, Holm p=0.000348 (53 differ) | 0, wins 7%, p=0.00505, Holm p=0.0707 (20 differ) | 120, wins 17%, p=1.9e-06, Holm p=5.31e-05 (59 differ) | 0, wins 35%, p=0.14, Holm p=0.84 (60 differ) |
| joint vs sequential | 75 | 59 / 15 / 1 | (primary) | (primary) | 120, wins 3%, p=3.98e-09, Holm p=1.59e-07 (53 differ) | 0, wins 0%, p=0.000292, Holm p=0.00584 (17 differ) | 300, wins 3%, p=7.33e-10, Holm p=3.08e-08 (57 differ) | 1001, wins 17%, p=1.15e-06, Holm p=3.9e-05 (59 differ) |
| joint vs resolve | 75 | 64 / 6 / 5 | 0, wins 0%, p=0.0588, Holm p=0.588 (4 differ) | -364, wins 81%, p=1.87e-11, Holm p=8.21e-10 (63 differ) | -120, wins 64%, p=0.00353, Holm p=0.0565 (62 differ) | 0, wins 0%, p=0.000131, Holm p=0.00287 (19 differ) | -240, wins 75%, p=1.6e-05, Holm p=0.000384 (69 differ) | 996, wins 13%, p=1.29e-06, Holm p=4.13e-05 (61 differ) |

**Secondary sensitivity: all instances, no-plan scored as cancel-everything and counted as a loss**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 75 | 66 / 9 / 0 | -1, wins 53%, p=3.24e-08, Holm p=1.23e-06 (40 differ) | 0, wins 49%, p=0.739, Holm p=1 (65 differ) | 0, wins 25%, p=0.000501, Holm p=0.00902 (55 differ) | 0, wins 8%, p=0.00604, Holm p=0.0725 (20 differ) | 90, wins 16%, p=1.75e-06, Holm p=5.24e-05 (61 differ) | 0, wins 37%, p=0.0832, Holm p=0.666 (63 differ) |
| joint vs contract_net | 75 | 63 / 11 / 1 | 0, wins 48%, p=1.57e-07, Holm p=5.66e-06 (37 differ) | 0, wins 45%, p=0.689, Holm p=1 (62 differ) | 30, wins 16%, p=1.34e-05, Holm p=0.000348 (53 differ) | 0, wins 7%, p=0.00505, Holm p=0.0707 (20 differ) | 120, wins 17%, p=1.9e-06, Holm p=5.31e-05 (59 differ) | 0, wins 35%, p=0.14, Holm p=0.84 (60 differ) |
| joint vs sequential | 75 | 59 / 15 / 1 | (primary) | (primary) | 120, wins 3%, p=3.98e-09, Holm p=1.59e-07 (53 differ) | 0, wins 0%, p=0.000292, Holm p=0.00584 (17 differ) | 300, wins 3%, p=7.33e-10, Holm p=3.08e-08 (57 differ) | 1001, wins 17%, p=1.15e-06, Holm p=3.9e-05 (59 differ) |
| joint vs resolve | 75 | 64 / 6 / 5 | 0, wins 0%, p=0.0588, Holm p=0.588 (4 differ) | -364, wins 81%, p=1.87e-11, Holm p=8.21e-10 (63 differ) | -120, wins 64%, p=0.00353, Holm p=0.0565 (62 differ) | 0, wins 0%, p=0.000131, Holm p=0.00287 (19 differ) | -240, wins 75%, p=1.6e-05, Holm p=0.000384 (69 differ) | 996, wins 13%, p=1.29e-06, Holm p=4.13e-05 (61 differ) |

## Size medium

**Plan rate**

| method | with a plan | run | rate |
|---|---|---|---|
| greedy | 75 | 75 | 100.0% |
| contract_net | 75 | 75 | 100.0% |
| sequential | 75 | 75 | 100.0% |
| resolve | 75 | 75 | 100.0% |
| joint | 75 | 75 | 100.0% |

**Median (IQR) per metric, on each method's own solved instances**

| method | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|
| greedy | 1 (0 to 6) | 1436 (609 to 4298) | 90 (0 to 1395) | 0 (0 to 20) | 120 (0 to 1815) | 7106 (2050 to 20399) |
| contract_net | 1 (0 to 3) | 1436 (589.5 to 4244) | 90 (0 to 1380) | 0 (0 to 10) | 180 (0 to 1800) | 7167 (1607.5 to 21005.5) |
| sequential | 2 (0 to 8.5) | 904 (259.5 to 1904.5) | 0 (0 to 300) | 0 (0 to 0) | 0 (0 to 375) | 4061 (1020 to 15640.5) |
| resolve | 0 (0 to 0) | 2514 (1010.5 to 5749.5) | 630 (135 to 3090) | 0 (0 to 0) | 1350 (375 to 3945) | 4082 (91 to 34964.5) |
| joint | 0 (0 to 1) | 1111 (294 to 2391) | 150 (0 to 1965) | 0 (0 to 0) | 300 (60 to 2295) | 5101 (1077 to 13737.5) |

**Time limits and start plan (runs)**

| method | stopped at a time limit | final plan no better than the greedy start plan |
|---|---|---|
| greedy | 0 of 75 | 75 of 75 |
| contract_net | 20 of 75 | 45 of 75 |
| sequential | 22 of 75 | 33 of 75 |
| resolve | 47 of 75 | 25 of 75 |
| joint | 36 of 75 | 8 of 75 |

**Planning time in seconds, median (IQR), solved instances**

| method | stage seconds (tier) | wall time total | start plan | after start plan |
|---|---|---|---|---|
| greedy | - | 3.68571 (0.636006 to 18.1845) | 0 (0 to 0) | 3.68571 (0.636006 to 18.1845) |
| contract_net | 90 (90 to 90) | 17.9579 (1.43338 to 104.358) | 3.79348 (0.642079 to 18.541) | 12.8333 (0.749864 to 90.0044) |
| sequential | 90 (90 to 90) | 14.528 (6.57517 to 30.2691) | 0 (0 to 0) | 14.528 (6.57517 to 30.2691) |
| resolve | 90 (90 to 90) | 20.8639 (6.99354 to 51.0846) | 3.70851 (0.638487 to 18.1642) | 16.2655 (5.97227 to 29.6645) |
| joint | 90 (90 to 90) | 33.7597 (8.27614 to 87.665) | 3.67289 (0.639169 to 18.2117) | 29.0602 (7.43082 to 73.0605) |

**Primary: joint against sequential, instances both solved (median paired difference, negative favours joint; Holm over C and P)**

| comparison | n | win / tie / loss | cancellations | people_moved |
|---|---|---|---|---|
| joint vs sequential | 75 | 54 / 19 / 2 | -1, wins 53%, p=5.57e-08, Holm p=1.11e-07 (42 differ) | 0, wins 44%, p=0.493, Holm p=0.493 (56 differ) |

**Secondary: the other comparisons, instances both solved (median paired difference, negative favours joint; Holm over the whole secondary family, this table and the next)**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 75 | 67 / 5 / 3 | 0, wins 45%, p=3.28e-07, Holm p=1.31e-05 (34 differ) | -275, wins 75%, p=0.000148, Holm p=0.00375 (70 differ) | 0, wins 20%, p=0.000134, Holm p=0.00375 (52 differ) | 0, wins 13%, p=0.21, Holm p=1 (21 differ) | 90, wins 17%, p=2.85e-06, Holm p=9.67e-05 (59 differ) | -22, wins 60%, p=0.173, Holm p=1 (70 differ) |
| joint vs contract_net | 75 | 64 / 4 / 7 | 0, wins 40%, p=1.38e-05, Holm p=0.000442 (34 differ) | -275, wins 76%, p=0.000159, Holm p=0.00375 (71 differ) | 30, wins 17%, p=0.000154, Holm p=0.00375 (51 differ) | 0, wins 13%, p=0.144, Holm p=1 (21 differ) | 120, wins 17%, p=1.44e-05, Holm p=0.000442 (59 differ) | -39, wins 65%, p=0.0706, Holm p=0.848 (71 differ) |
| joint vs sequential | 75 | 54 / 19 / 2 | (primary) | (primary) | 90, wins 5%, p=5.26e-07, Holm p=2e-05 (48 differ) | 0, wins 1%, p=0.00107, Holm p=0.0171 (17 differ) | 150, wins 5%, p=4.2e-08, Holm p=1.76e-06 (56 differ) | 0, wins 41%, p=0.271, Holm p=1 (56 differ) |
| joint vs resolve | 75 | 67 / 0 / 8 | 0, wins 0%, p=0.00965, Holm p=0.135 (8 differ) | -927, wins 99%, p=7.73e-14, Holm p=3.4e-12 (74 differ) | -90, wins 68%, p=0.000141, Holm p=0.00375 (66 differ) | 0, wins 0%, p=0.000429, Holm p=0.00772 (16 differ) | -420, wins 81%, p=2.66e-06, Holm p=9.57e-05 (74 differ) | 1002, wins 36%, p=0.807, Holm p=1 (73 differ) |

**Secondary sensitivity: all instances, no-plan scored as cancel-everything and counted as a loss**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 75 | 67 / 5 / 3 | 0, wins 45%, p=3.28e-07, Holm p=1.31e-05 (34 differ) | -275, wins 75%, p=0.000148, Holm p=0.00375 (70 differ) | 0, wins 20%, p=0.000134, Holm p=0.00375 (52 differ) | 0, wins 13%, p=0.21, Holm p=1 (21 differ) | 90, wins 17%, p=2.85e-06, Holm p=9.67e-05 (59 differ) | -22, wins 60%, p=0.173, Holm p=1 (70 differ) |
| joint vs contract_net | 75 | 64 / 4 / 7 | 0, wins 40%, p=1.38e-05, Holm p=0.000442 (34 differ) | -275, wins 76%, p=0.000159, Holm p=0.00375 (71 differ) | 30, wins 17%, p=0.000154, Holm p=0.00375 (51 differ) | 0, wins 13%, p=0.144, Holm p=1 (21 differ) | 120, wins 17%, p=1.44e-05, Holm p=0.000442 (59 differ) | -39, wins 65%, p=0.0706, Holm p=0.848 (71 differ) |
| joint vs sequential | 75 | 54 / 19 / 2 | (primary) | (primary) | 90, wins 5%, p=5.26e-07, Holm p=2e-05 (48 differ) | 0, wins 1%, p=0.00107, Holm p=0.0171 (17 differ) | 150, wins 5%, p=4.2e-08, Holm p=1.76e-06 (56 differ) | 0, wins 41%, p=0.271, Holm p=1 (56 differ) |
| joint vs resolve | 75 | 67 / 0 / 8 | 0, wins 0%, p=0.00965, Holm p=0.135 (8 differ) | -927, wins 99%, p=7.73e-14, Holm p=3.4e-12 (74 differ) | -90, wins 68%, p=0.000141, Holm p=0.00375 (66 differ) | 0, wins 0%, p=0.000429, Holm p=0.00772 (16 differ) | -420, wins 81%, p=2.66e-06, Holm p=9.57e-05 (74 differ) | 1002, wins 36%, p=0.807, Holm p=1 (73 differ) |

## Size large

**Plan rate**

| method | with a plan | run | rate |
|---|---|---|---|
| greedy | 75 | 75 | 100.0% |
| contract_net | 75 | 75 | 100.0% |
| sequential | 75 | 75 | 100.0% |
| resolve | 75 | 75 | 100.0% |
| joint | 75 | 75 | 100.0% |

**Median (IQR) per metric, on each method's own solved instances**

| method | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|
| greedy | 0 (0 to 3.5) | 2356 (704.5 to 4362) | 30 (0 to 675) | 0 (0 to 0) | 60 (0 to 915) | 10383 (3080 to 22530.5) |
| contract_net | 0 (0 to 2.5) | 2356 (721 to 4407.5) | 30 (0 to 780) | 0 (0 to 0) | 60 (0 to 915) | 10828 (3113.5 to 22014.5) |
| sequential | 0 (0 to 4) | 1397 (330 to 7422) | 0 (0 to 45) | 0 (0 to 0) | 0 (0 to 135) | 10077 (1562 to 36596) |
| resolve | 0 (0 to 0) | 3609 (1075 to 9835.5) | 540 (75 to 2025) | 0 (0 to 0) | 960 (225 to 3615) | 13738 (1072 to 40960) |
| joint | 0 (0 to 0) | 1470 (252 to 5398) | 120 (0 to 1485) | 0 (0 to 22.5) | 240 (0 to 2055) | 9443 (2051.5 to 25479.5) |

**Time limits and start plan (runs)**

| method | stopped at a time limit | final plan no better than the greedy start plan |
|---|---|---|
| greedy | 0 of 75 | 75 of 75 |
| contract_net | 15 of 75 | 52 of 75 |
| sequential | 33 of 75 | 33 of 75 |
| resolve | 59 of 75 | 41 of 75 |
| joint | 37 of 75 | 16 of 75 |

**Planning time in seconds, median (IQR), solved instances**

| method | stage seconds (tier) | wall time total | start plan | after start plan |
|---|---|---|---|---|
| greedy | - | 5.12581 (2.18424 to 34.8321) | 0 (0 to 0) | 5.12581 (2.18424 to 34.8321) |
| contract_net | 180 (180 to 180) | 11.6346 (4.80107 to 195.129) | 5.24484 (2.26523 to 35.4282) | 7.01139 (2.53427 to 148.455) |
| sequential | 180 (180 to 180) | 52.3977 (25.1146 to 79.2043) | 0 (0 to 0) | 52.3977 (25.1146 to 79.2043) |
| resolve | 180 (180 to 180) | 58.1404 (28.9499 to 128.144) | 5.08232 (2.20185 to 34.7798) | 41.2244 (22.9525 to 93.5085) |
| joint | 180 (180 to 180) | 106.616 (32.501 to 188.44) | 5.1677 (2.1799 to 34.7998) | 90.486 (29.6902 to 153.22) |

**Primary: joint against sequential, instances both solved (median paired difference, negative favours joint; Holm over C and P)**

| comparison | n | win / tie / loss | cancellations | people_moved |
|---|---|---|---|---|
| joint vs sequential | 75 | 49 / 23 / 3 | 0, wins 40%, p=5.61e-06, Holm p=1.12e-05 (32 differ) | 0, wins 49%, p=0.00844, Holm p=0.00844 (51 differ) |

**Secondary: the other comparisons, instances both solved (median paired difference, negative favours joint; Holm over the whole secondary family, this table and the next)**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 75 | 59 / 11 / 5 | 0, wins 32%, p=1.76e-05, Holm p=0.000669 (24 differ) | -199, wins 59%, p=0.0833, Holm p=0.666 (64 differ) | 0, wins 8%, p=0.000295, Holm p=0.00701 (33 differ) | 0, wins 7%, p=0.00253, Holm p=0.0455 (19 differ) | 30, wins 9%, p=3.43e-06, Holm p=0.000137 (47 differ) | -39, wins 53%, p=0.195, Holm p=0.666 (64 differ) |
| joint vs contract_net | 75 | 58 / 10 / 7 | 0, wins 25%, p=0.000243, Holm p=0.00632 (23 differ) | -199, wins 60%, p=0.106, Holm p=0.666 (65 differ) | 0, wins 9%, p=0.000648, Holm p=0.013 (37 differ) | 0, wins 7%, p=0.00253, Holm p=0.0455 (19 differ) | 30, wins 12%, p=2e-05, Holm p=0.000721 (49 differ) | -45, wins 55%, p=0.0937, Holm p=0.666 (65 differ) |
| joint vs sequential | 75 | 49 / 23 / 3 | (primary) | (primary) | 0, wins 8%, p=5.96e-05, Holm p=0.00191 (42 differ) | 0, wins 1%, p=0.000189, Holm p=0.00543 (20 differ) | 90, wins 5%, p=7.68e-07, Holm p=3.23e-05 (50 differ) | 0, wins 49%, p=0.00308, Holm p=0.0455 (52 differ) |
| joint vs resolve | 75 | 62 / 8 / 5 | 0, wins 0%, p=0.0588, Holm p=0.588 (4 differ) | -947, wins 85%, p=4.82e-12, Holm p=2.12e-10 (65 differ) | -90, wins 61%, p=0.000181, Holm p=0.00543 (58 differ) | 0, wins 0%, p=0.000292, Holm p=0.00701 (17 differ) | -270, wins 65%, p=2.26e-05, Holm p=0.00077 (64 differ) | -45, wins 56%, p=0.00513, Holm p=0.0616 (67 differ) |

**Secondary sensitivity: all instances, no-plan scored as cancel-everything and counted as a loss**

| comparison | n | win / tie / loss | cancellations | people_moved | delay | cost | start_shift | tie_break |
|---|---|---|---|---|---|---|---|---|
| joint vs greedy | 75 | 59 / 11 / 5 | 0, wins 32%, p=1.76e-05, Holm p=0.000669 (24 differ) | -199, wins 59%, p=0.0833, Holm p=0.666 (64 differ) | 0, wins 8%, p=0.000295, Holm p=0.00701 (33 differ) | 0, wins 7%, p=0.00253, Holm p=0.0455 (19 differ) | 30, wins 9%, p=3.43e-06, Holm p=0.000137 (47 differ) | -39, wins 53%, p=0.195, Holm p=0.666 (64 differ) |
| joint vs contract_net | 75 | 58 / 10 / 7 | 0, wins 25%, p=0.000243, Holm p=0.00632 (23 differ) | -199, wins 60%, p=0.106, Holm p=0.666 (65 differ) | 0, wins 9%, p=0.000648, Holm p=0.013 (37 differ) | 0, wins 7%, p=0.00253, Holm p=0.0455 (19 differ) | 30, wins 12%, p=2e-05, Holm p=0.000721 (49 differ) | -45, wins 55%, p=0.0937, Holm p=0.666 (65 differ) |
| joint vs sequential | 75 | 49 / 23 / 3 | (primary) | (primary) | 0, wins 8%, p=5.96e-05, Holm p=0.00191 (42 differ) | 0, wins 1%, p=0.000189, Holm p=0.00543 (20 differ) | 90, wins 5%, p=7.68e-07, Holm p=3.23e-05 (50 differ) | 0, wins 49%, p=0.00308, Holm p=0.0455 (52 differ) |
| joint vs resolve | 75 | 62 / 8 / 5 | 0, wins 0%, p=0.0588, Holm p=0.588 (4 differ) | -947, wins 85%, p=4.82e-12, Holm p=2.12e-10 (65 differ) | -90, wins 61%, p=0.000181, Holm p=0.00543 (58 differ) | 0, wins 0%, p=0.000292, Holm p=0.00701 (17 differ) | -270, wins 65%, p=2.26e-05, Holm p=0.00077 (64 differ) | -45, wins 56%, p=0.00513, Holm p=0.0616 (67 differ) |

## Priority and fallback

Totals over each method's solved runs. Stage C above is a weighted count when priority is on; these are plain class counts.

| method | cancelled tier 0 | cancelled tier 1 | cancelled tier 2 | make-up slots | online |
|---|---|---|---|---|---|
| greedy | 348 | 162 | 0 | 60 | 0 |
| contract_net | 300 | 136 | 0 | 69 | 0 |
| sequential | 321 | 234 | 1 | 57 | 0 |
| resolve | 141 | 55 | 0 | 77 | 0 |
| joint | 163 | 60 | 0 | 92 | 0 |

## Machines

Runs per CPU model; wall time in seconds is the median over solved runs. Sizes are not spread evenly over CPUs, so compare times within a size.

| CPU | instances | runs | stopped at a time limit | greedy wall time | contract_net wall time | sequential wall time | resolve wall time | joint wall time |
|---|---|---|---|---|---|---|---|---|
| AMD EPYC 7763 64-Core Processor | 30 | 150 | 68 | 13.2 | 64.8 | 13.9 | 34.8 | 53.0 |
| AMD EPYC 9V45 96-Core Processor | 30 | 150 | 7 | 0.4 | 1.0 | 2.4 | 2.4 | 2.8 |
| AMD EPYC 9V74 80-Core Processor | 60 | 300 | 95 | 2.8 | 8.5 | 17.0 | 27.2 | 36.6 |
| INTEL(R) XEON(R) PLATINUM 8573C | 15 | 75 | 6 | 0.7 | 2.6 | 5.2 | 3.3 | 4.8 |
| Intel(R) Xeon(R) 6975P-C | 90 | 450 | 146 | 2.6 | 18.4 | 14.9 | 22.1 | 33.6 |

## Threats to validity

- Instances are synthetic and generated by one seeded generator; results say nothing about real campuses.
- Solver stages that hit their time limit return the best solution found, not a proven optimum; time tiers differ by size, so times are only comparable within a size. The limit-hit counts show how often that happened.
- Methods are given equal optimisation seconds per size tier after a shared greedy start plan. Wall time differs: joint costs up to 402 s on large instances against 192 s for greedy, so its gains are bought with roughly twice the compute. Stages stop at wall-clock limits, so plans on the largest instances can depend on CPU speed; every run used one worker and had its machine to itself. Shards ran on GitHub-hosted runners, which may have different CPU models; the Machines section counts runs per CPU model. A separate check ran the smoke instances and three slow large ones six times each: joint and sequential were identical on every smoke instance, but on large load-90 instances that stop at a time limit, people moved (P) varied by up to 33% between runs and sequential's cancellations by 1, also on one CPU model (docs/results/cpu-variation-2026-12-04.md). Differences between methods smaller than that on large instances are within run-to-run noise.
- The primary comparison is joint against sequential on the lexicographic order (win / tie / loss) with paired Wilcoxon tests on C and P, Holm-adjusted over those two. Every other test is secondary and Holm-adjusted as one family (per section); p-values are descriptive and differences of zero are dropped by the test.
- A method without a plan is a solver limit, not a property of the instance; the sensitivity view scores it as the cancel-everything plan and counts it as a loss.
- Re-solve is given the same complete greedy start-plan hint as joint; the hint only guides its search and its objective (no P, D, S stages) is what defines it, so a re-solve that ends no better than the start plan is a search limit, not a different objective.
- Contract-net's wall-clock limit (the size tier's total solver seconds) starts after its initial auction, which equals greedy; on large instances the rounds it completes depend on CPU speed.
