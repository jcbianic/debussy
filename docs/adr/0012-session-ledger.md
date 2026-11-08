# ADR 0012 — The session ledger: one SQLite file, written only through the session service

Date: 2026-11-07
Status: Proposed (first brick: sessions and runs; the agent level above them is a later ADR)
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
written to. A **run** is one execution of a session (one `claude -p`), numbered from 1: kept, as a detail of its session. Above
the session, a persistent **agent** (an identity on a subject that survives several sessions through the relève, with its
name, its charter and its closure) is the next brick and gets its own ADR; this one leaves it room (no key of today's tables
depends on it) and does not decide the relève. The record field that said `agent` for the execution backend (`claude`,
`claude-cloud`, `omp`) is called `backend` in the ledger. In the CLI the first group is `debussy session`.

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

**D3. The store is one SQLite file**, `memory/log/sessions.sqlite` (the setting `SESSIONS_DB` moves it, as `SESSIONS` and `LOGS` move the run files), through the standard `sqlite3` module (no dependency).
Tables `sessions`, `runs`, `events` (an append-only trail of every write: who, when, what), in WAL mode with a busy timeout.
Why a database and not one JSON file per session: one transaction for « create the entry, open the run, take the slot »,
real constraints (unique uuid, a run belongs to a session), queries and filters for the panel without reading every file,
one place for the schema and its versions (`PRAGMA user_version`, numbered migrations). The scale (dozens of sessions, a few
writers: the tick, the CLI calls, the console's gestures) is far under what SQLite handles. The `runtime/` files that are not
state (locks, the message queues `runtime/tell/`, prompts, logs) stay as they are; moving the queues is a later decision.

**D4. One writer: the `SessionLedger` service, reached by the CLI.** `repository/` has the port `SessionStore` and its adapter
`SqliteSessionStore`; a fake in memory serves the tests. Only `service/session_ledger.py` writes; `cli/` and, later, `gateway/` call
the service; every other reader opens the file read-only (`mode=ro`). The gate of ADR 0011 will apply to the writes.

**D5. Identity is declared, never proven.** The point is that every session is recorded, with who asked for it and in what
context, and that this costs no one a gesture; it is not an access barrier. So:
- The **spawner declares it for the child**, automatically: it writes the ledger row, then starts the process with
  `GUILDERY_SESSION_ID` (already set today) in its environment. The agent does nothing. Every `debussy` call reads that variable
  and finds its row; the **requester** of what it creates is that session (its role, its kind, its parent). Nobody checks the
  value; an agent that wants to act as another can, and the trail (`events`) says what it declared.
- The **engine** (tick, spawn-drain) declares itself by name (`engine:tick`) when it calls the service.
- A call with **no declaration** is recorded as `unknown` and handled by the policy like any other role (ADR 0011); nothing
  special-cases it.
- Optionally, a global option (`--as SESSION`) lets a script or a test declare another identity explicitly.
There is no `identify` verb (a process cannot keep one between an agent's Bash calls, and the spawner already did it), no
process table, no ancestry walk, no token. `debussy whoami` prints what the ledger holds for the declared session.

**D6. Honest limit.** Nothing here stops an agent from writing the SQLite file with another client, or from declaring a different
session. What bounds an agent is the confinement of its tools (ADR 0011 D10), not the identity; the identity is for traceability
and administration. Every write through the service is in `events` (who declared what, when, which verb).

**D7. Grammar.** `debussy session start | resume | list | show | tell | stop | wait | close | interrupt | reconcile`, and
`debussy session runs --id` (the runs of one session). `show` returns the entry and its runs. `list` filters on status, role,
kind, requester, context. The mailbox send (`send`) and the `improve-where` switch are not sessions and get their own groups
(`debussy mail`, `debussy switch`; open question 2). The runner's protocol verbs (`_watch`, `_finish`, `_reap`, `_cloudwatch`)
stay outside the typer app (a plain entry), and they write the ledger through the same service.

**D8. No history, and a mirror first.** The ledger starts empty; nothing is imported from `runtime/sessions/` or
`memory/log/identities/`. A run started before the ledger existed is simply not in it. In the first landings `Sessions` writes the
ledger as a **best-effort side effect** of what it already does (`service/_session_mirror.py`: create or next run at the start,
the pid when the process is up, the end, the stop, the loss): the run files stay the authority, and a ledger that cannot be
written is warned once and never stops a run. The readers (the gateway's `sessions.py`, `pool.py`, `dag.py`, bash and jq
scripts, `ps`, `logs`) move to the ledger next; when the last one has moved, the ledger becomes the authority, the mirror's
tolerance goes (a failed write fails the verb), and the run files stop being written.

**D9. Hooks complete the ledger (later, optional).** A Claude Code `SessionStart` hook receives the real Claude session uuid, the
transcript path and the origin (`startup`, `resume`, `compact`), and can register sessions the spawner did not start (opened by
hand); a `SessionEnd` hook notes the end. They are best effort (always exit 0, short timeout); the spawner's row, written first,
and `reconcile` remain the base. To be confirmed against Claude Code's current documentation when it is built.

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
1. **Where `send` and `improve-where` go**: `mail` and `switch` groups, or elsewhere? Proposed: as above.
2. **Do relations in the ledger** (a child tells its parent, a parent stops its children) grant rights in the policy, or does
   the role alone decide? Later, with the policy.

## Plan
0. **Done (the schema and its one writer):** `domain/session_ledger.py`, `repository/session_store.py` (`SqliteSessionStore`),
   `service/session_ledger.py` (`SessionLedger`: `create`, `open_run`, `start_run`, `settle_run`, `get`, `list`, `runs`), tested in
   memory and on disk.
0b. **Done (the mirror):** `Sessions` writes the ledger as a side effect (`service/_session_mirror.py`), best effort.
1. Inventory the readers and writers of `runtime/sessions/` and `memory/log/identities/` (the planner's grep, extended).
2. `SessionStore` port, `SqliteSessionStore`, the fake, the schema and its migrations; `SessionLedger` with `create`, `open_run`,
   `settle_run`, `close`, `list`, `get`; requester and kind recorded from the declared identity. Tests first.
3. `Sessions` writes the ledger in `open`, `_settle`, `stop`, `reconcile`; reads go through it.
4. `debussy session` verbs on the ledger (`start`, `resume`, `list`, `show`, `tell`, `stop`, `wait`, `runs`, `reconcile`, `whoami`).
5. The gateway and the shell scripts move to the ledger; the run files and the adoption path are removed.
6. The hooks (D9), then the gate and the policy (ADR 0011 D5-D9).
