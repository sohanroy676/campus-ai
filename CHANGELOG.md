# Changelog

All notable changes to this project are documented here.
Format follows Keep a Changelog. Generated from Conventional Commits — regenerate via the `/commit` command, do not hand-edit.

## [Unreleased]

### Added
- Add time model and core schemas
- Add hard-rule checks and plan validator
- Add CP-SAT encodings for hard rules
- Add source-side equipment contention to R4
- Add lexicographic objective stages and scorer
- Add lexicographic solve and infeasibility explanation
- Add start-shift stage between K and T
- Add append-only event store and state projection
- Add scenario file loader and demo scenario
- Add greedy recovery baseline
- Run one scenario end to end with joint or greedy
- Derive recovery window and movable classes
- Derive window and movable ids when a scenario omits them
- Add seeded synthetic scenario generator
- Freeze 12 small scenarios, keep medium as candidates
- Start joint from the greedy plan
- Add medium time tier and freeze medium scenarios
- Freeze small and medium grids, 135 each
- Add large time tier and freeze large set
- Add re-solve from scratch method
- Add sequential per-domain repair
- Add harness, stats and report; wire eval and compare
- Add approval triggers and the re-plan loop
- Add contract-net as the fifth method
- Stamp records with commit, settings and generator version
- Limit flags, run manifest, Holm statistics, wall-time report
- Live demo dashboard over the event log
- Shard the evaluation for GitHub Actions
- Start eval runs from bench branches only
- Add campus config, inbox and officer flow
- Add priority tiers and term fairness
- Add make-up slots and online fallback
- Add generator version 2
- Add the v2 evaluation sets
- Lock a class during a re-plan
- Plan alternatives and a cost card
- Inbox panel and cost card in the dashboard
- Add a configurable campus calendar
- Import CSV, iCal and ITC 2019 data
- Treat exams as movable classes
- Plan for uncertain repairs and maintenance
- Estimate HVAC energy and reassign rooms

### Changed
- Share stage K move cost with greedy
- Group R6 back-to-back constraints by time and building
- Share per-class literals; build objective per stage
- Check R6 only for people-sharing pairs that touch in time
- Index the R1 and R2 checks
- Cache fixed placements, add greedy-unchanged golden test

### Documentation
- Record scaffold status and add changelog config
- Record scaffold merge and push
- Add model spec and ADR 0002
- Update progress, roadmap and changelog
- Extend R4 in the spec and refresh memory-bank
- Record solver status and open spec questions
- Correct memory-bank after solver-stages merge
- Record Gate 1 and refresh memory-bank and changelog
- Record the sim-and-greedy merge in memory-bank
- Record impact/ in memory-bank, roadmap and changelog
- Hand off after impact/ merge
- Add next-session prompt
- Record frozen small set, R6 change and open medium question
- Record medium results after the second shrinking step
- Regenerate changelog and write next-session prompt
- Record confirmation of spec assumptions 1-24
- Set the evaluation set to 405 instances
- Rewrite the next-session prompt
- Record timing runs and hand off to the next session
- Record joint check on 240 frozen scenarios
- Hand off after the joint check on the frozen grid
- Hand off after the hint fix, baselines and eval harness
- Implement first, run the full evaluation last
- Record approval and re-planning decisions (ADR 0008)
- Specify contract-net and update the hand-off
- Record eval stamping in ADR 0007, spec and hand-off
- Record the contract-net subset check
- Hand off after the recovery loop, contract-net and eval stamping
- Record the large one-seed-per-cell check
- ADR 0007 estimate and policy, large re-check, hand-off
- Hand off before the freeze
- Demo guide, ADR 0011, hand-off
- Add README with setup and run instructions
- Record the CPU-variation test result
- Publish the v1.0 evaluation
- Add ADR 0013, spec updates and walkthrough
- Roadmap for the product goal and ADR 0014
- Add the officer and facilities kit
- Add the v2 evaluation and Phase 2 gate
- Evaluate Phases 3 to 6 and update docs

### Fixed
- Write an em dash in progress.md as UTF-8
- Hint every variable, not only decisions
- Start contract-net's limit after its first auction
- Give re-solve the greedy start-plan hint
- Count flat-priority runs by v2 tiers
- Keep a timetable's own same-day exams
- Name all nine rules in the summary

### Maintenance
- Add project docs, agent rules and CI config
- Scaffold uv project, package layout and CLI stub
- Shorten a comment to fit the line limit
- Fix a long docstring line, pin LF for smoke and golden files
- Bump actions/checkout from 4 to 7
- Bump gitleaks/gitleaks-action from 2 to 3
- Bump astral-sh/setup-uv from 5 to 7
