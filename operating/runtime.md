# Runtime — heartbeat, sessions, bridge (v0)

Implements ADR 0009. Everything is bash + `claude -p`. State lives in
`runtime/`, which is gitignored and ephemeral. Durable conversation lives in
`bridge/` and `memory/`.

## Pieces
| File | Role |
|---|---|
| `guildery.conf` | paths, AIR model roles (`scout`→haiku, `default`→sonnet, `slow`→opus), permission mode, budgets |
| `bin/tick` | 15-min heartbeat. Bash gate, zero tokens when idle (see below) |
| `bin/guildery` | control plane: `ps`, `spawn`, `stop`, `logs`, `send`, `reconcile`. Each spawn records the session's **scope** in `runtime/sessions/<id>.json`, the ledger the console reads: `items` (`pr-<n>`, `issue-<n>`, `release-<v>`, `ask-<key>`, `proposal-<id>`; from `--item`, and a `--thread`'s subject), `release` (`--release`), `dept` (`--dept`, a roster id); `--resume` inherits and adds. `bin/build`, `bin/pr-review`, `bin/converse`, `bin/brief`, `bin/tick` and `bin/compact` declare theirs; the console guesses one from the role for older records |
| `bin/usage` | real subscription quota (weekly + 5-hour) and the weekly pace check |
| `bin/notify` | posts to `#guildery` as the responder's bot (threaded via `reply_to:` frontmatter), notifying the Director: a reply mentions him, any other post starts with `@Director` (`ping: false` opts out); webhook fallback, then log only |
| `bin/conversation` | conversations from `bridge/`, oldest first: `--thread <id> [N]`, `--thread <id> --since <epoch>` (what a resumed turn missed), `--current <subject>`, `--pending` (governor mail); bare = the governor's current chat |
| `bin/converse` | `bin/converse <agent> <thread>`: one turn of a Director conversation, resuming the thread's previous session (see *Conversations*) |
| `bin/lib/allow.sh` | pre-approved tool rules for the governor and department heads (sourced by tick and converse) |
| `bin/review` | opens a decision batch (`*.json`) in the browser; answers land in `bridge/inbox/` (see `bridge/review/README.md`) |
| `bin/build` | `bin/build <issue> <branch> <specialist> [--release release/<id>] [spawn opts]`: worktree on the release branch (default `RELEASE_BRANCH`; a missing one is cut from `main`) + builder session (`operating/prompts/builder.md`) |
| `bin/pr-review` | `bin/pr-review <pr> [spawn opts]`: reviewer session in the PR's worktree, against the PR's own base; posts one "Guildery review" comment (`operating/prompts/reviewer.md`) |
| `bin/pr-size` | `bin/pr-size <pr> [--update]`: the size box (app code added/removed without tests, docs, tooling, comments, blank lines; whole diff; caps `PR_MAX_*`), upserted under the PR's TL;DR. `--local [base]` for a builder's worktree |
| `bin/sweep` | bash-only, run every tick over open PRs on every `release/*` branch: refreshes each PR's size box when its head moves; flags stalls (review posted blockers / commits pushed, no follow-up session since), PRs newly ready for the Director, and the Director's own GitHub feedback on any open PR, as one `runtime/mailboxes/governor/` message each, dedup'd per trigger |
| `bin/stack` | live stacks, one per open `release/*` branch: `ls`, `up`, `down`, `rm`, `refresh` (tick), `url` (portal link). See *Live stacks* |
| `bin/stack-portal` | the portal behind `bin/stack url`: logs the Director into a stack as a demo writer or a new one, which is how he switches release |
| `bin/serve-demo` | `bin/serve-demo [ttl-min]` (default 120): serves `bridge/review/` files read-only on `0.0.0.0:8904` behind a secret token, stops itself at the ttl, prints one link per file. Director-authorised (2026-10-01) for sending demos (videos, screenshots) since Discord can't carry attachments |
| `bin/responder` | always-on Claude Code session with the `discord` channel plugin (inbound) |
| `bin/console` | the Director's management page (see *Console*): `bin/console url` prints the link, `bin/console passwd` sets its login |
| `bin/observe` | the event log (see *Event log*): diffs the file state + release PRs into `memory/log/events/<day>.jsonl`; `observe stats <day> [days]` |
| `bin/committee` | `bin/committee <file>`: a steering committee convened from the console |
| `bin/compact` | `compact daily [day]` / `compact weekly [day]`: nightly review and weekly retrospective with improvement proposals |
| `operating/prompts/governor.md` | governor instructions: triage, act on sweep mail, drive (keep work in flight, digests, ready notices) |
| `operating/prompts/responder.md` | responder instructions (relay only) |
| `ops/systemd/guildery-tick.{service,timer}` | user timer `*:0/15`, symlinked into `~/.config/systemd/user/` |
| `ops/systemd/guildery-responder.service` | runs `bin/responder` in tmux (socket `guildery`), `Restart=always` |
| `ops/systemd/guildery-stack@.service` | one live stack (`bin/stack run <slug>`: backend + frontend), restarted by `bin/stack up` |
| `ops/systemd/guildery-stack-portal.service` | the portal, `Restart=always` |
| `ops/systemd/guildery-console.service` | the console, `Restart=always` |
| `ops/systemd/guildery-compact@.service` + `guildery-compact-{daily,weekly}.timer` | nightly 23:40 Paris, weekly Thursday 23:55 |

