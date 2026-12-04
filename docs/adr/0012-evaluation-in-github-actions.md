# ADR-0012: Run the evaluation in GitHub Actions, one job per seed

## Status
Accepted (replaces the single-machine run-safety steps of ADR 0007; the rest of ADR 0007 stands)

## Date
2026-12-04

## Context
ADR 0007 planned one run of 405 instances x 5 methods on one Windows machine, one job at a time,
about 20 h (up to 36 h). The user has no machine that can run for that long, so every evaluation
run (the 405 run and later ones) goes to GitHub Actions. The repository is public, so hosted
runners are free and unlimited (4 CPUs, 16 GB, 6 h per job, 20 concurrent jobs on the free plan).

Solver stages stop at wall-clock limits, so a plan can depend on CPU speed, and hosted runners do
not all have the same CPU model. Before this change the manifest recorded only `x86_64` on Linux
(`platform.processor()`), so two runners could not be told apart, and records said nothing about
which plan was made, only its scores. A job can be cancelled or time out, and Actions jobs cannot
resume from each other's files.

## Decision
- **Shards.** `.github/workflows/eval.yml` (starts only from a push to a `bench/*` branch that changes `.github/eval/current.json`, which holds the scenario directory, seeds, pattern, methods, replicas and expected count; never on main, no dispatch trigger, the pattern the mac-world benchmarks use) runs one job per seed:
  15 jobs for the 405 set, each running all 27 cells x 5 methods for its seed with the existing
  `smartcampus eval --pattern "*-s<seed>.json"`. One job per runner, `num_workers=1`, no lanes
  inside a job, because the CPU is part of the result. The runner is pinned (`ubuntu-24.04`), as
  are uv and Python, and dependencies come from `uv sync --frozen`. A job fails if tracked files
  differ after setup, so every record names a clean commit. The eval step has a 300-minute
  timeout and the job 345 minutes (6 h limit); a shard measured about 1.4 to 1.7 h locally.
- **Results survive failure.** Each job uploads its results directory as an artifact with
  `if: always()`, and also prints it into its log as base64 tar.gz blocks with a SHA-256
  (`.github/scripts/bundle.py`), so results can be read through the job-logs API alone.
- **Records.** Every record carries `cpu` (the model name from `/proc/cpuinfo` on Linux) and
  `plan_hash` (SHA-256 of the plan's assignments, cancellations and moves in a fixed order;
  version and status left out). Both default to "" so older records still load.
- **Merge.** `smartcampus merge <shards...> --out <dir> --methods all --expect 2025` builds the one
  `results.jsonl` and `report.md`. It refuses shards from different commits, a dirty or unknown
  commit, or different Python, OR-Tools, NumPy or SciPy versions (CPU and OS may differ). Each
  instance is taken whole from the latest attempt in which it is complete, never put together
  from two attempts; incomplete instances are dropped and listed in `merge.json`. With `--expect`
  it fails unless the merged set has exactly that many records. The report gains a Machines
  section: instances, runs, limit hits and median wall time per CPU model. The workflow's merge
  job runs this when `replicas` is 1.
- **CPU-variation test before the freeze.** The same workflow with `replicas=6` on the 20 smoke
  instances plus the 3 slowest large instances, on at least 2 CPU models. Wall-clock limits are
  kept if at most 1 of the 23 instances differs in C or P for joint or sequential across replicas
  and no no-plan appears. Otherwise deterministic limits are tried, and adopted only if they pass
  the quality gate in the final plan; if not, wall-clock stays and the variation is reported.
- **Order.** Workflow on `main` by PR, dispatch test (one smoke shard), CPU-variation test, tag
  (the user's yes), smoke dry run at the tag with one shard cancelled and re-run to show merge
  drops the partial attempt, then the 405 run. Not at the same time as mac-world batches, which
  share the 20 concurrent job slots.

## Alternatives considered
- Self-hosted runner on the user's machine: no machine is available for the run.
- One job running everything: 20 h or more is past the 6 h job limit.
- Shards by instance (405 jobs) or by cell: more jobs and more setup time for no gain; seeds keep
  every cell and size in each shard, so each shard's run time is about the same.
- Several solver jobs per runner (lanes, as in mac-world): faster, but jobs would compete for CPU
  and change wall-clock-limited results.
- Resuming a cancelled shard from its artifact: possible, but it would mix two runners' CPUs inside
  one instance's records; re-running the whole shard is simpler and cheap (under 2 h).

## Consequences
- The 405 run takes about 1.5 to 3 h of wall time instead of a day, at no cost on the public repo.
- Results can come from more than one CPU model. The report shows the split, and the claim is
  "repeatable within the measured variation", not bit-for-bit.
- ADR 0007's run-safety steps 3 to 6 (Windows sleep settings, memory log, kill and resume on one
  machine, one job at a time) no longer apply; steps 1 and 2 (clean tagged commit, manifest) are
  enforced by the workflow and by `merge`. Its mid-run bug policy still applies, per shard.
- Runs never happen on main: the workflow's push trigger names `bench/**`, so a run is started by
  pushing a config change to a bench branch. The tagged commit for the 405 run is a bench-branch
  commit (or the tag is placed on it); the manifest and every record name that commit.
- Later phases use the same workflow with their own scenario directory and seeds.

## Update 2026-12-04: CPU-variation result
The test ran from `bench/eval` (smoke instances x 6 replicas on 7 CPU models; 3 slow large
instances x 6 replicas on 5). Joint and sequential were identical on all 20 smoke instances, but
2 of the 3 large instances differed in C or P between replicas (P by up to 33%, sequential's C by 1),
also on a single CPU model, so the rule "at most 1 of 23" failed. Decision: stay on wall-clock
limits and report the variation; deterministic limits are not adopted (they would change `solve()`
and all frozen results, and their quality gate was not run). The report's threats section states
the measured variation. Details: `docs/results/cpu-variation-2026-12-04.md`.
