# ADR-0020: Uncertain repair times, room risk and maintenance in idle slots

## Status
Accepted

## Date
2026-12-07

## Context
Phase 6 of the final plan: recovery over sampled repair times; a degradation model; risk-aware placement; maintenance in idle slots. There is no repair-time, asset or meter data and no facilities interview, so every constant is an assumption that the docs must call one. Constraints: rules only in `rules/`; v1.0 and v2 behaviour unchanged.

## Decision
1. **Repair times** (`uncertainty/repair.py`): a fault's interval is the estimate; the real length is lognormal with the estimate as median and `spread` (default 0.5) as sigma of the log. `robust_problem(problem, quantile)` stretches every non-maintenance fault to that quantile and derives the window and movable classes again; `exposure(problem, plan, samples, seed)` counts, over seeded samples, the plan's classes that land in a still-closed room, using the validator's R2 on the sampled problem (no second copy of the rule). Both plans are scored against samples of the same estimates. CLI `smartcampus risk` prints cancellations, people moved and classes hit again for the estimate plan and the quantile plan. Robust planning is a choice the officer makes per incident, not a configuration default: it moves more people now to avoid a cascade later.
2. **Degradation model** (`maintenance/degradation.py`): per asset a daily hazard `base[kind] x (age/life)^2 x (1 + 0.5 x faults in 90 days) x (1 + days since service / 365)`, capped at 0.5; a room's risk is the chance in percent that one of its assets fails within the horizon (7 days). Stored on `Room.risk` (None by default, left out of JSON) by `smartcampus room-risk`.
3. **Risk-aware placement**: `ObjectiveOptions.risk_per_person` adds `people x weight x risk / 10` (rounded down) to stage P for a changed class placed in a risky room. Only changed classes pay it, so risk never moves a class that is fine where it is. It shares the per-placement cost function with `evaluate` (property test). Off by default and hash-excluded; on (1) in the `india` preset.
4. **Maintenance in idle slots** (`maintenance/schedule.py`): jobs (room, minutes, due day) go to the earliest slot of an open day after plan time where the room has no class, fault or hold, with at most `crews` at once; riskier rooms and earlier due days first. Jobs become planned closures (`Fault(kind="maintenance")`), so the existing rules keep later re-plans out of them; a test checks they affect no class. CLI `smartcampus maintain`.

## Alternatives considered
- **A stochastic program over samples** (one model with a scenario per sample): the right tool once repair data exists, but many times the model size for an assumed distribution. Quantile planning plus sampled exposure gives the officer the trade-off now.
- **Risk as a hard rule** (never use a room above x%): would turn an uncalibrated score into cancellations. Rejected for a weight.
- **Maintenance inside the CP-SAT recovery model**: jobs are not classes and have their own deadline logic; a greedy first-fit over idle slots is enough at campus scale and never moves a class.

## Consequences
- No savings or reliability claims: the hazard constants and the spread are assumptions until a campus provides fault and repair logs (stated in `docs/phase6.md` and the final report).
- `Room.risk` and `risk_per_person` leave v1.0 and v2 scenarios, models and the v1.0 preset hash unchanged.