## What a tick does
1. `reconcile`: running sessions whose process died are marked `lost`.
2. Route each Director message of `bridge/inbox/*.md` to its agent's box
   `bridge/inbox/to-<id>/` (`to:` of the roster, the governor by default, or
   `committee`). A message without `thread:` joins that agent's current
   conversation; one starting with `/new` (Discord) opens a new one, and alone
   it only opens it (a confirmation is posted).
2b. Flush `bridge/outbox/*.md`, oldest first by mtime, then move them to
   `outbox/sent/`: each reply is first stamped with its conversation (an ops
   post without one joins the governor's current chat) and the `session:`,
   `model:` and `context:` of the turn that wrote it; `channel: console` replies
   are only filed, the others go to Discord with the model as a footer. This
   still happens while paused.
3. `operating/PAUSE` present → stop here.
4. Pacing on the real quota (`bin/usage check`): weekly quota ≥ `WEEKLY_HARD_PCT`
   → write `PAUSE` and alert. 5-hour window ≥ `FIVE_HOUR_HOLD_PCT` → hold until it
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
   5b. `bin/stack refresh`: stacks whose release branch moved are redeployed by
   one background job; stacks whose release reached `main` are removed.
   5c. Drive (Director 2026-09-27: the governor must move releases, not only
   answer): once per `DIGEST_HOURS` slot (Paris, 13h and 21h) a `from: digest`
   mail; and every `DRIVE_EVERY_MIN` while the week is on pace (`usage check`
   rc 0) and fewer than `DRIVE_MAX_WORKERS` build-/review- sessions run, a
   `from: drive` mail. Both carry a bash snapshot (sessions, release PRs, open
   asks, stacks, quota). State in `runtime/drive/`.
   5d. `bin/brief scan` (Director 2026-10-01): each open ask without a card
   gets a reader session (`brief-<key>`, sonnet, $1,
   `operating/prompts/director-reader.md`, at most 2 per tick, 2 tries) that
   reads it as the Director would and writes `bridge/briefs/<key>.json`:
   enough context to decide, ~250 words at most. A card it can't make
   decidable is `bounced` and mailed back to the governor. The console's
   « Pas assez clair » writes `<key>.redo` with his note: re-read next tick.
6. Gate: agent mail in `runtime/mailboxes/governor/` and no `governor` session
   running (ops run or conversation turn) → the **ops run**: `guildery spawn
   governor` with `runtime/governor.prompt.md` = `governor.md` + the time,
   release branch, latest journal, the main chat's last 12 messages and the
   mail. Otherwise log `idle` or `busy`.

When a turn or an ops run ends, its runner calls `tick --followup`: replies are
posted at once, the next waiting conversation turn starts, and the rest of the
tick runs only if mail arrived meanwhile (not in `runtime/governor.pending`).
Mail it failed to drain waits for the next regular tick, so a failing governor
never loops.

The tick is `flock`-guarded, so ticks never overlap. Spawned sessions get their
own process group, and `stop` kills the whole tree. The tick unit uses
`KillMode=process`: with the default, systemd kills every session the oneshot
spawned as soon as the tick exits.

## Weekly pacing
Director rule (2026-09-24): the weekly quota resets Thursday 21:00, and each 24h
may use about 1/7 of it. `bin/usage` reads the same quota Claude Code's `/usage`
shows (OAuth usage endpoint, token from `~/.claude/.credentials.json`, cached
5 min in `runtime/usage.json`). At +N hours into the week the allowance is
`(N+24)/168`, so each day's seventh is available from that day's start.
`PACE_UNTIL` in `guildery.conf` compresses one week: 168 becomes the hours up to
that time, and it is ignored once the week resets past it.
`guildery spawn` refuses to start a session when the week is ahead of pace
(`--force` overrides, and the tick uses it for the scout governor). If the quota
can't be read, spawn is allowed and the tick drops the governor to `scout`.
`SESSION_BUDGET_USD` stays as a per-session runaway cap.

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
  the branch tip, a `nuxt build` (production, like `make qa`), uvicorn without
  reload, DB `live_<release>` on the dev Postgres (`:5334`). The backend reads
  the Director's `backend/.env` for third-party keys (AI, Stripe test, Google)
  and gets its own DB, `SECRET_KEY`, URLs and `DEBUG_ENDPOINT_SECRET` inline;
  only the portal knows that secret, so only the portal can mint sessions.
- **Data:** base seeds + app/journal demos on a fresh DB (each demo that seeds
  becomes a portal login); kept across redeploys. If the branch's migrations no
  longer apply (rewritten history), the DB is rebuilt and reseeded.
- **Refresh:** each tick, `bin/stack refresh` compares the branch tip with the
  deployed commit; a moved branch is redeployed in the background, one build
  at a time (`runtime/stacks/build.lock`), and the running build keeps serving
  until the new one answers. A commit that failed to deploy is retried only
  once the branch moves again. Up/failed/removed are posted to Discord without
  a ping. Merged or deleted releases are torn down (worktree, DB, state).
- **By hand:** `bin/stack up 1.3.10`, `bin/stack down 1.3.10`, `bin/stack rm
  1.3.10`. Logs: `runtime/stacks/<slug>/deploy.log`, `run.log`,
  `runtime/logs/stack.log`. State: `runtime/stacks/<slug>/{env,status.json,deployed}`.
- Builders and reviewers never touch these stacks (builder.md hard limits).

## Console
`bin/console` serves one page on `CONSOLE_BIND:CONSOLE_PORT` (default the stack
portal's reach, port 8905). `bin/console url` prints the link. Off loopback it
asks for the login set with `bin/console passwd` (identifier + password,
PBKDF2 in `runtime/console.auth`); a signed cookie then keeps the device in for
90 days, and a new password logs every device out. Plain HTTP: LAN only. Off
the LAN, add `-L 8905:localhost:8905` to the `bin/stack tunnel` command.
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
  that mention the release or one of its numbers. GitHub is read every 2 min
  (one GraphQL call for open PRs).
- **Usine** (`bin/lib/factory.py`, `bridge/console/factory.js`): why nothing
  moves. Every live Claude Code process on the host, from Claude Code's own
  registry `~/.claude/sessions/<pid>.json`, and every live omp process (no
  registry: found in `/proc`, its transcript is the session file it holds open
  under `~/.omp/agent/sessions/`); one not in `runtime/sessions/` is
  marked *hors gouvernance* (no budget, no registry). A Guildery one shows its
  scope: the item it works on (opens the card's drawer), its release and
  department. Each one shows its last
  step from its transcript (`~/.claude/projects/*/<id>.jsonl` or
  `~/.omp/agent/sessions/*/*_<id>.jsonl`), the full thread on demand
  (`/api/session?id=`), its `claude --resume` / `omp --resume` line, a pulsing
  *au travail* chip while the model owes the next step (last step a tool call,
  tool result or prompt, transcript moved in the last 10 min) or *en attente*
  once it answered, and a flag
  when a headless one has been silent 10 min. Also: the tick's last decision
  (`runtime/drive/state.json`, written at every exit of a regular tick: paused,
  hold, idle, busy, wake, and why no drive mail went out), the governor's last
  drive verdict (`runtime/drive/verdict.json`, `governor.md` § *Drive*), the
  governor's mailbox and the inbox boxes, and every open PR and release with
  what it waits for and who must act (gouverneur / toi / en cours).
- **Décisions**: open asks, each shown as the reader's card (title, why now,
  situation, each option's effect, recommendation, links; the raw ask folded
  below), its options as buttons, plus « Pas assez clair » to have it redone.
  An answer goes into the ask's own conversation (`ask-<key>`, console only):
  the drawer opens on it, the governor replies there, and the 💬 stays on the
  card once answered and in « Dernières asks fermées » once ticked.
- **Améliorations**: weekly improvement proposals (Go / Pas maintenant /
  Recadrer / Fermer).
- **Conversation**: the governor's main chat, the same as Discord (see below).
- **Activité**: running and recent sessions with cost, the event log, tick.log.
- **Journal**: weekly retros, nightly reviews, the governor's journal.
- **Démos**: `bridge/review/` served in place (no temporary link needed). A
  click on a capture or video (here or in a card's drawer) opens the gallery
  over the demos around it: ←/→ or the strip switch, « Côte à côte » shows A
  beside B (scroll in sync at 100 %, « ▶ A et B » starts two videos together),
  « Superposer » wipes capture B over A. Files are served with an ETag and
  byte ranges, so switching back costs nothing and videos seek.
- **Départements → roadmap**: a head claims an inklyne issue with
  `gh issue edit N -R jcbianic/inklyne --add-label dept:<id>,roadmap`; its page
  lists it as à venir / en cours / livré (rules: `departments/README.md` § *Roadmap claims*).

**The page never acts.** Every click is written to `bridge/inbox/` as a Director
message (`via: console`, plus `ask:`/`answer:`, `pr:`/`verdict:`,
`proposal:`/`answer:` or `release:` in the frontmatter) and wakes the tick; the
governor applies it with a trace (`governor.md` § *Answers from the console*).
The only direct write is `operating/PAUSE` (the kill-switch). Updates are pushed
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
proposal). A **subject** (`dept-<id>`, `pr-<n>`, `release-<x.y.z>`, …) holds any
number of conversations: thread `<subject>` (the first; messages from before
threads existed are `dept-governor`) and `<subject>-<YYYYmmdd-HHMMSS>`.
- **Resumed sessions.** `bin/converse` resumes the thread's previous session
  (`guildery spawn --resume`, forked) when its transcript still exists: the
  agent keeps what it read and said, and the turn only adds the time, what was
  posted in the thread since (`conversation --since`) and the new messages. A
  first turn starts from the agent's prompt (`governor.md` or `department.md` +
  the department, charter, signals), `operating/prompts/conversation.md` (the
  reply protocol) and the last 12 messages. A new conversation starts blank.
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
  conversation, then department, then `guildery.conf` (sonnet, Claude Code's
  effort). The governor's default also applies to its card and release
  conversations and to its ops runs (still scout when ahead of pace). A head's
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
  `bin/committee` (opus, $8 cap, `operating/prompts/committee.md`): one
  subagent per department, a chair's synthesis, minutes in
  `bridge/meetings/<day>/committee-<HHMM>.md` (Journal tab), decisions in
  asks.md, actions to the governor. One committee at a time.
- A head or committee session that ends without filing its messages is not
  relaunched on the same ones (`runtime/to-<id>.spawned`); a new message is.

### Budget instructions
The quota meters (or the *budget* chip) open **Consigne de budget**: *Tout
consommer* (no weekly pace, no working-hours reserve, hard stop 99%, drive every
tick, optional worker cap), *Rythme normal*, *Économe* (no drive wakes,
optional weekly cap), until a deadline (default: the weekly reset). It writes
`operating/budget.json`, which `guildery.conf` applies to every script until
`until` (then it is ignored: it expires by itself), and sends the governor the
instruction with `budget: <mode>`. `bin/usage` prints the instruction in force.
Like PAUSE it is a direct control of the deterministic loop, not an answer.
Note: a quota hard-stop still writes `operating/PAUSE`, which stays after the
weekly reset until the Director resumes (console banner: *Reprendre*).

## Event log
`bin/observe` records what happens in the Guildery as dated JSON lines in
`memory/log/events/<Paris day>.jsonl`. It is deterministic (no LLM) and diffs the
state already kept in files, so nobody has to remember to log: sessions
(start, end with cost/turns/duration), Director and Guildery messages and when
they were handled, agent mail (drive, digest, sweep), asks opened/closed, PAUSE,
stack status, tick decisions read from `tick.log` (wakes and why, holds,
errors), an hourly quota sample, and with gh the release PRs (opened, pushed,
Guildery verdict, merged, closed). State between passes: `runtime/observe.json`.
Each tick runs it in the background; the console runs `observe --no-gh` on every
file change. Its first pass backfilled sessions and messages from 2026-09-19.

**Compaction.** `observe stats <day> [days]` computes the numbers (cost and
median duration per session family, wakes by reason, reply latency, review
rounds per PR, asks, holds). On top of them:
- nightly 23:40, `bin/compact daily` → `memory/log/daily/<day>.md` (sonnet,
  $2 cap, `operating/prompts/compact-daily.md`): numbers, what moved, frictions
  with evidence, signals for the week;
- Thursday 23:55, `bin/compact weekly` → `memory/log/weekly/<day>.md` and
  `memory/log/proposals/<day>.json` (opus, $5 cap,
  `operating/prompts/compact-weekly.md`): the week's frictions and 0–4 small,
  measurable improvements to the Guildery itself, each with its evidence and
  the number it should move. They appear in the console; a Go is applied by an
  `improve-<id>` session the governor spawns, never committed by it.
Logs: `runtime/logs/compact.log`, `runtime/logs/observe.log`.

## Responder (inbound Discord)
For each Director message, the responder either flips `operating/PAUSE`
(`PAUSE`/`RESUME`), replies with `guildery ps` (the literal `status`/`ps`), or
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
bin/guildery spawn tech --model slow --cwd "$INKLYNE_DIR" --agent backend-lead -- "…"
bin/guildery stop 575b                     # id prefix is enough
bin/guildery spawn build-1903 --resume 8cea57ea -- "follow-up for the builder"   # forks it, same cwd/model
bin/build 1904 1904-feat-margin-current-worklist backend-dev --model slow --budget 12
bin/pr-review 1906 --model slow --budget 4
bin/guildery logs 575b
bin/guildery send governor "reprioritize: …"
echo "…" > bridge/inbox/$(date +%Y%m%dT%H%M%S)-director.md   # talk to the governor
touch operating/PAUSE                      # kill-switch;  rm to resume
tail -f runtime/logs/tick.log
systemctl --user list-timers guildery-tick.timer
```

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
