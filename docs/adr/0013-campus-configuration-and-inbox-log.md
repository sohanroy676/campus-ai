# ADR-0013: Campus configuration, a separate inbox log, and the officer workflow

## Status
Accepted

## Date
2026-12-04

## Context
Phase 1 of the final plan asks for a configuration file per campus with a v1.0 preset, notifications, approve/reject/what-if, two new objective terms (notice-period cost and same-room preference, both off by default), and a fix for the equipment-loan gap in re-planning. Constraints:

- The v1.0 results must not change: the preset must reproduce v1.0 plans exactly, and the frozen scenario files must stay byte for byte.
- Under ADR 0003 every simulation event raises the state version, so any event that is not a disruption or a plan (a notice, a rejection) would make pending plans stale. ADR 0008 put the approval inside `PlanApplied` for the same reason.
- Hard rules live only in `rules/`; a configuration must not be able to weaken them.
- Approval and notices must be repeatable: any decision should be traceable to the settings it was made under.

## Decision
1. **Configuration** (`config/model.py`): one validated, versioned TOML or JSON file (`schema_version = 1`) with `[objective]` (notice bands, same-room weight), `[approval]` (enabled triggers, the two thresholds) and `[notifications]` (routes per notice kind: roles and severity; digest window; escalation delay). It sets weights, thresholds and routing only. The `v1.0` preset (`config/presets/v1.0.toml`) has every option off and equals the default configuration; its hash is pinned in a test. Every `PlanApplied` written through the officer commands, and through `run --config`, stores the configuration hash. The optional objective terms travel on `RecoveryProblem.objective` (None when off), so `evaluate`, the solver stages and greedy read them through the same per-placement cost functions.
2. **Inbox log** (`inbox/`): notices, proposals (a valid plan waiting for approval, with the problem it was checked against) and decisions live in their own append-only SQLite file, by default `var/inbox.db` next to `var/campus.db`. Writing to it never changes the simulation state or its version.
3. **Officer workflow** (`coordinator/review.py`, CLI `incident`, `event`, `replan`, `approve`, `reject`, `whatif`, `inbox`, `config`): a plan that fires no trigger is applied at once; otherwise it becomes a proposal. Approving re-checks the stored plan with the validator, refuses a proposal whose log moved on (recorded as stale), appends `PlanApplied` with `approver = officer` and the officer's name, and marks any other pending proposal stale. Rejecting writes only a decision and a notice. A later event marks every pending proposal stale. What-if replays the log in an in-memory store and writes nothing.
4. **Equipment loans**: when re-planning, each move an applied plan made for a class that has already started becomes an `EquipmentLoan` (pool, units, until the class ends plus the return trip). R4 counts loans as lent out in both `check` and `post`; the hand-made and property agreement tests cover it.

## Alternatives considered
- **Notices as simulation events**: rejected; they would stale every pending plan (ADR 0003).
- **Pending plans in memory only** (as `recover --no-auto-approve` does): rejected; an officer decides later, in another command, so the proposal must persist with the problem it was checked against.
- **Objective weights in `SolverSettings`**: rejected; `evaluate()` and greedy do not see the settings, so the solver and the reference score could disagree.
- **Same-room preference in the tie-break stage T**: rejected; T only orders otherwise equal plans, so the preference would almost never act. Stage P is where officer-facing disruption is counted, as the research report suggested for the notice cost too.
- **A YAML configuration**: rejected; TOML is in the standard library (`tomllib`) and JSON is accepted for tools.

## Consequences
- The v1.0 evaluation is unchanged: `tests/golden/test_v1_preset.py` runs all five methods with the preset on six small frozen instances where no v1.0 run hit a time limit and compares plan fingerprints with `docs/results/v1.0/results.jsonl`; frozen files still regenerate byte for byte (empty `loans` and absent `objective` are left out of the JSON).
- New objective terms change P values; any evaluation that turns them on needs a new generator version or scenario set and its own Actions run, never `scenarios/frozen/`.
- Roles in routes are names only. Sign-in, real recipients and channels (email, SMS with DLT templates) are product-track work; nothing is sent outside the inbox log.
- The dashboard (`smartcampus demo`) does not show the inbox yet; the CLI is the Phase 1 demo path (`docs/phase1.md`).
