# ADR 0012 — The session ledger: one SQLite file, written only through the session service

Date: 2026-11-07
Status: Proposed
Deciders: Director
Amends: ADR 0011 (the `agent` group becomes `session`); `docs/operating/session-module.md` (the identity files and the « adoption » path give way to the ledger; its other decisions stand until the tranche that touches them).

## Context
- The word « session » covers three things in the code. `Sessions` / `Session` (`service/sessions.py`) is in fact a **run**: one
  `claude -p` invocation, one file `runtime/sessions/<run>.json`. The **Claude session** is the uuid in that file's `session`
  field: every `spawn --resume` or `tell` on an idle session writes a *new* run record on the *same* uuid (`resumed_from` points back).
  The **identity** (`Identities`, `memory/log/identities/<name>.json`) is a named subject that may span several Claude sessions
  (the « relève »). The Director means the second: *a Claude Code session one starts, resumes, reads, stops and writes to*.
- What is known about a session is spread over three stores (the run files, the identity files, the spend `Ledger`) and
  **the requester is nowhere**: neither the caller's role nor its session is written when a session is started. The kind of role
  (orchestrator, supervisor, worker, builder) is re-derived at every read (`limits.is_worker`, `is_supervisor`). A panel that
  lists the running and finished sessions with their context must cross-read these sources; an unnamed session has no identity
  file until its « adoption ».
- ADR 0011 wants every command gated by the caller's role. The caller's role is itself a fact about a session. The place that
  records sessions is therefore the root of the permission model, and who may write to it matters.
- `memory/log/` and `runtime/` are in the **data** layer (`core/etc/layers.json`): git-ignored, host-local. Nothing there is
  versioned or diffed, so a binary file loses nothing a JSON file had.

## Decision
**D1. Vocabulary.** A **session** is a Claude Code session: identified by its Claude uuid, started, resumed, read, stopped,
written to. A **run** is one execution of a session (one `claude -p`): kept, as a detail of its session. The **name**
(`card-2026-11-04-d18`, `governor`) is an alias of a session, or of a chain of sessions if the relève is kept (open question 1).
In the CLI the group is `debussy session`, not `agent` (« agent » meant the backend, an LLM in a role, and Claude Code's
sub-agents; it names no group).

**D2. The session ledger is the source of truth.** Starting a session writes its entry **before** the process launches; a
session without an entry does not exist. The entry holds:
- *identity*: the Claude uuid, the alias, how to find it (transcript, cwd);
- *requester*: the caller's role, the caller's session (its parent: the sessions form a tree), the sender;
- *role*: its name and its **kind** (`orchestrator | supervisor | worker | builder | …`), written once at creation;
- *context*: card, board, release, department, thread (what `scope`, `context` and `board` carry today);
- *life*: start, status (`running | done | failed | stopped | lost | closed`), closure (by, reason, note), cumulative cost,
  predecessor (relève), the process (pid and its start time, for D4);
- *runs*: id, start, end, status, cost, result, transcript, process.
The console's panel and `session list` read the ledger and nothing else.

