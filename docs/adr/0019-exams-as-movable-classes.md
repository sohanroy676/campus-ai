# ADR-0019: Exams as movable classes

## Status
Accepted

## Date
2026-12-07

## Context
Phase 4 of the final plan: exams as movable classes with seating, invigilators, same-day limits and strict approval, and "who controls it" per exam type, with university exams locked by default. The officer interviews that were to shape this cannot happen for a long time; the user asked to finish without them, so the choices below are Claude's and are open to change. Constraints: rules only in `rules/` with `check` and `post` in agreement; v1.0 and v2 plans, models and the v1.0 preset hash unchanged.

## Decision
1. **Data**: `RecoveryProblem.exams` (`ExamOptions`, None = no exams): per class an `ExamInfo` (`exam_type`, `seats_per_student`, `invigilators`, `time_fixed`), plus `max_per_cohort_day` and `invigilators_available`. The configuration's `[exams]` maps class kinds to exam settings (`ExamKind`: type, seating factor, students per invigilator) and resolves them per class, like priority tiers; `time_fixed_types` (default `["university"]`) says which exam types keep their time.
2. **Seating** is part of R3: an exam needs `cohort size x seats_per_student` seats (`_shared.required_seats`). The R3 message for ordinary classes is unchanged.
3. **Who controls it** is part of R1 through `valid_starts`: a time-fixed exam's only start is its original one (if inside the window), so the campus may change its hall but not its time; if no hall is free it is cancelled and escalated. "Locked" means time-fixed rather than untouchable: a university fixes the date and time, but a campus allocates halls, and refusing any change would make a closed hall an unsolvable input.
4. **R9 exam_limits** (new rule): a cohort sits at most `max_per_cohort_day` exams a day (or as many as the timetable as given holds that day, if more); the exams in any slot need at most `invigilators_available` invigilators. Both are linear constraints per (cohort, day) and per slot behind the R9 literal. R9's literal is created only when the problem has exams, so a problem without exams builds exactly the v1.0 model (the solver and explain skip a missing literal).
5. **Never online**: `online_eligible` refuses an exam whatever the configuration says.
6. **Strict approval**: a new `exam_change` trigger fires for any moved, cancelled or online exam; `ApprovalPolicy.exam_changes` (default on) turns it off. It is a separate flag, not a name in `enabled`, so the v1.0 preset hash is unchanged (also left out of the hash at its default, like `[exams]` itself).
7. **Preset `india`**: the `standard` priorities and fairness, Saturday make-up slots, internal tests (campus-set) and semester-end exams (university-set, alternate seating). Priority weights 1/3/10 there remain provisional assumptions.

## Alternatives considered
- **Exams fully locked** (never movable): simplest, but a hall fault would leave a fixed class in a closed room, which makes the input infeasible (R2) instead of producing a hall swap. Rejected.
- **Invigilators as named faculty in R6**: more exact, but needs invigilation rosters the campus data does not have yet; a staff count is what an exam cell plans with. Can be added later as faculty on the exam class.
- **Same-day limit as a soft cost**: universities in India state it as a rule for students; kept hard.

## Consequences
- All five methods respect exams with no method-specific code (greedy and contract-net validate each step; the solvers get R9 from the model).
- The R9 literal changes the model only for problems with exams; v1.0 golden tests and v2 golden files are unchanged.
- The same-day limit is grandfathered: a (cohort, day) that the timetable as given already fills beyond the limit may keep that many exams, but a plan may not add one there. Without this, a real timetable with two internal tests on one day (common in the v2 data) would be unsolvable. The invigilator limit is not grandfathered: a timetable that already needs more staff than available is reported as an R9 error by the importer's quality check.
