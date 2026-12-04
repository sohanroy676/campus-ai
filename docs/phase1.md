# Phase 1 walkthrough: configuration, approval and notices

Phase 1 (ADR 0013) adds a campus configuration, an inbox log beside the event log, and the
officer commands. Everything runs offline; nothing is sent outside `var/inbox.db`.

## Files

- `src/smartcampus/config/presets/v1.0.toml`: the v1.0 preset. Every Phase 1 option is off, and
  plans made with it equal the v1.0 evaluation's (`tests/golden/test_v1_preset.py`). Copy it to
  start a campus file.
- `docs/examples/campus.toml`: an example with notice-period cost and same-room preference on.
- `docs/examples/overrun.json`: a repair overrun for the scenario below.
- `var/campus.db`: the event log (simulation state). `var/inbox.db`: notices, proposals and
  decisions. Both are append-only.

## Commands

| Command | What it does |
| --- | --- |
| `smartcampus config [FILE]` | Check a configuration; print it and its hash |
| `smartcampus incident SCENARIO` | New logs; log the disruptions, notify, propose a plan |
| `smartcampus event SCENARIO EVENTS` | Log later events; pending plans go stale; propose again |
| `smartcampus replan SCENARIO` | Another proposal for the same state (other method or config); repeat `--method` (up to 3) for alternatives side by side |
| `smartcampus approve N --by NAME` | Apply proposal N; the others go stale |
| `smartcampus reject N --by NAME --reason TEXT` | Reject proposal N; the event log is not touched |
| `smartcampus whatif SCENARIO EVENTS [--db]` | Plan as if the events happened; nothing is written |
| `smartcampus inbox [--role R] [--now MIN]` | Send due escalations; show deliveries and digests |

All take `--config` (a file or `v1.0`, the default). `incident`, `replan` and `whatif` take `--lock CLASS` (repeatable) to keep a class at its room and time; a class a disruption hits cannot be locked. Every plan is shown with a "what it costs" card (classes changed, people, cohorts, other building, equipment moved, shortest notice). A plan that fires no approval trigger is
applied at once, unless it is one of several alternatives (`officer_choice`). The simulation has no wall clock: decisions are stamped with the event log's
clock, and `inbox --now` only says how much time has passed for escalations.

## Walkthrough

A small frozen scenario (an AC failure in `B1-lab-02` on Friday, plan time Fri 10:30). The plan
moves a class to another building, so it waits for approval; left undecided for 30 minutes it
escalates. The officer checks a repair overrun with `whatif`, rejects the first plan, logs the
overrun, asks for a plan under the campus configuration (which stops a class being pulled forward
to start right away) and approves it. Stage values under another configuration include its extra
P terms, so they are not comparable with v1.0 values.

```text
$ smartcampus incident scenarios/frozen/small-l75-room-s2.json
Config: v1.0 (179b0b113e74)
Plan: C 0  P 38  D 30  K 0  S 180  T 1008
Waiting for approval as proposal 1 (cross_building).
Notices (1):
  [warning] Fri 10:30 to officer: Plan 1 needs approval (cross_building)

$ smartcampus inbox --now 6420 --role officer
Fri 10:30 to officer [warning]: ac_failure fault closes B1-lab-02
Fri 10:30 to officer [warning]: Plan 1 needs approval (cross_building)
Fri 11:00 to officer [critical]: Plan 1 undecided for 30 min
3 delivery(ies); pending proposals: [1]

$ smartcampus whatif scenarios/frozen/small-l75-room-s2.json docs/examples/overrun.json --db var/campus.db
What-if (nothing written):
Plan: C 0  P 84  D 60  K 0  S 240  T 1008
Notices (7):
  [warning] Fri 11:00 to officer, facilities: Repair overrun: fault fault-01 now lasts until Fri 16:30
  [warning] Fri 11:00 to officer: This plan needs approval (cross_building, late_change)
  [info] Fri 11:00 to officer: Plan applied: 4 class(es) changed, 0 cancelled
  [info] Fri 11:00 to cohort:coh-002, faculty:fac-015: act-0229 moves to B2-lab-01 at Fri 13:00
  [info] Fri 11:00 to cohort:coh-005, faculty:fac-016: act-0236 moves to B2-lab-01 at Fri 11:00
  [info] Fri 11:00 to cohort:coh-016, faculty:fac-007: act-0237 moves to B1-lab-01 at Fri 13:30
  [info] Fri 11:00 to cohort:coh-012, faculty:fac-004: act-0240 moves to B1-lab-01 at Fri 15:30
Would need approval: cross_building, late_change

$ smartcampus reject 1 --by Officer A --reason check the overrun first
Proposal 1 rejected by Officer A.
Notices (1):
  [info] Fri 10:30 to officer: Plan 1 rejected by Officer A

$ smartcampus event scenarios/frozen/small-l75-room-s2.json docs/examples/overrun.json
Plan: C 0  P 84  D 60  K 0  S 240  T 1008
Waiting for approval as proposal 2 (cross_building, late_change).
Notices (1):
  [warning] Fri 11:00 to officer: Plan 2 needs approval (cross_building, late_change)

$ smartcampus replan scenarios/frozen/small-l75-room-s2.json --config docs/examples/campus.toml
Plan: C 0  P 266  D 90  K 0  S 120  T 1009
Waiting for approval as proposal 3 (people_moved, cross_building).
Notices (1):
  [warning] Fri 11:00 to officer: Plan 3 needs approval (people_moved, cross_building)

$ smartcampus approve 3 --by Officer A
Proposal 3 approved by Officer A and applied.
Notices (6):
  [info] Fri 11:00 to officer: Plan applied: 4 class(es) changed, 0 cancelled
  [info] Fri 11:00 to cohort:coh-002, faculty:fac-015: act-0229 moves to B2-lab-01 at Fri 13:00
  [info] Fri 11:00 to cohort:coh-005, faculty:fac-016: act-0236 moves to B2-lab-02 at Fri 14:00
  [info] Fri 11:00 to cohort:coh-016, faculty:fac-007: act-0237 moves to B1-lab-01 at Fri 13:30
  [info] Fri 11:00 to cohort:coh-012, faculty:fac-004: act-0240 moves to B1-lab-01 at Fri 15:30
  [info] Fri 11:00 to officer: Plan 2 stale by system

$ smartcampus inbox --role cohort:coh-005
Fri 11:00 to cohort:coh-005 [info]: act-0236 moves to B2-lab-02 at Fri 14:00
1 delivery(ies); pending proposals: none
```
