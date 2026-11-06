# Glossary

The words of the Guildery, in one place. Level 0: Core, Instance, Extension, Data, Deliverable, and the Console. The rest of Debussy's glossary (framing, verdict, session, quota…) comes in later levels.

Source: Debussy's `GLOSSARY.md` (commit 791c1b0), checked against this repository (`operating/layers.json`, `operating/modules.json`, `operating/instances.md`). Only labels and documents follow this glossary; code identifiers (`engine`, `module`, `bin/console`…) do not change.

## Language

**Core**:
The context-independent part of the software: what any instance needs to run (the tick, sessions, landing, quota, the event log, conversations). Today `layers.json` calls it `engine`. A core file that names the product is *neutrality debt*.
_Avoid_: Engine, kernel

**Extension**:
An optional capability that an instance enables or not. Today `operating/modules.json` lists them (`voix`, `discord`, `vpn`), each with a switch or a list of files.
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
The interface through which the Director steers an instance. There may be several implementations (the v1 and the v2); the word names the role, not a program. Ideally it holds no delivery logic and can be stopped without affecting work in progress.
_Avoid_: Dashboard, back office

**Console UI**:
The front-end of a console. In the v1 (**frozen** since 2026-11-02: no evolution, to be unplugged; evolutions go to the v2), `bridge/console/` (27k lines).

**Console server**:
The back-end of the v1 console, `bin/console` (8.4k lines). It serves the UI and also holds logic that is not interface (see *Where the console server overreaches*).

**Console gateway**:
The module of the core through which a console reads the state of an instance and sends it commands: a snapshot, a stream of snapshots, a command. The v2 console speaks only to it. The v1 has none.
_Avoid_: API, backend

**Channel**:
A means of communication between the Director and an instance. The console is a channel (`channel: console`), Discord is a channel (an extension). Both carry the Director's decisions; the console is where decisions are taken with the whole context in view.

**Director**:
The human who directs an instance. He owns intent (constitution, L0–L2).

**Release**:
A release of the *product*: a branch `release/x.y.z` of the product's repository with its own circuit (grill, review, straightening, gates). Not a version of the Core. Debussy's glossary uses « release » for a built version of its core; here that is an **engine version**.

**Go en réserve**:
A Go the Director has given on an orchestrated card that the tick has not yet told to its orchestrator session, because the *Mode présence* switch of the board is on (`card_focus` in `operating/workers.json`). While it is on, the framing and the validation go first and the Go waits; once it is turned off, the next pass tells it. A Go already told before the switch is not held, and a build under way carries on. The console shows « N Go en réserve » next to the switch.
_Avoid_: Go suspended, Go queued (the spawn queue is another thing: it waits for a place in the pool)

## Where things go

The map is `operating/layers.json` (`bin/lib/layers.py classify <path>`). The right column is the proposed reading; the left is today's map. Nothing is moved by this glossary.

| Path | Today | Proposed | Why |
|---|---|---|---|
| `bin/` spine (tick, guildery, land, usage, observe, converse, conversation, compact, notify, doctor, test…) | engine | **Core** | what any instance needs |
| `bin/` release train (grill, release-*, straighten, sweep, publish, sync, push, ci-prep, pr-*, auto-merge, build, stack*, verify, serve-demo, tls) and `bin/lib/release_*.py`, `production.py`, `verify_queue.py` | engine | **Extension** (« release-train ») | about 5.7k lines tied to the product's release branches and GitHub; not needed to run an instance |
| `bin/voice`, `bin/responder`, `bin/notify`, `bin/lib/remote.py`, `bin/tls`, `bin/serve-demo` | module | **Extension** | as `modules.json` |
| `bin/console`, `bridge/console/` | engine | **Console server**, **Console UI** (v1) | to be split, see below |
| `tests/`, `ops/`, `AGENTS.md`, `GLOSSARY.md` | engine | **Core** | |
| `guildery.conf` | engine (mixed) | **Core** defaults + **Instance** values | the product's checkout and repo, `PRODUCT_*`, the Discord channel |
| `departments/<id>/charter.md`, `departments/roster.json`, `constitution.md`, `norms/` | instance | **Instance** | |
| `operating/pipeline.json`, `workflows.json`, `modules.json`, `improvement-themes.json`, `grill-calibration.md` | instance | **Instance** | |
| `operating/prompts/` shaped for the product (`builder`, `shaper`, `video`, and the engine prompts with the product written in) | mixed | **Instance** around a generic Core prompt | the engine keeps a generic one when the slice moves them |
| `operating/release-priorities.json`, `release-summaries.json`, `release-moves.json`, `release-notes-ok.json`, `auto-mode.json` | instance / engine | **Data** | written by `bin/console` or `bin/grill` while running |
| `operating/routines.json` | instance | **Instance** (catalogue) + **Data** (the Director's settings) | mixed, to split |
| `departments/{data,tech,product,design}/*` reports, audits, plans, prototypes | instance | **Deliverable** | the result of a department's work |
| `departments/product/roadmap.md` | instance | **Deliverable** (living) | Product's own document |
| `memory/decisions/` | instance (mixed) | **Core** (founding choices 0001–0005, 0009) and **Deliverable** (the Director's decisions) | to split by record |
| `memory/decisions/registre-violations.md` | instance | **Deliverable** (to confirm) | a legal register |
| `memory/log/`, `memory/journal/`, `runtime/`, `bridge/{inbox,outbox,asks.md,conversations,…}`, `operating/ledger/` | data | **Data** | |

## Where the console server overreaches

`bin/console` is not only a console: besides serving the UI and reading state, it
- follows a release's gates after its merge (`refresh_gates`);
- generates release summaries with an LLM and writes them to `release-summaries.json`;
- opens and closes Dependabot lots;
- writes `release-priorities.json` and `routines.json`;
- runs authentication, voice, push notifications and the installation of an instance.

What is not interface leaves to the Core or to an extension when the gateway exists. The tick does not depend on the console; the console depends on files the tick writes.

## What this glossary changes in the repository

Needed to land it:
- `GLOSSARY.md` is added to the engine paths of `operating/layers.json` (every tracked file must be classified, `tests/test_layers.py`).

Proposed, not done:
- `layers.json` gains a `deliverable` layer and `data` stops meaning « git-ignored » (`tests/test_layers.py` requires it today).
- `modules.json` gains `release-train` once its files are listed.
- `guildery.conf` splits into core defaults and instance values.
