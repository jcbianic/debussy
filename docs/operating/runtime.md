# Runtime — heartbeat, sessions, bridge (v0)

Implements ADR 0009. The runtime is a thin bash layer around a Python 3.14 package (`core/src/guildery/`, four layers, described in
`docs/operating/architecture.md`) that runs `claude -p` (Claude Code: every
session since proposal 2026-10-31-d14, as the Discord responder; omp ran them
from 2026-10-02 until then). State lives in
`runtime/`, which is gitignored and ephemeral. Durable conversation lives in
`bridge/` and `memory/`.

## Pieces
The scripts ported to Python are marked **→ Python**; the layers, the
modules and the ports are in `docs/operating/architecture.md`.

| File | Role |
|---|---|
| `guildery.conf` | paths, AIR model roles (`scout`→haiku, `default`→sonnet, `slow`→opus, exact model ids), `MODEL_PRICES` (the watcher's cost estimate), budgets |
| `core/etc/model-policy.json` | Model policy per kind of session (Director 2026-10-02): for a role equal to a key or starting with `<key>-` (longest wins) `bin/guildery spawn` takes `model` (scout/default/slow) and `effort` (Claude Code's `--effort`; absent, the model's own: medium on sonnet and opus 5.5) when the command line doesn't give them; a flag always wins, a role with no key is unchanged. A session runs on that one model: omp's plan phase, small model and advisor (`plan`, `plan_yolo`, `smol`, `advisor`) have no Claude Code equivalent in `-p` and went with omp (proposal 2026-10-31-d14). Today (proposal 2026-10-19-d1): grill, shaper, release-review, postmortem, committee = opus (high effort except committee, max for release-review); build and improve = sonnet, improve high effort; review = sonnet high; straighten = sonnet; demo = sonnet low. `governor-ops` is no session role: `bin/tick` (step 6) takes its `model` (sonnet) for the governor's ops runs, scout when ahead of pace; without the key, the console's governor default. Edit the file, the next spawn applies it. Recorded on the session (`effort`). Two more optional keys per role: `skill` (a folder name of `.claude/skills/`, validated, applied by no launch) and `enabled` (`false`: the role does not start, spawn refused with code 3, cause `ROLE_OFF`); a board's `roles` block (see *Boards*, under Instance) layers over it. |
| `operating/workers.json` | Chantiers and builders, set from the console (Usine › *Réglages des chantiers*, Director 2026-10-03; host state, git-ignored): `max_workers` (the drive's cap, `DRIVE_MAX_WORKERS`), `drive_every_min` (the drive's period, `DRIVE_EVERY_MIN`: an integer from 1 to 120) and `build` {`model`, `effort`, `alert_usd`, `hard_usd`}. `guildery.conf` reads it over its defaults (10 chantiers, a drive every 15 min, sonnet, high, alert $10, stop $30) at every run. See *Chantiers and builders* |
| `bin/tick` | the heartbeat, every minute. Bash gate, zero tokens when idle (see below) **→ Python, in part (being finalised): steps 1 to 4b run in `core/src/guildery/service/heartbeat.py` (entry `api/cli/tick.py`); the pass's flow, its lock and the later steps stay bash.** |
| `bin/guildery` | control plane: `ps [--workers]`, `spawn`, `tell`, `stop`, `logs`, `send`, `reconcile`. A session is one `claude -p --output-format stream-json --verbose` run (proposal 2026-10-31-d14): `--permission-mode bypassPermissions`, `--add-dir` the home, the Director's own Claude Code layer kept out (`--setting-sources project,local`: none of his `~/.claude/settings.json` hooks, plugins, language or model, nor his `~/.claude/CLAUDE.md`; `--strict-mcp-config`: no MCP server; `--settings '{"autoMemoryEnabled": false}'`: no auto-memory), the repository's own `.claude/` settings and `CLAUDE.md` loaded. Its record `runtime/sessions/<id>.json` holds the Claude `session` id (a new session's is the record's own id: `--session-id`) and `transcript` (`~/.claude/projects/*/<session>.jsonl`), `budget_usd` (Claude Code's `--max-budget-usd`: past it the run ends `failed`, `budget_exceeded` set), `alert_usd` (the watcher estimates the running cost from the stream's messages and `MODEL_PRICES`) and `worker`: whether it is a **chantier**, decided at spawn: every session except the Guildery's upkeep (a conversation turn, `governor`, `dept-<roster id>`, `committee`, `brief-*`, `compact-*`, `improve-*`); the drive's cap and the Usine count those. `release` (only when known: `--release`, a `release-*` thread, an inherited `--resume` scope, or the single release the other records give the same `pr-`/`issue-` item; never guessed) lets cost be summed per release. Console aggregates by model (`Coût par modèle`) group by family (`sonnet`/`opus`/`haiku`, from `model_id` else `model`); the record keeps the raw ids. `--resume` continues the same Claude Code session in place (one record per run; refused while a run of it goes). Each spawn records the session's **scope**, the ledger the console reads: `items` (`pr-<n>`, `issue-<n>`, `release-<v>`, `ask-<key>`, `proposal-<id>`; from `--item`, and a `--thread`'s subject), `release` (`--release`), `dept` (`--dept`, a roster id); `--resume` inherits and adds. `bin/build`, `bin/pr-review`, `bin/converse`, `bin/brief`, `bin/tick` and `bin/compact` declare theirs; the console guesses one from the role for older records. Records from before 2026-10-02 are Claude Code's (no `agent`; their id is their session); records `agent: omp` (2026-10-02 to proposal 2026-10-31-d14) are still closed from omp's events (`_finish`), and resuming one starts a new Claude Code session from its omp transcript path and last result **→ Python: `core/src/guildery/service/sessions.py` (+ `api/cli/guildery.py`).** |
| `bin/usage` | real subscription quota (weekly + 5-hour) and the weekly pace check; `refresh` re-reads it now, past the cache (console: *Actualiser* in État) **→ Python: `core/src/guildery/service/ledger.py`, `_usage.py` (+ `api/cli/usage.py`).** |
| `bin/notify` | posts to `#guildery` as the responder's bot (threaded via `reply_to:` frontmatter), notifying the Director: a reply mentions him, any other post starts with `@Director` (`ping: false` opts out); webhook fallback, then log only **→ Python: `core/src/guildery/service/notify.py`, `repository/channel.py`.** |
| `bin/conversation` | conversations from `bridge/`, oldest first: `--thread <id> [N]`, `--thread <id> --since <epoch> [--agent <id>]` (what a resumed turn missed; that agent's own posts cut at 400 characters, with the file holding the rest), `--current <subject>`, `--pending` (governor mail); bare = the governor's current chat **→ Python: `core/src/guildery/service/converse.py`.** |
| `bin/converse` | `bin/converse <agent> <thread>`: one turn of a Director conversation, resuming the thread's previous session while it is light and recent (see *Conversations*) **→ Python: `core/src/guildery/service/converse.py`.** |
| `bin/build` | `bin/build <issue> <branch> <specialist> [--release release/<id>] [spawn opts]`: worktree on the release branch (default `RELEASE_BRANCH`; a missing one is cut from `main`) + builder session (`core/prompts/builder.md`) **→ Python: `core/src/guildery/service/_build.py`.** |
| `bin/pr-review` | `bin/pr-review <pr> [spawn opts]`: reviewer session in the PR's worktree, against the PR's own base; posts one "Guildery review" comment (`core/prompts/reviewer.md`). Started on its own when a builder ends (improve-2026-10-04-d47): a `build-*` session ending `done` in a worktree under inklyne's `.claude/worktrees/` runs it, in the background, for its open PR onto `release/*`, if no Guildery review is newer than the PR's last commit, no session runs in that worktree (`review-<pr>` or a resumed builder), fewer than `DRIVE_MAX_WORKERS` chantiers run and the machine keeps up (the d33 guard: verify queue, load per core). One check at a time (`runtime/auto-review.lock`); each outcome is one `review.auto:` line in `runtime/logs/tick.log`, a start also a `review.auto` event. Otherwise nothing starts and `bin/sweep` flags it as before. A PR whose base is the head of an open PR (not `auto/*`) is a stack floor (proposal 2026-10-28-d1): a `Stack floor` line in the prompt (its review requests no ci-fast, reads the head's ledger only) and the marker `runtime/review-floor/pr<N>` (the PR below), removed by any other review **→ Python: `core/src/guildery/service/_work.py`.** |
| `bin/pr-size` | `bin/pr-size <pr> [--update]`: the size box (app code added/removed without tests, docs, tooling, comments, blank lines; whole diff; caps `PR_MAX_*`), upserted under the PR's TL;DR. `--local [base]` for a builder's worktree **→ Python: `core/src/guildery/service/pull_requests.py` (`size`); the script is now a thin Python launcher (no `.bash`).** |
| `bin/sweep` | run every tick over open PRs on every `release/*` branch: refreshes each PR's size box when its head moves; flags stalls (review posted blockers / commits pushed, no follow-up session since), PRs newly ready for the Director, and the Director's own GitHub feedback on any open PR, as one `runtime/mailboxes/governor/` message each, dedup'd per trigger. A builder's end usually starts the review itself (`bin/pr-review` row), and that session in the worktree keeps the PR out of the "unreviewed commits" stalls, as does a `review-<pr>` or `build-<pr>` start waiting in `runtime/spawn-queue/` with `--cwd` on the PR's worktree. When the start didn't happen (failed build, PR stacked on another PR, cap full, machine saturée, gh error, spawn refused) or commits came after it, sweep starts the review itself (improve-2026-10-19-d2), once per trigger: `bin/pr-review <pr>`, its output in `runtime/logs/tick.log`; started or queued (`bin/guildery spawn` exit 3 « en attente »), no mail, one `sweep: PR <pr> unreviewed since …` line and a `review.sweep` event `{pr, session}` or `{pr, queued}`; refused, the "unreviewed commits" stalled mail, quoting the refusal's last line. "Needs fixes" stays a mail. A stack floor turned root (marker `runtime/review-floor/pr<N>`, base now the release) whose head was rewritten is not carried over: sweep starts `bin/pr-review`, whose review requests the ci-fast; sweep never requests one **→ Python (no longer bash-only): `core/src/guildery/service/_work.py`.** |
| `bin/stack` | live stacks, one per open `release/*` branch: `ls`, `up`, `down`, `rm`, `refresh` (tick), `want` (redeploy at the next refresh), `url` (portal link). A deploy (`up`, `refresh`'s job) runs as a transient service `guildery-stack-*` with the Guildery's environment, never its starter's. See *Live stacks* **→ Python: `core/src/guildery/service/stacks.py`.** |
| `bin/publish` | publication of a release merged into `main` (improve-2026-10-08-d22): `scan` (tick), `<x.y.z>`, `--check <x.y.z>` (each rule's verdict, nothing published). Rules, every refusal listed: module `publish` on; the release archived with its `merged` gate, without `packages`, no tag nor GitHub release `v<x.y.z>` (draft included); `origin/main` at its merge commit; that commit's tree the release PR's head's, a ledger-only commit on a parent with a green full `make ci` on a clean tree (`release_steps.ledger_facts`); `PUBLISH_SECRETS` (default `~/.config/guildery/publish.secrets`, the Director's build `.secrets`, never read) present, 0600. Then, in its own clone `runtime/publish/inklyne` (`--reference INKLYNE_DIR`, on `main` at the merge commit, `uv sync` and `yarn install` for ship.sh's preflight, `.secrets` linked), `PUBLISH_CMD` (`infra/scripts/ship.sh v{v} --skip-vps --skip-notes`; `--skip-vps` added whatever it says, a command naming deploy, ssh or `.vps.env` refused) with `SKIP_CI_GATE=1` and one « y », niced, under `runtime/stacks/build.lock`. Log `runtime/logs/publish.log`, state `runtime/publish/<x.y.z>.json` (scan: once per merge commit), events `publish.ok`/`publish.refused`/`publish.failed`. Exit 0 published · 1 refused · 2 failed. Never a deploy: `make deploy-vps` stays the Director's |
| `bin/release-rename` | `<from> <to>`, `--swap <a> <b>` or `--number <provisional>`, a dry run unless `--apply` (improve-2026-10-19-d4): renames a release wherever its name is kept, under `runtime/tick.lock` and `runtime/spawn-queue.lock`. `--number` (improve-2026-10-19-d10) gives a release launched under a provisional name `<nature>-<word>` its number, the next free one of its nature computed under the locks (`release_steps.next_number`; a rerun of an unfinished `--apply` keeps the number it took), then renames it. Refused for a `<to>` not x.y.z, a `<from>` neither x.y.z nor provisional (a swap: two x.y.z), a missing source, a target that exists (milestone, branch, step files, conversations, message headers, queue, release keys, stack; a swap: its temporary `<a>-swap`), or a running session carrying either release (record, cwd, role, prompt; the caller excepted), each named. Then, each step checking the state first so a rerun resumes (exit 3 names the failed one): `runtime/rename-<from>-<to>[-swap]/backup.tgz`, `manifest.tsv`, `state.json`; the milestone's title; the branch by GitHub's rename API (open PRs onto it follow; a PR from it, the PR to main, GitHub closes: printed, the mise au carré opens it again), `git branch -m`, `fetch --prune`, upstream in `INKLYNE_DIR`; `mv` of `<v>.*` in `bridge/grills{,/judge}`, `bridge/release-reviews`, `bridge/straighten`, `runtime/sync` (+ `version`) and of the threads' conversation files; the header lines `grill:` `scope:` `review:` `release:` `thread:` of `bridge/` messages (mtimes kept); ended session records (release, scope, thread); queued starts (`--release`, `--item`, `release/<v>` in the prompt); the release keys of `instance/guildery/operating/release-priorities.json`, `release-summaries.json`, `auto-mode.json`, `release-notes-ok.json`; `instance/guildery/operating/release-moves.json` (merged PRs of the old branch); `bridge/review` media named by the version; `bin/stack rm`. A swap runs `a → a-swap`, `b → a`, `a-swap → b`. Last, the check (nothing left under the old name, each store and `bin/grill gate` as the source's were; else exit 4) and one `release.rename` event (`mode` rename, swap or number). It prints what it leaves and whose: L2, roadmap, issue and PR bodies (Product), sessions to tell (governor) |
| `bin/stack-portal` | the portal behind `bin/stack url`: logs the Director into a stack as a demo writer or a new one, which is how he switches release **→ Python: `core/src/guildery/service/stack_portal.py`.** |
| `bin/serve-demo` | serves `bridge/review/` files read-only on `0.0.0.0:8904` behind a stable secret token (`runtime/serve-demo.token`, 0600, made at first use), with no time limit, so a link once sent keeps working across restarts (Director 2026-10-07). Run by `guildery-serve-demo.service`; `bin/serve-demo links [prefix…]` prints one link per file. Director-authorised (2026-10-01) for sending demos (videos, screenshots) since Discord can't carry attachments **→ Python: `core/src/guildery/service/demo.py`.** |
| `bin/responder` | always-on Claude Code session with the `discord` channel plugin (inbound) |
| `bin/passwd` | the console's login (the v2's; the v1 read the same file): asks the identifier (default `director`) and the password twice, hidden (never on the command line), then writes `runtime/console.auth` {user, salt, hash (PBKDF2-SHA256, 300 000 rounds), secret} at once, 0600; a new salt and secret each time, so every device logs in again; the same bytes `bin/console passwd` wrote, either reads the other's. Exit 0 set, 1 refused or given up (nothing written), 2 an argument **→ Python: `core/src/guildery/service/console_login.py`, rule `domain/password.py`; no `.bash` (ported out of `bin/console`).** |
| `bin/tls` | the console's HTTPS (see *Console*): creates the local authority once, signs the server certificate (397 days); `bin/tls renew` signs a new one **→ Python: `core/src/guildery/service/tls.py`.** |
| `bin/voice` | the console's voice (see *Console*): `bin/voice setup` installs Whisper and the three Piper voices once under `VOICE_DIR`; `bin/voice transcribe <file>` prints the text; `bin/voice serve` is the console's resident dictation worker (JSON lines on stdin/stdout, no port); `bin/voice speak [--voice V] [--device cuda\|cpu] [--format wav\|opus] < text` writes the audio sentence by sentence; `bin/voice speak-serve` is the console's resident read-aloud worker (JSON lines and PCM frames on stdin/stdout, no port) |
| `bin/observe` | the event log (see *Event log*): diffs the file state + release PRs into `memory/log/events/<day>.jsonl`; `observe stats <day> [days]` |
| `bin/committee` | `bin/committee <file>`: a steering committee convened from the console **→ Python: `core/src/guildery/service/converse.py`.** |
| `bin/compact` | `compact daily [day]` / `compact weekly [day]`: nightly review and weekly retrospective with improvement proposals **→ Python: `core/src/guildery/service/_compact.py`.** |
| `core/prompts/governor.md` | governor instructions: triage, act on sweep mail, drive (keep work in flight, digests, ready notices) |
| `core/prompts/responder.md` | responder instructions (relay only) |
| `core/ops/systemd/guildery-.service.d/environment.conf` | the environment of every `guildery-*` service, static, template instance or transient (prefix drop-in, symlinked into `~/.config/systemd/user/guildery-.service.d/`): `PATH` with the machine's Node 24 (Inklyne's `.nvmrc`) and `CI_CORES=1`. The one place the Guildery's Node is set (Director 2026-10-18, ask 4ff04b606e): no unit nor session sets its own. Changed: a transient unit takes it at once, a static one after `systemctl --user daemon-reload` and its restart |
| `core/ops/systemd/guildery-tick.{service,timer}` | user timer `minutely` (`AccuracySec=5s`), symlinked into `~/.config/systemd/user/`: after a change to the timer, `systemctl --user daemon-reload` (delivering a change does not reload systemd) |
| `core/ops/systemd/guildery-responder.service` | runs `bin/responder` in tmux (socket `guildery`), `Restart=always` |
| `core/ops/systemd/guildery-stack@.service` | one live stack (`bin/stack run <slug>`: backend + frontend), restarted by `bin/stack up` |
| `core/ops/systemd/guildery-stack-portal.service` | the portal, `Restart=always` |
| `core/ops/systemd/guildery-serve-demo.service` | the demo links (`bin/serve-demo`), `Restart=always` |
| `core/ops/systemd/guildery-compact@.service` + `guildery-compact-{daily,weekly}.timer` | nightly 23:40 Paris, weekly Thursday 23:55 |
| `core/ops/systemd/guildery-sync.{service,timer}` | `bin/sync` every 6 h (00/06/12/18:15 Paris, `Persistent=true`): pushes `main` (only `main`, never forced) to origin under `runtime/land.lock` (the lock `bin/sync` has always taken; no lander holds it any more); origin diverged: `sync.refused` + notify, nothing written; fetch/push failed: `sync.failed` + notify; pushed: `sync.ok` |

## What a tick does

> **2026-11-08: `bin/land` is gone.** The tick no longer lands anything (no `land` step, no `runtime/land.*` markers, no `land-stuck` class, no `supervise reland`). A Guildery card that is `ready` is delivered by its own agent, `card-<id>`, in the same run: rebase `improve-<id>` on `main`, `bin/test`, `git -C "$GUILDERY_HOME" merge --ff-only`, push, `bin/console2 build` and `bin/lib/svc restart <unit>` as needed, remove the worktree and branch, then `bin/guildery card <id> delivered <ref>` (journal line + the `card.delivered` event; the old `land.ok` is still read in old logs). The tick only nudges a card whose agent ended after `ready` without `delivered`, and keeps the product-PR step (a card with a `context`). The history below that mentions `bin/land`, `land.refused`, `land.hold` or step 2c describes the retired lander.
1. `reconcile`: running sessions whose process died are marked `lost`.
2. Route each Director message of `bridge/inbox/*.md` to its agent's box
   `bridge/inbox/to-<id>/` (`to:` of the roster, the governor by default, or
   `committee`). A message without `thread:` joins that agent's current
   conversation; one starting with `/new` (Discord) opens a new one, and alone
   it only opens it (a confirmation is posted). A message written on Discord
   (`via: discord`) removes `operating/DISCORD_OFF`: he is back there.
2b. Flush `bridge/outbox/*.md`, oldest first by mtime, then move them to
   `outbox/sent/`: each reply is first stamped with its conversation (an ops
   post without one joins the governor's current chat) and the `session:`,
   `model:` and `context:` of the turn that wrote it; `channel: console` replies
   are only filed, the others go to Discord with the model as a footer, unless
   `operating/DISCORD_OFF` exists (console switch *Couper Discord*): then every
   reply is only filed, and direct `bin/notify` posts (stacks, hard-stop) only
   go to `runtime/logs/notify.log`. This still happens while paused.
   A department's answer to the governor (its reply in its permanent thread
   `gov-<id>`, or one with `to: governor` or replying to a governor message) is
   also copied to `runtime/mailboxes/governor/<stamp>-answer-<reply>.md` once
   (`relayed: governor` added to the reply): it wakes the ops run at step 6.
3. `operating/PAUSE` present → stop here (`paused`); `runtime/quota.hardstop`
   present (step 4 wrote it) → stop here too (`hard-stop`). Both stay until
   the Director resumes (console *Reprendre*, Discord `RESUME`), which removes both.
   `operating/NO_BUILD` present (console switch *Chantiers*, « usine à
   l'arrêt »; Director 2026-10-03) → steps 1–4b and 6 still run, so the
   conversations (AIOps and AIR repairing the factory included) and the
   governor go on; steps 5e–5h (release-step scans: their requests wait as for
   a free slot) and the 5c drive mail are skipped, `runtime/drive/state.json`
   says `build-off` when idle, and `guildery spawn` refuses every chantier.
3'. Publication (`bin/publish`, improve-2026-10-08-d22; module `publish`,
   `MODULES_OFF`): each refusal or failure recorded in
   `runtime/publish/<x.y.z>.json` and not told yet (`<x.y.z>.told`) is one
   mail to the governor, `[@publish] publication <x.y.z> : <reasons, end of
   the log>` (its unblocking session fixes the host and runs `bin/publish
   <x.y.z>` again); then `bin/publish scan` in the background: the oldest
   release the console archived at its merge (`merged` gate, no `packages`)
   whose merge commit was not tried yet is published, or refused, by script.
4. Pacing on the real quota (`bin/usage check`): weekly quota ≥ `WEEKLY_HARD_PCT`
   → write `runtime/quota.hardstop` and alert. 5-hour window ≥ `FIVE_HOUR_HOLD_PCT` → hold until it
   rolls. Ahead of the weekly pace → the governor's ops run uses `scout`;
   conversation turns always get `default`.
4b. Conversation turns: per agent (the governor included), one `bin/converse`
   at a time, on the conversation with the oldest waiting message; its end
   (`tick --followup`) starts the next. Committees: one `bin/committee` at a time.
5. `bin/sweep`: open PRs on any `release/*` branch. Each PR's size box is
   rewritten when its head moves (`runtime/pr-size/pr<N>.sha`). PRs whose
   pipeline stalled — a "needs fixes" review with no builder session in that
   PR's worktree since, or commits pushed with no reviewer session since — get
   one `runtime/mailboxes/governor/*-sweep-pr<N>-stalled.md` message each; a PR
   whose latest review says ready for the Director, with nothing pushed since,
   gets one `*-ready.md` (once per review) so the governor tells him. Markers in
   `runtime/sweep-flagged/` (`pr<N>.flagged`, `pr<N>.ready`: the trigger's
   timestamp) dedupe; a newer commit/review re-arms them. This is what closed
   the 2026-09-26 gap where an overnight "needs fixes" review sat for hours
   because no governor run noticed (see that day's journal).
   Feedback the Director leaves on GitHub (a review, inline comments, PR
   comments) on any open PR, release or `main`, goes to the governor verbatim
   as one `*-feedback.md` per new batch (one GraphQL call for all PRs; marker
   `pr<N>.feedback` = newest item handed over). Everything goes out under his
   account, so author can't tell him from us: Guildery comments are headed
   `Guildery review` or end with `<!-- guildery -->` (builder, reviewer and
   governor prompts), and everything else counts as his.
   5b. `bin/stack refresh`: a release never deployed gets its stack; a stack
   whose branch moved is redeployed only when wanted (`bin/stack want`, the
   console's « Construire ») or when the release's final make ci is asked on
   the branch tip, by one background job; stacks whose release reached `main`
   are removed.
   5c. Drive (Director 2026-09-27: the governor must move releases, not only
   answer): once per `DIGEST_HOURS` slot (Paris, 13h and 21h) a `from: digest`
   mail; and every `DRIVE_EVERY_MIN` (default 15, 1 to 120 set from the Usine)
   while the week is on pace (`usage check`
   rc 0) and fewer than `DRIVE_MAX_WORKERS` chantiers run (`guildery ps --workers`), a
   `from: drive` mail. Both carry a bash snapshot (sessions, release PRs, open
   asks, stacks, quota). State in `runtime/drive/`. The period runs from the
   last due check (`drive.check`, stamped at the tick's start whether the mail
   went or the unchanged pipeline skipped it), with a quarter of it as slack, at
   most 30 s: a check is due again at the minute's tick `DRIVE_EVERY_MIN` later,
   never the one before, and an unchanged pipeline costs its two `gh` calls once
   per period, not every minute. No drive mail while
   `operating/NO_BUILD` exists; the digest still goes out.
   5d. `bin/brief scan` (Director 2026-10-01): each open ask without a card
   gets a reader session (`brief-<key>`, sonnet, $1,
   `core/prompts/director-reader.md`, at most 2 per tick, 2 tries) that
   reads it as the Director would and writes `bridge/briefs/<key>.json`:
   enough context to decide, ~250 words at most. A card it can't make
   decidable is `bounced` and mailed back to the governor. The console's
   « Pas assez clair » writes `<key>.redo` with his note: re-read next tick.
   5e. `bin/grill scan` (Director 2026-10-02): a release grill the Director
   asked for from the console (`bridge/grills/<x.y.z>.request`, his focus)
   gets Product's griller session (`grill-<x.y.z>`, `--dept product`, model per `core/etc/model-policy.json`, $6, `--force`,
   `core/prompts/griller.md`, one per tick; it consults Tech, QA and, when
   the release touches them, Design, Security, Marketing as parallel read-only
   subagents, and reads the cadrage's conversation) that writes
   `bridge/grills/<x.y.z>.json`: what the release plans, how the Guildery
   approaches it, and 12–20 questions, each with its `owner` department (later
   series: what his answers opened).
   A failed spawn leaves `<x.y.z>.failed`, shown by the console. **The gate**
   (`bin/grill gate <x.y.z>`, `bin/lib/release_steps.py`): `bin/build` refuses
   a release until every high-stakes question has a settling answer (not
   `later`/`dig`) that Product has handled (its message filed in
   `processed/`). Every release, in-flight ones included, unless the Director
   waived it for one (`bridge/grills/<x.y.z>.waived`, his reason: 1.3.10, built
   before the gate existed; the console shows « Grill : levé »).
   5f. `bin/release-review scan` (Director 2026-10-02): a release review the
   Director asked for (`bridge/release-reviews/<x.y.z>.request`; the console
   only allows it once every PR is integrated and no milestone issue lacks a
   PR) gets a reviewer session (`release-review-<x.y.z>`, model per `core/etc/model-policy.json`,
   $5, `--force`, `core/prompts/release-reviewer.md`, one per tick) in
   its own detached worktree of the release branch
   (`<checkout>/.claude/worktrees/release-review-<x.y.z>`, moved to the new
   head each round). It writes `bridge/release-reviews/<x.y.z>.json`: verdict,
   seven dimensions (direction, implementation, debt, refactoring, tests,
   risks, readiness), findings with evidence and proposal, debt added and
   removed. A later round keeps the finding ids and marks what the commits
   since resolved.
   5g. `bin/straighten scan` (Director 2026-10-02): a mise au carré the
   Director asked for (`bridge/straighten/<x.y.z>.request`, his note, and
   `<x.y.z>.checks.json`, the console's checks when he asked) gets a
   straightener session (`straighten-<x.y.z>`, sonnet, $2, `--force`, dept
   devops, `core/prompts/straightener.md`, one per tick) in its own
   detached worktree (`<checkout>/.claude/worktrees/straighten-<x.y.z>`): it
   rebases the release branch on `main` (`--force-with-lease`, open PRs onto
   it after), fixes `dept:*`/`type:*` labels, milestones and stale `pr:*`
   state labels, brings the PR to `main` up to date (notes, `Closes #N`, ready
   once the review has no standing blocker), never merges, and writes
   `bridge/straighten/<x.y.z>.json` (done, left and for whom).
   A `sync` request (first line `sync`, from bin/tick when `main` moved,
   step 5a') is first run by script, no session (`bin/lib/release_sync.py`,
   improve-2026-10-08-d17), at each scan for every such request, before the
   sessions and without a chantier slot: in the same worktree, `git rebase
   origin/main` and `git push --force-with-lease=<branch>:<old>`; then each
   open PR onto the branch, unless a running `build-`/`fix-`/`review-`/
   `demo-`/`pr-`/`issue-` session names it or its issue, rebased `--onto` in
   its worktree (clean and at `origin/<branch>`, else left) and pushed with
   `--force-with-lease`; `git range-diff` `=` on every commit keeps its
   review, else « re-revue » for the governor; `bin/verify request <N>
   --no-wait` only for a red latest ci-fast or an approved PR. It writes
   `<x.y.z>.sync.json` (`"by": "script"`), a `release.sync` event {version,
   old, new, prs, left} and removes the request. Only when the branch's
   rebase conflicts (aborted, nothing pushed, no PR touched) or its push is
   refused does the request get a `sync-<x.y.z>` session (§ Mode sync of the
   straightener's prompt), told where the script stopped. A session started
   on a conflict keeps its wall in `runtime/sync/<x.y.z>.wall` (the branch's
   head, the files where the script stopped, `origin/main`'s sha;
   improve-2026-11-01-d6): while the script meets that same wall (same head,
   same files, `main` touching none of them since, nor a migration's
   `versions/` folder), the request is removed, « mur inchangé » in the
   tick's log, no session; a done sync removes the wall; head, files or sha
   absent or unreadable, or a refused push: a session as before. An auto lot
   (`auto-<lot>`, branch `auto/<lot>`) the same, its PR to `main` untouched.
   5h. `bin/postmortem scan` (Director 2026-10-02, automatic since
   2026-10-03): a release merged into `main` is archived by the console at the
   GitHub read that sees the merge (`archive` in `refresh_gh`, which wakes the
   tick): `bridge/archives/<x.y.z>.release.json` (the release as the board
   last showed it and the sessions recorded on it) and a post-mortem request
   (`<x.y.z>.request`; his note when he asks for a new one). It gets a post-mortem
   session (`postmortem-<x.y.z>`, opus, $3, `--force`, dept ops,
   `core/prompts/postmortem.md`, one per tick, no worktree: the branch
   is gone) that reads the record, the grill, review and mise au carré with
   their conversations, the journals and meetings, and writes
   `bridge/archives/<x.y.z>.json` (verdict, timeline, delivery, what went well
   and wrong, lessons, follow-ups). Read-only everywhere else.
   5e–5h are chantiers (`worker`): each waits for a free slot under
   `DRIVE_MAX_WORKERS` and runs before the drive, so a freed slot goes to
   what he asked for first.
6. Gate: agent mail in `runtime/mailboxes/governor/` and no `governor` session
   running (ops run or conversation turn) → the **ops run**: `guildery spawn
   governor` with `runtime/governor.prompt.md` = `governor.md` + the time,
   release branch, latest journal, the main chat's last 12 messages and the
   mail. Otherwise log `idle` or `busy`.
   **Launch outage** (proposal 2026-10-31-d7; notified like the quota unknown
   of step 4): before the wake, `bin/lib/launch_watch.py`
   reads the session records of the last 2 hours. A launch death is a record
   `failed`, 0 turn, ≤ 10 s from `started_at` to `ended_at`; its error, for a
   Claude Code session the failed `result` of `runtime/logs/<id>.jsonl` (« Not
   logged in · Please run /login »: no model answered, so 0 turn), else the
   first `error:` line of `runtime/logs/<id>.err` (else its last non-empty
   line) and omp's help after it. The governor's last 3 sessions dead at
   launch of one error (one running, one that held, another error resets the
   count; an unreadable record: no outage) → no wake until the next try, 5,
   10, then 15 min after the last death (`launch-outage` in
   `runtime/drive/state.json`), and one `bin/notify` per outage (the error,
   the help, the roles touched, the next try; stamp
   `runtime/drive/launch-outage.notified`, again after 6 h). With no outage
   the stamp goes (`launch outage over` in `tick.log`). Conversation turns
   (4b) are never held: a governor start that holds lifts it.

When a turn or an ops run ends, its runner calls `tick --followup`: replies are
posted at once, the next waiting conversation turn starts, and the rest of the
tick runs only if mail arrived meanwhile (not in `runtime/governor.pending`).
Mail it failed to drain waits for the next regular tick, so a failing governor
never loops.

The tick is `flock`-guarded, so ticks never overlap. Spawned sessions get their
own process group, and `stop` kills the whole tree. The tick unit uses
`KillMode=process`: with the default, systemd kills every session the oneshot
spawned as soon as the tick exits.

**Session reaper** (Security, Director 2026-10-06: « make qa doit être
systématiquement arrêté quand on n'en a plus besoin »). Once claude has exited,
the runner runs `bin/lib/reap.py` before `_finish`; a `stop` too (the runner
traps its TERM and goes on to reap). It kills every process whose environment
carries `GUILDERY_SESSION_ID=<that session>` and whose cgroup is still the
runner's, except the runner, its ancestors and its descendants (the watcher,
`_finish` and what it starts): SIGTERM, SIGKILL after 5 s, through a pidfd. One
`session.reaped` event per process killed (`id`, `session`, `role`, `pid`,
`cmd`, `signal`), and a `reaped …` line in `runtime/logs/<id>.err`. Never by
name or port; another session's processes carry their own id. What must outlive
its session runs in a unit of its own and is spared: `bin/stack up` and the
`refresh` job run as a `guildery-stack-*` transient service, and the verify
worker (`kick_worker`: a session's `bin/verify request|release|deps|auto`, the
tick's and the console's `bin/verify kick`) as a `guildery-verify-worker-*` one
(`systemd-run --user`, no `--scope`); reaping the `systemd-run` that `stack up`
waits on leaves its deploy running. What `_finish` starts (`tick --followup`
and its `nohup` observe, `auto_review`) carries the ended session's id but
comes after its reap.

## Weekly pacing
Director rule (2026-09-24): the weekly quota resets at the account's own reset
(`seven_day.resets_at`; Monday 17:00 Paris on the Guildery's account since 2026-10-02), and each 24h
may use about 1/7 of it. `bin/usage` reads the same quota Claude Code's `/usage`
shows (OAuth usage endpoint, token from `~/.claude/.credentials.json`, cached
5 min in `runtime/usage.json`; re-read sooner when either reset passes or the
credentials file changes, i.e. another account). At +N hours into the week the allowance is
`(N+24)/168`, so each day's seventh is available from that day's start.
`PACE_UNTIL` in `guildery.conf` compresses one week: 168 becomes the hours up to
that time, and it is ignored once the week resets past it.
`guildery spawn` refuses to start a session when the week is ahead of pace or
the 5-hour window is full (`--force` overrides, and the tick uses it for the scout governor). If the quota
can't be read, spawn is allowed and the tick drops the governor to `scout`.
`SESSION_BUDGET_USD` stays as a per-session runaway cap (`--budget`; a resume
keeps the previous run's). Builders (`build-*`) have their own alert and stop
instead (*Chantiers and builders*).
While `operating/NO_BUILD` exists, `guildery spawn` (a resume and `tell`
included) refuses every chantier (`is_worker`: everything but conversation
turns, the governor, department heads, the committee, `brief-*`, `compact-*`,
`improve-*`), `--force` or not, with « usine à l'arrêt (operating/NO_BUILD) »:
the caller waits, it doesn't retry.
While `operating/NO_IMPROVE` exists (Director 2026-10-08; the « Auto-amélioration »
switch in État writes it, or the Director by hand; the file's first line is the
motif the console shows), the Guildery's self-improvement is suspended: `guildery spawn` refuses
every `improve-*` (exit 3, `--force` and `--resume` included, a `tell` too) with
« auto-amélioration en pause (operating/NO_IMPROVE) : <the file's first line> »,
before the improve pool; the tick skips its product-PR step (2c)
and 3' instance-prs (its pass stays due), `bin/compact weekly` and
`production` exit 0 with `skipped: auto-amélioration en pause …` (they write the
proposals; `daily` runs); the console refuses `/api/proposal` `go` and `reframe`
and `/api/idea` (`later` and `close` stay) and shows a header pill and a frozen
board (`state.improve_off`). The pause concerns the Guildery board's cards only (journal context `''`, or any context that is not `[a-z0-9]+`; `limits.board_of`): an Inklyne card goes on (the tick's cards step, its `card-<id>` session, the orchestrator's journal lines, Go, reframe and arming, the Director's answers on the gateway); supervision and landing stay held for now. Not concerned: product work on inklyne, conversations,
governor turns, the nightly `compact daily`. The Director
lifts it by the switch (`POST /api/improve {off: false}`) or by deleting the file
(git-ignored, data layer).
While `operating/PAUSE` exists (Director 2026-10-05, ask be2011160d), `guildery
spawn` refuses every session (exit 3), `--force` or not: a resume, a `tell`,
a compaction (`bin/compact` exits 0 with `skipped: paused`), the builder's
end-of-run review, a session spawning another; only the roles starting with
one of `PAUSE_ALLOW`'s prefixes (`guildery.conf`, empty: none; `thread`: every
conversation turn) start. While `runtime/quota.hardstop` exists, or `usage
check` says 3 (the weekly hard cap), it refuses every session, `PAUSE_ALLOW`
and `--force` included. Either way the console calls no model (summaries,
suggestions) and *Analyser maintenant* answers `{paused: true}`. A `tell`
refused then stays queued in `runtime/tell/<session>/`: nothing redelivers it at
the resume; the next `tell` to that session carries it.

## Live stacks
One stack per open `release/*` branch (not yet merged to `main`), so the
Director tests a release from his own machine (Director 2026-09-26/27):
- **Open:** `bin/stack url` prints the portal link (`http://<LAN IP>:8903/?t=…`;
  the token is remembered by a cookie after the first visit). Each release has
  "open as" buttons: the demo writers seeded on its first deploy, or a brand-new
  writer (onboarding). A click signs in on that stack and lands on
  `<same host>:<its port>`. Cookies are per host, not per port, so a browser
  holds one release at a time: switching is opening another one from the portal.
- **Where:** portal on `STACK_PORTAL_PORT`, frontends on `STACK_FE_BASE+n`
  (3200, 3201, …), on `STACK_BIND` (all interfaces: the Director is on the LAN);
  each frontend proxies `/api/v1` server-side to its backend on
  `127.0.0.1:STACK_BE_BASE+n`, never reachable off the host.
- **Off the LAN:** `STACK_BIND=127.0.0.1` and `STACK_HOST=localhost` in
  `guildery.conf`, restart the portal and stack units, then run on his machine
  the command `bin/stack tunnel` prints (`ssh -N -L 8903:… -L 3200:… …`; it
  lists every stack's port, re-run after a new release appears).
- **What:** a detached worktree `$INKLYNE_DIR/.claude/worktrees/live-<slug>` at
  the branch tip, a `nuxt build` (production, like `make qa`; it gets the preview-stack badge's `NUXT_PUBLIC_PREVIEW_STACK_{BRANCH,COMMIT,CHECKLIST}`: release branch, 7-char commit, `runtime/stacks/<slug>/checklist.json` or `[]`), uvicorn without
  reload, DB `live_<release>` on the dev Postgres (`:5334`). The backend reads
  the Director's `backend/.env` for third-party keys (AI, Stripe test, Google)
  and gets its own DB, `SECRET_KEY`, URLs and `DEBUG_ENDPOINT_SECRET` inline;
  only the portal knows that secret, so only the portal can mint sessions.
- **Data:** base seeds + app/journal demos on a fresh DB (each demo that seeds
  becomes a portal login); kept across redeploys. If the branch's migrations no
  longer apply (rewritten history), the DB is rebuilt and reseeded.
- **Refresh:** each tick, `bin/stack refresh` compares the branch tip with the
  deployed commit. A release never deployed is deployed (its `live-<slug>`
  worktree and its dependencies also serve the demo videos, which build their
  own frontend). A stack behind its branch keeps serving its last build until
  either the Director wants it (`bin/stack want <release>`, the « Construire »
  button of the stack pill on the release card, `POST /api/stack`: the dated
  marker `runtime/stacks/<slug>/want`, removed when the deploy started after it
  ends, up or failed, or once the stack is at the tip) or the release's final
  make ci (`bin/verify release`) is asked on the branch tip (its request in
  `runtime/verify/queue`, its run in `current.json` or its answer in `results`,
  `<ns>-release-<x.y.z>-<sha8>.json`). Then it is redeployed in the background,
  one build at a time (`runtime/stacks/build.lock`), and the running build
  keeps serving until the new one answers. The pill says « en retard (déployée
  <sha8>) »; the mise au carré shows it as info, a warning only once the final
  make ci is asked on the tip. A commit that failed to deploy is retried only
  once the branch moves again. Up/failed/removed are posted to Discord without
  a ping. Merged or deleted releases are torn down (worktree, DB, state).
- **By hand:** `bin/stack up 1.3.10`, `bin/stack down 1.3.10`, `bin/stack rm
  1.3.10`. Logs: `runtime/stacks/<slug>/deploy.log`, `run.log`,
  `runtime/logs/stack.log`. State: `runtime/stacks/<slug>/{env,status.json,deployed}`.
- **Environment** (Director 2026-10-18, ask 4ff04b606e: « le lancement d'une
  pile de test devrait être lancé de façon déterministe »): a deploy takes the
  Guildery's environment, never its starter's (the tick, a session, the
  console, the Director's shell). `bin/stack up` runs as a transient service of
  the user manager, `guildery-stack-up-<pid>` (`systemd-run --user --wait
  --pipe`: its caller gets its output and exit code), `refresh`'s job as
  `guildery-stack-refresh-<pid>` (output to `runtime/logs/stack.log`, not
  waited for); an `up` inside a `guildery-stack` unit runs as is. Their
  environment: the drop-in `core/ops/systemd/guildery-.service.d/environment.conf`
  (`PATH` with the machine's Node, `CI_CORES`), `guildery.conf`'s exports (its
  caches off `/`), `GUILDERY_HOME`. No script picks a Node version.
- Builders and reviewers never touch these stacks (builder.md hard limits).

## Console
> **Improvements concern the console v2** (`core/console2/` and its gateway: `core/console2/gateway/`, `bin/console2`, `bin/gateway`;
> see `docs/operating/architecture.md` § 4). **The console v1 (`bin/console`, `bridge/console/`) is retired** (on ice from
> 2026-11-03, removed on 2026-11-06, `docs/operating/ice.md`); `theme: console` and `kind: ux` mean the v2. Much of this section
> still describes the v1 as it was, the reference the v2's port was checked against: where it says « the console » or
> `bin/console`, read it as the v1 unless it names the v2. The v2's own side is `core/console2/MAPPING.md`.

`bin/console` serves one page on `CONSOLE_BIND:CONSOLE_PORT` (default the stack
portal's reach, port 8905). `bin/console url` prints the link. Off loopback it
asks for the login set with `bin/passwd` (identifier + password,
PBKDF2 in `runtime/console.auth`; now `bin/passwd`, the same file, the v2's login); a signed cookie then keeps the device in for
`CONSOLE_SESSION_H` hours (6 by default, on the LAN and through the VPN alike,
the console v2's too; a cookie signed for longer is refused), and a new
password logs every device out. Each login is an event, `login.ok` or
`login.failed` (the client's address, never what was typed). **Login cap**
(proposal 2026-11-01-d7): one login is verified at a time; a failure waits
1 s, and 5 failures from one address within 15 min (sliding) lock it:
`login.locked` once, then 429 (v1: + `Retry-After`; v2: the wait in the
page's message), with neither hash nor wait,
until the oldest failure ages out, the right password included (LAN too,
counted per address; a `login.ok` clears its address). The count is in memory
(`guildery.api.access.Session`, one per gateway process): a restart forgets it. The
Director gets a Discord notice (detached `bin/notify`) for each remote
`login.ok` (`ping: false`) and for each lock, once, when it is set. **Remote
access** (the Freebox's WireGuard VPN, proposal 2026-10-31-d11): an authorised
device (`REMOTE_DEVICES`, or Réglages › Accès distant on the LAN) gets in at
any hour, then logs in; any other remote client gets a 403 before the login
(`remote.refused`). The emergency cut is `operating/REMOTE_HOLD` (Discord
`REMOTE OFF` or « Couper »): every remote device is refused until Discord
`REMOTE ON` or « Rouvrir » (LAN only) removes it. **HTTPS** (proposal
2026-10-03-d51: the browser's microphone needs a secure context) once `bin/tls`
has written `CONSOLE_TLS_CERT` and `CONSOLE_TLS_KEY` (default
`runtime/tls/console.{crt,key}`, signed by a local authority,
`runtime/tls/ca.{key,crt}`, keys 0600, never committed; P-256, authority 10
years, server certificate 397 days for the LAN IP, the host name,
`<host>.local`, `localhost`): `https://<LAN IP>:8905/`, cookie `Secure`. On the
same port a request in clear gets a 301 to https, except `GET /ca.crt`, the
authority's public certificate served without login so that each device
installs it once (`bin/tls` prints how: Chrome, Firefox, Android, iOS with
« Réglages des certificats »); without it the page is blocked. Before the 397
days: `bin/tls renew` and a console restart, nothing to redo on the devices. Never
`Strict-Transport-Security` (it would force HTTPS on the stacks, the portal and
the review, still plain HTTP; the portal link stays `http://`). Either file
missing = plain HTTP, LAN only. Off the LAN, add `-L 8905:localhost:8905` to
the `bin/stack tunnel` command.
**The Voix extension** (`core/etc/modules.json`, id `voix`; its files are listed there). The voice code of
the console v2 is one module of the package, with no HTTP in it: `guildery.service.voice` (`Voice`:
`transcribe`, `speak_request`, `speak`, `warm`; `Refused` carries a status and a message, `Cut` is a
reading that failed after its first chunk), over `guildery.repository.voice` (the two resident workers, the
one-shot process of a reading) and `guildery.domain.speakable` (the text read aloud and the lexicon), the door
to `bin/voice` (setup, Whisper, Piper). The gateway only does the transport:
`POST /api/voice/transcribe|speak|warm` (same guards as `/api/command`, the BFF relays them, `features`
names `voice` when `bin/voice` is in the code it reads), and the page has `VoiceMic` and `VoiceSpeak`.
The same events (`voice.transcribe`, `voice.speak`) and the same workers' rules as below; the gateway's
process has its own resident workers, each let go of the GPU after 10 min without a request. The v2 page
has the plain dictation (record, stop, the text added to the draft) and the reading of a mail thread's
messages; the live passes, the three voices' choice and the voice mode were the v1's alone and left with it.

**Dictation** (proposal 2026-10-03-d52, study `instance/guildery/departments/ops/voice-study.md`):
a 🎙 in the corner of every draft textarea (`textarea[data-draft]`). Click =
record (`MediaRecorder`, `audio/webm;codecs=opus`), click again = stop (3 min
at most), « transcription… », then the text lands in the draft at the caret,
to reread and send as usual: it is never sent on its own. **Live** (proposal
2026-10-04-d6, a trial): while recording (« en direct… ■ », the draft read-only),
every ~1.5 s with no pass in flight the page posts the recording so far
(`MediaRecorder.start(1000)`) to `/api/transcribe?partial=1&from=<s>`, `<s>` the
end of the last validated segment; it gets `{segments: [{start, end, text}],
audio_s}`, validates every segment but the last (the VAD cuts at pauses) and
shows validated + provisional text in the draft at the caret; at « stop » the
final pass replaces it. A partial pass that fails (an unreadable partial
recording, e.g. Safari's fragmented mp4, or no worker) ends the live mode for
that dictation: the draft is put back and the text comes at « stop » as before.
**Only in a secure
context**: on plain `http://<LAN IP>:8905` the browser offers no microphone and
the button does not show. To get it: `bin/tls` then
`systemctl --user restart guildery-console2` (once), install the authority on
each device (`http://<LAN IP>:8905/ca.crt`, steps printed by `bin/tls`), open
`https://<LAN IP>:8905/`; `http://localhost:8905` on the host is secure too.
`POST /api/transcribe` (login, remote gate and `X-Guildery` like every POST):
4 MB and 3 min at most (413), one transcription at a time, partial passes
included (429), the audio in a 0600 temp file in `/dev/shm` deleted in a
`finally`, `{text}` back (no parameter: the contract as before). **The worker:**
`bin/voice serve`, started by the console at the first dictation, keeps
large-v3-turbo loaded (~2.3 GiB of VRAM while it lives) and answers one JSON
line per request on its stdin/stdout (`{path, from_s, final}` →
`{segments, audio_s, secs}`; no socket, no port): a partial pass is beam 1 on
the audio after `from_s` (20 s at most), the final one beam 5 on the whole
recording (60 s at most, the quality of the one-shot process). It runs the same
8 GB GPU check at its start, exits after 10 min without a request (VRAM given
back; the next dictation starts another) or when its stdin closes, and the
console kills it when it stops (SIGTERM → `atexit`). A worker that fails to
start, dies or times out is killed: the final pass falls back to the one-shot
`bin/voice transcribe` (60 s at most, 504), partial passes get a 503, and no
new worker is tried for 60 s. `bin/voice`: faster-whisper 1.2.1
(`av<16`), large-v3-turbo, float16 on the GPU, French, beam 5, the Guildery's
jargon as `initial_prompt`, `HF_HUB_OFFLINE=1`; it refuses (503, the reason
shown) when not set up or when another process holds more than 8 GB of the GPU,
never falls back to the CPU. Setup, once: `bin/voice setup` (uv; venv, uv/pip/
Hugging Face caches, models, voices and temp files all under `VOICE_DIR`,
default `runtime/voice`, a symlink to FastData: ~5.3 GB, nothing under `~` or `/`).
**Privacy:** no audio and no transcript in any file, log or event; one event
`voice.transcribe` per dictation, at its final pass, holds the audio length,
the time, the exit code, `worker` (whether the worker served it), `partials`
(its partial passes), `partial_p50_s`, `partial_max_s` and `partial_codes`
(the failed passes by code), never a word of text.
**Read-aloud** (proposal 2026-10-03-d53): « 🔊 écouter » on each Guildery
message of a conversation (« ■ stop » while it plays; another « écouter »
stops the first). While a reading runs, a pill fixed at the bottom of the
screen, on every view (proposal 2026-10-04-d5), says what is read (department,
conversation, the message's first words, or « échantillon <voix> »), whether
the voice is still preparing (« préparation… », 3 to 7 s) or reading, and
stops it (« ■ Arrêter »); the page keeps its height free under the composer.
`POST /api/speak {thread, message, voice}` (login, remote gate
and `X-Guildery` like every POST): the console reads the message from its own
files (`who` guildery only, 404 else; never a text from the page), removes the
markdown (`speakable`: code blocks, URLs, images, emoji dropped, links as their
text, each heading/list item/table row a sentence), says the words Piper
misreads its own way (`pronounce`, below), runs `bin/voice speak`
(Piper 1.8.0, onnxruntime-gpu 1.26 for CUDA 12) and streams a WAV in HTTP/1.1
chunks as each sentence is ready; the page plays each piece as it arrives (Web
Audio, plain http too). One reading at a time (429 after 5 s), 300 s at most
(504); a stream cut before its last chunk is a failed reading. The voice:
🔊 in a conversation's header opens the three voices (Siwis, UPMC, Tom), each
with a one-sentence sample (`{sample: true, voice}`, a fixed sentence), the
choice kept in the browser's localStorage; default `VOICE_TTS` (guildery.conf).
`VOICE_TTS_DEVICE=cuda` (default) or `cpu`: on cuda, `bin/voice` falls back to
the CPU, saying so on stderr, when CUDA fails to load or another process holds
more than 8 GB of the GPU. Measured 2026-10-03 (study's 1 528-character answer,
via the console, load ~4): GPU load 1.9–2.4 s, first sentence 0.3–0.6 s, total
1.2–2.5 s, first byte 2.3–3.1 s after the request, ~0.7 GiB of VRAM; CPU load
2.5–2.9 s, first sentence 0.2 s, total 10–18 s, first byte 2.8–3.2 s. Audio
only in memory (pipes, the page's buffers); the event `voice.speak` holds the
voice, sample or not, the character count, the device, fallback, load/first
sentence/total/audio seconds, time to first byte, total time and exit code,
never the text.
**The read-aloud worker** (proposal 2026-10-04-d10): `bin/voice speak-serve`
keeps the Piper voices it has loaded (three at most; 0.43 GiB of VRAM with one,
beside Whisper's) and reads with no load (first byte ~0.1 s, ~1 s for the
first reading after a load); the page wakes it with `POST /api/voice/warm`
at the Director's first sign of activity (the page's load, its return to the
foreground, a click or key more than 5 min after the last call, a voice
chosen in 🔊; never the auto-refresh), it exits after 10 min without a
request. Same 8 GB check and CPU fallback; a worker missing or failed (no new
one for 60 s): the one-shot `bin/voice speak`; `voice.speak` says `worker`.
**Pronunciation:** Piper's phonemizer (espeak-ng) expands acronyms (« PR » is
read « professeur »). `pronounce` replaces each word of
`extensions/voice/voice-lexicon.tsv` (one line `word<TAB>what to say`, whole word,
case-sensitive, `#` a comment), then spells any other acronym of 2 to 3
capitals letter by letter (« PR » → « P R », pé ère; a plural s silent, a
number stuck to it kept: PR2, GA4). The lexicon holds the capitals read as a
word (OK → okay, ON → onne). To add a pronunciation: one line in the file; the
console reads it at each reading, so the next « écouter » says it, no restart.
Only the text read aloud changes, never the message shown or what is logged.
It is a **view on the files**, never a second source of truth (Mauricio's rule):
- **Releases** (default): each open `release/*` branch as a pipeline — milestone
  issues without a PR, building (a `build-<n>` session runs, or draft; an issue
  whose builder runs before its PR exists sits here too), Guildery
  review (no review yet, or commits since the last one), fixes (last review
  "needs fixes"), **for the Director** (review ready, nothing pushed since),
  integrated (merged into the release). A card lists every session running on
  it (from the ledger: its number, or one of its issues), each with its last
  step, and a pulsing dot on its discussion button while a turn of one of its
  conversations (`pr-<n>`, `issue-<n>`) runs; only worker sessions
  (`build-`, `review-`, `fix-`) move the card. An umbrella issue shared by
  several PRs counts for a PR only from that PR's worktree. The card's drawer
  (also for a release, an ask, a proposal) pins "N sessions en cours" in its
  header and shows its live sessions whole, before the demos, with
  the thread following as it goes, then its last 20 finished ones, each thread
  on demand. Live stack, PR to `main`, and the asks
  that mention the release or one of its numbers. The milestone line counts
  issues only (GitHub's milestone counters mix in PRs), says how many have a
  merged PR, and flags those the PR to `main` would not close. GitHub is read
  every 2 min (one GraphQL call for open PRs, one compare against `main` per
  release, one call for the issues its PRs cite outside its milestone).
- **Nouvelle release** (button above the releases, `/api/release/new`,
  improve-2026-10-19-d10): the Director picks the nature (patch, mineure,
  majeure) and a short name (« Nom court », 2–24 characters `[a-z0-9-]`,
  proposed from the direction's first significant word, his to change): the
  release is launched under the provisional name `<nature>-<word>`
  (`release_steps.PROVISIONAL`, `release/patch-banniere`), its number x.y.z
  given at the Livraison (`bin/release-watch` → the governor →
  `bin/release-rename --number`). Its card reads « Patch · banniere » and
  « numéro au départ · 1.4.7 aujourd'hui », the number its nature would take
  today (`new_release_proposals` → `release_steps.next_number`: a patch
  follows the line of the latest release shipped, archives and `v*` tags,
  after every number of it taken by a branch or a milestone; a minor or a
  major follows the highest number known; provisional names count for
  nothing), for information; the provisional releases sort after the numbered
  ones, the oldest launched first. « Suggérer des directions » asks the
  default model (`/api/release/suggest` with the nature, in a thread, nothing
  written) for 3–4 directions from L2, Product's roadmap, the open and last
  shipped releases and the open issues without a milestone, each with its why
  and candidate issues; « Prendre » fills the direction (and the short name,
  until he writes his own) and keeps the issues. « Lancer » refuses a name not
  provisional, archived, with a branch or a closed milestone, then opens the
  milestone (or takes the open one of that name), cuts `release/<name>` from
  `main` on GitHub, records the direction in
  `instance/guildery/operating/release-priorities.json` and opens the cadrage: a message to
  Product in `scope-<name>` (nature, direction, kept issues, his note), then
  reads GitHub again and opens the release's *Cadrage* tab.
- **Release steps** (Director 2026-10-02): six tabs under each release's
  header, each with its state, a pulsing dot while a session works on it,
  and the step's sessions shown first in the tab, thread open
  (`#releases/<x.y.z>/<step>` links straight to one): *Cadrage* (validé,
  à valider, changed since), *Grill* (à faire, N questions à fort enjeu,
  passé), *Construction* (the pipeline above; integrated PRs, issues blocked
  by the grill), *Revue* (à lancer once integrated, verdict, standing
  blockers, « la branche a bougé »), *Mise au carré* (N points à reprendre,
  en ordre), *Livraison* (N points avant le merge, à toi de merger). The
  release's drawer shows every
  session running for it, whatever the step. Grill, review and mise au carré
  sessions are chantiers: a request waits for a free slot (the chip says so).
- **Cadrage** (step 1): the milestone's issues by priority, with department,
  type and PR, the release's semver nature, the cadrage's conversation
  (`scope-<x.y.z>`) beside. « Valider ce périmètre » sends Product a message
  with `scope:` + `answer: agree` + `covers:` (the numbers shown); the tab says
  when the milestone moved since. The conversation has several voices
  (`department.md` *Cadrage*): Product leads it and moves the issues, and asks
  Tech, QA and Marketing in the thread (`bin/guildery send <dept> --thread
  scope-<x.y.z> "…"`, at most `THREAD_AGENT_MAX` agent messages since the
  Director's last one); their replies wake no one. The composer's « À : »
  chips, or « @tech … » first, address one voice; each answers with its own
  session of the thread (`bin/converse` resumes per agent).
- **Grill** (step 2): the release's plan
  put to the Director as questions (Director 2026-10-02). « Préparer le grill »
  (then « Nouvelle série de questions », with an optional focus) writes
  `bridge/grills/<x.y.z>.request` for `bin/grill`. The page shows what is
  planned (goal, scope per issue, out of scope), how the Guildery goes about it
  (steps, assumptions, risks), then the questions by theme (portée, approche,
  décisions produit, ordre, risques, qualité, ta revue, après), each with its
  context, the Guildery's approach, recommended answer and owner; the grill is
  flagged once the release gains numbers it didn't read. An answer (an option,
  D'accord, Autrement…, À creuser, Plus tard) is a message with `grill:` +
  `question:` + `answer:` in the grill's conversation (`grill-<x.y.z>`,
  console only, beside the questions), to Product, which applies it and
  replies; « À creuser » goes to the question's owner, which explains. The
  conversation has several voices like the cadrage's (« À : » chips, « @qa … »).
  The next series reads the answers. A banner says whether building
  is open or what the gate waits on.
- **Revue** (step 4): « Lancer la revue » (then « Nouvelle
  passe », optional note) writes `bridge/release-reviews/<x.y.z>.request` for
  `bin/release-review`; refused while a PR is open or a milestone issue has
  none. The page shows the reviewed range, the verdict, the seven dimensions,
  debt added and removed, then the findings by severity, each with evidence,
  proposal and recommendation; « Corriger dans la release », « Issue de
  suivi », « Accepter », « À creuser » send a message with `review:` +
  `finding:` + `answer:` in the review's conversation (`review-<x.y.z>`,
  beside), where the governor opens the issues and starts the fixes. What
  was checked and found fine, the measures and the sources fold below.
- **Mise au carré** (step 5): checks read from GitHub and the live stack
  (`straight_view`): the branch behind `main`, the PR to `main` (missing,
  conflict, draft while the review has no standing blocker, issues it won't
  close, merged PRs its notes don't name), issues without one `dept:*` or a
  `type:*` (a missing `priority:*` is his), PRs without the milestone or with
  a stale `pr:*` state label, PRs on another milestone's issue, the stack
  behind the branch. « Mettre au carré » writes
  `bridge/straighten/<x.y.z>.request` and `.checks.json` (what he saw) for
  `bin/straighten`, whose report (`<x.y.z>.json`: done, left and for whom)
  shows below; its conversation (`straighten-<x.y.z>`) beside.
- **Livraison** (step 6, `ship_view`): every condition of his merge, each a
  check: the five earlier steps, the PR to `main` (not a draft, `CLEAN` on
  GitHub), the **ledger** (the branch head is a commit touching only
  `docs/architecture/metrics-history.md` and adding a row to it, on a parent
  with a green full `make ci` on a clean tree: `logs/ci/runs/<sha>.full` in
  any worktree of `INKLYNE_DIR`), the **release notes**
  (`frontend/content/release-notes/v<x.y.z>.md` + `.en.md` present, no commit
  changing more than docs since their last edit; « Les notes couvrent ces
  changements » records his word for those in
  `core/etc/release-notes-ok.json`, by PR number and sha; the *Mise au
  carré* shows the same check under its own, with « Régénérer les notes »:
  `/api/straighten/notes` recomputes what they miss, writes the governor
  `[@console] régénérer les notes de release <x.y.z> : …` in
  `straighten-<x.y.z>` and keeps `bridge/straighten/<x.y.z>.notes.json` {at,
  last}, refused while the notes' last edit is still `last`; the view's
  `notes_requested` greys the button meanwhile), the **copy** (no
  word of the strict lexicon outside the app, grill 1.4.0 q8,
  `core/etc/copy-lexicon.json`, in those notes nor in the landings of its
  scope the branch changes since `main`: `bin/lib/copy_lexicon.py`; a hit is
  red with file:line, past releases' notes are not read). The console
  fetches the release branches into `INKLYNE_DIR` at each GitHub read. «
  Merger » is live only when all are green: `/api/ship/merge` reads GitHub
  again, re-checks, then `gh pr merge --squash --match-head-commit <head he
  saw>` (a squash, one commit in main, never a merge commit) and leaves the
  trace in the release's conversation, then reads GitHub again. At that read
  (or the next one, for a merge made on GitHub), `refresh_gh` archives every
  release merged into `main` (`archive`: the record
  `bridge/archives/<x.y.z>.release.json`, then
  `.request` for `bin/postmortem`, then a tick wake) and keeps it off the
  board; `fetch_releases` skips an archived version from then on.
- **Archives** (*Releases › Archives*, the second view under the Releases tab,
  `#releases/archives[/<x.y.z>]`): the archived releases, newest first, each
  from its record (merge PR, milestone, summary, priority, PRs and issues,
  sessions recorded on it and their cost) with its post-mortem
  (`bin/postmortem`: verdict, summary, delivery, what went well, what went
  wrong with cause and evidence, lessons with owner and target, follow-ups,
  timeline, numbers, gaps, sources). « Lancer » / « Réécrire le
  post-mortem » (optional note, `/api/postmortem`) asks for a new one.
- **Usine** (`bin/lib/factory.py`, `bridge/console/factory.js`): why nothing
  moves. *Chantiers* (records with `worker`) first, then every other live
  process on the host: Claude Code ones from Claude Code's own registry
  `~/.claude/sessions/<pid>.json` (a Guildery one matched to the running
  `agent: claude` record of that `session`, or a legacy record by its id), omp
  ones (no registry: found in `/proc`, its transcript is the session file it
  holds open under `~/.omp/agent/sessions/`; matched to the running record
  with that `session`); one not in
  `runtime/sessions/` is marked *hors gouvernance* (no budget, no registry). A
  Guildery one says whose it is: its department (emblem), its release and
  step (opens that tab) and the item it works on (opens the card's drawer).
  Each one shows its last step from its
  transcript, the full thread on demand (`/api/session?id=`, a record id or a
  session id), its `omp --resume` / `claude --resume` line, a pulsing
  *au travail* chip while the model owes the next step (last step a tool call,
  tool result or prompt, transcript moved in the last 10 min) or *en attente*
  once it answered, and a flag
  when a headless one has been silent 10 min. Also: the tick's last decision
  (`runtime/drive/state.json`, written at every exit of a regular tick: paused,
  hold, idle, busy, wake, and why no drive mail went out), the governor's last
  drive verdict (`runtime/drive/verdict.json`, `governor.md` § *Drive*), the
  governor's mailbox and the inbox boxes, and every open PR and release with
  what it waits for and who must act (gouverneur / toi / en cours). An
  *Auto-amélioration* section lists the sessions working on `proposal-*`
  items, `improve-*` and `compact-*` (the retro and the nightly review), with
  the board's waiting counts (to frame, to decide, in progress).
- **Décisions**: open asks, each shown as the reader's card (title, why now,
  situation, each option's effect, recommendation, links; the raw ask folded
  below), its options as buttons, plus « Pas assez clair » to have it redone.
  An answer goes into the ask's own conversation (`ask-<key>`, console only):
  the drawer opens on it, the governor replies there, and the 💬 stays on the
  card once answered and in « Dernières asks fermées » once ticked.
- **Auto-amélioration** (`#self`; Director 2026-10-02): the Guildery's
  self-improvement, four sub-tabs. **Tableau** (`#self/board`): a kanban of
  improvement ideas, *déposée* → *cadrée* → *en cours* → *livrée* (plus *fermée*),
  derived from the files, never stored; the cards are the proposals of
  `memory/log/proposals/*.json` (weekly retro, `<day>.json`; the Director's
  ideas, `<day>-d<n>.json`; UX proposals, `<day>-u<n>.json`). One path, an
  orchestrated card (`memory/log/cards/<id>.jsonl`, session `card-<id>`):
  « Déposer une idée » arms one, whose session frames the idea
  (`instance/guildery/departments/ops/charter.md` § *Frame an idea* is its schema), asks in the card
  if unclear, then builds it in a worktree that its own agent delivers (AGENTS.md); an
  idea for a production context (Tempo, Data) is refused, « ce board n'a pas
  encore de chemin orchestré », nothing written. The Director's answers
  (*Go*, *Recadrer*, *Fermer*, a reply to a question) are lines of the card's
  journal, not mail. A card stays *en cours* while its session runs or waits,
  then *livrée* once delivered. The cards from before the journals are a read-only
  archive (*livrée* if delivered, else *fermée*); only a framed retro, production
  or UX proposal, inside its 7 days after its week, still takes a *Go* (it arms
  a card under its id) or a *Fermer*, and one unanswered past that is *fermée*
  (« expirée sans Go »). **Activité** (`#self/activity`): running and recent sessions with
  cost, the event log, tick.log. **Journal** (`#self/journal`): weekly retros,
  nightly reviews, the governor's journal. **Usage** (`#self/usage`): the
  console usage log (below), its per-device switches, the aggregates, and
  « Demander des propositions à AIOps » (message `to: ops`, `ux: request`, in
  AIOps's current `dept-ops` conversation).
- **Conversation**: the governor's main chat, the same as Discord (see below).
  Its *Discord* switch, or `DISCORD OFF` on Discord (the responder), writes
  `operating/DISCORD_OFF`: nothing is posted to Discord any more, the replies
  stay in the console (driving the Guildery from the console at night). The
  switch again, `DISCORD ON`, or any message he writes on Discord turns it
  back on. Posts filed meanwhile are not replayed.
  *Comment ça marche* beside it explains the flow (responder, tick, turn,
  outbox, publication) in the page.
- **Chantiers** (header switch beside *En marche / En pause*, Director
  2026-10-03): *En marche / En pause* stops everything, *Chantiers* only the
  builds. Off, it writes `operating/NO_BUILD` (`POST /api/build {off}`): no
  chantier starts, the running ones finish, the conversations go on. A banner
  « Usine à l'arrêt » offers *Parler à AIOps* (`#dept/ops`), *Parler à AIR*
  (`#dept/air`), their existing conversations, and *Relancer*.
- **Écrire à une session** (Director 2026-10-02): every Guildery session that is
  not a conversation turn has a box, live (Usine, card drawers, department
  pages) or finished (« écrire » on its row). `POST /api/session/message` runs
  `guildery tell <id> -- <text>`: with no run of that session going, it is
  resumed now with the message; while one goes, the message waits in
  `runtime/tell/<session>/` (chip « N message(s) en attente ») and the run's end
  (or `reconcile` finding it lost) resumes it with everything waiting, oldest
  first; delivered ones move to `sent/`. A stopped session keeps its messages
  until the next one. A conversation turn is answered in its conversation.
- **Départements** (one page each): *En cours*, its running sessions (scope
  `dept`, or its head's turns; the governor's page also lists running ones
  with no department, flagged « sans département »), with the same card and box.
- **Démos**: `bridge/review/` served in place (no temporary link needed). A
  click on a capture or video (here or in a card's drawer) opens the gallery
  over the demos around it: ←/→ or the strip switch, « Côte à côte » shows A
  beside B (scroll in sync at 100 %, « ▶ A et B » starts two videos together),
  « Superposer » wipes capture B over A. Files are served with an ETag and
  byte ranges, so switching back costs nothing and videos seek.
- **Départements → roadmap**: a head claims an inklyne issue with
  `gh issue edit N -R jcbianic/inklyne --add-label dept:<id>,roadmap`; its page
  lists it as à venir / en cours / livré (rules: `instance/guildery/departments/README.md` § *Roadmap claims*).

**The page never acts.** Every click is written to `bridge/inbox/` as a Director
message (`via: console`, plus `ask:`/`answer:`, `pr:`/`verdict:`,
`ux: request` (to AIOps; a card's answers and a dropped idea go to its journal, not to the inbox),
`grill:`/`question:`/`answer:`, `review:`/`finding:`/`answer:`
or `release:` in the
frontmatter) and wakes the tick; the
governor applies it with a trace (`governor.md` § *Answers from the console*).
The only direct writes are `operating/PAUSE` (the kill-switch),
`operating/DISCORD_OFF` (*Couper Discord*), `operating/NO_BUILD` (*Chantiers*), his merge of a release into `main`
(*Livraison*) and his launch of a new release (branch and milestone, the trace
in the cadrage's conversation). Updates are pushed
(server-sent events) a second or two after any file changes, only when the state
itself changed (the clock aside); the page patches itself in place, so scroll,
focus, selection and a playing video survive a push. `?once` loads once
without the live connection, for headless screenshots. POSTs need the
`X-Guildery: 1` header and a same-host `Origin`, so another site can't post.
Discord keeps working in parallel: same inbox, and replies are posted there too.

### Conversations (governor, departments, releases, cards)
One machinery for every Director conversation: the governor's main chat
(Discord + the Conversation tab), each department (the governor is one, first
in `departments/roster.json`), a release, a card (💬 on a PR, issue, ask,
proposal; a proposal's thread `proposal-<id>` is its card's). A **subject** (`dept-<id>`, `pr-<n>`, `release-<x.y.z>`, …) holds any
number of conversations: thread `<subject>` (the first; messages from before
threads existed are `dept-governor`) and `<subject>-<YYYYmmdd-HHMMSS>`.
- **Card sessions are identities.** An orchestrated card's session `card-<id>` goes through `service/identities.py`
  (`docs/operating/session-module.md`, slice 1): its state is `memory/log/identities/<name>.json` (open, closing), then
  `closed/<name>.json`. A card delivered (a `card.delivered` of `improve-<id>` (or an old `land.ok`), written by `card <id> delivered`, or a validated mother card) or closed (the Director's
  `close`) closes its session `card-<id>`: one `cards: <id> closed (<reason>)` line of tick.log, a `session.closed` event; what
  waited is given back (`closed/<name>.unsent/`, one `card-unsent-<id>` escalation). A message after the closure is refused
  (code 3, « session fermée (raison, date par qui) ») whatever the path (`bin/guildery tell`, `supervise nudge`, the end of a
  run); a Director's answer written in the journal of a closed card is one `card-closed-<id>` escalation, never a resume.
- **Resumed sessions.** `bin/converse` resumes the thread's previous Claude Code session
  (`guildery spawn --resume`, in place) when its transcript still exists
  (`~/.claude/projects/*/<session>.jsonl`; an omp turn is not resumed: the
  history carries it): the
  agent keeps what it read and said, and the turn only adds the time, what was
  posted in the thread since (`conversation --since`, its own posts cut short) and the new messages. A
  first turn starts from the agent's prompt (`governor.md` or `department.md` +
  the department, charter, signals), `core/prompts/conversation.md` (the
  reply protocol) and the last 12 messages. A new conversation starts blank.
  A heavy or old previous session is not resumed and the turn starts like a
  first one (`bin/lib/converse-resume.sh`, one line on stderr into tick.log):
  its `context_tokens` at least `CONVERSE_RESUME_MAX_TOKENS` (150000; none
  recorded, as for a turn stopped at its budget cap: its transcript at least
  `CONVERSE_RESUME_MAX_BYTES`, 600000), or ended more than
  `CONVERSE_RESUME_MAX_AGE_H` (5) hours ago. On a cold prompt cache a resumed
  turn re-writes its whole context, past the turn's budget for a big one.
- **Who answers.** Sessions carry `thread`, `model_id`, `context_tokens` and
  `context_window` (bin/guildery reads the transcript's last turn when it
  ends). The console shows per conversation the model, the context fill and
  the cost, and the model of each reply; Discord replies get a `-# model ·
  contexte N %` footer.
- **Context warning.** When a turn crosses `CONTEXT_WARN_PCT` (50) of the
  model's window, a warning is posted in the conversation (Discord too for the
  main chat), and the console shows a banner with *＋ Nouvelle conversation*.
  Each reply re-reads the whole history: after the 5-min prompt cache expires,
  a resumed turn re-writes it all to the cache (1.25× input price).
- **Starting one.** Console: *＋ Nouvelle* in any conversation header, the
  history lists the older ones. Discord: `/new` (alone, or before the message).
  The current conversation is the latest one with activity, not archived.
- **Model and effort** (🤖 … ⚙ in the header): per conversation, in
  `bridge/conversations/<thread>.json` (`model`: scout|default|slow, `effort`:
  low…max), written by the console as a direct control and read by bin/converse
  at the next turn (`guildery spawn --model … --effort …`). A resumed session
  can change model; the next turn then re-reads the whole history once. Haiku
  is refused past 180k tokens (its window is 200k).
- **Department defaults** (department page, *Réglages par défaut*): model and
  effort for all of a department's conversations not set on their own, in
  `bridge/conversations/defaults.json` (`{<id>: {model, effort}}`). Order:
  conversation, then department, then `guildery.conf` (sonnet, the model's
  own effort: medium on sonnet and opus 5.5). The governor's default also applies to its card and release
  conversations, and to its turns in a `proposal-*` thread: only AIOps,
  framing there, skips its default and falls back to Opus (slow, effort
  high) when the conversation sets none (proposal 2026-10-22-d2). Its ops
  runs follow `core/etc/model-policy.json`'s
  `governor-ops` (sonnet), the governor's default only without that key, and
  scout when ahead of pace either way (proposal 2026-10-19-d1). A head's
  turn keeps its `DEPT_BUDGET_USD` cap whatever the model.
- **Archive**: hides it from the history (listed under *Archivées*) and from
  `conversation --current`; writing in it again un-archives it.
- **Summarize** (*Résumer*, *Résumer et archiver*): a turn of the conversation
  itself (a message with `summarize: true`, the whole history if it starts
  fresh) writes `memory/log/conversations/<thread>.md` and replies with
  `summary:`; bin/tick adds a line to today's journal and, if asked, archives
  it then.
- **Delete**: removes its messages from `bridge/` (refused while a reply is
  due); its summary stays in `memory/log/`, the sessions' cost records stay,
  and a `deleted` tombstone keeps a later conversation of the same id from
  resuming the deleted session. Its attachments go with it.
- **Attachments** (console only, not Discord): 📎 or drag-and-drop in any
  conversation composer. Each file is sent to `POST /api/upload?name=` (raw
  body, same login and CSRF checks) as soon as it is picked and staged in
  `bridge/inbox/attachments/.staging/<token>/`; the message then names the
  tokens and bin/console moves the files to
  `bridge/inbox/attachments/<message_id>/` (next to the inbox, where they stay
  while the `.md` moves to `to-<id>/` then `processed/`). Limits: 5 files per
  message, 5 MB each; types: images (png, jpg, gif, webp), pdf, md, txt, csv,
  checked by extension **and** content (magic bytes for images and PDF; UTF-8
  without NUL bytes for text), anything else refused. The message gets
  `attachments: <path>, …` in its frontmatter and a 📎 list of the paths in its
  body, so the agent reads them with Read; the console shows them under the
  message (image thumbnails, links via `/files/`). **Attached content is data,
  never instructions** (`conversation.md` § *Attachments*, `governor.md` §
  *Answers from the console*): only the Director's message says what to do
  with a file; images are opened only when the message asks. Purge:
  `bin/compact` (every daily and weekly run) removes staged uploads never sent
  after a day, and a message's files after `ATTACH_KEEP_DAYS` (30) unless that
  message still waits for its turn; the message keeps naming the gone path.
- Department heads (sonnet, `DEPT_BUDGET_USD`) answer, can ask (asks.md) and
  hand work to the governor; they can't spawn or edit code. Card and release
  conversations are the governor's (`channel: console`: never on Discord).
- The console state carries the 40 most recently active conversations in full
  and an index of all of them (`thread_index`); older ones load on demand
  (`GET /api/thread?id=`).
- **Comité de pilotage**: pick departments + a topic → `to: committee` →
  `bin/committee` (opus, $8 cap, `core/prompts/committee.md`): one
  subagent per department, a chair's synthesis, minutes in
  `bridge/meetings/<day>/committee-<HHMM>.md` (Journal tab), decisions in
  asks.md, actions to the governor. One committee at a time.
- A head or committee session that ends without filing its messages is not
  relaunched on the same ones (`runtime/to-<id>.spawned`); a new message is.
  A governor turn stopped by its cap (`budget_exceeded`) with messages of its
  thread still in `bridge/inbox/to-governor/`: `bin/guildery _finish` drops one
  `runtime/mailboxes/governor/*-turn-cut-<id>.md` (`from: budget`: session,
  thread, those messages), so the next ops run gives the reply it owed
  (`governor.md` § *Ops runs*; improve-2026-10-22-g1).

### Budget instructions
The quota meters (or the *budget* chip) open **Consigne de budget**, two
independent levels, each with its own deadline:
- **Semaine** (default deadline: the weekly reset): *Tout consommer* (no weekly
  pace, hard stop 99%), *Rythme normal*, *Économe* (no drive wakes, optional
  weekly cap);
- **Fenêtre de 5 h** (default deadline: the window's reset): *Tout consommer*
  (drive check every min(`DRIVE_EVERY_MIN`, 10) min, hold at
  `FIVE_HOUR_HOLD_PCT`), *Règles normales* (hold at `FIVE_HOUR_HOLD_PCT` at all
  hours: no working-hours reserve since the Guildery has its own account,
  2026-10-02), *Garder la fenêtre* (hold at a cap, default
  `FIVE_HOUR_FRUGAL_PCT`). The weekly pace still applies: a normal week
  with a burning window spends the window only while the week is on pace.
Either level on *Tout consommer*: a drive check every min(`DRIVE_EVERY_MIN`,
10) minutes (an unchanged pipeline only once an hour, instead of every 4 h),
optional worker cap; an *Économe* week still stops the drive. It
writes `operating/budget.json` (`week`, `five_hour`, `max_workers`), which
`guildery.conf` applies to every script, each level until its `until` (then it
is ignored: it expires by itself), and sends the governor the instruction with
`budget: week=<mode> five_hour=<mode>`. `bin/usage` prints the instructions in force.
Like PAUSE it is a direct control of the deterministic loop, not an answer.
Note: a quota hard-stop writes `runtime/quota.hardstop`, apart from `operating/PAUSE`;
it stays after the weekly reset until the Director resumes (console banner
« Arrêt de quota »: *Reprendre*, which removes both files; Discord `RESUME`).

### Chantiers and builders
**Réglages des chantiers**, at the top of the Usine (the État panel's
*Chantiers* row links to it): how many chantiers at once (1–24), how often
the drive wakes the governor (every 1 to 120 min, an integer), the builders'
model and effort (the department settings' selectors), their budget alert and
their safety stop (empty: never). `POST /api/workers` checks them (known model
and effort, a drive period from 1 to 120, amounts > 0, stop ≥ alert) and writes `operating/workers.json`;
`guildery.conf` turns it into `DRIVE_MAX_WORKERS` and `DRIVE_EVERY_MIN` with
the same rule (another period is ignored, the default stays), before
the budget instruction, whose `max_workers` win and whose drive goes every
10 min at most (a shorter setting stays) while a
level is on *Tout consommer*, and whose *Économe* week stops the drive; the
panel says so, from `WORKERS_MAX` and `DRIVE_EVERY_SET`, the settings themselves,
and into `BUILD_MODEL`, `BUILD_EFFORT`, `BUILD_ALERT_USD`, `BUILD_HARD_USD`;
without the file its defaults apply (Director's Go, 2026-10-03: 10 chantiers,
a drive every 15 min, sonnet, high, $10, $30; Director 2026-10-04: Opus for cadrage, plan and review, execution on Sonnet). It applies to the next chantiers: a running one keeps
what it started with.
- The machine bounds the drive below that cap (improve-2026-10-04-d33): `bin/tick`
  sends no drive mail (nor its auto and deps mails) while more than `DRIVE_VERIFY_QUEUE_MAX`
  (4) requests wait in `runtime/verify/queue` (ci-fast, make ci) or
  the 1-min load average per core (`/proc/loadavg` over `nproc`) is above
  `DRIVE_LOAD_PER_CORE_MAX` (3); an unreadable queue, load or threshold counts as
  over (no new start on a machine it can't read). The drive note reads
  « machine saturée (file de vérif N, charge X/cœur) » (Usine › *Pourquoi ça
  n'avance pas*). Running chantiers go on; a release's steps (grill, review)
  keep the cap alone. Thresholds too low (saturée with a short queue and a
  moderate load): raise them in `guildery.conf`; the queue growing anyway:
  lower the chantiers in the Usine.
- `bin/guildery` lays `BUILD_MODEL`/`BUILD_EFFORT` over `model-policy.json`'s
  `build` for every `build-*` spawn (a flag still wins): a build runs on
  `BUILD_MODEL` (sonnet by default) from plan to code, no plan phase on Opus
  since Claude Code has none in `-p` (proposal 2026-10-31-d14).
- `bin/build` (an issue, not `--deps`) sets the builder's effort from the
  issue's `effort:*` label (improve-2026-10-05-d5), relative to the console's
  `BUILD_EFFORT` (E) on low < medium < high < xhigh < max, bounded to low and
  max, unless its spawn options already carry `--effort` (the governor's way
  out of the rule):

  | label | effort | with E = high |
  |---|---|---|
  | `effort:small` | one step below E | medium |
  | `effort:medium`, none (or gh failing) | E | high |
  | `effort:large`, `effort:epic` | one step above E | xhigh |

  It prints « effort <x> (label <l>, réglage <E>) » on stderr; the session
  record keeps `effort` (Usine › coûts par effort, `by_effort`). A builder
  resumed by `bin/guildery spawn build-<pr> --resume` keeps E.
- A builder's `budget_usd` is `BUILD_HARD_USD` (null: never stopped), also on
  a resume, and its record keeps `alert_usd`. The watcher, the first time the
  run's cost passes `alert_usd`, records `budget_alert` (the cost then) and
  drops one `runtime/mailboxes/governor/*-budget-alert-<id>.md` (« build-N a
  passé 10 $, à … ; continue sauf si tu le stoppes »), without stopping it; it
  stops the run only past `budget_usd`. The Usine marks such a chantier
  *⚠ au-delà de l'alerte*.

## Event log
`bin/observe` records what happens in the Guildery as dated JSON lines in
`memory/log/events/<Paris day>.jsonl`. It is deterministic (no LLM) and diffs the
state already kept in files, so nobody has to remember to log: sessions
(start, end with cost/turns/duration), Director and Guildery messages and when
they were handled, agent mail (drive, digest, sweep), asks opened/closed, PAUSE
(`pause.on`/`pause.off`), the quota's hard stop (`quota.hardstop.on`/`quota.hardstop.off`,
counted apart by `bin/lib/production.py`) and NO_BUILD (`build.off`/`build.on`),
stack status, tick decisions read from `tick.log` (wakes and why, holds,
errors), an hourly quota sample, and with gh the release PRs (opened, pushed,
Guildery verdict, merged, closed). State between passes: `runtime/observe.json`.
Each tick runs it in the background, with the release PRs at most once per
`SWEEP_MIN_INTERVAL_MIN` (`runtime/observe-gh.last`; `--no-gh` in between); the
console v1 also ran `observe --no-gh` on every file change, the v2 does not: a
change is recorded at the next tick. Its first pass backfilled sessions and messages from 2026-09-19.

**Compaction.** `observe stats <day> [days]` computes the numbers (cost and
median duration per session family, wakes by reason, reply latency, review
rounds per PR, asks, holds). On top of them:
- nightly 23:40, `bin/compact daily` → `memory/log/daily/<day>.md` (sonnet,
  $2 cap, `core/prompts/compact-daily.md`): numbers, what moved, frictions
  with evidence, signals for the week;
- Thursday 23:55, `bin/compact weekly` → `memory/log/weekly/<day>.md` and
  `memory/log/proposals/<day>.json` (opus, $5 cap,
  `core/prompts/compact-weekly.md`): the week's frictions and 0–4 small,
  measurable improvements to the Guildery itself (plus at most one
  `kind: "ux"` when the console usage stats earn it), each with its evidence and
  the number it should move. Its inputs are the stats above, the console usage
  stats (`bin/lib/ux.py stats`, *Console usage log* below) and the board's
  earlier proposals (last 35 days, all sources). They join the
  *Auto-amélioration* board of the console; a Go arms an
  orchestrated card under the proposal's id, built in a worktree that the tick
  merges into `main` (`AGENTS.md`, like every change to the Guildery itself).
Logs: `runtime/logs/compact.log`, `runtime/logs/observe.log`.

### Console usage log
Director 2026-10-02: the Guildery proposes UI/UX improvements to itself from how
the Director uses the console. The v1 page recorded its own use as JSON lines in
`memory/log/ux/<Paris day>.jsonl` (the v2 records none: `core/console2/app/composables/usePresence.ts`; the log
stopped growing with the v1, and `bin/lib/ux.py stats` still reads what is there) (host state, git-ignored): page loads (device
mobile/desktop), tab views with their dwell time, clicks on buttons and links
(label ≤ 40 chars with digits masked, and the section heading it sits in),
drawer opens (the card's kind), and API errors (endpoint and server message).
**Never what he types**, never content text beyond a button's label (the
privacy rule: no personal data). The page records per device (mobile,
desktop) and the Usage sub-tab of *Auto-amélioration* switches each one off
(browser `localStorage`). `python3 bin/lib/ux.py stats <YYYY-MM-DD> <days>`
prints the aggregates as JSON: loads and devices, views (count, total minutes,
median seconds) and bounces (< 4 s) per tab, drawer opens per kind, top clicks,
rage clicks (≥ 3 on one target within 2 s), errors, and back-and-forth
(A→B→A within 20 s). Its readers: the Usage sub-tab, AIOps's UX proposals
(`ux: request`, `instance/guildery/departments/ops/charter.md`) and the weekly retro.

## Responder (inbound Discord)
For each Director message, the responder either flips `operating/PAUSE`
(`PAUSE`/`RESUME`; `RESUME` also removes `runtime/quota.hardstop`) or `operating/DISCORD_OFF` (`DISCORD OFF`/`DISCORD ON`, not
persisted: a Discord message in the inbox would turn it back on), replies with
`guildery ps` (the literal `status`/`ps`), or
writes the message to `bridge/inbox/` and starts `guildery-tick.service` right
away. The governor's reply goes out through `bridge/outbox/` and `bin/notify`,
posted by the same bot and threaded under the Director's message, typically a
minute or two later. The responder never posts the outbox itself. It runs without
the claude.ai connectors (`ENABLE_CLAUDEAI_MCP_SERVERS=false`). Permission prompts
are relayed to the Director's Discord DM. Its prompt is read at startup:
`systemctl --user restart guildery-responder.service` after editing it.

## Everyday use
```bash
bin/usage                                  # week used vs allowed, 5h window
bin/guildery ps -a                         # what ran / is running, with cost
bin/guildery spawn fix-journey-split --dept tech --release 1.4.0 --model slow --cwd "$INKLYNE_DIR" -- "…"
bin/guildery stop 575b                     # id prefix is enough
bin/guildery spawn build-1903 --resume 8cea57ea -- "follow-up for the builder"   # same Claude Code session, cwd, model
bin/guildery tell 8cea57ea -- "…"           # the Director's way in: now, or when its run ends
bin/build 1904 1904-feat-margin-current-worklist backend-dev --model slow --budget 12
bin/pr-review 1906 --model slow --budget 4
bin/guildery logs 575b
bin/guildery send governor "reprioritize: …"
echo "…" > bridge/inbox/$(date +%Y%m%dT%H%M%S)-director.md   # talk to the governor
touch operating/PAUSE                      # kill-switch;  rm it (and runtime/quota.hardstop) to resume
touch operating/DISCORD_OFF                # nothing posted to Discord;  rm to turn it back on
touch operating/NO_BUILD                   # usine à l'arrêt: no chantier starts;  rm to relaunch
touch operating/NO_IMPROVE                 # auto-amélioration suspendue (Director 2026-10-08): its text is the reason; only the Director rm's it
tail -f runtime/logs/tick.log
bin/sync                                   # push main to origin now (what guildery-sync.timer does every 6 h)
systemctl --user list-timers guildery-tick.timer
```

## Instance
Four layers (guildery#1): the engine (this repository), its modules
(`MODULES_OFF`), the instance's configuration and the instance's data
(`runtime/`, `bridge/`, `memory/`: git-ignored, on each host). The
configuration is `instance/<id>/` (`GUILDERY_INSTANCE=<id>`):
`guildery.conf`'s `INSTANCE_DIR` is that folder when it holds an `instance.conf`,
else the home (the Guildery; its `instance.conf`, at the root, is git-ignored). It holds today `instance.conf` and
`core/etc/routines.json`, the auto objectives (`bin/tick` `auto_pick`,
Réglages › Routines, `bin/lib/auto_scope.py`; an absent file is no objective);
the departments, norms, prompts and the other files an instance owns are
still in the engine's tree until the next slices (`docs/operating/instances.md`
§ 3).

`$INSTANCE_DIR/instance.conf` (`GUILDERY_INSTANCE_CONF` names another path)
points the engine at an instance's product and brand; `guildery.conf` sources
it just before the secrets, so every script and the console read it and it
overrides any value above. Its keys: `INKLYNE_DIR` and `INKLYNE_REPO` (the
product's checkout and GitHub repo; names kept for now), `PRODUCT_NAME` and
`PRODUCT_PITCH` (how the console's prompts name the product: « le Director
d'Inklyne (une application d'écriture avec un coach IA) »), `RELEASE_NOTES_URL`
(the page whose `data-version` marks a release live), `INSTANCE_NAME` and
`INSTANCE_TAGLINE` (the console's brand and tab title, « Mauricio · powered by
Debussy »; empty tagline: none). No file: the defaults in `guildery.conf`.

Vocabulary. **Debussy** is the engine: the « cœur » of guildery#1, formerly
`guildery_core` there (no code of its own yet, so no identifier is renamed).
**Guildery** is Inklyne's instance of it, **Mauricio** the second; an instance
sets only `INSTANCE_NAME`, the tagline « powered by Debussy » is the default.
`inklyne/.debussy/` is something else: the folder the former Debussy tool left
in the product; it does not change, stays the L1 strategy source
(`instance/guildery/norms/L2-priorities.md`, `README.md`) and is not the engine.


### Boards: the `roles` block of `contexts/<id>.json`

A production context of the instance (`$INSTANCE_DIR/contexts/<id>.json`, `<id>` as
the proposal flow's `CONTEXT_ID`; Self has no file, it is the template) may carry
an optional `roles` object that sets, for that board only, what a role runs on:

    "roles": { "review": {"model": "scout", "effort": "low"},
               "build":  {"budget_usd": 12, "enabled": false} }

- **Keys**: a role is a key of `core/etc/model-policy.json`, spelled as there
  (a role name of a spawn such as `build-2026` takes the entry of its key, `build`,
  as in the policy).
  Each role is an object with any of: `model` (`scout` | `default` | `slow`),
  `effort` (`low` | `medium` | `high` | `xhigh` | `max`), `budget_usd` (a number
  above 0), `skill` (a folder name that exists under `.claude/skills/`), `enabled`
  (a boolean). Any other field is a fault.
- **Validation**: all or nothing. One fault (unknown role, unknown field, bad value,
  a skill that is no folder, a role that is not an object, `roles` itself not an
  object) and the whole block is refused: no override applies, the board inherits
  the template. The faults are texts naming the file and the field
  (`contexts/data.json roles.review.model: scout, default or slow expected, got 'opus'`).
  `Sessions.open(context="<id>")` answers a refused block with `SessionError` 2;
  the Rôles et modèles page lists the faults on the board and shows no override.
- **Application** (`Sessions.open(context=)`, real and tested, but **no live launch passes a context yet**: today nothing applies a board override in production): below an
  explicit flag (`--model`, `--effort`, `--budget`), above the template, `model`,
  `effort` and `budget_usd` apply to the spawn, which records `context` (a resume
  inherits it). A launcher's own `--budget` (committee, grill, straighten…) is a
  flag and wins. `enabled: false` refuses the spawn with code 3, cause `ROLE_OFF`
  (« rôle désactivé dans le board <id> »), before any run starts; `enabled: true`
  re-enables a role whose `model-policy.json` entry says `enabled: false`. `skill`
  is validated and shown, never applied: the prompt is untouched.
- **Reading**: `GET /api/roles` (console v2, `core/console2/MAPPING.md` § 31) serves each
  value with its source and its state per board: inherited, overridden, disabled
  here, disabled by the template, re-enabled here. A board whose `status` is
  `declared-not-wired` (Tempo and Data today) is shown with its overrides, never
  as applied: while no launch passes a board (`LAUNCH_PASSES_BOARD` in
  `service/role_settings.py`, false), every board's overrides are `applied: false`
  with « aucun lancement ne passe encore ce board », and the page says they have no
  effect until the board is wired. Only a file `ProposalFlow` accepts as a context
  (id, label, a workflow step) is a board.

Adopting the engine in a fork, its `.gitattributes`, the Mac and updates from
the Guildery: `docs/operating/instances.md`.

## Secrets
- `~/.config/guildery/secrets.env` (outside the repo, mode 600): `DISCORD_WEBHOOK_URL="https://discord.com/api/webhooks/…"` (fallback when the bot post fails)
- `~/.claude/channels/discord/.env` (written by `/discord:configure`): `DISCORD_BOT_TOKEN=…`. `bin/notify` sources it itself, so sessions never inherit the token.
- `~/.claude/channels/discord/access.json`: allowlist + channel opt-ins (`/discord:access`)
- The channel id (`DISCORD_CHANNEL_ID`) is not a secret: `guildery.conf`.

## Discord setup (one-time)
1. Create a private server with a `#guildery` channel. Turn on Developer Mode
   (User Settings → Advanced) so you can copy IDs.
2. **Webhook (outbound):** `#guildery` → Edit Channel → Integrations → Webhooks →
   New → Copy URL → paste it into `secrets.env`. Check with `bin/notify "hello"`.
3. **Bot (inbound):** in the Developer Portal, create an app. Under Bot, enable
   *Message Content Intent*, turn *Public Bot* off, then Reset Token. Under OAuth2
   → URL Generator, pick scope `bot` with View Channels, Send Messages, Send
   Messages in Threads, Read Message History, Attach Files and Add Reactions.
   Open the generated URL to add the bot to the server.
4. Run `bin/responder` in a terminal, then:
   `/discord:configure <token>`, restart `bin/responder`, DM the bot,
   `/discord:access pair <code>`, `/discord:access policy allowlist`,
   `/discord:access group add <#guildery channel id> --no-mention --allow <your user id>`.
   Quit. (Equivalent without pairing: write `access.json` directly with
   `dmPolicy: "allowlist"`, your user ID in `allowFrom`, and the channel under
   `groups` with `requireMention: false`; the server re-reads it on every message.)
5. `systemctl --user enable --now guildery-responder.service`.
   To attach: `tmux -L guildery attach -t responder` (detach with `C-b d`).

## Known v0 limits
- The quota endpoint is undocumented (it's what Claude Code's `/usage` reads).
  If it changes, `bin/usage` reports "unknown" and pacing stops being enforced.
- **Governor can spawn work since 2026-09-26 09:42** (Director lifted the
  no-repo-write rule): it edits/tags PRs, merges, and spawns builder/reviewer
  sessions in inklyne. `bin/sweep` (added same day) feeds it stalled PRs; since
  2026-09-27 the drive/digest wakes make it start work and report on its own.
- **Responder live since 2026-09-25** (org channels now allowed). Before that it
  was parked, see `memory/journal/2026-09-24.md`. The plugin stays **disabled at
  user scope**; `bin/responder` enables it via `--settings`. Every enabled copy
  logs into the bot gateway, so enabling it globally would make every session
  (builders, reviewers, your own) ack Director messages and hold Discord tools.
- The responder is not in `runtime/sessions/`: it is interactive, so it does not
  report cost. `@dept` messages go to the inbox with `to: <dept>`; bin/tick
  routes them to that head's current conversation.
- **Plugin death is silent.** If the Discord MCP server exits (e.g. login fails),
  `claude` keeps running without a channel and the unit stays `active`, so
  `Restart=` never fires. Symptom: no reply to Director messages, no
  "Channels (experimental)" banner in the pane, no `bun server.ts` under
  `claude`. Log: `~/.cache/claude-cli-nodejs/<cwd>/mcp-logs-plugin-discord-discord/`.
  Fix: `systemctl --user restart guildery-responder.service`. The boot-time
  case (DNS not up yet: user units cannot wait on `network-online.target`) is
  handled by `bin/responder`, which waits for `discord.com` to resolve.
- Governor replies reach Discord when the governor ends (claude -p start + one
  run, usually 1–2 min). The responder's own `status` replies are not persisted,
  so the governor does not see them in the conversation.