**D3. The store is one SQLite file**, `memory/log/sessions.sqlite`, through the standard `sqlite3` module (no dependency).
Tables `sessions`, `runs`, `events` (an append-only trail of every write: who, when, what), in WAL mode with a busy timeout.
Why a database and not one JSON file per session: one transaction for « create the entry, open the run, take the slot »,
real constraints (unique uuid, a run belongs to a session), queries and filters for the panel without reading every file,
one place for the schema and its versions (`PRAGMA user_version`, numbered migrations). The scale (dozens of sessions, a few
writers: the tick, the CLI calls, the console's gestures) is far under what SQLite handles. The `runtime/` files that are not
state (locks, the message queues `runtime/tell/`, prompts, logs) stay as they are; moving the queues is a later decision.

**D4. One writer: the `SessionLedger` service, reached by the CLI.** `repository/` has the port `SessionStore` and its adapter
`SqliteSessionStore`; a fake in memory serves the tests. Only `service/session_ledger.py` writes; `cli/` and, later, `gateway/` call
the service. Every reader other than the service opens the file read-only (`mode=ro`). The gate of ADR 0011 applies to every
write: an operation that changes the ledger is `access="write"`, and a role the policy does not allow is refused (exit 3) with the
refusal itself recorded in `events`.

**D5. Who is calling is read from the ledger, and it resists forgery.** A caller is resolved by walking the process ancestry and
matching the pid and start time against the `running` runs of the ledger, not by trusting `GUILDERY_SESSION_ID` alone (an
environment variable is the caller's to set). This is what `Sessions._own_run` already does for the runner's verbs; D5 makes it
the general rule. A process that matches no session is refused (ADR 0011: the Director is not a caller).

**D6. Honest limit.** « Only the CLI can write » holds against an agent whose tools go through `debussy` and whose file tools
cannot write the ledger path (ADR 0011 D10). An agent with free `Bash` as the same operating-system user can open the file with
any SQLite client; the file mode and `mode=ro` do not stop it. What the design adds for those roles is **detection**: every
write through the service is in `events`, and a periodic check compares the tables with the trail and raises an incident on a
mismatch. Making it impossible needs the writer to be another user or a process that owns the file (the gateway as the one
writer); that is not decided here.

**D7. Grammar.** `debussy session start | resume | list | show | tell | stop | wait | close | interrupt | reconcile`, and
`debussy session runs --id` (the runs of one session). `show` returns the entry and its runs. `list` filters on status, role,
kind, requester, context. The mailbox send (`send`) and the `improve-where` switch are not sessions and get their own groups
(`debussy mail`, `debussy switch`; open question 2). The runner's protocol verbs (`_watch`, `_finish`, `_reap`, `_cloudwatch`)
stay outside the typer app (a plain entry), and they write the ledger through the same service.

**D8. Migration, once.** A one-off `debussy session import` fills the ledger from `runtime/sessions/*.json` and
`memory/log/identities/**` (the requester stays empty for history; the kind is derived with today's rules), after which the
adoption path is deleted. Until the readers are moved (the gateway's `sessions.py`, `pool.py`, `dag.py`, the bash and jq
scripts that read `runtime/sessions/`), the run files keep being written; there is **no** period in which both are authoritative:
the ledger is authoritative from the first landing, the files are a copy that is removed with the last reader.

## Consequences
- The panel, `session list` and the supervisors' scans become one query. The requester and the kind answer « who started this »
  and « what is it » without a re-derivation.
- ADR 0011 gets its root: the policy gates on the role the ledger holds, and the ledger is written through the same gate.
- The readers of `runtime/sessions/` have to be inventoried and moved (one of the first plan steps).
- `bin/doctor` checks the schema version and that the ledger opens; backup is a copy of one file (`.backup` API).
- The CLI start-up pays for opening one SQLite file (small), and gains a place for concurrent writers to queue rather than race.
- `session-module.md` stays the reference for the message delivery, the residency and the garbage collection; its sections on
  the identity files and the adoption are superseded as the tranches reach them.

## Open questions (for the Director)
1. **The relève.** A named subject whose Claude session grows too long hands over to a new one (generation 2, with a debrief).
   Keep it, as a *predecessor* link between two sessions with the name following the chain? Proposed: yes.
2. **Where `send` and `improve-where` go**: `mail` and `switch` groups, or elsewhere? Proposed: as above.
3. **Is D6's detection enough** for the roles that keep a free shell, or must the ledger have a single owning process
   (the gateway) so that no one else can write it? Proposed: detection now, the owning process if an incident shows the need.
4. **Backfill**: import the history once (D8), or let the ledger start empty and keep reading the old files for the past?
   Proposed: import.

## Plan
1. Inventory the readers and writers of `runtime/sessions/` and `memory/log/identities/` (the planner's grep, extended).
2. `SessionStore` port, `SqliteSessionStore`, the fake, the schema and its migrations; `SessionLedger` with `create`, `open_run`,
   `settle_run`, `close`, `list`, `get`; the requester and kind recorded at creation. Tests first.
3. `Sessions` writes the ledger in `open`, `_settle`, `stop`, `reconcile`; reads go through it. Import (D8).
4. `debussy session` verbs on the ledger (`start`, `resume`, `list`, `show`, `tell`, `stop`, `wait`, `runs`, `reconcile`).
5. The caller resolution by ancestry (D5) and the supervisor guard on top of it (the planner's step 1, now after the ledger).
6. The gateway and the shell scripts move to the ledger; the run files and the adoption path are removed.
7. The gate and the policy (ADR 0011 D5–D9).
