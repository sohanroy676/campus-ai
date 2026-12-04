# ADR-0017: Generator version 2 and the v2 evaluation set

## Status
Accepted

## Date
2026-12-04

## Context
Phase 2 features (priority, term fairness, the fallback ladder) need scenarios that carry what they key on, and the final plan asks generator v2 for "priorities, power cuts with generator-backed rooms, heat-driven AC faults, Saturday make-up slots", with all five methods on the same objective. Version 1 output and `scenarios/frozen/` must not change.

## Decision
1. `generate_scenario(..., version="2")` uses its own random stream (`"2/size/load/severity/seed"`), so version 1 files regenerate byte for byte.
2. Version 2 adds: a year of study (1 to 4) per cohort; a kind per class (`lab` for lab rooms; otherwise `internal_test` 8%, `tutorial` 25%, `lecture` the rest); a term move history per cohort (0 to 4 earlier moves); two severities: `power_cut` (one building loses power for the disruption, a quarter of its other rooms, at least one, are on generator backup and stay usable) and `heatwave` (the target room and a fifth of all other rooms lose air conditioning for the same interval).
3. The v2 objective and fallback ladder (`V2_CONFIG`, equal to the `standard` preset's settings, checked by a test) are resolved into every v2 scenario file, so the file alone repeats a run and every method reads the same objective.
4. Variant `flat-priority` is the same instance with priority weights off, to measure what priority changes.
5. **Saturday make-up slots are not in v2**: the time model is Monday to Friday until the Phase 3 calendar (ADR 0016); make-up slots fall on the next weekday.
6. **v2 set** (`scenarios/v2/`): small, medium and large x loads 50, 75, 90 x five severities x five seeds. Seeds are set by load (50: 1 to 5, 75: 6 to 10, 90: 11 to 15), so the existing eval workflow, which shards by seed, runs 15 shards of 15 instances, each with five instances of every size. Spreading large instances over all shards keeps each shard well inside its 300-minute limit: a large load-90 heatwave instance took about 25 minutes for all five methods in a local check. `scripts/make_v2_sets.py` writes both sets. `scenarios/v2-flat/` holds the flat-priority variant of the same instances. `tests/golden/test_v2_set.py` regenerates both byte for byte.

## Consequences
- v2 results are not comparable with v1.0 numbers: the objective, the disruptions and the timetables differ.
- Make-up options roughly double the decision variables of eligible classes; the v2 run measures whether the time tiers still hold.
