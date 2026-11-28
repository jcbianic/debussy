# Debussy

Debussy lets one Director, or a few peers, get a lot of work done by agents without losing control of it. These are its words; the
code, the commands and the console speak them. Each word is defined in a sentence or two: how it works is in the ADRs.

## Language

### Debussy as a whole

**Director**:
A person who directs Debussy: they own the intent and take the decisions, known by their login. Debussy takes as a Director whoever
opened the hub's door, at the console or at a terminal outside any session, as declared, never proven (ADR 0018, 0027). French: *Directeur*.
_Avoid_: User, operator, admin

**Peer**:
Another Director of the same instance: peers are equal, and each may take any decision, answer any question and transfer any card.
French: *pair*.
_Avoid_: Co-director, colleague, partner, party

**Core**:
What every instance runs, whatever its context: the domain, made of bricks and modules, and the edges that serve it.
_Avoid_: Engine (an actor), platform

**Brick**:
A part of the domain with its own words, rules and share of the ledger, that the Director names as one thing: *Session*, *Agent*,
*Board*, *Card*, *Host*, *Queue* and *Account*. Every instance has every brick. French: *brique*.
_Avoid_: Module, feature, plugin

**Module** (of the domain):
A part of the domain that is not a brick: it has its words and rules but no command, route or console page of its own, and the bricks
reach it through its interface alone (Artifact, Cycle, Git, Ids, Instance, Journal, Library, Runtime, Worksite). French: *module*.
_Avoid_: Brick, helper

**Edge**:
A way into the domain that holds no rule of its own: the command line, the **gateway** (the HTTP edge the console speaks to) and the
console.
_Avoid_: Layer, front end, API, backend

**Console**:
The screen through which the Directors see and steer Debussy: it decides nothing, it shows what the gateway gives and passes on what
they do. French: *console*.
_Avoid_: Dashboard, back office, UI

**Ledger**:
The single record of what happened in every brick, and the authority on it, held by the hub; each table in it belongs to one brick or
one module. French: *registre*.
_Avoid_: Database, store, state

**Data**:
What a running Debussy keeps on a host to go on and to remember (the ledger, the files of its runs, the clones), never versioned: if it
is lost, Debussy starts again with a gap in its memory. French: *données*.
_Avoid_: State, runtime

**Engine**:
Debussy acting on its own account rather than for a person: its pass, or an extension acting in its name, always at the hub.
French: *moteur*.
_Avoid_: Core, system, bot

**Pass**:
The engine's round over every brick, repeated on its own: it settles the runs that ended and delivers what was held. French: *passe*.
_Avoid_: Tick, tend

**Extension**:
An optional capability an instance declares and turns on or off: it names the core, the core never names it, and removing it leaves
Debussy whole (ADR 0057). French: *extension*.
_Avoid_: Module, plugin, integration

**Instance**:
What configures Debussy for one context so that its behaviour can be reproduced: a repository of its own, versioned, holding its
definition, its boards, its agents and its library, which may edit itself. Its Data live outside that repository and change through
Debussy only (ADR 0015). French: *instance*.
_Avoid_: Deployment, project, fork

**Product**:
The repository an instance moves forward, the one its sessions work on and deliver to: one per instance, and not the instance's own
repository. French: *produit*.
_Avoid_: Target, project, codebase

**Runtime**:
The Debussy that runs for an instance on a host: the version the instance **pins**, its channel, and its own start, restart, update
and rollback (ADR 0064). The pin is Debussy's own version alone. French: *runtime*, *épingle*.
_Avoid_: Installation, deployment, engine, harness

**Channel**:
Which tags of Debussy a runtime takes: `stable`, the published versions alone, or `nightly`, the **nightlies** too, pre-versions
tagged on the way to the next one and never moved (ADR 0015). French: *canal*, *nightly*.
_Avoid_: Track, ring, snapshot, release candidate

**Launcher**:
The `debussy` that the work Debussy launches for an agent finds first on its PATH: it reaches the instance for the agent, while the
code the agent builds carries no context of the instance (ADR 0075). French: *lanceur*.
_Avoid_: Shim, wrapper, alias

**Git**:
The module that holds what Debussy still asks of git and GitHub itself: the issues a card is armed from, a pull request's state, a
branch's diff and Debussy's own versions. Everything else of git is the agents' (ADR 0063).
_Avoid_: VCS, forge

### Hub and ateliers

The words of the multi-Director mode (card 219): they name the target, and not all of it is in the code yet.

**Hub**:
The one Debussy that holds an instance's ledger, runs the engine's pass and serves its gateway and console: nothing runs while it is
out of reach. It has an atelier of its own for the work no Director carries, such as the stewards and the routines. French: *siège*.
_Avoid_: Server, seat, headquarters, host (a machine)

**Atelier**:
A Debussy on a Director's machine, or the hub's own, that runs the runs the hub gives it and reports them back: it keeps no ledger and
decides nothing. A session runs on one atelier, fixed at its birth. French: *atelier*.
_Avoid_: Workshop (too close to Worksite), worker, node, client

**Absent**:
Said of an atelier the hub has heard nothing from for longer than it allows: its work waits, and past that delay its runs that were
going are lost, for good. French: *absent*.
_Avoid_: Offline, down, dead

**Transfer**:
Giving a card to another Director, or to none, so that its next sessions run on another atelier; no session moves. French: *transfert*.
_Avoid_: Relief, handover, move, migration

