# Glossary

The words of the Guildery, in one place. Level 0: Core, Instance, Extension, Data, Deliverable, and the Console. The rest of Debussy's glossary (framing, verdict, session, quota…) comes in later levels.

Source: Debussy's `docs/GLOSSARY.md` (commit 791c1b0), checked against this repository (`core/etc/layers.json`, `core/etc/modules.json`, `docs/operating/instances.md`). Only labels and documents follow this glossary; code identifiers (`engine`, `module`, `bin/console`…) do not change.

## Language

**Core**:
The context-independent part of the software: what any instance needs to run (the tick, sessions, landing, quota, the event log, conversations). Today `layers.json` calls it `engine`. A core file that names the product is *neutrality debt*.
_Avoid_: Engine, kernel

**Brick**:
A capability of the core with its own words, rules and memory, that the Director names as one thing: *Session* today, *Card* and *Board* next. Every instance has every brick; it is not optional (that is an *Extension*). French: *brique*.
_Avoid_: Module (a design word for any interface and its implementation), feature, plugin, domain (one brick is not the whole domain)

**Ledger**:
The single record Debussy keeps of what happened in every brick (sessions and their runs, what was told, the trail of who did what; later cards and boards) and the authority on it. A brick owns its part; the bricks' parts may refer to one another. French: *registre*.
_Avoid_: Database, store, state

**Extension**:
An optional capability that an instance enables or not. Today `core/etc/modules.json` lists them (`voix`, `vpn`, `gestion-horaires`), each with a switch or a list of files and a `contract` key (6 verbs, `docs/operating/extensions.md`; nothing live reads it yet). Two off-levels: *non activée* (its word is in `MODULES_OFF`, only `guildery.conf` lights it) and *coupée* (its flag file is set, the console lifts it).
_Avoid_: Module, plugin, integration

**Instance**:
What configures the core for one context so that the same behaviour can be reproduced: departments and their charters, the constitution, the norms, the prompts shaped for the product, the pipeline and workflows, the extensions it enables. It is *versioned*, and it may be edited by the instance itself (a norm a department stewards is instance). The Guildery is the instance for Inklyne.
_Avoid_: Deployment, project, fork

**Data**:
The operating state of an instance: what it needs in order to keep running and to remember. The event log, sessions, the bridge (inbox, outbox, asks, conversations), the memory, quotas and ledgers, and the settings the running system writes in place (`release-priorities.json`, `release-summaries.json`, `release-moves.json`, `release-notes-ok.json`). Whether git versions it is a storage choice, not what makes it Data.
Test: if it is lost, the instance can rebuild itself, with a gap in its memory.
_Avoid_: State (use it for one snapshot of Data), runtime

**Deliverable**:
What an instance produces for the Director or for the product: a report, an audit, a plan, a prototype, a decision record, a PR. It is kept because it is the result of the work, and it is versioned. A department's report is a Deliverable, not Data.
Test: if it is lost, the instance still runs but the work is lost.
_Avoid_: Output, artifact (reserved for the console v2 artifact store)

**Console**:
The interface through which the Director steers an instance. There may be several implementations (today the v2, `core/console2/`; the v1, `bin/console`, is retired); the word names the role, not a program. Ideally it holds no delivery logic and can be stopped without affecting work in progress.
_Avoid_: Dashboard, back office

**Console UI**:
The front-end of a console: the v2's Nuxt app, `core/console2/app/` (the v1's `bridge/console/` was frozen on 2026-11-02 and removed on 2026-11-06).

**Console server**:
The back-end of a console: the v2's Nuxt server, `core/console2/server/` (login, CSRF, relays), in front of the gateway. The v1's was `bin/console`, which also held logic that was not interface (see *Where the console server overreached*).

**Console gateway**:
The module of the core through which a console reads the state of an instance and sends it commands: a snapshot, a stream of snapshots, a command. The v2 console speaks only to it (the v1 had none).
_Avoid_: API, backend

**Channel**:
A means of communication between the Director and an instance. The console is the channel (`channel: console`); Web Push (`bin/notify`, `bin/push`) only tells him something is waiting there. Decisions are taken in the console, with the whole context in view.

**Director**:
The human who directs an instance. He owns intent (constitution, L0–L2).

**Session**:
A thread of conversation with an agent, as close as possible to a Claude Code session (same context from one turn to the next). It has a name, unique among the sessions not archived, a role, a fixed **owner** (Board, Card, Director, Session or `external`) and a *requester* (who asked for it). It chains *runs* (a run is a process launched to handle a batch of messages; internal, visible through `get`). It is *active* (a run is going) or *at rest*, and can always be woken by a message, even archived: *archiving* takes it out of the default lists and frees its name, nothing more. Verbs: `tell` (speak to it; starts, wakes or queues it by state; creating one is a `tell` with start options, the owner among them, given at creation only), `get`, `list`, `stop` (interrupt the current run), `archive`.

