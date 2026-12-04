# ADR-0013: Widen the brief for a product and week-wide room reassignment

## Status
Proposed (applies after the v1.0 run; changes nothing in v1.0)

## Date
2026-12-04

## Context
The user's goal is now a product for a real campus in India, then more campuses, not only a research prototype. The brief excluded production deployment, real student or staff data, and any building-wide energy lever. The user also agreed to widen the brief for week-wide room reassignment, because a single recovery re-plan moves too few classes to save energy.

## Decision
- In scope from now: production deployment, a pilot with real data (cohorts, not named students, by default), exams as movable classes (university-run exams locked by default), week-wide room reassignment with class times fixed, per-campus configuration.
- Still out: full timetable generation, real HVAC or electrical control (building data is read-only advice), attendance, transport, a chatbot, savings claims without real meter data, the LLM checking rules, choosing plans or writing state.
- Configuration sets weights and parameters only; hard rules R1 to R8 stay in `rules/` and cannot be switched off. Each plan stores the config hash and author.
- New features are off in a "v1.0 preset" and live in new generator versions; `scenarios/frozen/` is never edited.

## Alternatives considered
- Keep the research-only brief: does not match the goal.
- Allow full timetable generation: a different problem and size; not needed for recovery.

## Consequences
- `memory-bank/projectBrief.md` and ROADMAP.md change; the 405 results stay valid because nothing here touches the frozen code paths.
- A privacy design (India's DPDP Rules, under-18 students), a legal review and a security review become gates before any pilot.