**Card's Director**:
The Director a card is addressed to: its waits count in their « À vous » and its work runs on their atelier. A card born of no Director
has none until one takes it. French: *Directeur de la carte*.
_Avoid_: Owner, assignee, requester

**Stale**:
Said of a Director's act on a card that changed since they read it (a peer acted, a new deposit came): it is refused, nothing is
written, and they read again. French: *périmé*.
_Avoid_: Conflict, outdated, late

### Sessions

**Session**:
A conversation with an agent, as close as possible to a Claude Code session: the same context from one run to the next, addressed by its
**name**, unique among the sessions not archived. It is *active* while a run goes, *at rest* otherwise, and a message can always wake
it, even archived. French: *session*.
_Avoid_: Thread, agent, conversation thread

**Run**:
One execution of a session, which handles a batch of messages; the runs of a session are numbered from one. French: *run*.
_Avoid_: Job, task, turn (an exchange inside a run)

**Message**:
Something told to a session, kept until a run reads it, with its **attachments**: files sent with a text, which carry no type and are no
artifact. French: *message*, *pièce jointe*.
_Avoid_: Prompt, mail

**Owner**:
Who a session or an assignment works for, one and only one, fixed at its birth: a Director, another session, an assignment, or
something of a brick above (a card, a board), which the brick below keeps as an opaque key and never reads (ADR 0016). French: *propriétaire*.
_Avoid_: Parent, holder, creator, requester

**Requester**:
Who asked for a session or one of its runs (a Director, a session, the engine): a fact kept for the record, distinct from the owner.
French: *demandeur*.
_Avoid_: Owner, author

**Caller**:
Who asks for an act (a Director, a session or the engine), as declared, never proven: a right that rests on it guards an honest party
against a mistake, never Debussy against a party that lies (ADR 0018). French: *appelant*.
_Avoid_: User, identity

**Party**:
Anyone a session or a card deals with (an owner, a requester, a sender, the **actor** of a journal's line, the agents and Directors of
a card), shown everywhere by its **key**, which links follow, and by a name for a person. A session's key is its id, never its name,
which archiving frees. French: *partie*.
_Avoid_: Participant, entity

