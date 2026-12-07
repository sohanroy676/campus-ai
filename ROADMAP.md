# Roadmap

Goal (decided 2026-12-04): a product that re-plans rooms, equipment and timing after a campus disruption, first for one campus in India in shadow mode, later for more. The v1.0 research result is done. Full plan: the "Campus-ai: final project plan" Claude Doc (https://claude.ai/artifact/CgxUuJkPev4Q8tjbyG5VCr); evidence: the research report (https://claude.ai/artifact/WcZvsE9XYUVfMjQKMqGm1Y). Every phase ends at a gate you can stop at. New model features go in a new generator version and a new set, never `scenarios/frozen/`.

## Done (v0.1 to v0.5 research system)
- Gate 1 (2026-10-29): `smartcampus run` works end to end with the event log, greedy baseline and CP-SAT solver.
- Seeded generator and the frozen 405-instance set; five methods (greedy, sequential, re-solve, joint, contract-net); evaluation harness, statistics and report; repair-overrun loop and approval triggers (ADR 0008); live demo dashboard (ADR 0011).
- v1.0 run done (2026-12-04): all five methods on 405 instances in GitHub Actions (ADR 0012); plan on 2,025 of 2,025. Results: `docs/results/v1.0-evaluation-2026-12-04.md`. Wall-clock limits kept; CPU variation reported (`docs/results/cpu-variation-2026-12-04.md`).

## Phase 0: finish v1.0 (DONE 2026-12-04)
- Eval changes, `eval.yml` shards, CPU-variation test, freeze marker `bench/v1.0-freeze`, 405 run, report.
- Still open from Phase 0: officer review of 5 plans (waits for the interviews).

## Phase 1: configuration core (DONE 2026-12-04, ADR 0013)
- Built: config and v1.0 preset, inbox log, approve/reject/replan/what-if, notice and same-room terms (off by default), equipment-loan fix. Added later: lock a class (`--lock`), the fairness report (`smartcampus fairness`), plan alternatives (`replan --method` repeated), the cost card and the dashboard inbox. Nothing left over.
- Original scope:
- Per-campus config (versioned, validated, hash stored with each plan) and a "v1.0 preset" that reproduces v1.0 plans (golden test).
- Notifications in their own log (severity, digest, escalation); approve, reject, lock; what-if; plan alternatives; "what it cost" card; fairness report.
- Notice-period cost and same-room preference (off in the v1.0 preset); fix the equipment-loan gap in `coordinator/replan.py`.

## Phase 2: priority, fairness, fallback (DONE 2026-12-05, ADRs 0015 to 0017; gate in `docs/results/v2-evaluation-2026-12-05.md`)
- Built: priority tiers with officer overrides, term fairness, make-up slots and online fallback, generator v2 with `scenarios/v2/` and `scenarios/v2-flat/` (`docs/phase2.md`). Make-up slots fall on the next weekday until the Phase 3 calendar. Gate result: joint vs sequential 162 / 57 / 6; priority cuts critical cancellations 10 to 0 and high 108 to 60, but costs 84 more normal ones (total +13%), so the weights stay provisional until the interviews.
- Priority presets and officer overrides mapped to 2 to 3 tiers in C and a multiplier in P (ADR 0002 amendment); fairness over the term.
- Fallback ladder: in-person re-plan, make-up slot, online (only online-capable class types, off by default), cancel.
- Generator v2: priorities, power cuts, heat-driven AC faults, Saturday make-up slots. All five methods use the same objective.

## Officer and facilities interviews (postponed indefinitely, 2026-12-07)
- Review of 5 plans; re-rank Phases 3 to 6 from the findings. The pilot is gated on this.
- Kit ready (2026-12-04): `docs/interviews/` (session plans, the 5-plan review pack, feedback template). Needs people to run it.
- The user cannot run interviews for a long time and asked to finish the project without them (2026-12-07). Claude ranked the phases: 3 (calendar and data, needed by every later phase), 4 (exams), 6 (uncertainty and maintenance), 5 (energy, simulated estimates only). Priority weights 1/3/10 stay provisional: they are assumptions, not interview results.

## Phase 3: configurable calendar and real data (DONE 2026-12-07, ADR 0018, `docs/phase3.md`)
- Built: `[calendar]` (teaching days, hours, slot length, make-up-only days such as Saturday); CSV, iCal and ITC 2019 import with data-quality checks that reuse the rule validator; synthetic equipment for ITC. Not built: the Southampton room mix (needs the published data, unreachable from the cloud session); the ITC loader is tested on a hand-made instance only.
- Original scope: teaching days, hours and slot length from config (v1.0 stays Monday to Friday, 30 minutes); ITC 2019 loader with synthetic equipment; Southampton room mix; CSV and iCal import with data-quality checks.

## Phase 4: exams (DONE 2026-12-07, ADR 0019, `docs/phase4.md`)
- Built: `[exams]` (kinds that are exams, alternate seating, invigilators per students), rule R9 (same-day limit, invigilator capacity), time-fixed university exams (hall may change, time may not), never online, `exam_change` approval trigger, `india` preset.
- Original scope: Exams as movable classes with seating, invigilators, same-day limits, strict approval; "who controls it" per exam type (university exams locked by default).

## Phase 5: energy (DONE 2026-12-07, ADR 0021, `docs/phase5.md`)
- Built: `[energy]` (zones, kW, lead time, tariff and carbon by hour, target cost/carbon/peak), `smartcampus energy` (estimate, waste per zone) and `--reassign` (week-wide room reassignment with times fixed, rule-checked, move cap). Estimates from configured loads only; no savings claims.
- Original scope: HVAC zones, selectable target (cost, carbon, peak), conditioning lead time, waste view; week-wide room reassignment with times fixed (ADR 0014). Simulated estimates only.

## Phase 6: uncertainty and maintenance (DONE 2026-12-07, ADR 0020, `docs/phase6.md`)
- Built: `smartcampus risk` (lognormal repair times, quantile planning, sampled exposure), degradation model and `room-risk`, risk-aware placement (`risk_per_person`), `maintain` (jobs in idle slots as planned closures). All constants are assumptions until real fault and repair logs exist.
- Original scope: Recovery over sampled repair times; degradation model, risk-aware placement, maintenance in idle slots.

## Phases 3 to 6 check (DONE 2026-12-07, `docs/results/phases3-6-evaluation-2026-12-07.md`)
- 75 small v2 instances, 495 runs, all valid. Joint still beats sequential under `standard` (58 / 15 / 2) and `india` (56 / 18 / 1); `india` cuts joint cancellations 69 to 53. Planning on P80 repair times cuts re-hits 1.09 to 0.20 a plan but doubles cancellations. Room reassignment cuts estimated energy cost 8.4% at load 50 and nothing at load 90. All settings provisional until the interviews.

## Product track (alongside Phases 1 to 3)
- Sign-in and roles, audit, PostgreSQL and deployment, reliability fallbacks, real web UI, security review, privacy and legal review (India's DPDP Rules, about May 2027).
- Pilot gate: interviews done, legal review done, `PRE-DEPLOY-CHECKLIST.md` passed; shadow mode for a full semester first (earliest July 2027, more likely January 2028).
- After the first pilot: multi-campus tenants, student information system integration.

## Explicitly not planned
- Real HVAC, building or safety system control (building data is read-only advice).
- Generating a full timetable from scratch.
- Attendance, transport and shuttles, a chatbot.
- Real-world savings claims without real meter data.
- The LLM checking rules, choosing plans or writing state.
