# ADR 0013 — The session module: `tell`, `get`, `list`, `stop`, `archive`, one pass for the engine

Date: 2026-11-08
Status: Amended 2026-11-08 (wayfinder #135, see « Amendment »): five verbs, archiving instead of closing. Accepted by the Director (« ça me va, tu planifies et tu implémentes »); first landing narrowed to an isolated slice (see « Scope of the first landing »); the assumptions at the end are mine to confirm. Amended by card 348 (what the glossary no longer says).
Deciders: Director
Supersedes: ADR 0012 D8 (the mirror) and its note leaving the message queues for later; the verb list of ADR 0011 D3 for the session group.
Method: three independent designs (minimal, flexible, most-common-caller), compared on depth, locality and seam placement.

## Context
`Sessions`, `Control`, `Followups`, `Cloud`, `SpawnQueue`, `Identities`, `SessionLedger`, `SqliteSessionStore` and a mirror make a wide
surface for what a caller wants: say something to a session, see how it is doing, list what runs, stop it. The Director asked for a
deep module and for a **fresh base**: at landing everything switches to the new CLI and module, with no support for what was
written before (no `bin/guildery`, no run files, no mirror, no migration).

Measured on the code, the common callers are the engine's readers (about 38 `sessions.list(...)` calls, mostly `settle=False`,
asking « is a session of role X running », « the latest of role X », « how many workers ») and the writers, who address a session
by its **name** (`build-1903`, `card-12`), never by uuid, and whose typical gesture is « say this to that session; start, resume or
queue it as needed ».

## Decision
**D1. Interface.** Agent-facing, five verbs on `Sessions` (`service/sessions.py`): `tell(name, text, *, start=None, awaited=True)`,
`get(name, *, steps=0, wait_s=None)`, `list(*, status, role, kind, owner, requester, **context)`, `stop(name)` (interrupt the current run),
`archive(name, *, reason="")`. The CLI is `debussy session tell | show | list | stop | archive` and `debussy whoami`. The requests are pydantic models (`service/agent_ops.py`).

**D2. One act: `tell`.** Starting, resuming and messaging are one gesture seen from different states.
- no run is going and the session exists: it **resumes**, inheriting cwd, model, context and items (the caller never says « resume »);
- a run is going: the message is **queued**, read when that run ends, in order, one batch per run;
- a soft gate holds it (pace, gap, machine load, a full pool, queue depth): the outcome is **held**, exit 0, the message is kept
  and the engine's pass delivers it; a caller never retries and the prompts need no « en attente » rule;
- a hard gate refuses (PAUSE, a disabled role, NO_BUILD, NO_IMPROVE): exit 3, nothing written but an `events` row.
`Told.outcome` is `started | resumed | queued | held`, with the session id and the run number.

**D3. Names.** A session has a `name`, unique among the sessions that are not archived (a partial unique index, checked in the same
transaction as its creation). `get`, `tell` and `stop` take a name, a uuid or a unique prefix of four characters or more; a name
resolves to the newest session that carries it. A name is also the seed of the later persistent « agent » module; it decides nothing
about the relève.

**D4. Creation is explicit.** `tell` on a name that exists nothing for is exit 1 unless the caller gives the start options
(`start=Start(role, cwd, …)`; on the CLI `--role` and its siblings). Start options given for a session that already exists are exit 3
(`EXISTS`, « options apply at start only »; exit 2 until the rule of `kernel/errors.py` made a conflict with the current state a
refusal). `fresh=True` opens a new Claude session under the same name. A typo in a name never starts a session.

