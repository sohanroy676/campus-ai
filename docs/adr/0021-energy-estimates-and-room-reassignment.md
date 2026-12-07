# ADR-0021: Energy estimates and week-wide room reassignment

## Status
Accepted

## Date
2026-12-07

## Context
Phase 5 of the final plan: HVAC zones, a selectable target (cost, carbon, peak), conditioning lead time, a waste view, and week-wide room reassignment with class times fixed (ADR 0014). Building data is read-only advice: no control of HVAC, no savings claims without meter data. There is no meter or zone data for a real campus yet.

## Decision
1. **`[energy]` in the campus configuration** (`energy/model.py`): zones (rooms, kW while conditioned, lead time), a tariff and a carbon intensity by hour of day, a target, and `max_moves`. Off (no zones) by default and left out of the configuration hash, so the v1.0 preset hash is unchanged.
2. **Estimate**: a zone is conditioned from `lead_min` before a run of classes to its end; a gap no longer than the lead keeps it on. kWh, cost and CO2 integrate the zone loads over the conditioned time in 5-minute steps; peak is the largest sum of zone loads at one time; waste is conditioned time without a class. Labelled "configured loads, not metered" everywhere it is printed.
3. **Week-wide reassignment** (`energy/reassign.py`): a deterministic greedy over conditioning runs (shortest first, where lead time is the largest share): move every class of a run, at its own time, into a room of another zone (smallest that passes); keep the change only if the target falls and at most `max_moves` classes have moved. Every candidate timetable is checked with the shared validator on the whole week (no rule logic here). It plans a normal week ahead, so faults and holds are ignored and changes can be announced in advance.
4. **Not in the recovery objective**: recovery minimises cancellations and people moved; energy is a separate, slower decision. Mixing a kWh estimate into stage P would trade real people's moves for an unmetered estimate.
5. **Zone helpers** for campuses without zone data and for the evaluation: one zone per building, or one per room (split ACs, common in Indian colleges), load by seats.

## Alternatives considered
- **A CP-SAT model of the whole week with zone on/off variables**: exact, but the week-wide model of a medium campus is many times the recovery model, for an estimated objective. The greedy keeps every step rule-checked and explainable ("this lecture moves so block A can stay off on Tuesday afternoon").
- **Energy as stage E in recovery**: rejected (point 4).

## Consequences
- `smartcampus energy SCENARIO --config FILE [--reassign] [--target]` prints the estimate, the waste per zone, and a proposed reassignment.
- With per-room zones the reassignment lowers the estimated cost by about 6% on load-50 v2 instances and finds nothing at load 90 (no free rooms); these are estimates from assumed loads, not savings.
