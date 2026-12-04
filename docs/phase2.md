# Phase 2 walkthrough: priority, fairness and the fallback ladder

Phase 2 (ADRs 0015 to 0017) lets a campus say which classes matter most, spreads changes fairly
over the term, and adds make-up slots and online teaching before a class is cancelled. Every option
only sets weights or allows extra placements; the hard rules R1 to R8 always hold. The v1.0 preset
turns all of it off, so v1.0 plans are unchanged (`tests/golden/test_v1_preset.py`).

## What a campus configures

Start from `src/smartcampus/config/presets/standard.toml` (`--config standard`):

- `[priority]`: a tier per class (0 normal, 1 high, 2 critical) from its kind (`by_kind`) and its
  cohort's year (`by_year`); the higher one wins. Officer `overrides` keep who set them and why.
  Cancelling a tier-t class counts `cancel_weights[t]` times in stage C; moving its people costs
  `people_multipliers[t]` times as much in stage P.
- `[objective]`: `fairness_per_person` adds cost per person for each earlier move of a cohort this
  term (`RecoveryProblem.prior_moves_this_term`), up to `fairness_cap` moves.
- `[fallback]`: kinds that may take a make-up slot (any free slot on the next `makeup_days`
  teaching days) and kinds that may be held online at their original time (never labs or
  practicals, nor classes that need equipment). The ladder is in-person re-plan, make-up, online,
  cancel: make-up and online cost extra people and a tie-break surcharge, so every method prefers
  an in-person room when one fits.

## Commands

| Command | What it does |
| --- | --- |
| `smartcampus config standard` | Print the preset, its hash and whether priority is on |
| `smartcampus run SCENARIO --config standard` | Plan under the preset; the report marks online classes |
| `smartcampus fairness SCENARIO [--db]` | This week's changes per cohort, with term totals |
| `smartcampus generate --generator-version 2 --severity heatwave` | A v2 scenario (kinds, years, term history, power cuts, heatwaves) |

## Generator v2 and the evaluation sets

`scenarios/v2/` holds 225 instances: three sizes x loads 50, 75, 90 x five severities (room,
building, hold, `power_cut`, `heatwave`) x five seeds, with seeds set by load (50: 1 to 5, 75: 6
to 10, 90: 11 to 15) so each Actions shard holds one load and every size. `scenarios/v2-flat/` is
the same instances with priority weights off; comparing the two measures what priority changes.
`scripts/make_v2_sets.py` writes both and `tests/golden/test_v2_set.py` checks them byte for
byte. v2 numbers are not comparable with v1.0: the objective, disruptions and timetables differ.

The Phase 2 gate: on the v2 set, high-priority cancellations fall against the flat variant at
little cost to other classes, and joint still beats sequential. Results go to `docs/results/v2/`.
