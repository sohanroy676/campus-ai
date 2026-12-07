# Phase 3 walkthrough: calendar and real data

Phase 3 (ADR 0018) lets a campus set its own teaching week and bring in its own timetable. The
default calendar is the v1.0 one, so v1.0 and v2 plans and files are unchanged
(`tests/golden/test_v1_preset.py`, `test_frozen_set.py`, `test_v2_set.py`).

## The calendar

Add a `[calendar]` section to the campus configuration:

```toml
[calendar]
days = [0, 1, 2, 3, 4]       # teaching days, 0 = Monday
makeup_only_days = [5]       # Saturday: make-up slots only
day_start_min = 480          # 08:00
day_end_min = 1080           # 18:00
slot_minutes = 30            # 15, 20, 30, 45 or 60
```

- Re-plans inside the affected days use only teaching days.
- With the fallback ladder on (`[fallback] makeup_kinds`), a make-up slot may go on the next
  `makeup_days` open days, make-up-only days included. A Friday class that v1.0 had to cancel can
  move to Saturday.
- A scenario must fit its calendar: every class on a slot of a teaching day, slot lengths equal.
  `apply_config` refuses a configuration that does not fit the scenario.

## Importing a timetable

| Command | Input |
| --- | --- |
| `smartcampus import csv FOLDER --out scenario.json` | `rooms.csv`, `cohorts.csv`, `timetable.csv`, optional `walks.csv`, `equipment.csv` |
| `smartcampus import ical FILE.ics --campus FOLDER --out scenario.json [--week-of 2027-01-11] [--tz Asia/Kolkata]` | one VEVENT per class, rooms and cohorts from the CSVs |
| `smartcampus import itc PROBLEM.xml SOLUTION.xml --week 0 [--equipment-seed 1]` | an ITC 2019 instance and solution |

All take `--config FILE` for the calendar. Examples of every format are in
`docs/examples/import/`; the column list is at the top of `importer/csv_files.py`, the iCal
properties at the top of `importer/ical.py`.

Each import prints a data-quality report and writes nothing when there are errors. Errors list
the file and line: bad values, unknown rooms or cohorts, ids used twice, times off the calendar's
slots, and every hard rule the timetable already breaks as given (a double booking is R2, an
overfull room R3, a clash R6, missing equipment R4). A missing walking time is assumed with a
warning (`--default-walk`, 10 minutes).

The result is a scenario at rest (nothing disrupted). Disrupt it with `smartcampus event` or
`smartcampus incident` and re-plan as usual.

## ITC 2019

The loader keeps one teaching week, a cohort per ITC class, one room type and no faculty, and
rounds times to the calendar's slots (ADR 0018 lists every approximation). The ITC site is not
reachable from the cloud session, so it is tested on a hand-made instance in the published
format. Put real files in `data/itc2019/` (gitignored) to use it.
