# ADR-0018: Configurable calendar and data import

## Status
Accepted

## Date
2026-12-07

## Context
Phase 3 of the final plan: teaching days, hours and slot length from configuration (v1.0 stays Monday to Friday, 08:00 to 18:00, 30 minutes), Saturday make-up slots (deferred from ADR 0016), and a way to bring a real campus's timetable in: CSV and iCal import with data-quality checks, and an ITC 2019 loader with synthetic equipment. Officer interviews that were meant to re-rank Phases 3 to 6 cannot happen for a long time; the user asked to finish the project without them. Constraints: v1.0 and v2 plans, scenario files and the v1.0 preset hash must not change; hard rules live only in `rules/`.

## Decision
1. **`Calendar`** (`domain/time.py`): `days`, `makeup_only_days`, `day_start_min`, `day_end_min`, `slot_minutes` (15, 20, 30, 45 or 60; the day must hold whole slots and start on a multiple of the slot length). `V1_CALENDAR` is the default and answers exactly as the v1.0 module functions (unit test over every quarter hour of the week). `RecoveryProblem.calendar` is None for the v1.0 calendar and left out of scenario JSON, so every frozen and v2 file is unchanged byte for byte.
2. **Where the calendar is used**: `valid_starts` (so R1's check and the decision variables agree by construction), the make-up days (the next `makeup_days` open days after the window, make-up-only days included), the end of the week for moves (R4, R5 and the start bounds), the impact window and the re-plan window. Slot keys for R2 and R6 are `minute // slot length`, which is the same grouping as the v1.0 week slot index.
3. **Activities**: `Activity.slot_minutes` (None = 30) keeps `duration_slots` meaningful under another slot length. The activity alone checks only that it is aligned inside one day; the problem checks that it lies on a slot of a teaching day of its calendar and that the slot lengths match. (One unit test moved from the activity to the problem for this.)
4. **Configuration**: `[calendar]` in the campus configuration; left out of the configuration hash while it holds the default, so the v1.0 preset hash is unchanged. `apply_config` sets the problem's calendar and raises `ConfigError` when the scenario does not fit it.
5. **Import** (`importer/`): CSV files, an .ics file plus the campus CSVs, or an ITC 2019 problem and solution become a scenario at rest (nothing disrupted). Every importer only produces rows; `importer/build.py` builds the problem and checks it, reporting every problem at once with file and line. The data-quality check runs the rule validator on the timetable as given (every class kept in place over the whole week), so double bookings, overfull rooms, clashes and missing equipment are reported as the rule they break, never by a second copy of a rule. Nothing is written when there is an error. Missing walking times are assumed (default 10 minutes) with a warning.
6. **ITC 2019 approximations**: one teaching week; a cohort per ITC class (student-level clashes dropped, which also keeps people as cohorts); no faculty (ITC has none); one room type; rooms with travel entries become their own buildings, the rest share one; starts rounded down and lengths up to the calendar's slots, with a warning; seeded synthetic equipment on 20% of rooms. The ITC site is blocked from the cloud session, so the loader is tested on a hand-made instance in the published format (`docs/examples/import/`), not on a real one.

## Alternatives considered
- **Global calendar constants set at start-up**: no change to call sites, but two campuses (or a test) could not use different calendars in one process, and the v1.0 golden tests would depend on process state. Rejected.
- **Durations in minutes on `Activity`**: clearer, but changes every scenario file. Rejected for the optional `slot_minutes`.
- **An `icalendar` dependency**: the subset needed (unfolding, parameters, DTSTART/DTEND/DURATION, weekly RRULE) is small; the standard library suffices and avoids a new dependency.
- **The Southampton room mix for the generator**: needs the published data, which the cloud session cannot fetch; left for when the files are available.

## Consequences
- Saturday make-up slots exist (`makeup_only_days = [5]`); a Friday class that v1.0 must cancel can move to Saturday.
- A campus can import its own week, disrupt it with `smartcampus event` / `incident`, and re-plan it.
- iCal recurrence is limited to weekly events; exceptions (`EXDATE`, `RECURRENCE-ID`) are not read.
