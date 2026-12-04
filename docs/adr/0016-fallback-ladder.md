# ADR-0016: Fallback ladder: make-up slots and online classes

## Status
Accepted

## Date
2026-12-04

## Context
The final plan settles a fallback ladder for a class that cannot be re-planned in person inside the recovery window: (1) re-plan in person inside the affected days (v1.0), (2) a make-up slot later in the week or on Saturday, if the campus allows it for that kind of class, (3) online, only for kinds the campus marks online-capable, never labs or practicals, off by default, (4) cancel, with the conflicting rules named. Steps 2 and 3 "each need a rule in `rules/` and a cost tier" and are off in the v1.0 preset. Constraints: hard rules only in `rules/` with `check` and `post` in agreement; the v1.0 plans and preset hash must not change; all five methods must use the same objective.

## Decision
1. **Options** live on `RecoveryProblem.fallback` (`FallbackOptions`, None = v1.0) and in the configuration's `[fallback]` section: `makeup_kinds`, `makeup_days` (1 to 4), `makeup_per_person`, `online_kinds` (refuses `lab` and `practical`), `online_per_person`. Eligibility keys on `Activity.kind`.
2. **Make-up slot (R1)**: `valid_starts` adds every slot on the `makeup_days` teaching days after the window's last day, up to Friday, for an eligible class. R1's `check` and the decision variables both use it, so they agree by construction. Everything else (rooms, capacity, equipment, people, faults and holds on those days, fixed classes there) is checked by the existing rules.
3. **Online (R1, R6)**: `Plan.online` holds classes held online at their original time, with no room and no equipment. R1 counts online as the class's one fate and refuses it for a class that may not go online (wrong kind, or it needs equipment). R6 keeps the class's cohort and faculty busy at the original time in no building: it may not overlap another class of a shared person; the travel limit does not apply. CP-SAT: one `online[a]` literal per eligible class, in R1's exactly-one and in R6's pairwise exclusions. Hand-made, unit and property agreement tests cover both rules.
4. **Costs**: neither step is a cancellation, so stage C always prefers them to cancelling. In P a make-up placement adds `people x makeup_per_person`, an online class costs `people x (lateness + online_per_person)` plus the optional terms and the priority multiplier, and both count as a move of the cohort. In T a make-up placement adds 5000 and an online class 10000, so re-solve (which skips P) and sequential's later passes also follow the ladder. The defaults (2 and 4 per person) put make-up before online; a campus can change that order by its weights, and the officer review should check it.
5. **Methods**: greedy tries online only after every room has failed; contract-net bids online only after every room bid has failed; sequential's timing pass may use make-up slots, and a fourth pass (added only when some class may go online) may hold still-cancelled classes online; joint and re-solve get both from the model.
6. **Around the plan**: holding a class online fires the `cancellation` approval trigger (and `late_change` by its original start); notices say "held online"; the plan fingerprint includes `online` only when it is not empty, so v1.0 fingerprints are unchanged; a re-plan counts an online class as a move and makes it recoverable again if it has not started; eval records count `makeup_classes` and `online_classes`.

## Alternatives considered
- **Saturday make-up slots now**: the time model is Monday to Friday with week slots 0 to 99; adding Saturday touches every slot index and the frozen v1.0 encodings. Saturday waits for the configurable calendar in Phase 3; until then make-up slots are later weekdays.
- **Online as a virtual room**: a room with no building breaks the campus model (every building pair needs a walk time) and every room rule would need an exception. Rejected for a separate plan field.
- **Online at any time in the window**: more freedom, but it moves people's time as well as their place; the plan keeps the original time so only the mode changes.
- **A lexicographic stage per ladder step**: extra solves for every re-plan. The C-first order plus P and T surcharges give the ladder without new stages.

## Consequences
- The v1.0 evaluation and preset are unchanged (golden tests).
- Online classes carry no room, so later re-plans may need to place them again; a started online class whose room is still disrupted becomes movable and can only be held online or cancelled.
- The approval trigger list is unchanged (a new trigger name would change the v1.0 preset hash); online uses the cancellation trigger.
