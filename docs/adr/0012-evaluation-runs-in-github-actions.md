# ADR-0012: Evaluation runs in GitHub Actions

## Status
Proposed (replaces the run-safety part of ADR 0007 once accepted)

## Date
2026-12-04

## Context
ADR 0007 planned one 20 to 30 hour run on a single machine. The user has no machine for that, so the 405 run and later runs go to GitHub Actions. Hosted runners are free and unlimited on a public repo (4 CPU, 16 GB), a job may run 6 hours, and 20 jobs run at once per account (shared with other repos and CI). Stages stop at wall-clock limits, so a runner with a slower CPU can return a different plan.

## Decision
- Shard by seed: 15 jobs, each running all 27 cells and all 5 methods of its instances (`smartcampus eval scenarios/frozen --pattern "*-s<N>.json"`), one job per runner. About 1.4 to 1.7 hours per shard measured locally; step timeout 300 minutes, job 345.
- `eval.yml` is `workflow_dispatch` only, on `main` by PR, run on a tag. Pinned runner image, uv and Python; `uv sync --frozen`; clean-tree check; uploads with `if: always()`; results also printed as base64 blocks in the log.
- Records carry `cpu` (read from `/proc/cpuinfo`) and `plan_hash`. A `merge` command keeps whole instances from one attempt, refuses mixed code or package versions, requires 2,025 records and writes the only `report.md`, with a per-CPU breakdown.
- A CPU-variation test runs before the freeze tag. Wall-clock limits are accepted if at most 1 of 23 test instances differs in C or P for joint or sequential and no no-plan appears. Deterministic limits are adopted only if a four-part quality gate shows no loss; otherwise the report states the measured variation.

## Alternatives considered
- Self-hosted runner on the user's machine: no such machine.
- A paid larger runner or a Hugging Face Space with one CPU type: kept as a fallback if variation is high.
- Sharding by cell: ties CPU differences to size and load.

## Consequences
- A full run takes about 1.5 to 3 hours of wall time instead of 20 to 30.
- The repo must stay public while the 405 run happens; a private repo gets 2 CPU, 8 GB and a minutes cap.
- ADR 0007's sleep, memory-monitor and kill-and-resume steps no longer apply; its mid-run bug policy still does.
- The claim "every run can be repeated exactly" becomes "repeatable within the measured variation" unless deterministic limits pass the gate.