> **Amendement à D4 — proposé (2026-11-09), à confirmer par le Directeur.** Un `tell` peut aussi s'adresser à **la session qu'un
> propriétaire tient dans un rôle** (`Tell(owner=…, role=…, start=…)`, les deux ou aucun) : la session de ce propriétaire dans ce
> rôle, celle non archivée d'abord (la plus récemment démarrée), sinon la plus récente archivée, que le message réveille comme tout
> `tell`. S'il n'y en a aucune, le `tell` la démarre, et il lui faut alors `start` (sinon NOT_FOUND) ; le propriétaire et le rôle de la
> nouvelle session sont ceux de l'adresse (un `start.owner` ou `start.role` qui les contredit est INVALID) ; `name` n'est plus qu'un nom
> préféré, pris s'il est libre, sinon la brique nomme la session. Les options de démarrage, et `Start.instructions` (ce que la session
> lit d'abord, avant le message), ne valent que si la session n'existe pas : elles sont ignorées sinon, ce qui est le but de cette
> adresse, alors que D4 reste vrai pour un `tell` par nom. Tout se décide dans la transaction du `tell` : deux messages ne démarrent
> jamais deux sessions. Session ne lit pas le propriétaire (ADR 0016), il en compare le texte. Pourquoi : Board (son master) et Card
> (son orchestrateur) refaisaient chacun ce protocole (chercher, démarrer, rattraper par une nouvelle recherche l'`EXISTS` d'un
> message arrivé entre-temps), avec une course que seul un retry attrapait, et des noms (`master-<id>`, `card-<id>`) qu'une autre
> session pouvait prendre pour bloquer le board ou la carte pour de bon. Par la même occasion, un `tell` qui démarre par un nom ne
> regarde que ce nom parmi les sessions non archivées : un uuid ou un préfixe d'uuid ne fait plus « exister » un nom.

**D5. The ledger is the single authority.** Tables `sessions` (with `name`), `runs`, `events`, and **`messages`**, which holds
every message not yet read, the first one of a held start included (a held start is a session row with no run and a pending first
message). This replaces `runtime/tell/<s>/` and `runtime/spawn-queue/`: no `replay`, no `--queued`, no `bin/spawn-drain`. The row and
its first run are written in one transaction before the process is launched (ADR 0012 D2).

**D6. Reads are pure.** `get` and `list` never write (the file opens `mode=ro`). A run whose process died reads `running` until the
engine's pass settles it; `get(wait_s=…)` runs a check on that session first, then waits.

**D7. The engine's pass.** `Tick.sweep()` (a small object of its own, `service/session_tick.py`), idempotent and safe to run
concurrently: settles runs whose process died (`lost`), delivers waiting messages, starts what was held, applies the archive rules.
`list` carries the capacity (workers running, the cap, what waits) in its listing, replacing `saturation` and `pool`.

