# Debussy

Debussy lets one Director, or a few peers, get a lot of work done by agents without losing control of it. These are its words; the
code, the commands and the console speak them. Each word is defined in 2 sentences and 300 characters at most, its _Avoid_ line and French aside (`core/tests/test_glossary.py`): how it works is in the ADR it cites.

## Language

### Debussy as a whole

**Director**:
A person who directs Debussy: they own the intent and take the decisions, known by their login. Debussy takes as a Director whoever
opened the hub's door: from the network the door **establishes** which one by their login, at the hub it stays declared, never proven
(ADR 0018, 0027, 0107). French: *Directeur*.
_Avoid_: User, operator, admin

**Director's key**:
A secret kept in the instance's runtime, one per hub, which signs the **badges** of every Director. While no login exists it founds the
first one (the link `debussy start` prints), and founding renews it; it opens no session. French: *clé du Directeur*.
_Avoid_: Token, password, authentication (it proves nothing)

**Align** (the instance's root):
Bring the root of the instance's repository up to its remote and take up what the new definition says, by fast-forward only: it never
merges, rebases nor commits (ADR 0064, D5). French: *aligner*.
_Avoid_: Sync (the boards' own pass), pull

**Draft** (the instance's definition):
A worktree of the instance's repository where what Debussy writes of the definition (a board's file, for now) waits, so that the root has
one writer, `align` (ADR 0063, D3 amended). French: *brouillon*.
_Avoid_: Staging, pending changes, working copy

**Publish** (the draft):
Push the draft's branch, open its pull request (or take up the open one), merge it as a squash, then align the root: `debussy instance
publish`, the Director's alone. It never rebases: a draft that conflicts is refused (`CONFLICT`) and stays, to be resolved by an agent.
French: *publier*.
_Avoid_: Deploy, release (a version of Debussy), push

**Peer**:
Another Director of the same instance: peers are equal, and each may take any decision, answer any question and transfer any card.
French: *pair*.
_Avoid_: Co-director, colleague, partner, party

**Named Director**:
A Director who signs as a *login*, whose key is `director:<login>`; the anonymous Director is whoever opens the door with the key.
Both are recognised by `is_director`, never by an equality (ADR 0102). French: *Directeur nommé*.
_Avoid_: User, account

**Director's login**:
A Director's immutable identifier, the `<login>` of `director:<login>`: it signs their acts, never changes and is never given again once
revoked. It carries a display name apart, which may change (ADR 0107, D1). French: *login du Directeur*.
_Avoid_: Account (a harness's account is another thing: the brick Account, the page *Compte*), user, profile

**Badge**:
The cookie the console's door hands out: a login, a generation and an end, signed by the key, valid 24 hours. Setting a password again
or revoking the login closes its badges at once. French: *badge*.
_Avoid_: Session (those are the agents'), token

**Invitation**:
The single-use link that sets a login's password, on creation or on reset: `/welcome#<secret>`, the secret in the fragment no server
receives, valid 24 hours. Whoever holds it is as good as the password until it is used. French: *invitation*.
_Avoid_: Signup, reset link

**Core**:
What every instance runs, whatever its context: the domain, made of bricks and modules, and the edges that serve it.
_Avoid_: Engine (an actor), platform

**Brick**:
A part of the domain with its own words, rules and share of the ledger, that the Director names as one thing: *Session*, *Agent*,
*Board*, *Card*, *Plan*, *Host*, *Queue* and *Account*. Every instance has every brick. French: *brique*.
_Avoid_: Module, feature (a plan's), plugin

**Module** (of the domain):
A part of the domain that is not a brick: it has its words and rules but no command, route or console page of its own, and the bricks
reach it through its interface alone (Artifact, Cycle, Git, Ids, Instance, Journal, Library, Runners, Runtime, Worksite). French: *module*.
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

**Service extension**:
An extension that brings no page and that a page depends on, a client of Slack or GitHub say; none exists yet (ADR 0057). French: *extension de service*.
_Avoid_: Connector (an MCP server's word, ADR 0098), integration

**Instance**:
What configures Debussy for one context so that its behaviour can be reproduced: a repository of its own, versioned, holding its
definition, its boards, its agents and its library, which may edit itself. Its Data live outside that repository and change through
Debussy only (ADR 0015). French: *instance*.
_Avoid_: Deployment, project, fork

**Setup**:
Where an instance stands in its getting started: seven steps worked out from what exists, never stored, with the next one to do (ADR 0117). French: *mise en route*.
_Avoid_: wizard, installation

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
The `debussy` that the work Debussy launches for an agent finds first on its PATH: it reaches the instance for the agent, while the code the
agent builds carries no context of the instance (ADR 0075, 0106). It is neither a **run** nor a **runner**. French: *lanceur*.
_Avoid_: Shim, wrapper, alias, remote CLI

**Git**:
The module that holds what Debussy still asks of git and GitHub itself: the issues a card is armed from, a pull request's state, a
branch's diff and Debussy's own versions. Everything else of git is the agents' (ADR 0063).
_Avoid_: VCS, forge

### Hub and runners

The words of the multi-Director mode (card 219): they name the target, and not all of it is in the code yet.

**Hub**:
The one Debussy that holds an instance's ledger, runs the engine's pass and serves its gateway and console: nothing runs while it is
out of reach. It has a runner of its own for the work no Director carries, such as the stewards and the routines. French: *siège*.
_Avoid_: Server, seat (a post's word, and a licence's), headquarters, host (a machine)

**Runner**:
A Debussy on a Director's machine, or the hub's own, that runs the runs the hub gives it and reports them back: it keeps no ledger and
decides nothing. A session runs on one runner, fixed at its birth. French: *atelier*.
_Avoid_: Atelier (its French), workshop (too close to Worksite), worker, node, client, runner as the code's `AgentRunner` (`session/runner.py`, Session's adapter that launches a run on a runner: not a runner)

**Runners**:
The module that keeps the register of the runners, the hub's own among them (`id = ''`, `director = ''`: the shared work), and the one live runner each Director may have. Not a **runner**: it is the book of them, a runner being a machine (ADR 0106). French: *registre des ateliers*.
_Avoid_: Atelier (its French), fleet, pool

**Place key**:
How a place is named across the hub and a runner, by a root and a relative path (`runtime:cards/12`, `instance:…`, `local:…`), never by an absolute path, which only the machine that holds it can read. Outside the hub a cwd is a `runtime:` key. French: *clé de lieu*.
_Avoid_: Path, URL, address

**Order**:
What the hub writes for a runner to do (`run.launch`, `site.open`…): a kind, an opaque body and the key by which its writer finds it again.
The runner always calls the hub, never the reverse (ADR 0106). French: *ordre*.
_Avoid_: Channel, canal, job (the queue's), task, command

**Runner token**:
The secret a runner presents to the hub to ask for its orders: it is made at the runner's join, and only its SHA-256 is kept. It is not the **run token**, which is made when an order is taken. French: *jeton d'atelier*.
_Avoid_: Token alone, key, credential

**Protocol number**:
The number a runner and its hub must share to talk (`PROTOCOL`); a join at another one is refused with both numbers. French: *numéro de protocole*.
_Avoid_: Version (the runtime's), API level

**Take**:
An order taken by its runner: the moment the **run token** of a runner's run is made, only its SHA-256 being kept. A retake makes a new secret. French: *prise*.
_Avoid_: Claim, pick up, lease

**Fingerprint**:
The SHA-256 of the certificate of the runners' door, pinned at join and checked before any byte is sent. French: *empreinte*.
_Avoid_: Hash alone, thumbprint, key

**Absent** (a runner):
Said of a runner the hub has heard nothing from for longer than it allows: the `ABSENT` barrier holds its messages and says « silent since… », and past that delay its runs that were
going are lost, for good. French: *absent*.
_Avoid_: Offline, down, dead

**Transfer**:
Giving a card to another Director, or to none, so that its next sessions run on another runner; no session moves. French: *transfert*.
_Avoid_: Relief, handover, move, migration

**Card's Director**:
The Director a card is addressed to: its waits count in their « À vous » and its work runs on their runner. A card born of no Director
has none until one takes it. French: *Directeur de la carte*.
_Avoid_: Owner, assignee, requester

**Stale**:
Said of a Director's act on a card that changed since they read it (a peer acted, a new deposit came): it is refused, nothing is written,
and they read again (ADR 0102). Not the *stale* of an owed piece in the module Cycle, which refuses nothing (ADR 0108). French: *périmé*.
_Avoid_: Conflict, outdated, late

### Sessions

**Session**:
A conversation with an agent, as close as possible to a Claude Code session: the same context from one run to the next, addressed by its
**name**, unique among the sessions not archived. It is *active* while a run goes, *at rest* otherwise, and a message can always wake
it, even archived. French: *session*.
_Avoid_: Thread, agent, conversation thread

**Run**:
One execution of a session, which handles a batch of messages, at the hub's runner or at a Director's; the runs of a session are numbered from one. Each run has its own **run token**. French: *run*.
_Avoid_: Job, task, turn (an exchange inside a run)

**Run token**:
The secret a run is given at its launch, which its CLI presents to the hub with each command: the hub derives the caller from it, that
run's session, for as long as the run goes on. It names the run, proved at the door and never a boundary (ADR 0018, 0075). French: *jeton de run*.
_Avoid_: Token alone (an artifact's deposit has one), key (a party's, the Director's), session id, credential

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
Who asks for an act (a Director, a session or the engine). From the network a Director's login establishes it; at the hub it is declared,
never proven: a right that rests on it guards an honest party against a mistake, never Debussy against a party that lies (ADR 0018, 0107). French: *appelant*.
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

**Verbatim**:
The whole text of what a run said and did, with nothing cut: the **trace** keeps extracts and marks each cut, the verbatim is what a cut
leaves out. It is read again from the run's stream when asked, never kept (ADR 0013). French: *texte entier*.
_Avoid_: Transcript (the file a harness keeps of a session; `debussy session transcript` prints the verbatim), full log

**Tell**:
The one act of speaking to a session: it starts it, resumes it, queues the message while a run goes, or holds it while a soft barrier
objects. French: *dire*.
_Avoid_: Send, spawn, resume

**Stop**:
Interrupting a session's current run; the session stays and can be told again. French: *arrêter*.
_Avoid_: Kill, interrupt, close

**Archive**:
Taking a session or a card out of the default lists, never deleting it: a message wakes an archived session, and an archived card keeps
its journal and may be **unarchived**. French: *archiver*, *désarchiver*.
_Avoid_: Close, delete, remove, restore

**Barrier**:
A check before a run starts: a **hard barrier** refuses, and nothing starts; a **soft barrier** holds the message, which the pass delivers
once the barrier opens. French: *barrière*.
_Avoid_: Gate (a board's), guard, lock

**Pause**:
A hold the Director sets and lifts, each on its own: a host's refuses every new run, a board's or a state's starts no new card there,
the queue's holds its line, and a card's puts it aside (*frozen*, in the console). French: *pause*, *gelée*.
_Avoid_: Freeze (but for a card), maintenance mode

**Hide** (a board):
A named Director takes a board out of *their own* sidebar, and shows it again, under their login. It is neither a **pause** (which stops
the board for everyone) nor a right: the board runs as before (ADR 0102). French: *masquer*, *afficher*.
_Avoid_: Subscribe, unsubscribe, follow

**Capacity**:
How much may work at once: the runs at a runner (the Hub's own by default), the cards on a board or at a state. A full capacity is a soft barrier, and lowering it stops
nothing. French: *capacité*.
_Avoid_: Pool, slots, WIP, limit, quota

**Budget**:
The dollars the runs of a runner (the Hub's by default) may cost over a sliding period: once spent, a message that would start a run is held until the
budget is raised or the period empties (ADR 0049). French: *budget*.
_Avoid_: Quota (the account's), spend cap

**Priority**:
The order in which the sessions waiting for a place are served, as the instance declares it: by kind of post, then board, then state,
then age. It interrupts no run (ADR 0038). French: *priorité*.
_Avoid_: Rank, preemption

**Harness**:
The agent CLI a session runs on (Claude Code, Mistral Vibe), fixed at its birth from its agent's file (ADR 0090). French: *harnais*.
_Avoid_: Runtime, provider, engine

**Provider**:
The account of a harness that the instance has added on the Accounts page (Claude Code, Mistral Vibe), the Director's choice and kept in the
ledger; a provider not added has no quota (ADR 0020 D13). In the code, `Provider` is the port of a harness's account. French: *provider*.
_Avoid_: Harness (the harness is the CLI a session runs on, not its account)

**Connector**:
An MCP server the instance defines and an agent may be given (ADR 0098). French: *connecteur*.
_Avoid_: tool

**Plugin**:
A Claude Code plugin (a folder with `.claude-plugin/plugin.json`), pinned whole at a commit and installed on an agent like a skill (ADR 0093). French: *plugin*.
_Avoid_: Extension, brick, layer, module (none of these is a Debussy plugin)

**Hook**:
A guard the instance defines in `hooks.toml` and an agent names, never defines; its runs are given it (ADR 0118). French: *hook*.
_Avoid_: Plugin, callback, script

**Account**:
The account a harness's CLI runs under on a runner, which Debussy shows with its **quota** (the share used of each rate-limit window)
and its history, and keeps no token of. The instance may name an **expected account**: another one logged in is a warning, never a barrier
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

**Agent configuration**:
What an agent is as a file and its versions: instructions, permissions (skills, tools), harness, model and effort, department, and the
persona that plays it. It is half of what the agent module holds (ADR 0116). French: *configuration d'un agent*.
_Avoid_: Settings, profile, config (alone)

**Agent trace**:
What an agent leaves by working: its assignments, the delegations below them, their sessions and their costs. The other half of the
agent module (ADR 0116). French: *trace d'un agent*.
_Avoid_: History, log, usage

**Card trace**:
What a card shows of the work done on it: who worked on it and with what, the time it took and what it cost, read from its journal and from
the sessions of its agents. Its **timeline** and its **relations** are parts of it. French: *trace d'une carte*.
_Avoid_: History, log, usage

**Documents**:
The Markdown files an agent keeps (`owns`, ADR 0068), read and edited from its page, in a module beside the agent's. The module knows the
keeper as an opaque key and the agent as nothing else: the agent says what it keeps, the Product's clone is given by the composition root.
French: *documents gardés*.
_Avoid_: Files, pages, notes

**Fund** (*Fonds*):
What the instance keeps for its agents and offers from the **library**: the skills' catalogue, the personas with their cast, the avatars. It
names no agent: it asks the agent through ports (ADR 0116). French: *fonds*.
_Avoid_: Stock, catalogue (the skills' alone), store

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
_Avoid_: Role, seat (the seat of the instance is the **Hub**), slot, position, function (the former word)

**Steward**:
The post that watches over a scope: the **Instance Steward**, a **Board Steward** (whose file it writes and keeps), a **Stage Steward** (a state) or a **Task Steward** (a board's watch).
A steward moves no card and holds none back, and is relieved at its threshold (ADR 0074). French: *steward*.
_Avoid_: Master (the former word, ADR 0074), supervisor, taskmaster, watcher

**Handler**:
The assignment a card owns to move it forward, given by the post its card type declares: it delegates the work, deposits the artifacts,
asks for the decisions, says the progress and moves the card. It is never relieved: at its threshold, the same agent starts a new
session (ADR 0073). French: *handler*.
_Avoid_: Orchestrator (the former word, ADR 0073), card session, worker, taskmaster

**Tuning** (*Réglage*):
The harness, the model and the effort a card asks of the agent that takes it, chosen when the card is created and fixed after. It is laid over
the agent where its assignment is born (ADR 0115). French: *réglage*.
_Avoid_: Provider (the harness is not one), preset, profile

**Brief**:
The work to do, told to an agent at the start of an assignment: a post's, in its board's words, a card's, written by the Director, or a
delegation's text (ADR 0067). French: *brief*.
_Avoid_: Complement, guide, instructions (the agent's)

**Team**:
The agents of a board or of the plan: a board's **holders** of its posts, the Board Steward's first (its **head**), then its **recruits**, listed without a post. A recruit gives no right, nor a **stage recruit**, one a state names: the post does (ADR 0079). French: *équipe*, *titulaire*, *recrue*, *recrue d'état*.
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
Whose turn it is in a conversation: the Director's, the agent's, held by a barrier, failed, idle or closed. French: *la main*.
_Avoid_: Turn, awaits

**Delegation**:
An assignment whose owner is another assignment: an agent gives part of its work to another, not already in its chain of owners, and is
told when a run of it ends (ADR 0071). An agent's **partners** are those it delegates to and those that delegate to it. French: *délégation*.
_Avoid_: Sub-agent, sub-session, child, helper

**Relief**:
An assignment of a steward's post, which holds it until its context reaches the threshold; then, on a last run, it writes its **handover** to
its successor, kept in its owner's journal (else the end of what it last said, named as such), and a new relief takes the post. French: *relève*, *passation*.
_Avoid_: Shift, rotation, term, transfer

**Threshold**:
How full a session's context may get before its assignment is relieved or starts a new session, as a share of its model's window.
French: *seuil*.
_Avoid_: Limit, quota, capacity

**Version** (of a board):
One commit of a board's file in the instance's repository: when, who signed it, its message and the lines it changed. A gesture
not published yet is none. French: *version d'un board*.
_Avoid_: Revision, release (a plan's)

**Version** (of an agent):
What an agent was when an assignment was born, its instructions and its permissions: the assignments of one version are counted and
costed together, and its persona, model and effort make none (ADR 0042). French: *version d'un agent*.
_Avoid_: Revision, release (a plan's)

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

**Follow**:
A card subscribed to another (`card follow`): its handler is told each passage of the card followed, and its tile says which card it follows
and where that one is. A message, never a barrier: nothing waits because of it. French: *suivre*.
_Avoid_: Block, depend, wait for, watch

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
_Avoid_: Guard, rule, gate (the whole entry)

**Gate**:
The entry of a board's state: its conditions, read on a card's facts. It is **open** when all hold, else **held** by the handler (an
artifact to deposit), the sub-cards (still at work), other cards (those that block it, not yet where the board asks) or the Director (a verdict, answers). French: *gate*.
_Avoid_: Barrier (a session's), guard, transition

**Verdict**:
The decision a gate waits for from the Director, once its pieces are deposited after the last answer; the card then `awaits`. A verdict taken not green is the handler's to act on, and
is asked again when the card comes back to its gate (a `state` line) or its pieces are deposited again.
French: *verdict*.
_Avoid_: Approval, go, vote

**Decision**:
What a Director chooses about a card among the options its card type declares; an agent asks for it, never takes it. It is **green**
when its option opens a condition, and **fresh** when it comes after the last deposit of what it judges. French: *décision*.
_Avoid_: Go, approval, vote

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
**feedback** on a capture, a text or a mark (*conform*, *adjust*; see **Mark**), which moves nothing. French: *captures*, *retour*.
_Avoid_: Screenshot set, proof, evidence

**Mark**:
The Director's appreciation on a place of an artifact, `conform` or `adjust`, with a text or without. A mark moves nothing: no gate, no state;
one per place (ADR 0033, 0113). French: *marque*. _Avoid_: Verdict (a card's word, ADR 0108)

**Proposal**:
A bullet of a markdown text that opens with its **marker** (`- [P3] …`), read when the text is deposited and settled one by one by the
Director's **mark** on its line (ADR 0113). The head of the text counts them and those left to settle; a mark waiting to be sent counts as
settled. French: *proposition*. _Avoid_: Item, point, verdict (a card's word, ADR 0108)

**Marker** (*repère*):
The `[Pn]` a proposal opens with: its identity in the text (`P3`), written by the text's author, and cited in what the handler is told
(`cadrage.md ligne 12 [P3] (« … ») : validée`). A marker stands once in a file (a repeat refuses the deposit) and is not reused for another
proposal. French: *repère*. _Avoid_: Id, tag, number

**Contract**:
The grid of a card's **criteria** and the **proofs** each promises, which its framing writes and the measure will fill (ADR 0072, card 308).
A board names the artifact type that carries it; promising judges nothing and blocks nothing. French: *contrat*.
_Avoid_: Spec, checklist, acceptance test

**Criterion**:
A top-level bullet of the contract's section, `- [Cn: test, capture] text`: what the card must satisfy and the proofs it promises for it.
Its `Cn` stands once in a file and does not restart in a sub-card. French: *critère*. _Avoid_: Requirement, acceptance criterion, item

**Promised proof**:
One of `test`, `capture` or `structure` that a **criterion** announces, in that canonical order; review is not promised, it contests.
Its cell reads *promised* until a measure fills it. French: *preuve promise*. _Avoid_: Check, evidence

**Finding** (*constat*):
A bullet or a heading of the review that opens with `[Rn]` or `[Rn: C3, C5]`, read when the review is deposited (ADR 0072, card 309). One that
names a criterion of the **contract** contests its row; one that names none is **off contract**. French:
*constat*. _Avoid_: Issue, remark, defect

**Relevé** (*statement*):
What the contract reads at the card's validation: a promised proof nothing judged is *without proof*, and the rows are counted for the
verdict's banner. It judges, never blocks: no transition is refused. French: *relevé*. _Avoid_: Audit, gate

**Off circuit** (*hors circuit*):
A branch with a worktree and work ahead of the trunk, on an upstream that still exists, which no card owns by its head, its name or its folder: work done by hand, out of Debussy. It is read as git sees it: an agent's branch kept outside its card's folder is off circuit too. French: *hors circuit*.
_Avoid_: orphan branch, stray branch (a *stray* is a card off its type's path)

**Off contract** (*hors contrat*):
A **finding** that names no criterion of the contract; counted apart from the rows, in a neutral tone. (The structure that moved and no
ticket promised is outside the plan, not off contract.) French: *hors contrat*. _Avoid_: Out of scope, extra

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
*idle*, *blocked*, *paused*, *done*…); it is not a state. The cards that ask or await make the « À vous ». French: *activité*.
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
Said of a card that has awaited the Director longer than its board allows; four times longer, it is very late. French: *en retard*, *très en retard*.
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
The card a session belongs to, through its chain of owners: a session writes on its own card alone (ADR 0047), but for `tell` between a parent card and its sub-cards (ADR 0109) or two linked cards (card 641); either end poses the parent link (ADR 0125). French: *carte propre*.
_Avoid_: Permission, scope, sandbox

**Parent card**:
A card that other cards of its board, its **sub-cards**, name as theirs, linked at birth or at any state, on one level
(ADR 0069, ADR 0125). They `tell` each other, never sisters (ADR 0109). French: *carte mère*, *sous-carte*.
_Avoid_: Epic, family, child, subtask

**Theme**:
The subject of the product a card moved forward: one short name, one per card, that an agent gives and the Director corrects; the
Director's own stands (ADR 0111). A card with none is « sans thème ». French: *thème*.
_Avoid_: Tag, label, category, epic

**Lot**:
A release target a board declares, by a name (`1.9.0`) and a goal, `open` until the Director lands or abandons it, both undoable; he alone renames it (ADR 0123); `[lots] meaning` says what one means there. A card is carried by one open lot of its board, or none. French: *lot*.
_Avoid_: Release, target, milestone, version

**Couloir**:
A display mode of the board's Cards view: a row for each lot, a closed and finished one only when filtered on or found by a search, and one for no lot, under one head of columns (cards 597, 657). It is not a workflow *lane*, which ADR 0069 withdrew. French: *couloir*.
_Avoid_: Lane (the workflow's), swimlane

**Lot Steward**:
The post a board declares (`[lots] steward`) for a lot's conversations, each opened by the Director. It reads, creates and attaches cards and, the Director agreeing, writes its open lot's goal; it moves no card (ADR 0123 D7). French: *steward de lot*.
_Avoid_: Release manager, lot agent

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

**Place (in a board's file)**:
Where the file writes a setting, named in the grammar's own words (`board.name`, `states[2].steward`) and given with its line, from 1: the
word of an error's location and of a former form's. Not the place of a line in a journal, nor the group and rank of a board in its list.
_Avoid_: Path, location
French: *lieu*.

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

**Pace** (of a board):
How much of a board's work goes on at once on this machine: its **capacity** and its states', its **pauses** and its states', its share of
the queue. The ledger keeps it, never the board's file; a **preset** sets part of it at once. French: *allure*.
_Avoid_: Limits; the **pacing** (the quota's)

**Preset**:
A named set of a board's pace settings (its capacity, its states' capacities and pauses), declared in its file and applied at once
(ADR 0054). French: *preset*.
_Avoid_: Profile, mode

**Routine**:
A card a board opens by itself, every so often, when its conditions allow, never two in flight (ADR 0041). One that declares `arms`
lets its card **arm** one issue that never had a card, within the instance's bound of live cards; only the Director switches it on or
runs it. French: *routine*.
_Avoid_: Cron, schedule, job

**Target**:
An indicative figure a board's file sets for its cards, such as a cost, a lead or a **stay** in a state: the **gap** is a figure read
against it, and nothing is refused for it (ADR 0078). French: *cible*, *écart*, *séjour*.
_Avoid_: Objective, SLA, KPI, budget

**Tracked figure**:
A metric a board's file declares it follows, taken from Card's closed vocabulary, with the **side** that worries (high, low or both) and, if
wanted, a **target** set by hand (ADR 0078). It asks nothing of the pass and sends no message. French: *métrique suivie*, *côté*.
_Avoid_: KPI

**Arm**:
Creating a card from a GitHub issue, or from a pull request that exists, which it then takes up, through the same creation as any card
(ADR 0029). The Director and sessions arm; the card of a **routine** arms only what its `arms` says, one issue, never one that had a
card. French: *armer*.
_Avoid_: Import, sync

**Pull group**:
A group of a board that reads the open pull requests carrying all its labels (`debussy board group --pulls --labels`), kept by the ledger
beside the issue groups, which it never joins: `debussy card pulls` lists them, each with the card that arms or holds it. Arming one is arming
its address. French: *groupe de PR*.
_Avoid_: PR filter

**Repository**:
A git repository a board's cards move forward, declared in its file with its role: its **default** one, the Product unless it names
another, and the others, **connected** (ADR 0056). French: *dépôt*.
_Avoid_: Project, source

**Clone**:
A git copy of one of a board's repositories on a runner, made by an agent: Debussy says where it is and clones nothing. French: *clone*.
_Avoid_: Checkout, workspace, worktree

**Copy**:
A repository the core keeps on its machine to read, never to work in: one word for the Library's **sources** and the seat's **read copy**
of a board's repositories (ADR 0093, 0103). Neither a **clone** nor a worktree. French: *copie*.
_Avoid_: Mirror, cache, read clone

**Worksite**:
Where a card works, apart from every other: its folder and a work folder for each of its board's repositories, on its runner, where its
delegations work too (ADR 0083); its **bench** is beside it, not in it. French: *chantier*.
_Avoid_: Workspace, sandbox, worktree

**Bench**:
A card's own folder in the instance's runtime, outside any repository, where its agent prepares the files it will deposit: made when the card
wakes and gone with it (ADR 0083). Not the copy Debussy keeps of a deposited artifact, and not a work folder. French: *établi*.
_Avoid_: Scratch, drafts, tmp

**Clone tree**:
The shape of a board's clone, read from its refs without a fetch: its trunk, and its branches each with its distance to the trunk, its upstream, its worktree, its card and its sessions (card 254), apart from the branches **off circuit**. French: *arbre du clone*.
_Avoid_: Git graph, branch list, repository map

**Trunk**:
The default branch of a clone: what `origin/HEAD` points at, else the branch checked out at the clone's root. A branch is measured
against it. French: *tronc*.
_Avoid_: Main, master, base (a diff's base is another thing: a card's declared ref)

**At work / Spent / At rest**:
The side of a branch in the clone tree. A branch is at work when its card is open or has a live session, or when it has a worktree and no
card (the clone's root too); *spent* when it has a worktree, a finished card and no live session (card 554); at rest otherwise. French:
*en travail / à nettoyer / au repos*.
_Avoid_: Active/inactive, stale, dormant, dead

**Tidy**:
The Director's one gesture on the spent branches of a clone: it removes, without force, the worktrees of delivered cards that are clean and hold no live session; the branches stay (card 554, ADR 0063). French: *nettoyer*.
_Avoid_: Prune, clean up (prune is git's own, which also forgets the worktrees whose folder is gone, and this does not), delete

**Recipe**:
A command a board names once in its file, which an artifact type cites (ADR 0099). French: *recette*.
_Avoid_: Script, task, preset

**Server** (of a card):
A process launched on a card's work folder when the Director asks, for an artifact that says what to look at and at which commit; it is
not itself an artifact (ADR 0097). French: *serveur*.
_Avoid_: Dev server, preview

**Merge a pull request** (from a card):
The Director runs the board's merge recipe on one pull request of the card, and the forge's reading of it, not the command's exit code,
says whether it is merged (ADR 0099, amendment of card 471). Not *merged* (an intake), *publish* nor *delivered*. French: *fusionner une PR*.
_Avoid_: Land, ship, publish

**Publish (a review)** (from a card):
The Director sends the comments he wrote on lines of a pull request's diff, and no publication has carried yet, as one review on that pull
request (ADR 0099 and ADR 0053, amendments of card 545). French: *publier une revue*.
_Avoid_: Post, push, export

**Board template**:
A board's file that names nothing of one instance, offered by a source: pulled, it becomes a board of the instance, the Director naming
the repositories it leaves empty (ADR 0093). French: *template de board*.
_Avoid_: Preset, blueprint, manifest

**Guide** (of a board):
A Markdown file of the instance (`[board] guide`) holding what belongs to the board and to no agent: its repository, branch and test rule. Every session under the board gets it after its agent's own instructions (ADR 0121). French: *guide*.
_Avoid_: Brief (the work told at the start of an assignment), README

### Plan

**Plan**:
What the Director means to do before any card is born: its intakes, gathered into features, ordered by their dependencies, staged into
releases and placed on horizons. One per instance; it moves no card, it only arms them (ADR 0110). French: *plan*, *planification*
(its page).
_Avoid_: Roadmap (its tab), backlog, project, board

**Intake**:
An idea or a GitHub issue taken into the plan before any card: *raw*, *unclear*, *ready*, then *armed* once its one card is born. It leaves by
being *dropped*, with a reason, or *merged* into another (ADR 0110). French: *entrée*.
_Avoid_: Entry (a gate's), item, ticket, issue (GitHub's)

**Handoff**:
The passage of a feature from one team to the next in hub mode: a dependency of the plan, crossed when a Director arms the next card, which
carries the dossier the sending team deposited before its gate. Never a state or a mechanism of its own (ADR 0119). French: *remise*.
_Avoid_: Passation (the word of a steward's relief), handover

**Addressee**:
The Director an intake names, optional: the card armed from it is born in his name and runs at his runner, whoever arms it (ADR 0119).
French: *destinataire*.
_Avoid_: Assignee, owner, recipient

**Feature**:
Intakes gathered under a **destination**, what is true once they are finished, across boards and before their cards are born; its
progress is counted in intakes. It is not a parent card. French: *feature*, *destination*.
_Avoid_: Epic, theme, parent card, project

**Dependency**:
An intake, or a card, **blocked by** another, never in a loop. An intake is not armed until its blocker ended in success, which touches no born card; a card declares its blockers, all of its board (ADR 0124). French: *dépendance*, *bloquée par*.
_Avoid_: Link, prerequisite, relation (a card's)

**Frontier**:
The ready intakes whose blockers all ended in success: what may be armed now; computed, never kept. French: *frontière*.
_Avoid_: Next, line (a board's), queue

**Release**:
A named milestone of the plan, in order, holding features, its date indicative: *ready* when each of its intakes is finished, dropped
or merged (one at least), *delivered* when the Director says so, then frozen; the core knows no tag (ADR 0063). French: *release*,
*prête*, *livrée*.
_Avoid_: Milestone (GitHub's), version, tag, channel

**Horizon**:
When the plan means to do something: one of the ordered buckets its file declares (by default *now*, *next*, *later*), kept on what
has no container; what is contained takes its container's. French: *horizon*.
_Avoid_: Sprint, quarter, date, column (a board's)

**Cut**:
How the plan's page lays it out: its columns (horizon or release) and its rows (feature, board or none), from a closed list, kept in
the address; the plan decides what a tile is. It also holds the boards the page is limited to (all by default). French: *coupe*.
_Avoid_: View, lens, layout, filter

### Queue and host

**Queue**:
The line of the long commands sessions and Directors ask to run (a test suite, a build), one per runner: each waits its turn and is kept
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

### Console

**Shell**:
The console's `app/`: its layout, its frame, its base components, its look, and the deep modules every layer uses to read, act, write,
bind keys and speak the reader's language and time; it names no brick, but in the layout. French: *coque*.
_Avoid_: Socle, kernel, core, app

**Day network**:
The page of Observabilité that draws one UTC day of the journal as a network around Debussy: agents, cards, artifacts, repositories,
skills and MCP servers. What it draws at a minute depends on the lines and runs up to that minute alone. French: *réseau* (the tab
« Réseau »).
_Avoid_: Graph, network (the delivered cards' own view)

**Layer** (of the console):
A brick's Nuxt layer, `layers/<brick>/` (the instance and each extension have one too), which reaches another layer through its
**interface** alone. French: *couche*.
_Avoid_: Module, feature (a plan's), plugin

**Interface** (of a layer):
What another layer may use of it, listed and pinned in `layers/<brick>/interface.json` (ADR 0104): its addresses, and the regions and
presenters it offers; the rest is its own, even what Nuxt auto-imports. French: *interface*.
_Avoid_: Surface (a **composer**'s place), API, exports

**Page**:
A route of a layer: it reads its **address** into identifiers, declares its meta and places its regions and presenters in the **page
frame**. French: *page*.
_Avoid_: View, screen, route

**Region**:
A part of a page that does its work alone (ADR 0104), `<Name>Region.vue` and its composable: identifiers in, it reads, reads again and
acts, and emits almost nothing. French: *région*.
_Avoid_: Container, panel, section, island

**Presenter**:
A component with no effect, props in and events out, at most 20 entries (ADR 0104). French: *présentateur*.
_Avoid_: Dumb component, view, widget

**Relay**:
A layer's `use<Brick>Api`: one function per route of its brick, with no rule, called by its layer's composables alone. French: *relais*.
_Avoid_: Client, service, API

**Read** (of the console):
What a page or a region asks of the gateway under a key (`usePolledRead`): shared by whoever reads the key, read again when the ledger
moves (ADR 0087), never while the tab is hidden. French: *lecture*.
_Avoid_: Fetch, query, subscription, poll

**Act**:
What the console sends the gateway on a gesture of the Director (`useAct`): its failure said, never retried. French: *acte*.
_Avoid_: Action, mutation, command

**Command**:
What the console does on demand, known by its id, its label and its keys (ADR 0031); not a command of the CLI. French: *commande*.
_Avoid_: Action, hotkey, shortcut (a command's keys)

**Address**:
A page's URL, written by its layer alone (`cardPath`), which also keeps the page's choices (`?vue=`): with a read, the only state two
regions share. French: *adresse*.
_Avoid_: Link, route, path

**Page frame**:
What the shell gives every page (`<AppPage>`): its width, its header and its **rail** of **folds**, which the page fills and never
wires. French: *cadre*, *rail*, *pli*.
_Avoid_: Layout, sidebar, drawer

**Focus** (of a page):
The mode of a page that gives its content the whole width: its **rail** folds into its gutter from the first render, and what the page draws beside its content (a card's course) steps aside (ADR 0104). The mode of a page, not the keyboard's focus. French: *focus*.
_Avoid_: Zen mode, full screen (a viewer's, `f` on an image), maximise, keyboard focus

**Composer**:
The one field where the Director writes (`<BaseComposer>`); where it sits is its **surface** (ADR 0081). French: *surface d'écriture*.
_Avoid_: Textarea, input, editor

**Message catalogue**:
A layer's texts in French and English, each key under its layer's prefix (ADR 0082). French: *catalogue*.
_Avoid_: Translations, strings

**Pure model**:
What a layer computes to draw (`utils/`), with no effect and no rule of the domain, one file per concept. French: *modèle pur*.
_Avoid_: Model alone (a session's), helpers, business logic

**Deep module**:
A design word, not a part of Debussy: a small interface over much behaviour (AGENTS.md); a brick, a layer and a region are meant to be
one. French: *module profond*.
_Avoid_: Module alone (the domain's)

**Waiting screen**:
What the console shows while it cannot reach its server, and what the Director's door is drawn on: the instance's **scene**, or the lake
*Clair de lune*, behind a cartouche that names the instance and the Debussy that runs it; the reader chooses it animated, still or bare
(Appearance). French: *écran d'attente*; in the code, the *curtain* (*rideau*).
_Avoid_: Loading screen, splash, loader

**Hub** (of the waiting screen):
The waiting screen filled with the console's links, each hung on a thing of the lake, by one gesture (`g l`, Appearance) that also empties it, and each time the Director's door opens; the rest waits
on its shore. In a phone, an ultra-wide or an instance's own scene the links stand in a column. French: *le lac*.
_Avoid_: Home, menu, launcher

**Scene** (of the waiting screen):
The drawing of the waiting screen: data in the curtain's vocabulary, layers of colour roles and motions (ADR 0114), which an instance
declares (`[instance] curtain`) and the core checks and rewrites; without one, the lake. French: *scène*.
_Avoid_: Background, wallpaper, theme

**Walkthrough** (*la visite*):
The narrative a developer deposits with their pull request: steps that say why the diff changes, each drawn on it by anchors (ADR 0120). A board declares its type with `walkthrough = true`. French: *la visite*.
_Avoid_: Tour, review notes, changelog

**Step** (of a walkthrough):
A part of the walkthrough, opened by a level-2 heading: its title, its why, at most one point of attention (`> [!WARNING]`), its anchors (one at least) and
the contexts it quotes. French: *étape*.
_Avoid_: Section, slide

**Preamble** (of a walkthrough):
What a walkthrough says before its first step, a first level-1 heading apart: its summary, shown at its head (ADR 0120).
French: *préambule*.
_Avoid_: Intro, abstract

**Anchor** (of a walkthrough):
What a step designates in the diff: a file, a side and lines, written ```` ```diff path:from-to ```` with no body. It points, it never
copies; its print is the text of the lines at the deposit, which tells when it is **outdated**. It may carry a one-line legend (` : …` after
the address). French: *ancre*.
_Avoid_: Excerpt, snippet

**Outdated** (a step or anchor):
Said of an anchor whose lines no longer hold, on the card's branch, the text they held at the deposit; the step stays readable. The rule is
the one of a review comment's line. French: *périmée*.
_Avoid_: Stale, broken
