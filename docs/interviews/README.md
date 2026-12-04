# Officer and facilities interviews

The gate between Phase 2 and Phase 3 (ROADMAP): review five plans with a timetabling officer,
talk to facilities, and re-rank Phases 3 to 6 from what they say. The pilot is gated on this.
Only people can run these sessions; this folder holds what they need.

## Files

- `plan-review-pack.md`: five recovery plans, each with what happened, the class changes, the
  "what it costs" card and the approval triggers, and the questions to ask. Regenerate with
  `uv run python scripts/make_review_pack.py` (about 40 seconds).
- `feedback-template.md`: one copy per officer; the recorded feedback.
- This file: the session plans.

## Timetabling officer session (about 60 minutes)

1. Five minutes: what the tool does and does not do. It proposes; the officer decides. It never
   controls buildings, never sees named students, and the AI model does not choose plans.
2. Ten minutes: how disruptions are handled today. Ask for the last real one: what broke, who
   decided, how long it took, who was told and how.
3. Thirty minutes: the five plans in `plan-review-pack.md`, one at a time, with the questions under
   each. If possible, show plan 1 live on the dashboard (`smartcampus demo`) and let them compare
   the five methods; locking a class and filing alternatives are in the officer CLI
   (`docs/phase1.md`).
4. Ten minutes: the "across the plans" and re-ranking sections of the feedback template.
5. Five minutes: data for a shadow pilot (last section of the template).

## Facilities session (about 30 minutes)

- Which faults close rooms, and how often (AC, power, projectors, network, leaks)? Ask for the
  last three.
- How long do repairs take, and how often do they overrun? Who reports the end of a repair?
- Generator backup: which rooms, for how long; what happens in a power cut today?
- Heat: which rooms become unusable in summer, from what temperature or time of day?
- Moving equipment between rooms: who does it, how long it takes, what may not move.
- Read-only data the tool could use (fault tickets, BMS alarms), and who owns it. The tool will
  never control a building system.

## Afterwards

- Save each filled template as `docs/interviews/feedback-YYYY-MM-DD-<role>.md` (no names without
  consent).
- Write the findings and the new phase order into ROADMAP and a short ADR; record any rule we
  break as an issue before Phase 3 starts.
