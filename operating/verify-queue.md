# Verification queue (design, Director 2026-10-02)

Answer to ask « Gate e2e des releases »: no remote CI, everything local.
`make ci-fast` gates each PR (iteration loop); `make ci` (full, both E2E tiers) is
reserved for the end of a release. The Director runs `make ci` by hand for now;
automating it comes later, through the same queue.

## Measured today (inklyne `logs/ci/runs/*.fast`, all worktrees, 2026-09-28 → 10-02)
- 59 runs: min 283 s, median 355 s, p90 520 s, max 680 s; 22 red.
- Median run, per check (s): pytest 156, vitest 149, vue-tsc 86, eslint 83, pyright 19,
  i18n 13, race guards 11, migration heads 7. Backend and frontend already run in
  parallel inside one run, so one run alone loads the 4 cores.
- The slowest runs (e.g. sync-main 584/637 s on 09-28 20:09–20:27) overlap in time with
  another run (#2000, 20:10–20:40) [INFERENCE: contention, not measured separately].
  Machine: 4 cores, 31 GB; load average was 4.2 when measured.
- ci-fast already runs from agent sessions (it is the PR gate today). Full `make ci`
  has no record in any worktree: only the Director's terminal runs it.

## Risk
N builders/reviewers each launching ci-fast = N × 4 cores and N × pytest on one machine,
and shared Postgres (`inklyne_test` on :5334/:5432, see scripts/ensure-db.sh) [INFERENCE:
concurrent runs share it]. Result: timeouts, flaky reds, 10+ minute runs.

## Design
- One slot. A request = `{pr, worktree, commit, mode: fast|full, requester}` dropped as a
  file in `runtime/verify/queue/`.
- One worker (`bin/verify worker`, flock on `runtime/verify/slot.lock`) takes requests
  FIFO, checks the worktree is clean on that commit, runs `make ci-fast` (or `make ci`) there,
  copies `logs/ci/runs/<sha>.<mode>` and the tail of `failures.md` to
  `runtime/verify/results/<id>.json`.
- Agent side: `bin/verify request <pr> --wait` blocks until its result (or `--no-wait`
  and read later); a request for a commit already green is answered from the ledger
  (`make ci-status`) without running. Same commit queued twice = one run.
- `full` mode stays Director-only until he decides to hand it over; the worker refuses it
  unless the request carries his flag.
- The console shows queue depth and wait time (so the cost of the single slot is visible).
- Open point: the 4-core machine may run 2 slots if Postgres is isolated per slot; measure
  before widening.

## V1 built (2026-10-02, Director answered A: build now)
`bin/verify` (state logic shared with the console in `bin/lib/verify_queue.py`), mode fast only.
- `request <pr> [--wait|--no-wait]`: resolves the PR's worktree and HEAD; refuses a dirty
  worktree (same dirtiness as `scripts/ci.sh`), refuses `--mode full`. A commit already green
  (`make ci-status MODE=fast COMMIT=<sha>` in the worktree) is answered from the ledger, no
  run. The same commit queued twice shares one request id, one run. Default is `--no-wait`
  (prints the id and the result path); agents use `--wait` (exit 0 green, 1 red, 2 refused
  at once, 3 not verified).
- `worker`: flock on `runtime/verify/slot.lock`, FIFO over `runtime/verify/queue/`, runs
  `flock /tmp/inklyne-pg-tests.lock make ci-fast` (`NODE_OPTIONS=--max-old-space-size=8192`) in
  the worktree, then writes `runtime/verify/results/<id>.json`: sha, status, duration, wait,
  the `logs/ci/runs/<sha>.fast` path, and on red the tail of `failures.md`. Before running, it
  rechecks the commit (HEAD moved → `stale`), the tree (dirty → `refused`) and the ledger (went
  green meanwhile → answered without a run). A run past 3600 s is killed (`error`); a worker
  that died mid-run is recovered by the next one. Started by `bin/tick` (step 1c) and by
  `request` itself; the flock makes any number of starts harmless.
- `status [--json]`: depth, the run in the slot, the queue, wait times (last 20 runs).
- Console: Usine tab, « Files d'attente », shows depth, the run in the slot and the average wait.
- Briefs: `norms/L5-quality.md` §4, `operating/prompts/builder.md`, `operating/prompts/reviewer.md`.

Still open: mode full through the queue (Director's flag, not built); a second slot (needs
Postgres isolated per slot, measure first); the red-run retry policy (a red commit requested
again simply runs again).