**D8. The runner's reports** are a separate small module (`service/session_runs.py`: `started(run, pid)`, `ended(run, rc, pid)`,
`cloud_watch(run)`) reached through a plain entry, not typer (a run's start and end must not pay for it). It shares the internal
settle code with the pass; it is not part of the agents' interface.

**D9. The sender is derived from the caller**, never claimed: a supervisor's session is `taskmaster`, the engine is `engine`, the
console is `director`. The guard « a supervisor never speaks as the Director » falls out of this.

**D10. Seams.** Real ones, each with two adapters: `AgentRunner`, narrowed to `launch`, `observe`, `kill` (+ `send` for a resume),
with adapters `ClaudeLocal`, `ClaudeCloud` (cloud is an adapter, not a branch of the service), `FakeAgent`; the `Github` port stays.
Everything else is internal: the gates are pure functions in `domain/` in a declared order (the policy of ADR 0011 will be the
first of them); the reactions to a run's end (governor alert, auto-review, context warning, turn cut) are a table by role in
`service/_aftermath.py`; the store is `SqliteSessionStore` tested on `:memory:` (no port, no fake: one adapter is a hypothetical seam).

**D11. What is deleted.** `bin/guildery` and `api/cli/guildery.py`; `bin/spawn-drain`; `service/_session_mirror.py`,
`_spawn_queue.py` (its gates go to `domain/`), `_cloud.py` (becomes the cloud adapter), `identities.py` and the identity files,
`_followups.Control` (`finish/reap/watch/cloudwatch` → `session_runs`; `deliver/drain` → the pass; `archived` → `archive` on a cloud
session; `stderr_tail` → `get`; `send` → `debussy mail send`; `improve_where` → `debussy switch`; `compact` → its own chore); the
`Session`/`Told`/`Output` records and `Sessions.open/output/ps/saturation/pool/reconcile/wait`; the stores `runtime/sessions/`,
`runtime/tell/`, `runtime/spawn-queue/`, `memory/log/identities/`; the `VERB_EXCEPTIONS` for `Sessions` and `AgentRunner`.
Tests of the deleted classes are replaced by tests at the new interfaces (FakeAgent + `:memory:` SQLite), not kept in parallel.

**D12. Callers switch at once** (one landing): the engine's scripts and tick modules, `converse`, `talk`, `supervision`, the gateway
(reads through `Sessions` read-only, its `tell` through the module in-process), and every prompt, skill and agent file that names
`bin/guildery` for sessions, which now name `debussy session …`.

## Assumptions of mine, to confirm
1. **Resident sessions** (the FIFO of the task-masters, `Launch.resident`) and the message urgencies `next/now/later` are **not**
   carried into the new module for now (the designs disagree; two of three drop them). If they must survive, they are added to
   `Start` and `tell` without changing the verbs.
2. The **permission policy** (ADR 0011 D5–D9) stays a later step; the gates leave it the first place.
3. The persistent **agent** (relève, closure by name) is a later module; names are the only trace of it.

## Decisions taken while planning (defaults, from the planner's open questions)
- `bin/guildery` also hosts `card`, `supervise`, `incidents` and `postmortems`. They are **mounted as they are under `debussy`** in the same
  landing (same words: `bin/debussy card <id> <verb>`); only the session verbs change shape.
- **One-shot sessions** (archived when their run ends) are every role except `card-*`, `build-*`, `role@thread` names and the supervisors
  (`tm-*`, `boardmaster`, `dispatch-*`). `tell(fresh=True, start=…)` on an idle existing name archives it as superseded and opens a new
  session under the name (the conversation flow needs it) instead of being an error.
- **No idempotence keys** (`key=` of `Identities.send`): the tick checks `get` and its own state.
- **`bin/release-rename`** stops rewriting old run records; it keeps its refusal while a session of the release is running.
- `get` resolves a **run id** too (callers hold run ids from the runner), and `list` filters on `cwd` as well.
- **At landing** nothing in flight survives: the Director puts `operating/PAUSE`, stops the tick timer, stops the running sessions
  (`bin/guildery ps -a`, `stop`), notes what waits in `runtime/tell` and `runtime/spawn-queue`, runs `uv sync` on the host, lands,
  restarts the cards that must go on, lifts PAUSE and restarts the timer.

## Scope of the first landing: isolated (2026-11-08, the Director)

The Director narrowed the first landing: a session CLI and gateway letting him, **from the console, as the Director**, create a session,
list the sessions with all their properties, enter one to see it and send it a message, **isolated from the rest**. So D11 and D12
(deleting the legacy, switching every caller at once) are **not part of it** and stay the target of a later change.
- The module lives in its own package, `core/src/debussy/` (domain / service / repository / api), the target name of ADR 0011 D1b. It
  may use building blocks of `guildery`; `guildery` does not know it. `bin/guildery`, the current `Sessions`, the tick, the supervision,
  the conversations, the prompts and the existing console panels are untouched; the new module has its own ledger, so its sessions do
  not show in the existing panels.
- CLI: `bin/debussy session tell | show | list | stop | archive` and `bin/debussy whoami` (`mail`, `switch`, `card`, `supervise`, `incidents`,
  `postmortems` are not in it). Gateway: `/api/debussy/sessions` (list, create, detail, message, stop, archive). Console: `/debussy`.
- A session created from the console is asked for by `engine("console")`, speaks as the Director, and is **never one-shot**: he can
  always come back to it.
- `--force` and `--force-unknown` lift soft gates for a resume as for a start; they are not start options.
- Known limit: a session started from the gateway runs in the gateway unit's cgroup; restarting the gateway kills it (as the current
  `bin/guildery tell` subprocess does).