**Owner**:
Who a session works for: a Board, a Card, the Director, another Session, or `external` (a session started outside the model: nothing is told to its owner). Mandatory, unique, fixed at creation (#134); a board owns its cards and supervisors, a card its orchestrator, a session the sessions it starts unless it names another owner. The Director may write to and stop any session; it never changes the owner.
_Avoid_: Parent, holder

**Requester**:
Who asked for a session (the Director, a session, the engine): a fact of the trail, distinct from the owner.

**Role**:
What a session does. Today free text given at creation; the *Agent* brick (to come) will define it as a role over a scope, for example the orchestrator of a card.

**Card**:
An abstract object of the core that carries a piece of work: a **journal** (an ordered, append-only list of typed events, the only truth), a current **state** (a word the core stores without understanding it), typed **artifacts** (append-only: a name, a type, an author; a new version is added, none is rewritten; the diff and the repository are one, a reference to a repository), one fixed **board**, at most one fixed parent (two levels at most), and the sessions it owns. The core does not know what a state means: the **board**, defined at the instance level, declares the possible states, the artifact types and, for each state, entry conditions (an artifact of a type is present, a verdict was given by a given author, all the children are in a given state, a journal event exists, combined by AND/OR). A card only moves to a state its board declares and whose conditions hold. Its supervisor is a replaceable fact of the journal, not a field.

**Release**:
A release of the *product*: a branch `release/x.y.z` of the product's repository with its own circuit (grill, review, straightening, gates). Not a version of the Core. Debussy's glossary uses « release » for a built version of its core; here that is an **engine version**.

**Lane**:
A body of work on one board that has its own coherence and gates: a *release* or a big *feature* coordinating several subjects. It is not a loose set of cards. The Director opens it and sets its scope (a statement and its cards); the Board Master may open one only when the Director asks. A lane has a stable id independent of any version, a free title, a kind (`release` or `feature`), and the states `incepted → scoped → designed → active → validated → merged | abandoned`, plus a *paused* flag that is not a state. Each state is entered when everything of the previous stage is validated: *incepted* (the lane exists, its scope is not agreed), *scoped* (every scope decision validated), *designed* (wayfinding and grilling done, the Director's intent understood), *active* (planning, implementation, review and proof, which are the cards' business), *validated* (all the work validated), *merged* (every card merged into the lane branch and the lane branch landed on its destination). A card is in at most one lane (lane-less cards are normal), and a lane belongs to exactly one board. A feature lane has a *destination*: the trunk, or one release lane (one level only); a release lane has none. A release lane carries a stable bump kind (major, minor, patch); its version is derived from the order of the lanes and recomputes when that order changes, and is final only once merged. Same thing as what the domain-model work called a swim lane.
_Avoid_: Swim lane; do not confuse with the card DAG roles (`card_dag.LANES`), which are another thing.

**Lane branch**:
The single branch of a lane's work in the board's repository, `lane/<slug>`, never renamed (it carries no version). It is cut from the lane's destination when the lane becomes active; the cards of the lane are merged into it by the Lane master once validated, and the lane is merged when it has landed on its destination.
_Avoid_: Release branch (a release lane's branch is not named after its version)

**Lane master**:
The supervisor of a lane: it makes sure the lane advances and judges and coordinates its cards, and proposes scope changes to the Director through an ask without ever editing the scope itself. It sits between the Taskmaster (cards) and the Board Master (board) in the ladder of supervisors; all of them talk to the Director, and the Director to them.
_Avoid_: Release manager

**Proof set**:
The proofs a card must bring to be validated: those its framing asks for, as the Director may edit them before validation (waive one with a reason, or add one). Complete when every required, non-waived proof is produced. Closed once the card is validated. Each proof type has a comparator that tells whether a re-produced proof moved.
_Avoid_: Evidence list

**Verdict**:
The Director's validation or refusal of a card, one per card, written from the card page or the lane view alike. Kept while a re-check of the card's proofs finds none moved; cleared when one moved. A refusal carries a reason and sends the card back to its Taskmaster.
_Avoid_: Approval, review (a second review at the lane gate does not exist)

**Context**:
A level of configuration that a more specific level inherits and may override downward. The new sense (design `departments/ops/swimlanes.md`, proposal 2026-11-06-d19, nothing built yet): board > swimlane > task master > card, each level inheriting from the wider and overriding downward, as the `roles` block of a board already resolves inherited / overridden / disabled (`core/src/guildery/domain/role_settings.py`). The older uses stay as they are: a board's `contexts/<id>.json` file (« the context of a board »; the journal's `context` field names that board, `''` being self), and the *production context* cards (`core/prompts/orchestrator-context.md` overlays the card prompt for a board that has a context).
_Avoid_: Using « context » alone for a swimlane or for a board's file: say which level.

**Swimlane**:
A context between a board and its task masters: it carries themes, a budget and a delivery branch `release/x.y.z`, and is opened and closed with its release. A board has one or several (self: one, implicit, to be confirmed by the Director; Inklyne: one per release in flight). A swimlane master prepares its scope, budget and grouped phases; the Director validates each of its four gates (scope, grouped framing, construction, landing), and the merge of the delivery branch stays his, by hand. Not a department. Not built: the word is the design's, the UI word (swimlane or *couloir*) is a later Director call.
_Avoid_: Lane (taken twice in the code: `lanesOf` / `phaseLanesOf` in `core/console2/app/utils/boardModel.ts` are theme and phase groups of cards, and `LANES` in `core/src/guildery/domain/card_dag.py` are a card's sub-agent lanes, none of them a swimlane), Release for the lane itself (a Release is the product's branch; a swimlane is the context that carries it)

## Where things go

The map is `core/etc/layers.json` (`bin/lib/layers.py classify <path>`). The right column is the proposed reading; the left is today's map. Nothing is moved by this glossary.

| Path | Today | Proposed | Why |
|---|---|---|---|
| `bin/` spine (tick, guildery, land, usage, observe, converse, conversation, compact, notify, doctor, test…) | engine | **Core** | what any instance needs |
| `bin/` release train (grill, release-*, straighten, sweep, publish, sync, push, ci-prep, pr-*, auto-merge, build, stack*, verify, serve-demo, tls) and `bin/lib/release_*.py`, `production.py`, `verify_queue.py` | engine | **Extension** (« release-train ») | about 5.7k lines tied to the product's release branches and GitHub; not needed to run an instance |
| `bin/voice`, `bin/tls`, `bin/serve-demo` | module | **Extension** | as `modules.json` |
| `core/console2/`, `bin/console2`, `bin/gateway` | engine | **Console server**, **Console UI**, **Console gateway** | the v1 (`bin/console`, `bridge/console/`) is retired |
| `core/tests/`, `core/ops/`, `AGENTS.md`, `docs/GLOSSARY.md` | engine | **Core** | |
| `guildery.conf` | engine (mixed) | **Core** defaults + **Instance** values | the product's checkout and repo, `PRODUCT_*` |
| `instance/guildery/departments/<id>/charter.md`, `instance/guildery/departments/roster.json`, `instance/guildery/constitution.md`, `instance/guildery/norms/` | instance | **Instance** | |
| `core/etc/pipeline.json`, `workflows.json`, `modules.json`, `improvement-themes.json`, `grill-calibration.md` | instance | **Instance** | |
| `core/prompts/` shaped for the product (`builder`, `shaper`, `video`, and the engine prompts with the product written in) | mixed | **Instance** around a generic Core prompt | the engine keeps a generic one when the slice moves them |
| `instance/guildery/operating/release-priorities.json`, `release-summaries.json`, `release-moves.json`, `release-notes-ok.json`, `auto-mode.json` | instance / engine | **Data** | written while running (the console's gateway, `bin/grill`) |
| `core/etc/routines.json` | instance | **Instance** (catalogue) + **Data** (the Director's settings) | mixed, to split |
| `instance/guildery/departments/{data,tech,product,design}/*` reports, audits, plans, prototypes | instance | **Deliverable** | the result of a department's work |
| `instance/guildery/departments/product/roadmap.md` | instance | **Deliverable** (living) | Product's own document |
| `docs/adr/` | instance (mixed) | **Core** (founding choices 0001–0005, 0009) and **Deliverable** (the Director's decisions) | to split by record |
| `docs/adr/registre-violations.md` | instance | **Deliverable** (to confirm) | a legal register |
| `memory/log/`, `memory/journal/`, `runtime/`, `bridge/{inbox,outbox,asks.md,conversations,…}`, `operating/ledger/` | data | **Data** | |

## Where the console server overreached

The v1's `bin/console` (retired 2026-11-06) was not only a console: besides serving the UI and reading state, it
- follows a release's gates after its merge (`refresh_gates`);
- generates release summaries with an LLM and writes them to `release-summaries.json`;
- opens and closes Dependabot lots;
- writes `release-priorities.json` and `routines.json`;
- runs authentication, voice, push notifications and the installation of an instance.

What was not interface left to the Core (the gateway's loops, `guildery.service`) or to an extension. The tick does not depend on the console; the console depends on files the tick writes.

## What this glossary changes in the repository

Needed to land it:
- `docs/GLOSSARY.md` is added to the engine paths of `core/etc/layers.json` (every tracked file must be classified, `core/tests/test_layers.py`).

Proposed, not done:
- `layers.json` gains a `deliverable` layer and `data` stops meaning « git-ignored » (`core/tests/test_layers.py` requires it today).
- `modules.json` gains `release-train` once its files are listed.
- `guildery.conf` splits into core defaults and instance values.
