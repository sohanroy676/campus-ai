# ADR-0015: Priority tiers and term fairness (amends ADR 0002)

## Status
Accepted

## Date
2026-12-04

## Context
Phase 2 of the final plan asks for configurable class priority ("presets by assessment type and year, plus logged officer overrides; 2 to 3 tiers inside cancellations (C), a bounded multiplier inside people moved (P)") and for fairness counted over the term, with each cohort's move history carried into every weekly problem. Constraints:

- ADR 0002 keeps the objective lexicographic because a weighted sum "lets a large cost term hide a cancellation". Priority must not reopen that.
- The v1.0 preset must still reproduce the v1.0 plans exactly (`tests/golden/test_v1_preset.py`), and its configuration hash is pinned.
- All five methods must use the same objective, so comparisons stay fair.
- Configuration sets weights only; it never touches the hard rules.

## Decision
1. **Tiers**: 0 normal, 1 high, 2 critical. A class's tier is the higher of its kind's tier (`Activity.kind`, e.g. `lab`, `internal_test`) and its cohort's year's tier (`Cohort.year`), unless an officer override names the class. Overrides carry `by` and `reason`, so the configuration hash stored with every plan ties the plan to who raised or lowered which class and why. `apply_config` resolves tiers into `ObjectiveOptions.priority_tiers` for the problem at hand, so the solver, `evaluate` and greedy read one resolved map.
2. **Stage C** becomes a weighted count with `cancel_weights` (one per tier, tier 0 weight 1, never falling, at most 100). Cancellations still come first: no P, D, K, S or T amount can buy a cancellation. Within C the weights are bounded rather than lexicographic per tier, so saving one critical class can cost at most `cancel_weights[2]` normal ones; the gate asks for "high-priority cancellations fall with little cost to others", which a strict per-tier order could not promise.
3. **Stage P** multiplies a changed class's whole people cost by `people_multipliers[tier]` (1 to 5): moving an exam disturbs more than moving a tutorial of the same size.
4. **Term fairness**: `RecoveryProblem.prior_moves_this_term` carries each cohort's moves before this week; the caller (a scenario, later the product's term store) supplies it. A changed class adds `people x fairness_per_person x min(fairness_cap, term moves so far)` to P, this week's earlier moves included. It is linear per placement, so it needs no new solver variables.
5. **One-at-a-time methods** (greedy, contract-net's first auction) take classes by tier, highest first, then by original start (`handling_order`). Sequential and re-solve use the solver stages and get the weighted objective directly.
6. **Reporting**: eval records get `cancelled_by_tier` (raw counts) when priority is on; `smartcampus fairness <scenario> --db` prints moves per cohort this week and this term (the weekly fairness report left over from Phase 1).
7. **Compatibility**: every new setting is off by default. With priority off, stage C is built with the v1.0 expression. The configuration hash leaves out settings added after v1.0 while they hold their defaults, so the v1.0 preset keeps hash `179b0b11...`. New fields (`kind`, `year`, `prior_moves_this_term`) are left out of scenario JSON when unset, so frozen files regenerate byte for byte.

A second preset, `standard`, turns on notice bands, fairness 1 per person (cap 3), tiers `internal_test` 2, `lab` and `practical` 1, year 4 at least 1, `cancel_weights = [1, 3, 10]`, `people_multipliers = [1, 2, 3]`. These numbers are a starting point for the officer interviews, not findings.

## Alternatives considered
- **One solver stage per tier** (C2, then C1, then C0): strictly lexicographic, but it adds two solves per re-plan, and a single critical class could cancel any number of normal ones. Rejected for Phase 2; a campus that wants it can set weights above the number of movable classes it ever sees (bounded at 100).
- **Priority as a hard rule** (a critical class may never be cancelled): makes problems infeasible exactly when a disruption is worst. Rejected.
- **Weighting cancellations by cohort size**: ADR 0002 rejected it; priority is the officer's judgement, size is not.
- **Fairness as a hard cap on moves per cohort**: infeasible under large disruptions and not configurable by degree. Rejected.

## Consequences
- Stage C values are not class counts when priority is on; reports must show `cancelled_by_tier` next to C.
- The v1.0 evaluation is unchanged (golden test). Evaluations with priority on need generator v2 and their own scenario set and Actions run.
- The tiers and weights in `standard` must be checked with officers; the interviews may change them.
