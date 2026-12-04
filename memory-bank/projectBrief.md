# Project brief

## What and who
A simulated campus that recovers from disruptions, such as a lab lost to an AC failure. It re-plans rooms, equipment and timing together in one CP-SAT model while changing as little as possible. It is built for the timetabling officer who approves re-plans. Students, faculty and examiners judge it by the evidence it produces.

## v1 goal
Show, on the 405 instances of the frozen v1.0 evaluation set (20 smoke instances are separate and not counted), whether joint minimal-change recovery beats sequential per-domain repair. Also show whether contract-net negotiation between agents can match a centralized solver.

## Success criteria
- No plan from our system breaks a hard rule. The shared rule library checks every plan.
- Every scenario gets either a valid plan or a list of the rules that conflict.
- All 5 comparators run on the frozen instance set: greedy, sequential, re-solve from scratch, joint CP-SAT and contract-net.
- Results are reported as medians and IQR, win/tie/loss counts and paired Wilcoxon tests, with threats to validity.
- Every run can be repeated exactly from its seed, generator version and solver settings.
- A timetabling officer reviews 5 plans, and their feedback is recorded.
- The demo cascade (AC failure, then a repair overrun) runs end to end, with saved outputs as a fallback.

## Direction after v1.0 (decided 2026-12-04, ADR 0013 proposed)
The goal is a product for a real campus in India, then more campuses. Plan: `ROADMAP.md` and the "Campus-ai: final project plan" Claude Doc. Finish and publish v1.0 first; the changes below apply after it and never touch `scenarios/frozen/`.
- In scope after v1.0: production deployment, a shadow-mode pilot with real data (cohorts, not named students, by default), exams as movable classes, week-wide room reassignment with class times fixed, per-campus configuration (priority presets, notification routing, energy target).
- Evaluation runs go to GitHub Actions (ADR 0012, proposed). Under wall-clock limits on mixed CPUs, "repeated exactly" means repeatable within the measured variation unless deterministic limits pass the quality gate.

## Explicitly out of scope
- Real building, HVAC or electrical control (building data is read-only advice).
- Generating a full timetable from scratch.
- Transport and shuttles, attendance, a chatbot.
- Any claim of real-world savings without real meter data.
- Letting the LLM check rules, choose plans or write state.
- Until ADR 0013 is accepted and v1.0 is done: production deployment and real student or staff data (people are modeled only as cohorts and faculty).