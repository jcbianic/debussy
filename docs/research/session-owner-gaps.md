# Session owner: where PR 130 and its ADRs meet the owner model

Research for jcbianic/guildery#132 (map: #131). Facts only, no design. Each finding is tagged **contradiction** (the source says the opposite or something incompatible), **missing** (the source is silent where the model needs a fact) or **compatible** (the source already holds or does not prevent it).

Target model (#131 Notes): every session has exactly one owner. The owner is the card for the orchestrator, the board (or lane) for supervisors, the Director for his own console sessions. A board owns cards, which own sessions; sessions interact with the card that owns them.

## Sources and how they were read

- PR 130 (draft), branch `claude/relaxed-einstein-wjalhl`, head `34880b4`, fetched with git and read as a tree. Paths below are in that tree; `svc/` stands for `core/src/guildery/service/`, `dom/` for `core/src/guildery/domain/`, `cli/` for `core/src/guildery/api/cli/`. The branch is 35 commits ahead of `origin/main` at the time of reading and diverged from it (a plain diff against main lists 1727 files), so everything below is about the branch, not about `main`.
- ADRs on that branch: `docs/adr/0011-debussy-cli-typer-gated.md`, `0012-session-ledger.md`, `0013-session-module.md`; `docs/operating/session-module.md` (1620 lines, dated 2026-11-06, design of `Identities`, "six verbs").
- `docs/GLOSSARY.md` on `origin/main` (124 lines; the branch's copy differs only by not having the Proof set entry).
- The artifact "Plan des trois briques" (claude.ai/artifact/RRFu1MFPxhYY64q13KRTdM, 2026-11-08), read for the "six verbs" and the card brick. The map says it is partly outdated on session.

Not run: no test, no import of the code. Statements are from reading.

## 0. State of the branch that the findings depend on

- ADR 0013 is "Accepted by the Director" and says the CLI is `debussy session tell | show | list | stop` plus `debussy whoami` (`docs/adr/0013-session-module.md:23`, status at `:4`). The service `svc/sessions.py` (293 lines) implements the four verbs (docstring `:1-35`).
- The CLI module on the same branch still carries the ADR 0012 grammar: `start | resume | list | show | runs | whoami | tell | logs | stop | wait | reconcile` (`cli/_session_cmd.py:76-285`, `cli/debussy.py:6`, `:16-23`). ADR 0013 D1 and the CLI therefore disagree about the verb list at this head. `bin/guildery` still exists (`core/bin/guildery`) although ADR 0011 D1 and ADR 0013 D11 delete it.
- Legacy readers that ADR 0013 D11 deletes (`runtime/sessions/`, `Identities`) are still read by code that matters for ownership: `svc/card_journal.py:50` (`SESSIONS_DIR = "runtime/sessions"`) and `:65-66` (`_session_signer`), `svc/switches.py:54-65` (`supervisor_caller`). So "who is the caller" is answered in two places on this head: the ledger (`svc/sessions.py:32-34`, `svc/_session_core.py:800`) and the run files.

## 1. The `owner` field in the ledger

| # | Finding | Tag | Where |
|---|---|---|---|
| 1.1 | No field, column, index or filter is called `owner` anywhere in the ledger, the store, the service, the CLI or the three ADRs. The word is not used for a session in ADR 0011-0013. | missing | `dom/session_ledger.py:75-110` (`SessionEntry`), `repository/session_store.py:25-35` (`sessions` table), `:64-65` (`FILTERS`) |
| 1.2 | The nearest field is the **requester**: who asked for the session, stored as `requester_kind`, `requester_session`, `requester_role`, `requester_entry`. It records the caller that created the session, not the party the session works for. ADR 0012 D2 calls it "the caller's session (its parent: the sessions form a tree)". | missing (as owner); the requester is a separate fact | `dom/session_ledger.py:85`, `session_store.py:28-29`, `docs/adr/0012-session-ledger.md:35-36` |
| 1.3 | The requester is mandatory and single (one row field set), and an index exists on `requester_session`; `list` can filter on it. A session therefore has exactly one recorded requester, which is the same cardinality as the model's "exactly one owner", but its values are `session`, `engine` or `unknown`. | compatible (cardinality) | `dom/session_ledger.py:25` (`CALLER_KINDS`), `session_store.py:38`, `:64`; `svc/sessions.py:22` |
| 1.4 | A card is not a value the requester can take: `Caller.kind` is `session`, `engine` or `unknown`, with a session id, a role and an entry name. The Director is not a value either (see 3.1). A board or lane is not a value (see 4.1). | contradiction | `dom/session_ledger.py:25`, `:28-38` |
| 1.5 | The requester is written at creation and not changed afterwards in the record shape (frozen dataclass, no setter); only closure fields are rewritten (`close`). Nothing in the shape allows or forbids reassigning an owner. | missing | `dom/session_ledger.py:75`, `:165-169` |
| 1.6 | ADR 0012 D5 says the requester is "declared, never proven": the spawner writes `GUILDERY_SESSION_ID` into the child's environment and nobody checks the value. An owner derived from the same declaration inherits that property; the ADR states it is for traceability, not access. | compatible (stated limit) | `docs/adr/0012-session-ledger.md:55-70` (D5, D6) |

## 2. The card as owner of its sessions

| # | Finding | Tag | Where |
|---|---|---|---|
| 2.1 | The ledger has no `card` field. A session belongs to a card only by name: `card-<id>` (and `card-rebase-<id>`). `kind_of` derives the kind `orchestrator` from the role prefix `card-`. The session-module doc does the same for supervision classes ("la classe de sa session `card-<id>`"). | missing | `dom/session_ledger.py:154-162`; `docs/operating/session-module.md:630-631`; `svc/_session_core.py:83` (`_POOLED = ("improve-", "card-")`) |
| 2.2 | A card's other sessions (sub-agents, builders `build-*`, `card-rebase-*`) are not tied to the card by any field. The card journal records sub-agent calls as journal events (`card <id> agent <role> start|end`), not as sessions. | missing | `cli/_card.py:30-31`, `:177-188`; `dom/session_ledger.py:158-160` |
| 2.3 | The `context` column carries the board identifier, not a card. `Start.context` is documented as "the production board whose `roles` block it is read on", and `_board` loads `contexts/<context>.json`. The glossary defines the same meaning ("the journal's `context` field names that board, `''` being self"). | compatible with the board link (4.2); contradiction with 2.4 | `svc/agent_ops.py:48-49`, `:63`; `svc/_session_core.py:678-693`; `docs/GLOSSARY.md` (main) `:74-76` |
| 2.4 | The CLI help for `session list --context` says "Only this context (a card)". ADR 0012 D2 lists "context: card, board, release, department, thread". The code and the glossary read `context` as a board id. The word "context" therefore means a card in two documents and a board in the code and the glossary. | contradiction | `cli/_session_cmd.py:161`; `docs/adr/0012-session-ledger.md:37-38`; `svc/_session_core.py:684`; `docs/GLOSSARY.md` (main) `:76` (the glossary tells to never use "context" alone) |
| 2.5 | `session start` has no `--context` or `--board` option, so those columns cannot be set from the CLI; they are set through `Start` in Python. | missing | `cli/_session_cmd.py:76-103`; `svc/agent_ops.py:45-64` |
| 2.6 | `Start` has both `context` (production board whose `roles` apply) and `board` ("the product board of a card-<id>; NO_IMPROVE holds only the Guildery's"). Two board-like columns coexist; `limits.board_of` maps a plain `[a-z0-9]+` slug to that product's board and anything else, `''` included, to the Guildery's. | missing (one board field is not defined) | `svc/agent_ops.py:48-50`; `dom/limits.py:279-282`; `svc/_session_core.py:580-581` |
| 2.7 | "Sessions interact with the card that owns them": the card journal is addressed by a positional card id (`debussy card <id> <verb>`), mounted "as it is" from `bin/guildery`; the session's identity is not checked against that id by the CLI wrapper. The journal only checks the caller for notes (signer, supervisor in custody). ADR 0011 D7 sketches a policy condition `card: own` ("only the card the session was spawned for"), but the policy is a later step and no session field says which card that is. | missing | `cli/_card_cmd.py:1-16`; `svc/card_journal.py:155-156`, `:254-273`; `docs/adr/0011-debussy-cli-typer-gated.md:58-62` (D7), `:130-134` (plan, step 5 later); `docs/adr/0013-session-module.md:87-88` |
| 2.8 | ADR 0011 D3 had `debussy card state read --id X` as the grammar. ADR 0013 overrides it for now: card, supervise, incidents and postmortems are "mounted as they are" with the same words (`debussy card <id> <verb>`). | compatible (a stated interim) | `docs/adr/0011-debussy-cli-typer-gated.md:38-41`; `docs/adr/0013-session-module.md:87-88` |
| 2.9 | Closing a session when its card ends: the design says "the tick at a card's landing" closes it ("fermeture par le sujet"), and `subject-gone` is a closure reason; there is no rule that closes a session because its owner closed. | missing (cascade) | `docs/operating/session-module.md:410`, `:947-948`, `:211` |

## 3. The Director's sessions

| # | Finding | Tag | Where |
|---|---|---|---|
| 3.1 | No Director value exists in the ledger's caller kinds. The console is recorded as `engine` with entry `console`; an undeclared caller is `unknown`, which the code comments call "the Director at his terminal". The sender word `director` is derived from those two (console and undeclared). | contradiction | `dom/session_ledger.py:25`; `svc/sessions.py:32-34`; `svc/_session_core.py:810-817`; `dom/session_life.py:78-86` |
| 3.2 | ADR 0011 D6 says the Director does not use the CLI, so no role is unrestricted. ADR 0012 D5 says a call without declaration is `unknown`. The code comment `svc/_session_core.py:811-812` says an undeclared caller is the Director. The three statements describe the Director's relation to the CLI differently. | contradiction (inside the PR) | `docs/adr/0011-debussy-cli-typer-gated.md:52-56` (D6); `docs/adr/0012-session-ledger.md:62-63`; `svc/_session_core.py:811-812` |
| 3.3 | A "Director's own console session" has a name convention in the older design: `<role>@<thread>`, "the thread is the Director's"; supervisors may not close it; the role rule row for `@` says `self_close: no`. Nothing in the ledger records that a session is the Director's apart from the name and `thread`. | missing (as a field); compatible (as a convention) | `docs/operating/session-module.md:116`, `:804`, `:938`; `dom/session_ledger.py:93` (`thread`) |
| 3.4 | The Director can intervene in any session in the older design: `send` (Écrire), `send(urgency="now")` (Arrêter et dire), `interrupt`, `close`. ADR 0013 keeps `tell` and `stop` for callers including the console (`engine:console`). | compatible | `docs/operating/session-module.md:195`, `:877-885`; `docs/adr/0013-session-module.md:23`, `:58` |
| 3.5 | Guard: a supervisor's session never speaks as the Director (`SessionError 3`, cause `supervisor`). This is the only rule on the branch that is conditioned on the kind of the caller against the Director. | compatible | `svc/sessions.py:16-17` (docstring), `docs/adr/0013-session-module.md:58-59` (D9); `session-module.md:301` |

## 4. Supervisors: board and lane as owner

| # | Finding | Tag | Where |
|---|---|---|---|
| 4.1 | Supervisor kinds in code: `tm-<board>-<n>` (many instances), `boardmaster` (one), `dispatch-*` (role prefix, `is_supervisor`). All three collapse to `kind = "supervisor"` in the ledger. No Lane master exists in the ledger's kinds or in `is_supervisor`. | missing (lane) | `dom/session_ledger.py:24`, `:156-157`; `docs/research/supervisor-machinery.md` (main, "Vocabulary" and section 1) |
| 4.2 | The supervisor's board is not a field either. `board`/`context` columns exist, but the role name carries the board (`tm-<board>-<n>`). A task-master's scope is defined by **custody** (a registry of cards per instance, `Custody.holder`), not by the session ledger. | missing | `svc/custody.py:47`; `dom/custody.py:168-180`; `svc/supervise_verbs.py:14` (guard 6), `:209-211` |
| 4.3 | So the ownership that exists for supervision is the opposite arrow of the model: a card has a **holder** (a task-master instance) in the custody registry, while the model says the card owns sessions and the board/lane owns the supervisors. The registry is a file store outside the session ledger. | contradiction (relation direction and store) | `svc/supervise_verbs.py:209-211`; `dom/custody.py:172-180`; `docs/operating/session-module.md:784` |
| 4.4 | A task-master's reach over sessions: it can `close` and `cool` the sessions of the cards in its custody (`card-<id>`, `card-rebase-<id>`), and the Board Master can close `tm-*` sessions of retired instances and any non-permanent session outside cards. This is a rights relation based on custody and role, not on a recorded owner. | compatible (a precedent for owner-based rights); missing (as a field) | `docs/operating/session-module.md:784-785`, `:798-805` |
| 4.5 | Supervisor guard in the CLI: `session start|resume|stop|reconcile`, `mail send` and `switch improve-where` are refused (exit 3) for a `tm-*`, `boardmaster` or `dispatch-*` caller. Supervisors act through `debussy supervise`. | compatible | `cli/_session_cmd.py:25-40`; `cli/debussy.py:28-29` |
| 4.6 | The caller's role is read from run files by `supervisor_caller`, with an ancestor-process walk, and its own docstring says it is not a security boundary. ADR 0012 D6 repeats it for the whole identity. | compatible (stated limit) | `svc/switches.py:54-65`; `docs/adr/0012-session-ledger.md:68-70` |
| 4.7 | Session keeping per supervisor kind: `tm` is `fresh` and not self-closable ("la garde décide la retraite"); `boardmaster` is `resume`, permanent, never closed. | compatible | `docs/operating/session-module.md:936-937`, `:804` |

## 5. Roles of session (kind, role, name)

| # | Finding | Tag | Where |
|---|---|---|---|
| 5.1 | `KINDS = (orchestrator, supervisor, worker, builder, other)`, written once at creation by `kind_of(role, worker)` from the role string: `card-*` gives orchestrator, `build*` builder, `is_supervisor` supervisor, else worker if the role is a department worker, else other. The Director's conversations and release stage roles fall in `worker` or `other`. | compatible with "orchestrator" and "supervisor"; missing for a Director kind | `dom/session_ledger.py:24`, `:154-162` |
| 5.2 | The kind is not a stored relation to an owner type. "Orchestrator" maps to the card and "supervisor" to board/lane only by the reader's knowledge of the naming. | missing | `dom/session_ledger.py:154-162` |
| 5.3 | Name: unique among sessions not closed, a partial unique index; `tell`, `get`, `stop` take a name, a uuid, a prefix of 4+ characters or a run id. A name is called "the seed of the later persistent agent module". | compatible | `docs/adr/0013-session-module.md:33-36`; `repository/session_store.py:41` |
| 5.4 | One-shot rule (closed at run end): every role except `card-*`, `build-*`, `role@thread` and the supervisors. So the sessions that persist are exactly the ones the model gives an owner (card, board, Director), plus builders. | compatible | `docs/adr/0013-session-module.md:89-91` |
| 5.5 | The persistent "agent" (relève, closure by name) is deferred to a later ADR in both 0012 and 0013; the ledger leaves it room. | compatible | `docs/adr/0012-session-ledger.md:27-30`; `docs/adr/0013-session-module.md:83-84` |

## 6. Verbs: four on the branch, six in the plan

| # | Finding | Tag | Where |
|---|---|---|---|
| 6.1 | ADR 0013: four agent-facing verbs on `Sessions`: `tell(name, text, start=, fresh=, awaited=)`, `get`, `list`, `stop(name, reason=, drain=)`. CLI names `tell | show | list | stop` + `whoami`. | (reference) | `docs/adr/0013-session-module.md:21-23`; `svc/sessions.py:3-30` |
| 6.2 | The six verbs of the older design and of the plan are `send, read, list, interrupt, close, tend` (`Identities`). The "Plan des trois briques" artifact repeats them ("envoyer, lire, lister, interrompre, fermer, entretenir"). ADR 0013 Supersedes "the verb list of ADR 0011 D3 for the session group" and the mirror; it does not name `session-module.md`'s six verbs but D11 deletes `identities.py`, `Control` and the identity files. | contradiction (the plan's verb set versus ADR 0013's) | `docs/operating/session-module.md:269-290` (signatures, "plafond de 7 verbes"); artifact "Plan des trois briques", header of brick 1; `docs/adr/0013-session-module.md:6`, `:67-73` |
| 6.3 | Mapping facts: `send` is folded into `tell` (start, resume, queue as one act, `docs/adr/0013-session-module.md:26-31`); `read` is `get`; `list` is `list`; `close` is `stop(reason=, drain=)` (a `reason` closes; `drain=True` closes without killing); `interrupt` (stop a run, and `cool`) is not a verb in the four, `stop` signals the latest run; `tend` is the engine's pass `Tick.sweep()` (`service/session_tick.py`), not agent-facing. | compatible with the same capabilities; contradiction on the verb count and names | `docs/adr/0013-session-module.md:47-53`; `svc/sessions.py:25-30` |
| 6.4 | No verb takes or returns an owner. `tell`'s `start` options (`Start`) carry `role, cwd, model, ..., context, board, thread, items, release, dept, cloud` and no owner. `list(**context)` filters on `context, board, release, dept, thread, backend`. | missing | `svc/agent_ops.py:45-68`; `svc/sessions.py:67`, `:235-240` |
| 6.5 | `tell` derives the sender from the caller: session gives its role's voice (`taskmaster` for supervisors), engine gives `engine`, console and undeclared give `director`. | compatible | `svc/_session_core.py:810-817`; `dom/session_life.py:78-86` |
| 6.6 | Permissions: the gate by role and context (`@gated`, `permissions.json`, `card: own`) is ADR 0011 D5-D9, explicitly **later** in all three ADRs; ADR 0013 only leaves the gates "the first place". The map lists "Qui a le droit de faire quoi" as not yet specified and the permissions gate as out of scope. | compatible (not decided, not excluded) | `docs/adr/0011-debussy-cli-typer-gated.md:46-62`, `:130-134`; `docs/adr/0013-session-module.md:82-83`; `docs/adr/0012-session-ledger.md:101-104` (question 2: do ledger relations grant rights) |

## 7. Resident sessions and urgency

| # | Finding | Tag | Where |
|---|---|---|---|
| 7.1 | `session-module.md` (firm decisions 2-5, 13): a resident process per active session for roles marked `resident`; message urgency `next` (default), `later`, `now`; `now` (cut the running run) is reserved to the Director, "never a supervisor nor the engine"; supervisors only `cool` or `supervise stop`. | (reference) | `docs/operating/session-module.md:30-33`, `:41`, `:299`, `:309-310`, `:788-790` |
| 7.2 | ADR 0013 Assumption 1: resident sessions (the task-masters' FIFO, `Launch.resident`) and the urgencies `next/now/later` are **not carried** into the new module "for now"; "two of three designs drop them". If needed, they are to be added to `Start` and `tell`. The module `svc/sessions.py` has no `urgency` or `resident` word; the runner keeps `Launch.resident` and `feed` for the existing task-master. | contradiction with `session-module.md` decisions 2-5; compatible with the model, which does not mention either | `docs/adr/0013-session-module.md:79-82`; `svc/sessions.py` (no match); `repository/agent_runner.py:16-17`, `:81`, `:376` |
| 7.3 | The Director-only emergency (`now`, "Arrêter et dire", `interrupt`) therefore has no equivalent verb on the branch except `stop`; whether "stop and tell" is one act is not stated. | missing | `docs/operating/session-module.md:877-885`; `docs/adr/0013-session-module.md:23`, `:47-48` |
| 7.4 | Under ADR 0013, a message to a running session is queued until the run ends ("one batch per run"); the soft/hard gate outcomes `held` and the refusal for PAUSE, NO_BUILD, NO_IMPROVE, a closed session are the only urgency-like controls. | compatible | `docs/adr/0013-session-module.md:26-31` |
| 7.5 | Which sessions are resident (and so long-lived) in the older design: cards (`resume` + resident, R2), conversations, task-masters (`fresh` resident, in service). All are the sessions the model gives an owner. | compatible | `docs/operating/session-module.md:933`, `:936`, `:938` |

## 8. What `card` and `supervise` assume of the session

| # | Finding | Tag | Where |
|---|---|---|---|
| 8.1 | `card` assumes: one orchestrated card is run by one session `card-<id>`; its journal line signer comes from the calling session's run file (`runtime/sessions/<id>.json`); a supervisor session writes no Director line. | compatible with "the card owns its session"; contradicts ADR 0013 D11 (deletes `runtime/sessions/`) | `svc/card_journal.py:3`, `:50`, `:65-66`, `:101`; `docs/adr/0013-session-module.md:71-72` |
| 8.2 | `supervise` assumes: the caller is `GUILDERY_SESSION_ID`'s session, with role `tm-*` or `boardmaster`; the card is live; the card is in the caller's custody (task-master) or on the `self` board (Board Master); the caps are read from a ledger of acts. The "supervisor of a card" is a custody row, not a session field. | missing (board/lane to session link); compatible (supervisor identified by session) | `svc/supervise_verbs.py:8-19`, `:188`, `:209-211` |
| 8.3 | Lane master sits "between the Taskmaster (cards) and the Board Master (board)" in the glossary and is "nothing built"; the code has no Lane master role, kind or custody level. | missing | `docs/GLOSSARY.md` (main) `:62-63`; `docs/research/supervisor-machinery.md` |
| 8.4 | ADR 0013 keeps `card`, `supervise`, `incidents`, `postmortems` outside the session module (mounted as is), so no ownership of cards or supervisors is touched by PR 130. | compatible | `docs/adr/0013-session-module.md:87-88`; `cli/debussy.py:10-12`, `:50-58` |
| 8.5 | The plan's card brick says a card has "a board, at most one swim lane, a Taskmaster and possibly a parent card" and does not list sessions as part of a card. | missing (session in the card) | artifact "Plan des trois briques", brick 2 header |

## 9. Cascade, closure and who may do what

| # | Finding | Tag | Where |
|---|---|---|---|
| 9.1 | Closure is independent of any parent: `close(entry, at, by, ...)` sets `closed_at` and the closer (`closed_by`, a `Caller`); a closed session's name is free; it is never reopened (a message gets exit 3 `CLOSED`). No code closes children of a closed session; `requester_session` is indexed but unused for cascade. | missing (cascade; the map lists it as not yet specified) | `dom/session_ledger.py:165-169`; `repository/session_store.py:38`; `docs/operating/session-module.md:36-37`; #131 "Not yet specified" |
| 9.2 | ADR 0012 open question 2: "Do relations in the ledger (a child tells its parent, a parent stops its children) grant rights in the policy, or does the role alone decide? Later." | compatible (the question is open, with the parent as the relation) | `docs/adr/0012-session-ledger.md:102-104` |
| 9.3 | Who may close what today: the session itself (only its own, `drain`), the caller who knows the subject is done, a supervisor for sessions in its custody or non-permanent ones, the Director; permanent sessions (`governor`, `committee`, `compact-*`, `boardmaster`) and Director conversations are not closable by a supervisor. | compatible (the rights are role- and class-based) | `docs/operating/session-module.md:36`, `:396-406`, `:798-805` |
| 9.4 | ADR 0013 puts "the close rules" in the engine's pass (`Tick.sweep()`) without listing them; the close reasons of `session-module.md` (§4.6) are not restated in ADR 0013. | missing | `docs/adr/0013-session-module.md:50-52` |

## 10. Glossary (main)

| # | Finding | Tag | Where |
|---|---|---|---|
| 10.1 | The glossary has no entry for Session, Card, Board, Taskmaster or Board Master. Its intro says "framing, verdict, session, quota... come in later levels". The words are used inside other entries (Lane master mentions Taskmaster and Board Master; Core and Data mention sessions). | missing | `docs/GLOSSARY.md` (main) `:3`, `:10`, `:22`, `:62-63` |
| 10.2 | The Director is defined as "the human who directs an instance. He owns intent (constitution, L0-L2)": ownership appears there, of intent, not of sessions. | compatible | `docs/GLOSSARY.md` (main) `:48-49` |
| 10.3 | Context is a level in the order "board > swimlane > task master > card", and the entry says the journal's `context` field names a board. The PR's use of `context` as a card (2.4) contradicts it. | contradiction (see 2.4) | `docs/GLOSSARY.md` (main) `:74-76` |
| 10.4 | PR 130 does not edit the glossary; its vocabulary (session, run, message, kind, requester, name) is defined in ADR 0012 D1 and ADR 0013 only. | missing | `docs/adr/0012-session-ledger.md:25-30`; diff of `docs/GLOSSARY.md` between main and the branch |

## 11. What remains valid under the owner model

Facts the owner model can sit on without contradicting them:

- One ledger row per session with a single mandatory requester and a frozen record; a name unique among live sessions; ids, kinds and closure as separate facts (`dom/session_ledger.py`, `repository/session_store.py`, ADR 0012 D2-D4, ADR 0013 D3).
- The declared (not proven) identity passed by the spawner through `GUILDERY_SESSION_ID`, with the caller recorded on every run and event (ADR 0012 D5-D6; `svc/sessions.py:32-34`).
- Kinds `orchestrator` and `supervisor` already exist and are written once (`dom/session_ledger.py:24`, `:154-162`).
- The sender derived from the caller, including the guard that a supervisor cannot speak as the Director (ADR 0013 D9).
- Tell as one act with outcomes `started | resumed | queued | held` and the refusals by hard gates; reads that never write (ADR 0013 D1-D2, D6).
- The sessions that last are the ones with an owner in the model: card, supervisor, Director conversation (ADR 0013 one-shot list).
- `card`, `supervise`, `incidents`, `postmortems` are untouched by the session module, so card and board brick work is not blocked by the verbs of PR 130 (ADR 0013 lines 87-88).
- Permissions are deferred in all three ADRs and rights-by-relation is an explicit open question (ADR 0011 D5-D9; ADR 0012 question 2).

## 12. Limits of this note

- The PR is a draft at the head read; its CLI, ADRs and service disagree among themselves (section 0), so some "contradictions" are between two parts of the same draft.
- The older design (`session-module.md`) is dated 2026-11-06 and is partly superseded by ADR 0013 (2026-11-08); sentences taken from it are tagged as such.
- The plan artifact was read for the verb list and the card brick only; it is private and its content is not copied here beyond those lines.
- No count of production sessions or ledger rows was made; no test was executed.