- Resident sessions and message urgencies are not carried (assumption 1); the permission policy and the persistent agent stay later.

## Consequences
- Five verbs for agents instead of eleven; the tick's 38 reads become `list(...)`.
- The queue subsystem and the run-file readers disappear; the gateway and the scripts read one SQLite file.
- A very large landing, deliberately: no period with two systems. It is built in slices on one branch and landed once.

## Amendment (2026-11-08, the Director, wayfinder #135)

Settled with the Director once ownership was fixed (ticket #134). It changes D1-D3, D7 and the one-shot rule above.
- **A session is a thread of conversation that can always be woken**, as a Claude Code session can. It is *active* (a run is going) or
  *at rest*. There is no definitive closure: **archiving** takes it out of the default lists and frees its name, and a `tell` on its id
  wakes it (same context, same owner). A closed session is therefore no longer a hard-gate refusal.
- **Five verbs**: `tell`, `get`, `list`, `stop` (interrupt the current run; the session stays wakeable), `archive`. Of the six verbs of
  `session-module.md` (`send, read, list, interrupt, close, tend`), `interrupt` and `close` are `stop` and `archive`; `tend` is the
  engine's pass (D7), not an agent verb. `whoami` stays outside the list. « Stop and tell » for the Director is `stop` then `tell`.
- **Owner** (ticket #134): every session has one owner, fixed, given at creation only, as a start option of `tell` (default: the calling
  session; the Director from the console; `external` outside the model; a card or a board declared explicitly). `get` returns it with
  the requester, `list` filters on it, no verb changes it. It is distinct from the requester, who stays a traceability fact.
- **Rights**: anyone reads (`get`, `list`); `tell`, `stop` and `archive` are for the Director, the owner and the session itself. The
  detail by role and supervisor stays the permissions step (assumption 2).
- Resident sessions and urgencies stay dropped (assumption 1).
- **The code is not yet aligned**: the ledger still has `closed_at` and an `owner` that is the requester, and has no `archive`. They
  follow in the implementation of the Session brick.

## Landing on v5 (2026-11-08, the Director)

The code now follows the amendment. A session has an `owner` (`director`, `session:<id>`, `card:<id>`, `board:<id>` or `external`),
fixed at creation and given as a start option of `tell`, and a separate `requester` (the caller); the default owner is the calling
session, the Director outside one, `external` for the engine. `archive(name, reason)` replaces closing: it frees the name and leaves
the session wakeable (a `tell` by its id, or by its name while no other session carries it, starts a new run of it, still archived);
start options on the name of an archived session create a new one. `stop(name, reason)` only interrupts the current run and keeps
the reason on that run. There is no `CLOSED` gate, no `fresh`. A session also has a `role`, free text until the Agent brick gives it
its meaning (a role over a scope, e.g. orchestrator of a card). Not done yet: the rights (`tell`, `stop`, `archive` for the Director,
the owner and the session itself) wait for the permissions step, and `list` filters on owner, role, status and thread, not on the
requester. Each `tell` decides and writes in one SQLite transaction, so two processes never decide on the same state.

## Amendment (2026-11-08, the Director): annotate

A sixth verb, `annotate(name, title)`, changes a session's **title** only: the role and the owner stay fixed at creation. It never
wakes the session, touches no run and no message, and works on an archived session too. It is allowed to the Director, the owner and
the session itself, and refused to anyone else: the first verb to enforce the rights of the amendment above, before the permissions
step gives them to `tell`, `stop` and `archive`.

## Amendment 2026-12-04 (card 348): what the glossary no longer says

The glossary keeps what the word is; the detail it carried lives here.

- **The verbatim (card 341).** The whole text of what a run said and did: every message it read, word it said, call with its input and its
  output, and its result, with nothing cut. It is read again from the run's stream when asked, one step at a time (one run, one step:
  `Sessions.verbatim`), and never kept. The **trace** keeps extracts and marks each cut; the verbatim is what a cut leaves out.
