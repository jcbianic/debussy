# Verification queue (design, Director 2026-10-02)

Answer to ask « Gate e2e des releases »: no remote CI, everything local.
`make ci-fast` gates each PR (iteration loop); `make ci` (full, both E2E tiers) is
reserved for the end of a release. Since 2026-10-04 (proposal 2026-10-04-d3, below) it runs
through the same queue, `bin/verify release <x.y.z>`; agents still never run it by hand.

## Measured today (the product `logs/ci/runs/*.fast`, all worktrees, 2026-09-28 → 10-02)
- 59 runs: min 283 s, median 355 s, p90 520 s, max 680 s; 22 red.
- Median run, per check (s): pytest 156, vitest 149, vue-tsc 86, eslint 83, pyright 19,
  i18n 13, race guards 11, migration heads 7. Backend and frontend already run in
  parallel inside one run, so one run alone loads the 4 cores.
- The slowest runs (e.g. sync-main 584/637 s on 09-28 20:09–20:27) overlap in time with
  another run (#2000, 20:10–20:40) [INFERENCE: contention, not measured separately].
  Machine: 4 cores, 31 GB; load average was 4.2 when measured.
- ci-fast already runs from agent sessions (it is the PR gate today). Full `make ci`
  had no record in any worktree: only the Director's terminal ran it (until d3, below).

## Risk
N builders/reviewers each launching ci-fast = N × 4 cores and N × pytest on one machine,
and shared Postgres (`inklyne_test` on :5334/:5432, see scripts/ensure-db.sh) [INFERENCE:
concurrent runs share it]. Result: timeouts, flaky reds, 10+ minute runs.

## Design
- One slot. A request = `{pr, worktree, commit, mode: fast|full, requester}` dropped as a
  file in `runtime/verify/queue/`.
- One worker (`bin/verify worker`, flock on `runtime/verify/slot.lock`, its pid written in it) takes requests
  FIFO (a release's make ci first since d16, then a deps lot's since d28, then an auto lot's, below), checks the worktree is clean on that commit, runs `make ci-fast` (or `make ci`) there,
  copies `logs/ci/runs/<sha>.<mode>` and the tail of `failures.md` to
  `runtime/verify/results/<id>.json`.
- The worker takes the Guildery's environment, never its starter's (Director 2026-10-18,
  ask 4ff04b606e: Node « se règle au niveau environnemental », a test run started
  « de façon déterministe »). `kick_worker` starts it, unless one is alive, as a transient
  service of the user manager, `guildery-verify-worker-<pid>` (`systemd-run --user`, not a
  scope; output to `runtime/logs/verify.log`), whoever kicks: `bin/tick` each pass and the
  console through `bin/verify kick`, a session's `request`, `release`, `deps`, `auto`. Its
  environment: the drop-in `core/ops/systemd/guildery-.service.d/environment.conf` (`PATH` with
  the machine's Node, `CI_CORES`), `GUILDERY_HOME`, and `guildery.conf`'s exports (its
  caches: `TMPDIR`, `UV_CACHE_DIR`, `YARN_CACHE_FOLDER`…), the unit sourcing it before it
  execs the worker, so its `make` gets them. No script picks a Node version.
  No `systemd-run` (macOS): the worker detached, with its kicker's environment.
- Agent side: `bin/verify request <pr> --wait` blocks until its result (or `--no-wait`
  and read later); a request for a commit already green is answered from the ledger
  (`make ci-status`) without running. Same commit queued twice = one run, unless asked
  with `--repeat N` (below).
- Stack floors (proposal 2026-10-28-d1): the review of a PR whose base is the head of an
  open PR (not `auto/*`; `bin/pr-review` says `Stack floor` in its prompt) requests
  nothing: its head is rewritten when the PR below merges. It reads the head's ledger
  only, a red one stays a blocker. The rewritten head's ci-fast is requested once the
  base is the release, by the review `bin/sweep` starts then (no carry-over for a floor
  turned root); `bin/release-merge` (green ci-fast on the exact head) stays the guard.
- `full` mode runs only as a release's final run (`bin/verify release`, below), a
  dependency lot's (`bin/verify deps`, below) and an auto lot's (`bin/verify auto`, below);
  `request --mode full` stays refused.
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
- `worker`: flock on `runtime/verify/slot.lock`, FIFO over `runtime/verify/queue/`, takes
  `$PRODUCT_PG_LOCK (default /tmp/product-pg-tests.lock)` (a blocking flock in the worker, at most 7200 s,
  `LOCK_WAIT_MAX_S`), then runs `make ci-fast` (`NODE_OPTIONS=--max-old-space-size=8192`) in
  the worktree, make and its children holding the lock by inheriting its fd (as under
  `flock(1)`), then writes `runtime/verify/results/<id>.json`: sha, status, duration, wait,
  `lock_wait_s` (the wait for the lock; `duration_s` includes it, `profile` measures the make
  alone), the `logs/ci/runs/<sha>.fast` path, and on red the tail of `failures.md`. Before running, it
  rechecks the commit (HEAD moved → `stale`), the tree (dirty → `refused`) and the ledger (went
  green meanwhile → answered without a run). A make past 3600 s from the lock taken is killed
  (`error`); the lock not taken in 7200 s: `error`, reason « verrou Postgres non pris en 7200 s :
  make n'a pas démarré, redemander » (proposal 2026-10-27-d6); a worker
  that died mid-run is recovered by the next one. Started by `bin/tick` (step 1c) and by
  `request` itself; the flock makes any number of starts harmless.
- `status [--json]`: depth, the run in the slot, the queue, wait times (last 50 ci-fast answers).
- Console: Usine tab, « Files d'attente », shows depth, the run in the slot and the average wait.
- Briefs: `instance/guildery/norms/L5-quality.md` §4, `core/prompts/builder.md`, `core/prompts/reviewer.md`.

## Three types of runs in the Labo (2026-10-03, improve-2026-10-03-d23)
Every type lands in `runtime/verify/results/` (`bin/lib/verify_queue.py` for the file names);
the console's Labo lists the last 50 of each, with a type chip and filter, who asked
(`requester_role`/`requester_dept` from `runtime/sessions/<id>.json`; « toi » for the
Director, « à la main » for a shell without a Guildery session) and the load.
- **ci-fast** (`mode: fast`): the queue above. The worker runs it through
  `verify_queue.run_profiled()`, which samples while it runs and stores `profile`.
- **make ci** (`mode: full`): run by the queue as a release's final gate (`bin/verify
  release`, below: `source: run`, its requester, a profile), or by hand. `bin/verify
  import-full`, called by `bin/tick` each pass, copies every new
  `logs/ci/runs/<sha>.full` of any product worktree into `results/full-<sha>-<date>.json`
  (`source: ledger`, `requester: director`; result, branch, duration, dirty, checks in
  failure, facts) so it outlives the worktree; the file's mtime is the run's end.
- **Targeted** (`mode: targeted`): an agent's pytest or vitest, run as
  `$GUILDERY_HOME/bin/testrun -- <command>` (builder, reviewer, release-reviewer briefs).
  Not queued: targeted runs stay parallel. For any pytest and the full vitest suite
  (vitest or `yarn test` with no file or path argument) testrun takes
  `$PRODUCT_PG_LOCK (default /tmp/product-pg-tests.lock)` itself (`wait_s` = time waiting for it) and sets
  `NODE_OPTIONS=--max-old-space-size=8192`; it streams the output, exits with the command's
  code (128+N when a signal N killed it), and records requester (`GUILDERY_SESSION_ID`),
  branch, sha, PR (gh, best effort), command (200 characters), exit_code, duration, profile,
  and on red the output's tail. A failure to record never changes the exit code.
  testrun holds the lock for its whole command, at most `HOLD_MAX_S` (600 s, bin/testrun)
  from the moment it takes it: past that the command is cut with its whole process tree,
  read in /proc (SIGTERM, then SIGKILL after `KILL_GRACE_S`, 5 s; a process detached from
  the tree is not reached), testrun exits 124 and records `status: red`, reason « verrou
  tenu plus de 600 s, commande coupée : un testrun par run ». One run per testrun: a script
  or a loop of runs under one makes everything queue behind it. A command without the lock
  is not bounded (proposal 2026-10-27-d5).

`profile`, from `run_profiled()` (sampled every 3 s, faster in the first seconds): the run
itself, `cpu_s` (user+sys of its processes, getrusage), `cores_avg` (cpu_s / wall time),
`rss_peak_gib` (peak of the summed RSS of its process tree); the **whole machine** during the
run, other work included, `load_peak` (1-min load average), `cpu_wait_peak_pct` (PSI cpu
`some avg10`), `mem_stall_peak_pct` (PSI memory `full avg10`), `mem_avail_min_gib`
(MemAvailable). The Labo's « Charge » column shows the run's cores and memory and the
machine's load, the rest on hover.

Retention: `bin/compact` (daily) deletes `runtime/verify/results/*.json` and
`runtime/verify/logs/*.log` older than `VERIFY_KEEP_DAYS` (30 days), never `current.json`
nor `queue/`; `import-full` doesn't bring back a ledger older than that.
Follow-up measure: the share of the day's builder and reviewer sessions with at least one
targeted result (target > 80 % after a week; below, agents forget the prefix).

## Repeated runs (2026-10-03, Director, grill 1.3.13 q13)
vitest flakes turned 38 of the 92 ci-fast runs of 09-25 → 10-03 red, so a flake fix proves
itself with three green runs in a row, without `Errors` (`instance/guildery/norms/L2-priorities.md`, 1.3.13).
- `bin/verify request <pr> --repeat N [--wait]` (N ≥ 1; without the flag a request stays one
  request, as above): N requests of the worktree's HEAD queued together under `queue.lock`,
  consecutive ids, so FIFO runs them in a row. Each is its own run: never answered from the
  ledger (neither at request nor when the worker takes it), never merged into a request already
  queued; a plain request for the same commit arriving meanwhile shares one of them. The
  queue stays the only launcher of `make ci-fast`: same slot, same Postgres lock, same checks
  (stale, dirty).
- Each answer is a normal `mode: fast` result (`<ns>-pr<N>-<sha8>.json`, sha, `source: run`,
  `duration_s`, profile) plus `repeat: {run, of, series}` (`series` = id of run 1) and
  `checks_log`: `runtime/verify/logs/<id>.checks.log`, the `logs/ci/*.log` and `failures.md`
  that run wrote, copied before the next run of the series overwrites them in the worktree.
  That is where the builder reads vitest's `Errors` for each run. `bin/compact` purges it
  with the other `*.log`.
- `--wait` prints the N results as a JSON list; exit 0 all green, 1 one red at least, 3
  otherwise one not verified. `--no-wait` prints the ids and result paths.
- Modes (d23): `--repeat` is mode fast only (`--mode full` stays refused); targeted runs and
  `import-full` are untouched. It doesn't read the ledger, so the tree credit of #2034 (mode
  full only, grill 1.3.13 q12) can't answer it.
- Fallback, if `--repeat` is not available: three empty commits (`git commit --allow-empty`),
  one request each; each new commit has no ledger entry so it runs (this holds because #2034
  credits trees in mode full only). Erased at squash.
- The Labo's « Derniers résultats » lists each run as a ci-fast row. Its checks in failure
  come from the commit's ledger when its result matches, and that ledger is the last run's:
  an earlier red run of a series whose last run is also red shows the last run's checks.

## The release's final make ci (2026-10-04, Director, proposal 2026-10-04-d3)
The end of every release waited on his terminal: `make ci` on the release head, its
debugging when red, then the commit of the metrics row it writes (the last commit
Livraison requires). The queue does it now; agents still never run `make ci` by hand.
- `bin/verify release <x.y.z> [--wait|--no-wait]`: mode full, same single slot and same
  Postgres lock as ci-fast (taken after `bin/ci-prep`, before make). Refused (exit 2) while a PR is open onto `release/<x.y.z>` (gh
  `--base`; its own PR to `main` doesn't count). Its worktree is the queue's own,
  `<checkout>/.claude/worktrees/release-<x.y.z>` on `release/<x.y.z>`: created (from the local
  branch, else tracking `origin/release/<x.y.z>`) or fast-forwarded to origin. Dirty or
  diverged (origin rewritten by a rebase) with no local commit (`git cherry
  origin/release/<x.y.z>` lists no `+`): made again from origin (event `verify.healed`); the
  branch held by another clean worktree with no commit missing from origin (`git cherry` lists
  no `+`: at origin's head, behind it after a push, or origin rewritten with the same patches):
  that one is detached where it is (improve-2026-10-25-d2); refused only when `git cherry`
  lists a `+` or fails, or that other worktree is dirty (improve-2026-10-08-d18). A metrics row a previous run left uncommitted is
  dropped first. A run of the release already queued or running is answered with its id.
- Worker: rechecks HEAD (`stale`), the tree (`refused`), no PR open, origin still at that
  commit (`stale`); runs `bin/ci-prep` (below; until d16 a bare `yarn install
  --frozen-lockfile --ignore-engines`), takes `$PRODUCT_PG_LOCK (default /tmp/product-pg-tests.lock)` (at most 7200 s), then
  `make ci` holding it, killed 7200 s after the lock is taken.
- **green** (exit 0 and this run's `logs/ci/runs/<sha>.full` says green, dirty false):
  commits `docs/architecture/metrics-history.md` alone, `chore(metrics): make ci <sha8>
  green, ledger row for <x.y.z>`, and pushes it to `release/<x.y.z>` (never `main`, never
  forced). `ledger_commit` names it; null with a `reason` when there is none (row not
  written, push refused: the commit is undone, request again on the new head).
- **red** (this run's ledger says red): no commit; `failures_tail` and `checks_log`
  (`runtime/verify/logs/<id>.checks.log`, as `--repeat`).
- **error** (timeout, lock not taken in 7200 s, no fresh ledger: disk full, no database, yarn install failed; or `/` under
  8 GiB free before the run starts, reason « disque »): not a
  test failure; no fix round opens on it.
- A normal answer: `<ns>-release-<x.y.z>-<sha8>.json`, `mode: full`, `source: run`, plus
  `release`; the Labo lists it as make ci. Exit codes as `request`.
- The loop (governor, `core/prompts/governor.md` § Livraison): requested once review
  and mise au carré are clean; each red round opens one issue `make ci rouge sur
  <x.y.z> : <checks>` and a builder (`core/prompts/builder.md` « make ci rouge »), whose
  fix PR follows the normal path; then the run again on the new head. At most 3 red rounds,
  then an ask to the Director. The merge to `main` stays his.

## Release first, targeted before ci-fast (2026-10-04, proposal 2026-10-04-d16)
FIFO made the release's make ci, the run that unblocks a delivery, wait behind every ci-fast
already queued (1.3.11's relaunch: one more ci-fast, ~7 min, with the rest of the release
ready), and targeted runs (median 14 s) wait for the Postgres lock behind a whole ci-fast (80
of 934 waited, 14 over 60 s, up to 503 s; 2026-10-02 → 10-04).
- **Order.** `verify_queue.priority()`: a release's make ci (`release` set) first, then
  ci-fast; FIFO by the id's ns timestamp within each. `queued()` returns the queue in that
  order and `bin/verify worker` takes it so, so the Labo and `verify status` show the real
  order. A `--repeat` series can have a release's make ci come between two of its runs (each
  run stays its own answer with its own `checks_log`).
- **Targeted runs first.** `bin/testrun`, when the lock is not free at once, leaves
  `runtime/verify/waiting/<pid>` while it waits and removes it once it holds the lock (or is
  interrupted). Before a ci-fast (never before a make ci) the worker waits while a marker of a
  live pid exists (a dead pid's marker is ignored and removed), at most `YIELD_MAX_S` (300 s)
  per request, and records `yielded_s` in the result (in the Labo's data, `result_row`); the
  wait (`wait_s`) then runs to the actual start. A release's make ci queued during that hold
  goes first: the ci-fast returns to the queue under its id, its hold kept toward the 300 s.
- **Grace after a targeted run** (proposal 2026-10-27-d2). The marker alone let the next
  ci-fast start the moment a testrun held the lock, so a builder's next targeted run of a
  series (test, fix, test: 0 to 28 s later) waited that whole ci-fast (6 of 20 such runs,
  403 to 1 095 s, 95 of 163 min of waiting in 24 h). A testrun that went for the lock, once it
  lets it go and whatever its exit code, touches `runtime/verify/targeted.last`
  (`verify_queue.mark_targeted_done()`); the worker also holds a ci-fast while that file is
  less than `TARGETED_GRACE_S` (60 s, bin/verify) old (`targeted_recent()`), in the same
  `YIELD_MAX_S` per request and with the same return to the queue before a higher priority. A
  testrun without the lock (vitest on named files) marks nothing; one killed outright
  (SIGKILL) marks nothing either: the grace only ever holds back, never locks.
- Nothing running is ever cut, except the command of a testrun holding the lock longer than
  `HOLD_MAX_S` (Targeted, above): a targeted run arriving during a ci-fast still waits for its
  end, a release's make ci waits at worst for the run in the slot.
- Measure: a release's make ci waits at most the run in progress; targeted runs waiting > 60 s
  for the lock (14 of 934) → almost none outside make ci; ci-fast p90 wait a little higher
  (`yielded_s` shows how much).

## Preparation before make ci (2026-10-04, proposal 2026-10-04-d16, step 2)
1.3.11's first make ci ended in `error` after 204 s of queue and 101 s of run: `yarn install`
met a corrupt archive of the shared yarn cache (`$GUILDERY_CACHE/yarn`, every chantier's), and
the governor cleaned it by hand. `bin/ci-prep <worktree>` does it before make ci, in place of
the bare `yarn install`; it can be run by hand. Steps, in order, the first failure stops it:
- **disque**: at least 8 GiB free on `/` (the queue also refuses to start any run under 8 GiB on `/`),
  on the worktree's volume and on `$GUILDERY_CACHE`'s;
  below, stop (a purge stays the Director's call).
- **yarn**: `yarn install --frozen-lockfile --ignore-engines --mutex file:$GUILDERY_CACHE/yarn/.mutex`
  in `frontend/` (`--ignore-engines` as `bin/stack`, 4365f08: the lockfile's jsdoc-type-pratt-parser
  9.2.1 wants node ≥ 24.15, the host has 24.12). An `error` line naming a corrupt archive (`Extracting tar content … corrupt`,
  integrity) → `yarn cache clean <package>` (the package from the registry URL) and one more
  try, `réparé` if it passes. The mutex only serialises installs that pass it (the chantiers'
  don't) [INFERENCE]: the clean-and-retry covers the rest.
- **postgres**: the product's `scripts/ensure-db.sh` answers (the same script `ci.sh`'s preflight
  calls; here a failure is named before make ci starts).
- **playwright**: the browsers this worktree's Playwright needs are installed
  (`PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` or `/opt/pw-browsers/chromium` when `ci.sh` would use
  it, else each location of `playwright install --dry-run chromium` has
  `INSTALLATION_COMPLETE`). Checked only: no download.
- **port 3100**: nothing listens on it (the live E2E tier's frontend; read from `/proc/net`,
  nothing bound). `ci-e2e-live.sh` would kill whatever is there.
- Not redone: what `scripts/ci.sh` does itself (uv's sync through `uv run`, the e2e builds,
  freeing :3001/:8100).
- Output: progress on stderr (the run's `output_log`), one JSON line on stdout `{prep: {step:
  ok|réparé|échec}, failed, detail}`; exit 0 ready, 1 a step failed. The worker stores `prep`
  in the result. A failed step: `error`, reason `préparation : <step> — <detail>`, make ci not
  started, so no ledger and no red round.
- Measure: release make ci in `error` from the environment (yarn, disk, database): 1 of 1 → 0.

## A release's make ci runs on its card (2026-10-04, proposal 2026-10-04-d16, step 3)
The Livraison step showed one line, the ledger check on the parent of the ledger commit:
1.3.11's error at 12:48 and its relaunch only showed in the Labo.
- `bin/console` `release_ci_runs(<x.y.z>)` adds `ci_runs` to each release (not to auto
  lots): its queue runs (results with `release` == x.y.z) and the ledgers `import-full` read
  back from `release/<x.y.z>` (`source: ledger`), newest first, with sha, status, wait,
  duration, checks in failure (`verify_queue.result_row`), reason and `prep`.
- `index.html` `shipCiRuns()` lists them in the Livraison step under the checks: time,
  commit, vert/rouge/erreur, duration, wait (« à la main » for a ledger read back), checks in
  failure or the reason (« préparation : … » included), a link to the Labo. Only this
  release's runs: the Labo keeps the full history.

## A dependency lot's make ci (2026-10-04, Director, proposal 2026-10-04-d28)
Dependabot's monthly lots waited weeks with no test run on them, then were fixed by hand
(`instance/guildery/norms/L5-quality.md` § « Mises à jour de dépendances »). The Director asked for the full
`make ci` on them, not ci-fast.
- `bin/verify deps <YYYY-MM> [--wait|--no-wait]`: mode full on `deps/<YYYY-MM>`, same single
  slot, Postgres lock (at most 7200 s of wait), `bin/ci-prep`, 8 GiB floor and 7200 s timeout from the lock taken as a release's. Its
  worktree is the queue's own, `<checkout>/.claude/worktrees/deps-<YYYY-MM>`, **detached** at
  `origin/deps/<YYYY-MM>` (the builder's worktree, `.claude/worktrees/deps/<YYYY-MM>`, holds the
  branch): created or moved to origin's head; refused (exit 2) when dirty or the branch is not
  on origin. The metrics row a previous run wrote is dropped first. A run of the lot already
  queued or running is answered with its id. No PR check: its own PR is onto `main`.
- Worker: rechecks HEAD (`stale`), the tree (`refused`), origin still at that commit (`stale`),
  then as a release's run. **green** commits nothing (no metrics row, no push): the result's
  `sha` and `finished_at` are what the PR body quotes. red and error as a release's.
- A normal answer: `<ns>-deps-<YYYY-MM>-<sha8>.json`, `mode: full`, `source: run`, plus `deps`;
  the Labo lists it as make ci (its `mode`). `verify status` names it `deps <YYYY-MM>`.
- **Order.** The worker takes a release's make ci, then a deps lot's, then ci-fast, FIFO by id
  in each (`verify_queue.priority()`, the one order since d27, below), and a ci-fast held back
  for targeted runs returns to the queue for either make ci. A deps run waits behind the
  release's run in the slot or queued, never ahead of it. `verify status` and the console list
  the queue in that order.
- Exit codes as `request`. The loop: the deps builder (`bin/build --deps`) asks for it once
  ci-fast is green and pushed, and asks for the Guildery review only on its green.

## An auto lot's make ci (2026-10-06, Director, on PR #2208)
An auto lot's PR `auto/<date>` → `main` had ci-fast only, and nobody may run `make ci` by
hand; the Director merges it only on a green `make ci` of its rebased head.
- `bin/verify auto <YYYY-MM-DD>[-<n>] [--wait|--no-wait]` (the lot's whole name, as `bin/build`
  and `bin/auto-merge` take it): mode full on `auto/<date>`, built as `verify deps` (same
  `prepare_detached()`): its worktree is the queue's own,
  `<checkout>/.claude/worktrees/auto-full-<date>`, **detached** at `origin/auto/<date>` (never
  `.claude/worktrees/auto/<date>`, the lot's builders' and its ci-fast requests', nor the
  governor's `auto-<date>`): created or moved to origin's head; refused (exit 2) when the name
  is not a date, the tree is dirty or the branch is not on origin. Same slot, Postgres lock (at most 7200 s of wait),
  `bin/ci-prep`, 8 GiB floor and 7200 s timeout from the lock taken. No PR check. A run of the lot already queued
  or running is answered with its id.
- Worker: as a deps run: HEAD (`stale`), tree (`refused`), `origin/auto/<date>` still at that
  commit (`stale`: a rebase or a merge into the lot while it waited), then `make ci`. **green**
  commits nothing: the result's `sha` and `finished_at` go in the PR body.
- A normal answer: `<ns>-auto-<date>-<sha8>.json`, `mode: full`, `source: run`, plus `auto`
  (request key, like `deps`); `checks_log`, no `ledger_commit`. `verify status` names it
  `auto <date>`.
- **Order.** release, then deps, then auto, then ci-fast (`verify_queue.priority()`); a
  ci-fast held back for targeted runs returns to the queue for an auto run too.
- The loop (improve-2026-10-06-d32): `bin/verify auto-scan` (`bin/tick` step 1c, after
  `import-full`, module `verify`, never in a dry run) asks for it on each PR `auto/<lot>` →
  `main` (label `auto`) open, not a draft nor `CONFLICTING`, whose head contains `origin/main`
  (the tick's sync rebases it first): once per head (none while the lot's run on that head
  waits or runs, none after a green or a red, a red being an issue, never a retry), a
  `refused`/`error`/`stale` on that head again after `AUTO_FULL_RETRY_MIN` (60); a refusal
  at queue time is a `refused` result (`requester: auto-scan`). The governor opens the PR,
  reads the results at its drives (`core/prompts/governor.md` § « Auto validation »).

## Interrupteur (2026-10-08, proposal 2026-10-08-d10)
On 10-08 the slot never emptied from 13:31 to 15:35 (a make ci, then 11 ci-fast in a row): each
ci-fast holds 1.9 to 2.5 of the 4 cores, the CPU wait reached 90–98 %, and chantiers waited up to
an hour for « machine saturée ». The Director could stop the orchestra (`operating/NO_BUILD`),
not the queue.
- `operating/NO_VERIFY`, a file like `NO_BUILD`: present = Répétitions à l'arrêt.
- `bin/verify worker` reads it before each dequeue: the run in the slot finishes, nothing is
  cut, no new request is taken; the worker exits with the queue as it is. `kick_worker` (the
  tick's `verify kick` each minute included) starts none while it exists. `request` still
  queues and `--wait` still waits; `verify status` says « à l'arrêt » (`off` in `--json`).
  `bin/testrun` (the agents' targeted runs) is not concerned.
- `guildery.conf` `machine_saturation`: the queue's depth doesn't count while it exists (a
  stopped queue that grows uses no CPU; the text says « file de vérif à l'arrêt »); load and
  CPU wait stay the guard.
- Console: `POST /api/verify {off}` writes it (with the date, as `/api/build`) or removes it
  and then runs `bin/verify kick` detached (the worker as a transient service of its own).
  The state has `verify_off {on, text}`. État has a « Répétitions » switch (confirmation when
  stopping), the header a « Répétitions arrêtées » pill, the tab's hint « à l'arrêt », and the
  Répétitions tab a banner with the switch.
- **Cost while off**: builders on `verify request --wait` stay blocked and keep their concert
  place, approved PRs don't merge (auto-merge needs a green ci-fast), a release's final make ci
  waits. A forgotten switch blocks deliveries; the pill and the growing queue show it.

## En tête, à la main (2026-10-08, Director, proposal 2026-10-08-d27)
The order was fixed: the Director could not put the ci-fast of a PR that unblocks the rest
ahead of up to 6 other runs of ~7 min (ci-fast since 10-06: wait p90 2 478 s, max 4 005 s).
And there were two orders: `bin/verify`'s (release, deps, auto, ci-fast) and
`verify_queue.priority()`'s, the console's, which ignored deps and auto.
- **One order.** `verify_queue.priority()` (`FULL_KINDS` moved there): first the requests
  carrying `front_at` (ns; the latest put in front first), then release, deps, auto, ci-fast;
  FIFO by the id's ns timestamp in each. `queued()`, `bin/verify`'s `dequeue()`, `verify status`
  and the console's Répétitions all use it.
- **`verify_queue.front(runtime, id)`**: under `queue.lock`, writes `front_at` in the request's
  file and in each waiting request of the same `--repeat` series (same `repeat.series`, which
  keeps its inner order); `NotQueued` when the queue no longer holds the id (taken by the
  worker, answered). Nothing running is ever cut: the request runs next, after the run in the slot.
- **Targeted hold.** `yield_to_targeted()` returns a held-back ci-fast to the queue only for a
  request of a higher priority than its own: a ci-fast put in front no longer steps back for a
  make ci queued after it, only for one put in front after it.
- **Console.** `POST /api/verify/front {id}` calls `front()` and writes an event `verify.front`
  (id, pr, by director); a request no longer queued answers 404 with its reason (the page shows
  it and refreshes). Répétitions › File: « Passer en tête » on each row but the first; a request
  put in front carries the chip « en tête (toi) ».
- **Cost.** A ci-fast put ahead of a release's make ci delays the delivery by one run (~7 min):
  his call, the chip shows it. A request put in front whose commit moved ends `stale` as before.
- Measure: each `verify.front` event against the `started_at` of its result: the wait after the
  click ≤ the run in the slot (median 409 s), not the whole queue (up to 67 min).

Still open: a second slot (needs Postgres isolated per slot, measure first); the red-run
retry policy for ci-fast (a red commit requested again simply runs again); a console button
for the release run; the product's Makefile still says `make ci` is not for an agent session
(the queue worker is a script; the line stays until a product PR).