**Sub-session**:
A session whose owner is another session, which is told when one of its runs ends. A session with its sub-sessions, and theirs, is its
**tree**. French: *sous-session*.
_Avoid_: Subagent (Claude Code's), child, worker

**Trace**:
What a session's runs did, read from what its harness reported: what they said, the tools they called, the files changed, how full the
context is. It is read apart, because it costs more. French: *trace*.
_Avoid_: Log, history, telemetry

**Tell**:
The one act of speaking to a session: it starts it, resumes it, queues the message while a run goes, or holds it while a soft gate
objects. French: *dire*.
_Avoid_: Send, spawn, resume

**Stop**:
Interrupting a session's current run; the session stays and can be told again. French: *arrêter*.
_Avoid_: Kill, interrupt, close

**Archive**:
Taking a session or a card out of the default lists, never deleting it: a message wakes an archived session, and an archived card keeps
its journal and may be **unarchived**. French: *archiver*, *désarchiver*.
_Avoid_: Close, delete, remove, restore

**Gate**:
A check before a run starts: a **hard gate** refuses, and nothing starts; a **soft gate** holds the message, which the pass delivers
once the gate opens. French: *barrière*.
_Avoid_: Guard, lock

**Pause**:
A hold the Director sets and lifts, each on its own: a host's refuses every new run, a board's or a state's starts no new card there,
the queue's holds its line, and a card's puts it aside (*frozen*, in the console). French: *pause*, *gelée*.
_Avoid_: Freeze (but for a card), maintenance mode

**Capacity**:
How much may work at once: the runs on a host, the cards on a board or at a state. A full capacity is a soft gate, and lowering it stops
nothing. French: *capacité*.
_Avoid_: Pool, slots, WIP, limit, quota

**Budget**:
The dollars the runs of the instance may cost over a sliding period: once spent, a message that would start a run is held until the
budget is raised or the period empties (ADR 0049). French: *budget*.
_Avoid_: Quota (the account's), spend cap

**Priority**:
The order in which the sessions waiting for a place are served, as the instance declares it: by kind of post, then board, then state,
then age. It interrupts no run (ADR 0038). French: *priorité*.
_Avoid_: Rank, preemption

**Harness**:
The agent CLI a session runs on (Claude Code, Mistral Vibe), fixed at its birth from its agent's file (ADR 0090). French: *harnais*.
_Avoid_: Runtime, provider, engine

**Connector**:
An MCP server the instance defines and an agent may be given (ADR 0098). French: *connecteur*.
_Avoid_: Plugin, tool

**Account**:
The account a harness's CLI runs under on an atelier, which Debussy shows with its **quota** (the share used of each rate-limit window)
and its history, and keeps no token of. The instance may name an **expected account**: another one logged in is a warning, never a gate
(ADR 0020). French: *compte*.
_Avoid_: User, login, profile

**Pacing**:
What the Director asks of the quota: `burn`, nothing held back, or `target`, where a window used faster than its time elapses (its
**pace**) holds the messages that would start a run (ADR 0085). French: *mode de consommation*, *rythme*.
_Avoid_: Throttle, rate

### Agents

**Agent**:
An identity the instance declares, one file each: its instructions, its permissions (its skills, the tools it has and never has), its
harness, model and effort, and its department. The core declares none; a **post** names it, and it keeps no memory from one assignment
to another (ADR 0042, 0067). French: *agent*.
_Avoid_: Role (the former word), worker, bot, subagent (Claude Code's)

**Persona**:
Who plays an agent: a name, a face (an **avatar**) and a personality, one file of the instance. Which persona plays which agent is the
instance's **distribution** (ADR 0096). French: *persona*, *distribution*.
_Avoid_: Role, character, profile, casting

**Agent template**:
A model of an agent's file that Debussy carries and the instance **pulls** into an agent of its own: once copied, the file is the
agent's alone, and keeps the template's word only as its provenance. French: *template d'agent*, *tirer*.
_Avoid_: Default agent, built-in agent, blueprint, preset

**Generic agent**:
The agent a post gets when no file declares its agent: no instruction, every tool. The instance's attention says which template to pull.
French: *agent générique*.
_Avoid_: Bare agent, default agent

**Instruction**:
What an agent is told to do and the commands that do it, which live in its file alone: a message of the core carries data and
**pointers** (where to read), never an instruction (ADR 0017). French: *consigne*, *pointeur*.
_Avoid_: Prompt, rule

**Library**:
What the instance owes to the outside: the **sources** it plugs in (Git repositories that offer skills, agents, personas, avatars,
boards, palettes) and what it **pulled** from them, each line at the version it was pulled at. The Director reads and applies their
updates (ADR 0077, 0093). French: *bibliothèque*, *source*, *tirer*.
_Avoid_: Registry, lockfile, pin (Debussy's own version)

**Post**:
A kind of post held for a scope by one agent, with its **brief**: a steward of the instance, a board, a state or a watch, or the handler
of a card type. Every assignment it gives is its agent's (ADR 0042, 0074). French: *poste*.
_Avoid_: Role, seat, slot, position, function (the former word)

**Steward**:
The post that watches over a scope: the **Instance Steward** (the whole instance), a **Board Steward** (a board, whose file it writes and
keeps), a **Stage Steward** (told each card that enters its state) and a **Task Steward** (told of its board's stalled cards). A steward
moves no card and holds none back, and is relieved at its threshold (ADR 0074). French: *steward*.
_Avoid_: Master (the former word, ADR 0074), supervisor, taskmaster, watcher

**Handler**:
The assignment a card owns to move it forward, given by the post its card type declares: it delegates the work, deposits the artifacts,
asks for the decisions, says the progress and moves the card. It is never relieved: at its threshold, the same agent starts a new
session (ADR 0073). French: *handler*.
_Avoid_: Orchestrator (the former word, ADR 0073), card session, worker, taskmaster

**Brief**:
The work to do, told to an agent at the start of an assignment: a post's, in its board's words, a card's, written by the Director, or a
delegation's text (ADR 0067). French: *brief*.
_Avoid_: Complement, guide, instructions (the agent's)

**Team**:
The agents of a board: the **holders** of its posts, the Board Steward's first (its **head**), then the **recruits** its file lists
without a post. A recruit gives no right: the post does (ADR 0079). French: *équipe*, *titulaire*, *recrue*.
_Avoid_: Member, assigned

**Department**:
A label an agent bears, which groups the organisation for the Director and gives no rank and no right (ADR 0071). French: *département*.
_Avoid_: Team, division, board

**Document** (of an agent):
A file the instance gives one agent to keep: that **keeper** alone writes it, the others ask it for a change, and the Director reads and
edits it on the agent's page (ADR 0068). French: *document*, *gardien*.
_Avoid_: Artifact (a card's), owner, lock

**Assignment**:
An agent given to an owner, played by sessions: a card's handler, a steward's relief, a delegation, a conversation of the Director. It
carries nothing from one owner to another; its **current session** is its newest not archived. French: *affectation*, *mission* in the console.
_Avoid_: Agent, session, job

**Hand**:
Whose turn it is in a conversation: the Director's, the agent's, held by a gate, failed, idle or closed. French: *la main*.
_Avoid_: Turn, awaits

**Delegation**:
An assignment whose owner is another assignment: an agent gives part of its work to another, not already in its chain of owners, and is
told when a run of it ends (ADR 0071). An agent's **partners** are those it delegates to and those that delegate to it. French: *délégation*.
_Avoid_: Sub-agent, sub-session, child, helper

**Relief**:
An assignment of a steward's post, which holds it until its context reaches the threshold; then it writes its **handover** in its
owner's journal, and a new relief takes the post. French: *relève*, *passation*.
_Avoid_: Shift, rotation, term, transfer

**Threshold**:
How full a session's context may get before its assignment is relieved or starts a new session, as a share of its model's window.
French: *seuil*.
_Avoid_: Limit, quota, capacity

**Version** (of an agent):
What an agent was when an assignment was born, its instructions and its permissions: the assignments of one version are counted and
costed together, and its persona, model and effort make none (ADR 0042). French: *version d'un agent*.
_Avoid_: Revision, release

### Ids and names

**Ids**:
The module that issues the ids of boards and agents and keeps their registry: an **issued id** is six Crockford characters (`k7m2qx`),
drawn by Debussy, never chosen nor typed, and it never changes (ADR 0076). French: *id émis*.
_Avoid_: Slug, handle, key (a party's), uuid

**Name**:
What a board or an agent is called for a person to read, the only thing that is renamed: the console shows it, never the issued id,
and nothing is deduced from it. French: *nom*.
_Avoid_: Id, label, title

### Cards

**Card**:
A piece of work that will be delivered: what is asked (a title, a brief), its board, its type, its state, its journal and its artifacts,
addressed by its number. What it means is its board's, and it is never destroyed, only archived. French: *carte*.
_Avoid_: Ticket, task, issue

**Card type**:
What a card carries and where it goes, declared by its board: its path, its artifacts, its decisions, the kinds of its journal's lines
and its handler. Framing may change it. French: *type de carte*.
_Avoid_: Template, kind, category, label

**Path**:
The states of its board a card type goes through, in the board's order. French: *chemin*.
_Avoid_: Workflow, flow

**State**:
The one word a card is at, which the core stores without understanding it: which states exist and what it takes to enter one are its
board's. French: *état*.
_Avoid_: Stage (a course's), step, column, status (a session's)

**End state**:
A state its board marks as the end of a card's work, with its **outcome**. French: *état de fin*.
_Avoid_: Terminal, final

**Outcome**:
How something ended: a card at an end state, a *success* or a *failure*; a conversation the Director closed, *done* or *dropped*.
French: *issue*.
_Avoid_: Result, resolution, status

**Move**:
A card's change of state, made by its handler: its board never refuses it, it admits it or the card is **stray**. French: *déplacement*.
_Avoid_: Transition

**Stray**:
A card whose place its board does not admit, because it entered a state it may not or its board changed; an agent is told, and puts it
back on its path. French: *égarée*.
_Avoid_: Invalid, blocked, lost

**Condition**:
What must hold for its board to admit a card at a state: an artifact deposited, a decision green and fresh, or what the Director
demanded deposited. French: *condition*.
_Avoid_: Guard, rule, gate (a session's)

**Decision**:
What a Director chooses about a card among the options its card type declares; an agent asks for it, never takes it. It is **green**
when its option opens a condition, and **fresh** when it comes after the last deposit of what it judges. French: *décision*.
_Avoid_: Verdict, go, approval, vote

**Demand**:
What the Director asks for a step ahead of a card: the artifacts they want deposited before it may enter that state, each required or
optional (ADR 0044). French: *demande d'artefacts*.
_Avoid_: Request, requirement, order

**Artifact**:
A file or a link deposited on a card, of a type its card type declares, appended and never rewritten; a decision closes its version.
Its type's **form** says how it is shown and answered: a file, a link, a questionnaire, captures, a prototype, a DAG or a server.
French: *artefact*, *dépôt*.
_Avoid_: Attachment (a message's), deliverable, proof

**Questionnaire**:
An artifact of questions the handler puts to the Director, each with its options and the one it recommends: the Director answers each,
and the verdict waits for the last answer. French: *questionnaire*.
_Avoid_: Form, survey, poll

**Captures**:
An artifact of screenshots, each said by its key, its side (before or after) and the commit it was taken at. The Director gives a
**feedback** on a capture, a text or a mark (*conform*, *adjust*), which moves nothing. French: *captures*, *retour*.
_Avoid_: Screenshot set, proof, evidence

**Review comment**:
A comment of the Director on lines of a card's branch diff, sent to the handler in a batch, a **review**; it is no verdict.
French: *commentaire de revue*, *revue*.
_Avoid_: Code review, annotation, inline comment

**Journal**:
The ordered, append-only list of what happened to a thing of Debussy (a card, a board, the instance, a runtime), each line typed and
naming its actor: the only truth about what it belongs to. It is also read wider: a board's journal is its cards' lines and its own
(ADR 0062). French: *journal*.
_Avoid_: Log, history, feed, event

**Place**:
The number of a line in its journal, which says what came before what: the board judges on it, never on the clock. French: *place*.
_Avoid_: Position, rank, timestamp

**Waiting line**:
A line of a card's journal of a kind that another kind answers, until a line of that kind answers it; one the Director may answer counts
among what the card asks of them. French: *ligne qui attend*.
_Avoid_: Question, pending

**Director's wait**:
The time a card waits on a Director, for a decision only they take or for their answer to a waiting line; it ends as soon as a peer
acts. French: *attente*.
_Avoid_: Delay, blocked

**Activity**:
What a card is doing now, in one word the core computes and never keeps (*running*, *queued*, *asks*, *awaits*, *handed*, *failed*,
*idle*, *paused*, *done*…); it is not a state. The cards that ask or await make the « À vous ». French: *activité*.
_Avoid_: Status, state, health

**Progress**:
A line in which whoever works on a card says in a few words where it is; the last one is what is shown of a card at work.
French: *avancement*.
_Avoid_: Status, phase, comment

**Stalled**:
Said of a card whose handler stopped without a word for longer than its board allows, while nothing else works for it; computed, never
kept. French: *arrêtée*.
_Avoid_: Stuck, blocked, late, dead

**Late**:
Said of a card that has awaited the Director longer than its board allows. French: *en retard*.
_Avoid_: Overdue, stale

**Relaunch**:
Asking a card's handler where its card is, which wakes it, or starts it if the card has none. French: *relancer*.
_Avoid_: Retry, restart, nudge

**Line**:
The cards that wait for a place on a full board or at a full state, in order; nothing moves a card past another. French: *file d'attente*.
_Avoid_: Queue (the long commands'), backlog

**Course**:
A card's way through its type's path, cut into **stages** by its decisions rather than by columns: for each, where the card went, for
how long, and the decision awaited, taken or to come (ADR 0025). French: *parcours*, *étape*.
_Avoid_: Steps, timeline, gate

**Timeline**:
A card's journal told as time: a **phase** per visit to a state, each split between the Director's wait, the work, the jobs and the
system, with its friction (ADR 0035). French: *chronologie*.
_Avoid_: Log, history, activity

**Relations of a card**:
Who worked on a card, with whom, and what they said to each other: its parties (an agent under one parent is one), their runs and their
**exchanges**, word for word (ADR 0089). French: *relations d'une carte*, *échange*.
_Avoid_: Graph, network

**Own card**:
The card a session belongs to, through its chain of owners: a session writes on its own card alone (ADR 0047). French: *carte propre*.
_Avoid_: Permission, scope, sandbox

**Parent card**:
A card **split** into 2 to 20 **sub-cards** on its board, in one act: the sub-cards name it, and its board says what it does once they
have ended (ADR 0069). French: *carte mère*, *sous-carte*, *découpage*.
_Avoid_: Epic, family, child, subtask

**Recap**:
What a finished card keeps of itself: the words its archivist wrote and the figures Debussy computed (ADR 0055). French: *récap*.
_Avoid_: Summary, report, post-mortem

**Measurement**:
The figures Debussy computes on a card's code when its tests pass whole, a line of its journal read against the last card of its board
that succeeded; observed, never enforced (ADR 0072). French: *mesure*.
_Avoid_: Score, grade, KPI

### Boards

**Board**:
What gives a card's states their meaning, declared by the instance in a file the Director edits: its states and columns, what it takes
to enter each, its end states, its card types, its repositories and its steward. A card sits on one board, fixed at its birth.
French: *board*.
_Avoid_: Workflow, pipeline, project, kanban

<<<<<<< HEAD
||||||| parent of cd4f0afd4 (Card 226, T6a-1: one word, copy, and ADR 0099 D4/D6 amended)
**Board group**:
How an instance sets its boards in order for the Director: a list of boards, with an optional name, in the order the instance gives
(`[[groups]]` of its `debussy.toml`). The groups come in the order of the file, the boards of a group in the order of its list;
the boards no group names come last, together, by id. A choice of presentation, the instance's, read at each ask, which the
console and the CLI draw and which gives a board no right (a board is in one group at most). Not an issue group (an extension's), nor a
department of agents. French: *groupe de boards*.
_Avoid_: Folder, category, family, team

**Self board**:
The board of the instance itself, the one its file declares with `self = true`: what the instance does to move its own work
forward, as opposed to the boards that move a Product forward. Declared, never inferred (the Product is what the instance moves
forward, not its own repository); one at most in an instance, which the Board brick holds (a second is refused, naming both). The
console marks it with a capsule. French: *board self*.
_Avoid_: Own board, main board, default board, home

**Post board** (*Board de poste*):
A board whose file says only `model = "poste"` (a name, and if it likes a description, an icon, a colour): its whole definition is the core's
**post model**, the same for every post (three columns: framing, under way, and a last one that holds both end states, *fait* and *sans-suite*, which stay two states), and it has no **steward** (`steward = false`). Its cards are the **requests** made of a post (the
Instance Steward's, or a Board Steward's). The model is not in the file: it evolves with the core, and the file never needs rewriting
(ADR 0051). Its id is **issued** like any board's; it says whom it is for by `for`. French: *board de poste*.
_Avoid_: Inbox, queue, ticket board

**`for`** (a post board's):
The key of a post board's file that says whom its requests are made to: `"instance"` (the Instance Steward) or `"steward:<id of the board>"`
(that board's Board Steward). Written by the core alone, invalid in a file that does not take the post model; the address of a request, the
deletion of a board (which takes the post board that names it) and what is asked of a post are read there, never in the board's id, which is
neither composed nor prefixed (ADR 0076, amending 0051, D5). French: *`for` (board de poste)*.
_Avoid_: Owner (a card's, an assignment's), parent, target

**Request** (*demande d'évolution*, *requête*):
A card of the instance's own board (`self = true`), born by `Cards.request` from a place (**asked from**): its text is the brief, its
title provisional, its handler started, its type the board's first; open to the Director and to any session (ADR 0101). In an instance
with no board `self`, a request is, as before, a card of a post's board, of its only type `requete`, which has no handler: its title is
what is asked of the post, its brief the detail, its journal what the post notes of it; it goes through *cadrage* (where it is born),
*en-cours*, *fait* (an end state, success) and *sans-suite* (an end state, failure; the cause is in the journal's note) (ADR 0051). Not
the **demand** (ADR 0044), which asks for artifacts for a step ahead of a card. French: *demande*, *requête*.
_Avoid_: Demand, ticket, task

**Asked from** (*demandée depuis*):
Where a **request** was made, a key kept on the card (`cards.asked_from`, fixed at birth) and in the `created` line of its journal:
`board:<id>`, `agent:<id>`, `card:<n>` or `instance`. A **learning card** is asked from its agent. `CardView.asked_from_name` is the
place's name (the key when it is gone); `Cards.list(asked_from=…, open=…)` lists the requests of a place. ADR 0101. French: *demandée depuis*.
_Avoid_: Origin, source, requester (the party that created the card)

**Arm**:
Creating a card from an issue of GitHub, through what any card's creation goes through: its board does not know where a card
comes from, from GitHub or from the console. Its **issue groups** (the issues it offers, named in advance by their filters) are
settings of the machine its board keeps until arming is an extension's (ADR 0063, D4; ADR 0065, D8): GitHub is read through the
module Git, never by the board. French: *armer*.
_Avoid_: Import, sync, Go, launch

**Clone**:
A git copy of one of a board's repositories on the machine Debussy runs on (the atelier's of the card), where its cards' work lands: at the path designated for it (a
path of that machine, kept in the ledger by repository, not in the board's file), or in the instance's runtime:
`<runtime>/clones/<board>` for the default repository, `<runtime>/clones/<board>+<id>` for a connected one (ADR 0056). An agent makes
it there; Debussy says where it is and whether its folder is there, and clones nothing (ADR 0063).
French: *clone*.
_Avoid_: Checkout, workspace (a session's), worktree

**Worksite**:
Where a card works, apart from every other: its own folder, a work folder for each of its board's repositories, what its branch
changed, what git says of its tree, the state of its pull requests. A card has one, shared with no other card, on the atelier of the card; its delegations work in
it. It holds no git of its own: the worktree in a work folder is its agent's. A module of the domain (ADR 0083). French: *chantier*.
_Avoid_: Workspace, workplace, sandbox, worktree

**Server** (of a card):
A process the Worksite launches on a card's work folder when the Director asks, for an artifact whose type's form is `server` (ADR 0097):
the board declares its command (`run`, split and never read by a shell, `{port}` for the port the OS gives), the agent deposits "ready to
look at, at this commit" (a `commit` and an optional `path`), the Director launches it from the artifact's page, opens it in a tab, stops it.
It is not an artifact: the deposit says what is looked at, the server is what runs. Four states: `off`, `starting`, `up`, `failed`.
It listens on `127.0.0.1` and opens on the other host than the console's; with ateliers, it opens only from the machine of the card's atelier. Only the Director launches or stops one. French: *serveur*.
_Avoid_: Dev server (the console says « serveur »), preview

**Recipe**:
A command a board names once, in its file (`[[recipes]]`, ADR 0099): an `id`, a label, `run` (split, never read by a shell), `cwd`,
`repository` and, for a server, `ready`, the time it has to answer. An artifact type cites it by `recipe =`; what its form is decides who
runs it (a `server`: the Director). A recipe nobody cites is refused. French: *recette*.
_Avoid_: Script, task, preset

**Repository**:
A git repository a board's cards move forward, declared in its file (`[[repositories]]`, ADR 0056): an **id** (a word, unique in the board),
its `owner/name`, a **role** (what is found in it, one line, for the agents) and whether it is the board's default one. The **default
repository** is the one a board's cards move forward first and the one meant when none is named: exactly one when the file declares
any, else the instance's **Product**. The others are its **connected repositories**: a card's handler is told where each one's clone is, and its diff reads, in each clone that is there, the card's **head** and **base**, resolved per repository (declared > pull request > default `card-<n>` against the remote's default branch; ADR 0099). The former `[board] repository = "owner/name"` is
read as the default repository alone, and said to be migrated. French: *dépôt*, *dépôt par défaut*, *dépôt connecté*.
_Avoid_: Project, module (a repository of the instance's Product is not a repository of a board's), source

**Board template**:
A board's file that names nothing of one instance, offered by a source: its team by words (`developer`), never by ids, and its repositories
as **repository slots**. Not a new format and no manifest; pulled with its whole tree of agents, skills and avatars, it becomes a board of
the instance, with an id of its own (ADR 0093). French: *template de board*.
_Avoid_: Preset (a board's pace settings), blueprint, manifest

**Repository slot**:
A repository a board template leaves empty (`repository = ""`), which the Director names when pulling it: the pull's only setting. A board
of the instance never has one; a template with none gives a board that works on the instance's **Product** (ADR 0093). French:
*emplacement de dépôt*.
_Avoid_: Placeholder, variable, parameter

=======
**Board group**:
How an instance sets its boards in order for the Director: a list of boards, with an optional name, in the order the instance gives
(`[[groups]]` of its `debussy.toml`). The groups come in the order of the file, the boards of a group in the order of its list;
the boards no group names come last, together, by id. A choice of presentation, the instance's, read at each ask, which the
console and the CLI draw and which gives a board no right (a board is in one group at most). Not an issue group (an extension's), nor a
department of agents. French: *groupe de boards*.
_Avoid_: Folder, category, family, team

**Self board**:
The board of the instance itself, the one its file declares with `self = true`: what the instance does to move its own work
forward, as opposed to the boards that move a Product forward. Declared, never inferred (the Product is what the instance moves
forward, not its own repository); one at most in an instance, which the Board brick holds (a second is refused, naming both). The
console marks it with a capsule. French: *board self*.
_Avoid_: Own board, main board, default board, home

**Post board** (*Board de poste*):
A board whose file says only `model = "poste"` (a name, and if it likes a description, an icon, a colour): its whole definition is the core's
**post model**, the same for every post (three columns: framing, under way, and a last one that holds both end states, *fait* and *sans-suite*, which stay two states), and it has no **steward** (`steward = false`). Its cards are the **requests** made of a post (the
Instance Steward's, or a Board Steward's). The model is not in the file: it evolves with the core, and the file never needs rewriting
(ADR 0051). Its id is **issued** like any board's; it says whom it is for by `for`. French: *board de poste*.
_Avoid_: Inbox, queue, ticket board

**`for`** (a post board's):
The key of a post board's file that says whom its requests are made to: `"instance"` (the Instance Steward) or `"steward:<id of the board>"`
(that board's Board Steward). Written by the core alone, invalid in a file that does not take the post model; the address of a request, the
deletion of a board (which takes the post board that names it) and what is asked of a post are read there, never in the board's id, which is
neither composed nor prefixed (ADR 0076, amending 0051, D5). French: *`for` (board de poste)*.
_Avoid_: Owner (a card's, an assignment's), parent, target

**Request** (*demande d'évolution*, *requête*):
A card of the instance's own board (`self = true`), born by `Cards.request` from a place (**asked from**): its text is the brief, its
title provisional, its handler started, its type the board's first; open to the Director and to any session (ADR 0101). In an instance
with no board `self`, a request is, as before, a card of a post's board, of its only type `requete`, which has no handler: its title is
what is asked of the post, its brief the detail, its journal what the post notes of it; it goes through *cadrage* (where it is born),
*en-cours*, *fait* (an end state, success) and *sans-suite* (an end state, failure; the cause is in the journal's note) (ADR 0051). Not
the **demand** (ADR 0044), which asks for artifacts for a step ahead of a card. French: *demande*, *requête*.
_Avoid_: Demand, ticket, task

**Asked from** (*demandée depuis*):
Where a **request** was made, a key kept on the card (`cards.asked_from`, fixed at birth) and in the `created` line of its journal:
`board:<id>`, `agent:<id>`, `card:<n>` or `instance`. A **learning card** is asked from its agent. `CardView.asked_from_name` is the
place's name (the key when it is gone); `Cards.list(asked_from=…, open=…)` lists the requests of a place. ADR 0101. French: *demandée depuis*.
_Avoid_: Origin, source, requester (the party that created the card)

**Arm**:
Creating a card from an issue of GitHub, through what any card's creation goes through: its board does not know where a card
comes from, from GitHub or from the console. Its **issue groups** (the issues it offers, named in advance by their filters) are
settings of the machine its board keeps until arming is an extension's (ADR 0063, D4; ADR 0065, D8): GitHub is read through the
module Git, never by the board. French: *armer*.
_Avoid_: Import, sync, Go, launch

**Clone**:
A git copy of one of a board's repositories on the machine Debussy runs on (the atelier's of the card), where its cards' work lands: at the path designated for it (a
path of that machine, kept in the ledger by repository, not in the board's file), or in the instance's runtime:
`<runtime>/clones/<board>` for the default repository, `<runtime>/clones/<board>+<id>` for a connected one (ADR 0056). An agent makes
it there; Debussy says where it is and whether its folder is there, and clones nothing (ADR 0063).
French: *clone*.
_Avoid_: Checkout, workspace (a session's), worktree

**Copy**:
A repository the core keeps on its machine to read it, never to work in. The word is shared by two uses, each with its own folder: the **sources**
of the Library (ADR 0093), under `<runtime>/library/sources/`, and the **read copy** the seat keeps of a board's repositories to read a card's diff
(card 226, ADR 0099 D4 and D6), one folder per `owner/name`, in lower case, under `<runtime>/copies/<owner>/<name>`. It is neither a **clone** (ADR 0017 A6: where an agent works, and the board's) nor a
**worktree**: no agent works in it, and what the core does there is read, and fetch. In the code: `copy`, `copies`. (*Seat* and *atelier*
stay working names until the ADR of card 224.)
French: *copie*.
_Avoid_: Mirror, cache, read clone, clone (of the core)

**Worksite**:
Where a card works, apart from every other: its own folder, a work folder for each of its board's repositories, what its branch
changed, what git says of its tree, the state of its pull requests. A card has one, shared with no other card, on the atelier of the card; its delegations work in
it. It holds no git of its own: the worktree in a work folder is its agent's. A module of the domain (ADR 0083). French: *chantier*.
_Avoid_: Workspace, workplace, sandbox, worktree

**Server** (of a card):
A process the Worksite launches on a card's work folder when the Director asks, for an artifact whose type's form is `server` (ADR 0097):
the board declares its command (`run`, split and never read by a shell, `{port}` for the port the OS gives), the agent deposits "ready to
look at, at this commit" (a `commit` and an optional `path`), the Director launches it from the artifact's page, opens it in a tab, stops it.
It is not an artifact: the deposit says what is looked at, the server is what runs. Four states: `off`, `starting`, `up`, `failed`.
It listens on `127.0.0.1` and opens on the other host than the console's; with ateliers, it opens only from the machine of the card's atelier. Only the Director launches or stops one. French: *serveur*.
_Avoid_: Dev server (the console says « serveur »), preview

**Recipe**:
A command a board names once, in its file (`[[recipes]]`, ADR 0099): an `id`, a label, `run` (split, never read by a shell), `cwd`,
`repository` and, for a server, `ready`, the time it has to answer. An artifact type cites it by `recipe =`; what its form is decides who
runs it (a `server`: the Director). A recipe nobody cites is refused. French: *recette*.
_Avoid_: Script, task, preset

**Repository**:
A git repository a board's cards move forward, declared in its file (`[[repositories]]`, ADR 0056): an **id** (a word, unique in the board),
its `owner/name`, a **role** (what is found in it, one line, for the agents) and whether it is the board's default one. The **default
repository** is the one a board's cards move forward first and the one meant when none is named: exactly one when the file declares
any, else the instance's **Product**. The others are its **connected repositories**: a card's handler is told where each one's clone is, and its diff reads, in each clone that is there, the card's **head** and **base**, resolved per repository (declared > pull request > default `card-<n>` against the remote's default branch; ADR 0099). The former `[board] repository = "owner/name"` is
read as the default repository alone, and said to be migrated. French: *dépôt*, *dépôt par défaut*, *dépôt connecté*.
_Avoid_: Project, module (a repository of the instance's Product is not a repository of a board's), source

**Board template**:
A board's file that names nothing of one instance, offered by a source: its team by words (`developer`), never by ids, and its repositories
as **repository slots**. Not a new format and no manifest; pulled with its whole tree of agents, skills and avatars, it becomes a board of
the instance, with an id of its own (ADR 0093). French: *template de board*.
_Avoid_: Preset (a board's pace settings), blueprint, manifest

**Repository slot**:
A repository a board template leaves empty (`repository = ""`), which the Director names when pulling it: the pull's only setting. A board
of the instance never has one; a template with none gives a board that works on the instance's **Product** (ADR 0093). French:
*emplacement de dépôt*.
_Avoid_: Placeholder, variable, parameter

>>>>>>> cd4f0afd4 (Card 226, T6a-1: one word, copy, and ADR 0099 D4/D6 amended)
**Definition**:
The text of a board's file, read and checked whole: the ledger keeps the last valid one, so a file edited into a mistake leaves the
board as it was. French: *définition*.
_Avoid_: Config, settings, schema

**Cycle**:
The rules of a board in the words of its file (its states, columns, types, paths and conditions): a module below Board and Card, which
both read it (ADR 0065). French: *cycle*.
_Avoid_: Workflow, state machine

**Column**:
How a board groups its states, each in exactly one: the big steps of the board, where its states are the small ones. French: *colonne*.
_Avoid_: Lane, stage

**Self board**:
The board of the instance itself, one at most, where the instance's own work moves forward rather than its Product's. French: *board self*.
_Avoid_: Own board, main board, home

**Post board**:
A board on the core's **post model**, with no steward, whose cards are the requests made of a post (ADR 0051). French: *board de poste*.
_Avoid_: Inbox, ticket board

**Request**:
A card asked of the instance from a place (a board, an agent, a card), born on its self board with its handler started, or with none, on
a post's board (ADR 0101, 0051). A **learning card** is one, asked of an agent to learn from its assignments. French: *demande
d'évolution*, *carte d'apprentissage*.
_Avoid_: Demand, ticket, task, proposal

**Preset**:
A named set of a board's pace settings (its capacity, its states' capacities and pauses), declared in its file and applied at once
(ADR 0054). French: *preset*.
_Avoid_: Profile, mode

**Routine**:
A card a board opens by itself, every so often, when its conditions allow, and never two in flight (ADR 0041). French: *routine*.
_Avoid_: Cron, schedule, job

**Target**:
An indicative figure a board's file sets for its cards, such as a cost, a lead or a **stay** in a state: the **gap** is a figure read
against it, and nothing is refused for it (ADR 0078). French: *cible*, *écart*, *séjour*.
_Avoid_: Objective, SLA, KPI, budget

**Arm**:
Creating a card from a GitHub issue, through the same creation as any card (ADR 0029). French: *armer*.
_Avoid_: Import, sync

**Repository**:
A git repository a board's cards move forward, declared in its file with its role: its **default** one, the Product unless it names
another, and the others, **connected** (ADR 0056). French: *dépôt*.
_Avoid_: Project, source

**Clone**:
A git copy of one of a board's repositories on an atelier, made by an agent: Debussy says where it is and clones nothing. French: *clone*.
_Avoid_: Checkout, workspace, worktree

**Worksite**:
Where a card works, apart from every other: its folder and a work folder for each of its board's repositories, on its atelier, where its
delegations work too (ADR 0083). French: *chantier*.
_Avoid_: Workspace, sandbox, worktree

**Recipe**:
A command a board names once in its file, which an artifact type cites (ADR 0099). French: *recette*.
_Avoid_: Script, task, preset

**Server** (of a card):
A process launched on a card's work folder when the Director asks, for an artifact that says what to look at and at which commit; it is
not itself an artifact (ADR 0097). French: *serveur*.
_Avoid_: Dev server, preview

**Board template**:
A board's file that names nothing of one instance, offered by a source: pulled, it becomes a board of the instance, the Director naming
the repositories it leaves empty (ADR 0093). French: *template de board*.
_Avoid_: Preset, blueprint, manifest

### Queue and host

**Queue**:
The line of the long commands sessions and Directors ask to run (a test suite, a build), one per atelier: each waits its turn and is kept
with its output and its return code (ADR 0052). French: *file*.
_Avoid_: Scheduler, pool, lock

**Job**:
One command in the queue, with who asked, its state and its return code; a **detached** job's owner leaves and is told when it ends.
French: *travail*.
_Avoid_: Task, process, run

**Test step**:
One command of the suite `debussy test` runs for a board's cards, declared in its file; a **heavy** step goes through the queue.
French: *étape de test*.
_Avoid_: Check, job

**Host**:
The machine a running Debussy runs on, as its brick holds it: its **measures** (CPU, memory, swap, disk, each ok, warn or bad) read now,
and their history. French: *hôte*.
_Avoid_: Server, node
