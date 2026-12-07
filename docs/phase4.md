# Phase 4 walkthrough: exams

Phase 4 (ADR 0019) treats exams as classes the planner may move, with rules of their own. Nothing
changes for a campus without `[exams]` (v1.0 and v2 plans unchanged).

## Configure

```toml
[exams]
time_fixed_types = ["university"]   # who controls it: these keep their time, only the hall changes
max_per_cohort_day = 1              # a cohort sits at most this many exams a day (R9; a day the timetable already fills past this keeps its count)
invigilators_available = 12         # staff for exams at any one time (R9); leave out for no limit

[exams.kinds]                       # which kinds of class are exams
internal_test = { exam_type = "internal", seats_per_student = 1, students_per_invigilator = 40 }
sem_end_exam = { exam_type = "university", seats_per_student = 2, students_per_invigilator = 30 }

[approval]
exam_changes = true                 # any change to an exam needs the officer's approval
```

The `india` preset (`--config india`) has all of this plus Saturday make-up slots.

## What the planner does

- **Seating** (R3): an exam needs cohort size x `seats_per_student` seats; 2 is alternate seating.
- **Who controls it** (R1): a university exam keeps its time and may only change hall. If no hall
  is free at that time it is cancelled, and the `exam_change` trigger sends it to the officer to
  escalate to the university.
- **Same-day limit and invigilators** (R9): checked for every plan by every method.
- **Never online**, whatever `online_kinds` says.
- **Approval**: every moved or cancelled exam fires `exam_change`.

## Try it

```
smartcampus run scenarios/v2/small-l75-room-s6.json --config india
smartcampus import csv docs/examples/import --config india --out var/campus.json
```
