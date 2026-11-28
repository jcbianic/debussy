# Debussy

Debussy lets one person, or a few, its Directors, get a lot of work done by Claude Code agents without losing control of it. These are its
words; the code, the commands and the console speak them.

## Language

### Debussy as a whole

**Director**:
A person who directs Debussy: they own the intent and take the decisions. An instance has one or several, its **peers**, each known by
their login, which is the key of their acts (`director:<login>`; the code still says `director` alone, the Director unnamed, and a line from before names no one else). A Director is not renamed: another login is another Director. Debussy takes as a Director whoever opened the hub's door, at the console or a terminal outside any session, as declared, never proven (ADR 0018); the console's door asks them their login, or their key (ADR 0027).
_Avoid_: User, operator, admin

**Director's key**:
A secret kept in the instance's runtime, one per hub, which signs the console's **sessions**, those of every Director: a session opens the gateway to a browser for a day.
Until a Director sets their login, the key opens the door too, given by the link `debussy start` prints. French: *clé du Directeur*.
_Avoid_: Token, password, authentication (it proves nothing)

**Director's login**:
A Director's name and a password, which they set on a terminal (`debussy director password`) and which then open the console's
door, in place of the key; one login per Director. The name is the Director's own, for Debussy to show, and is their key `director:<login>`: it is never changed. Like the key, it makes speaking to the gateway as the
Director harder for a session, never impossible: a session runs as the Director's user (ADR 0027). French: *login du Directeur*.
_Avoid_: Account (a harness's account is another thing), user, credentials

**Named Director**:
A Director who signs as a *login*: `director(login)`, whose key is `director:<login>`. The anonymous Director (`DIRECTOR`, key `director`)
is whoever opens the door with the key, and the author of the lines from before. Both are recognised by `is_director`, never by an
equality (ADR 0102). French: *Directeur nommé*.
_Avoid_: User, account

**Login** and **name** (of a Director):
The *login* is the identifier, `[a-z][a-z0-9-]{0,31}`, stable: it signs the Director's acts and never changes when the name does. The
*name* is what a person reads and may change. Until T2 the Director's login was only a name (ADR 0027); the two are split (ADR 0102).
French: *login*, *nom*.

**Core**:
What every instance runs, whatever its context: the domain and the edges that serve it.
_Avoid_: Engine (the engine is an actor, below), platform

**Domain**:
The bricks taken together: every rule Debussy holds, with no command line, HTTP or screen in it.
_Avoid_: Backend, business layer

**Brick**:
A part of the domain with its own words, rules and share of the ledger, that the Director names as one thing: *Session*,
*Agent*, *Board*, *Card*, *Host*, *Queue* and *Account*. Every instance has every brick. French: *brique*.
_Avoid_: Module (a module of the domain is not a brick, below), feature, plugin, domain (one brick is not the whole domain)

**Module** (of the domain):
A part of the domain that is not a brick: it has its words and rules, sometimes a table of the ledger, but the Director does not
address it as a thing of its own, so it has no command, route or console layer of its own, and the bricks reach it through its
interface alone. The **instance** is one (its mode on this machine), **Artefact** another (the artifacts' table, ADR 0060),
**Journal** a third (the journals' lines, ADR 0062), **Cycle** a fourth (a board's rules, ADR 0065), **Ids** a fifth (the registry of emitted ids, ADR 0076), **Chantier** a sixth (the **worksite**, ADR 0083). A table belongs to one brick or one module, whose store alone writes it. French:
*module*.
_Avoid_: Brick, library, helper

**Edge**:
A way into the domain that holds no rule of its own: the command line, the gateway, the console.
_Avoid_: Layer, interface, front end

**Gateway**:
The edge the console speaks to: it reads the bricks and carries the console's acts to them. It is the hub's.
_Avoid_: API, backend

**Console**:
The screen through which the Director sees and steers Debussy. It decides nothing: it shows what the gateway gives and passes on
what the Director does.
_Avoid_: Dashboard, back office, UI

**Palette** and **Style**:
The two things the console's appearance is made of, chosen apart. A **palette** is the colours (light and dark, each readable); a **style** is
the rest: fonts, radii, density, textures. Any palette goes with any style; a browser with no choice has Orbite and the dark mode. The
console's own, or pulled into the instance as data (`palettes/<word>.toml`, colour tokens only, no CSS: ADR 0093); a style is pulled as data
too (`styles/<word>.toml`, bounded values on a console style, no CSS). Not the commands' palette (⌘K), which is a list of commands. French: *palette*, *style*.
_Avoid_: Theme

**Skin**:
The Library's shelf that gathers the palettes and the styles a source offers; once pulled, they are choices in the Appearance page. Not a
kind: the palette and the style are each one, chosen apart (ADR 0093). French: *skin*.
_Avoid_: Theme, look (a board's icon and colour)

**Shortcut**:
A key with its modifiers (`meta+k`), or two keys one after the other (`g s`), that does one of the console's commands: go to a page,
show a view of it, a gesture of the console. Each command has its own; the instance may choose others in its `debussy.toml`
(`[shortcuts]`, by the command's id), which apply at once, without a restart. The palette lists those of the moment, the Raccourcis page
every one, and edits the instance's choice (ADR 0031). French: *raccourci*.
_Avoid_: Hotkey, keybinding

**Ledger**:
The single record Debussy keeps of what happened in every brick, and the authority on it, held by the hub alone. A brick owns its share; the shares may
refer to one another. French: *registre*.
_Avoid_: Database, store, state

**Engine**:
Debussy acting on its own account rather than for a person: its pass, or an extension acting in Debussy's name. It is the hub's: the ateliers report, the hub decides.
_Avoid_: Core, system, bot

**Pass**:
The engine's round over every brick, repeated on its own, at the hub: it settles the runs that ended and delivers what was held.
_Avoid_: Tick, tend

**Extension**:
An optional capability an instance turns on or off. It names the core, the core never names it, and removing it leaves Debussy
whole. The instance declares it (`[extensions.<name>]` in its `debussy.toml`); its package says it provides one (an entry point of the
group `debussy.extensions`), and Debussy finds it there, at start (ADR 0057).
_Avoid_: Module, plugin, integration

**Instance**:
What configures Debussy for one context so that its behaviour can be reproduced, kept in a repository of its own, outside
Debussy's: its definition (`debussy.toml`: id, name, version, icon, Product) and its configuration, its runtime's among it. It is
versioned (its own tags `vX.Y.Z`) and may edit itself. Its Data live out of its repository (`~/.local/state/debussy/<id>`, at the hub and in each atelier) and
change through Debussy only. Not a brick: every brick runs for it (ADR 0015). The Guildery is one, Mauricio another.
_Avoid_: Deployment, project, fork, dev instance

**Runtime**:
The Debussy that runs for an instance on a host: the version it runs, the versions its channel offers it, and its own start, restart
and update. One per instance on each host (on the hub's, it runs the hub and its atelier; on a Director's, their atelier, at the hub's version); its configuration lives in the instance's repository, its Data on the host, in its folder.
Updating moves the version of Debussy the instance pins, which every host that runs it then follows. It names no brick: what it went
through is lines of its journal, which the instance reads.
_Avoid_: Installation, deployment, engine (an actor)

**Pin**:
The version of Debussy an instance runs: the tag of `debussy-cli` in the instance's `pyproject.toml`, which `uv sync` reads. A runtime's
update moves it, then commits and pushes it in the instance's repository, so that every host that runs the instance follows (ADR 0064
D4). That commit is Debussy's own, never an agent's; a push the remote refuses is a failure that is said, and nothing is merged.
French: *épingle*. Reserved to Debussy's own version: what the library pulls has a `version`, never a pin (ADR 0088).
_Avoid_: Lock, version file

**Stage** (of an update):
Where an update is, as its cycle says it and the console follows it: *preparing* (the ledger copied, the pin moved, the packages synced,
the next console built beside the one that serves, all while Debussy serves), *ready*, *switching* (it stops a second or so and runs the
new code, the migrations applied), *pinning* (up on the new version, its pin committed and pushed), then done or failed with why. A
failed step puts the pin back and leaves Debussy running as it was. French: *étape*.
_Avoid_: Step (a command of `debussy test`, a queue job)

**Channel**:
Which tags of Debussy a runtime takes: `stable`, the published versions only, or `nightly`, the nightlies too. Part of the runtime's
configuration, so every host that runs the instance follows the same one.
_Avoid_: Track, ring, mode

**Nightly**:
A pre-version of Debussy the Director tags on its way to the next published version, which only a runtime on the `nightly`
channel takes; once tagged, it never moves (ADR 0015, amended 2026-11-14). French: *nightly*.
_Avoid_: Snapshot, dev version, release candidate

**Product**:
The repository an instance moves forward (`owner/name`, `product` in its `debussy.toml`): what its sessions work on and deliver to.
One per instance. It is not the instance's own repository, which holds its definition and configuration. Debussy does not check
that it answers: an agent that clones it finds out (ADR 0063).
_Avoid_: Target (a board's figure), project, codebase

**Git**:
The module of the core that holds what Debussy still asks of git and GitHub itself, and nothing else of the core runs `git` or `gh`
(ADR 0063): the issues of a repository a card is armed from and the state of a pull request a link shows (`gh`), what a branch
changed (its diff, which the Director reads and comments), Debussy's own versions (its repository's tags, its checkout) and the root
of the tree `debussy test` runs in. The rest is an agent's: it clones, branches, commits, pushes, opens its pull requests, and
declares what Debussy needs of it (a capture's commit). A module, not a brick: it names none and has no table.
_Avoid_: VCS, forge

**Account**:
The account a harness's CLI runs under, one per atelier and harness (the hub's atelier under the account the instance designates). **Claude Code's**: the one its `claude` is logged in to; Claude Code
keeps it, Debussy keeps no token of it, shows it (logged in or not, who, on which plan, and its **quota**: the share used of each
rate-limit window, as Claude Code reports it in the runs, or a tiny probe when none ran lately), keeps the quota's history (its
**consumption**: how each window's share moved, a reading per 5 minutes, 31 days) and the **expected account**, and asks Claude Code
to log in or out, the Director's act alone. **Mistral Vibe's**: an API key made at the Mistral console and kept in the instance's Vibe
folder, shown by its last four characters and never again, tried by the smallest run of Vibe (*check*); Vibe says neither who nor which
plan, and Debussy keeps no quota or expected account for it. Both stand behind one second port (`Provider`), which the Account brick
asks to say its state, log in, log out and check; a logout is refused while a session of that harness runs. A brick, beside Board and
above Session: its tables are the quota's history and the expected account (ADR 0020, D12).
_Avoid_: User, login, profile

**Pace** (_rythme_):
Where a quota window stands against its **target**: the share used against the share of the window that has elapsed (`below`, `on` or
`above`). Computed by Account for each window; not the quota's level (`within`, which the routines read: ADR 0041), nor a board's
target (ADR 0078, a figure to reach).
_Avoid_: Level, rate

**Pacing** (_mode de consommation_):
What the Director asks of the quota, set in the quota's popover with no restart: `burn` (« Tout brûler », nothing held back) or `target`
(« Suivre la cible »: while the followed window, five hours or seven days, is above its target, a message that would start a run is held,
a soft gate `PACE` after `BUDGET`; an unknown or stale quota holds nothing). Use outside Debussy (terminal, claude.ai) counts in the same
window (ADR 0085).
_Avoid_: Pace (that is a window's state), throttle, quota

**Harness**:
The agent CLI a session runs on: `claude` (Claude Code) or `vibe` (Mistral Vibe). It is fixed at the session's birth, from the `harness` key
of its agent's file (absent: `claude`), like its owner and its role, and a relief keeps it. The Director changes an agent's harness from its page: the model and the effort leave the file in the same write, and the switch is refused while the harness cannot launch (ADR 0090, amended); sessions in progress keep theirs. Each harness has one adapter in the Session
brick, which translates the **Kit** into its command line (ADR 0090). French: *harnais*.
_Avoid_: Runtime (a Debussy running on a host, ADR 0064), provider, engine

**Kit**:
What a session is given to run on, in the words of no harness: its agent's instructions, the file of the repository's context, the tools
it has and those it never has (whole or by pattern), its skills (names, or the folders of those installed when it is isolated), and the
model and effort its agent declares. The Agent brick works it out at each launch and composes no option; each harness's adapter translates
it (ADR 0090). It takes the place of `Launch.args`. French: *kit*.
_Avoid_: Profile, args

**Connector**:
An MCP server an agent may use. The instance defines it once in `mcp.toml` at its root (`command`, `args`, and the *names* of the variables
it is given, whose values stay in `.env.local`); an agent names those it has in its `mcp` key (absent: its sessions keep the account's
connectors; `[]`: none). A launch gives the session those servers alone, as the Kit's `mcp` (ADR 0098). Its state, from what the runs said of it (`connected`, `failed`, `unknown`, `undefined`, `undeclared` when seen without being given), is one rule in Agent (ADR 0098, D10). French: *connecteur*.
_Avoid_: Plugin, tool (a connector's tools are `mcp__<server>__<tool>`)

**Expected account**:
The account an instance's sessions are meant to run under, by its email, chosen by the Director and kept in the instance's ledger
(local to the host, never in `debussy.toml`). When Claude Code is seen logged in to another, the console warns of it: the sessions
consume another account's quota. A warning, never a gate (ADR 0020, D9). Each atelier has its own.
_Avoid_: Default account, required account

**Data**:
What a running Debussy keeps on its host to go on and to remember: the ledger, the files of its runs. It is never versioned. If it
is lost, Debussy starts again with a gap in its memory. With a hub, the ledger and the media are the hub's; the files of the runs, the clones and the worksites are those of the atelier that ran them.
_Avoid_: State (one snapshot of Data), runtime

**Instance context**:
What tells a command which instance it acts for and where that instance is: its folder, its Data, the checkout or virtualenv Debussy
runs from if any, and this machine's settings for it. The Director's commands and Debussy's own carry it; the work Debussy launches for an agent (a
session, a job, a test step) never does, and reaches the instance through its **launcher** (ADR 0075). French: *contexte de l'instance*.
_Avoid_: Environment (all of a process's variables), configuration

**Launcher**:
The `debussy` the work Debussy launches finds first on its PATH, kept in the instance's Data: it runs the Debussy that runs the instance,
with the instance's context. An agent's `debussy` reaches the instance through it; the code the agent builds does not (ADR 0075). With a hub, inside a session it is a client of the hub: it carries each command (its arguments, its files, its **run token**) to the hub, which runs it and answers its output and exit code, and it never opens the ledger; only the atelier's own verbs, those that touch its machine, run where it is. French: *lanceur*.
_Avoid_: Shim, wrapper, alias, remote CLI

### Hub and ateliers

The words of the multi-Director mode (card 219): one **hub** holds the instance, each Director's machine runs an **atelier**. The code is not there yet; these entries name the target, and the ones that already hold in the code say so.

**Hub** (*siège*):
The one Debussy that holds an instance's ledger and media, runs the engine's pass and serves its gateway and console; every Director and every atelier speaks to it, and nothing runs while it is out of reach (*unreachable*: there is no offline mode). One per instance, with an atelier of its own for the work no Director carries: the stewards, the routines, the archivist; that atelier runs under an account the instance designates, a board's work belonging to no Director. French: *siège*.
_Avoid_: Server (a card's), seat (a post's word, and a licence's), host (a machine), headquarters, master, instance (what is configured, not where it runs)

**Atelier**:
A Debussy that runs the runs the hub gives it and reports them back: their processes and transcripts, the worksites and their servers, the queue, the machine's measures, the account they run under. Each Director has one, and one only, on their machine, the hub one of its own; it keeps no ledger, decides nothing and, without the hub, starts nothing. A session runs on one atelier, fixed at its birth from what it works for: its card's Director's, its Director's, or the hub's. French: *atelier*.
_Avoid_: Workshop (too close to Worksite), worker, node, client, runner (Session's adapter, which launches a run on an atelier), post (*poste*: an agent's; the Director's machine is a host)

**Absent** (an atelier):
An atelier the hub has heard nothing from for longer than it allows. The work it carries waits, and says what it waits for; past that delay its runs that were going are **lost** (a run's status, already the one of a run whose process is gone with no exit code: its end will never be known), and **lost is final**: what the atelier reports when it comes back goes to the trace, never back into the run's status. Its sessions stay its own. Not *unreachable*, which is the hub as an atelier sees it. French: *absent*.
_Avoid_: Offline (there is no offline mode), down, dead, lost (a run's, not an atelier's)

**Transfer** (*transfert*):
Giving a card to another Director, or to none, so that its work runs on another atelier: its handler's next session and its delegations' start there, with the card's journal for memory; no session moves, its context stays on the atelier it ran on. Any peer may transfer a card: it is how a card whose atelier is absent goes on. Not a **relief**, a steward's post handing over at its threshold. French: *transfert*.
_Avoid_: Relief (*relève*, a steward's), handover (a relief's memory), move (a card's change of state), migration, reprise (French: the resume of a pause)

**Card's Director** (*Directeur de la carte*):
The Director a card is addressed to: its waits count in their « À vous », its work runs on their atelier, under their account. Not its owner, a card has none: any peer decides on it. A card born of no Director (a routine, a steward) has none until one takes it: its work runs on the hub's atelier, and it is addressed to every Director. French: *Directeur de la carte*.
_Avoid_: Owner (an assignment's, a session's), assignee, requester (who created it), sponsor

**Peer** (*pair*):
Another Director of the same instance. Peers are equal: none outranks another, each may take any decision, answer any question and transfer any card, and the journal says which one did. French: *pair*.
_Avoid_: Co-director, admin, colleague, partner (an agent's, in its delegations), party (anyone a session or a card deals with)

**Seen** (*vu*) and **stale** (*périmé*):
What a Director's act on a card carries, **seen**: the place of the last line of its journal, or the version of the deposit, they had before them. The act is **stale** when a line it bears on came after that place (a peer's act on the same decision or question, a new deposit of what it judges, a new version of an artifact): it is refused (`STALE`), nothing is written, and the Director reads again. Today only the send of a questionnaire's box holds it (`STALE`, the box rewritten since the version seen); the multi-Director mode extends it to every act a peer may race, the deposits of an artifact included. A stale act is never written; a decision that is no longer *fresh* was written, and stays. French: *vu*, *périmé*.
_Avoid_: Conflict, outdated, lock, version, late (the Director's wait)

**Run token** (*jeton de run*):
The secret a run is given at its launch, which its CLI presents to the hub with each command and from which the hub derives the caller: that run's session, for as long as the run, or a job it asked for (a detached one too), goes on. It names the run and proves nothing: the runs of one atelier share a user, and for the hub an atelier's sessions act for its Director (ADR 0018). A terminal outside any session has none: it passes the hub's door as the console does, with its Director's login. French: *jeton de run*.
_Avoid_: Token alone (an artifact's deposit has one), key (a party's, the Director's), session id (what a session claimed before), credential, pass (the engine's)

### Sessions

**Session**:
A conversation with an agent, as close as possible to a Claude Code session: the same context from one run to the next. Its atelier is fixed at its birth, as its harness is. It is
*active* while a run is going, *at rest* otherwise, and a message can always wake it, even archived. Callers address it by its
**name**, unique among the sessions not archived.
_Avoid_: Thread (that is the line of work), agent, conversation thread

**Run**:
One execution of a session, which handles a batch of messages; the runs of a session are numbered from one. It runs on an atelier.
_Avoid_: Job, task, turn (a turn is one exchange inside a run)

**Message**:
Something told to a session, kept until a run reads it, with the files attached to it, if any (ADR 0043): a run reads them at their path. A text the Director writes keeps its **attachments** where the text is kept (ADR 0080): with the message for a session, with the card for its brief, a decision's note, a reply or a comment. An attachment is no artifact: it carries no type.
_Avoid_: Prompt, mail

**Owner**:
Who a session works for, one and only one, given when it is created and never changed: a Director, another session, *external* (a
session started outside Debussy's model, whose owner is told nothing), or something of another brick, such as an assignment, a card or a board. The Session brick knows only the first three: something of another brick is an opaque `<kind>:<ref>` that it keeps, shows and
filters on, and never reads (ADR 0016). An assignment owns its sessions (ADR 0028, 0042); a session owns the sessions it
starts unless it names another owner. An assignment has an owner too, in the same words: a card (its handler), a board (its
steward), the instance, the Director, or another assignment. So has an artifact: what it is deposited on (`card:<id>`), opaque to
the module Artefact (ADR 0060).
_Avoid_: Parent, holder, creator, requester

**Requester**:
Who asked for a session or one of its runs (a Director, a session, the engine): a fact kept for the record, distinct from the
owner.
_Avoid_: Owner, author

**Title**:
What a session is for, in a few words, for a human to recognise it; it can change, unlike the role. A conversation the Director opens is
born with the first non-empty line of their message as its opening title (the fallback, composed, only when they said no words).
_Avoid_: Label, description, name (the name is the handle callers use)

**Sub-session**:
A session whose owner is another session. A session with its sub-sessions, and theirs in turn, from the highest one, is that
session's **tree**; seen over time, the runs of each and every message from the run that said it to the run that read it, it is the
session's **DAG**. When one of its runs ends (done, failed or lost, not stopped on purpose), its owner is told, by the pass: a
session that delegated is woken to go on. A session whose tree's root works for something of a brick above (`<kind>:<ref>`) creates no sub-session by name (`FREE_SESSION`, card 131): it delegates through its brick; the Director's sessions and theirs do. French: *sous-session*.
_Avoid_: Subagent (Claude Code's native subagent is a step inside a run: no name, never woken, never archived), child, worker

**Learning card**:
A card of the instance's own board (`self = true`) born from an agent instead of an issue, when the Director asks that agent to learn from its assignments (a **request** asked from that agent, ADR 0101): `cards.learns` keeps the agent, fixed at birth, and the brief carries what the learning is told. One open card per agent (`LEARNING`). Its handler leads the change to a pull request the Director merges; the core proposes and decides nothing. French: *carte d'apprentissage*. See ADR 0029 (amended), ADR 0042 D8.
_Avoid_: Proposal, learning (the former `hr` path)

**Link**:
What a sub-session, or a session drawn under another by a brick above, and the session it hangs from said to each other: every message from one to the other, both ways, in order and word for word,
with the results of the sub-session's runs. French: *lien*.
_Avoid_: Edge (a drawing word), channel

**Thread**:
The line of work a session belongs to, named freely; several sessions may share one. French: *fil*.
_Avoid_: Topic, project, context

**Caller**:
Who asks for an act, as declared, never proven: a Director (`director:<login>` once named: the kernel's key already says it, nothing sets the login yet), a session or the engine. Inside a session the hub derives it from the run's **run token**, never from what the session says; a message's **sender** is derived from its
caller, never claimed. A right that rests on the caller guards an honest party against a mistake, never Debussy against a party
that lies about who it is (ADR 0018).
_Avoid_: User, identity

**Party**:
Anyone a session deals with: its owner, its requester, a message's sender. A party is shown the same way everywhere: by its **key**,
which a link follows and a filter matches (a session by its id, never its name, which archiving frees; `director`, or `director:<login>` for a named Director; `engine:sweep`;
something of another brick as it was given), and by a name for a person. The one who wrote a journal's line is its **actor** (`actor`, its key; `actor_name`), a party like the others.
_Avoid_: Participant, entity

**Trace**:
What a session's runs did, read from what Claude Code reported and from the session's folder: what they said on the way, the tools
they called and what they answered, the files changed, the skills, the connectors, the permission mode, how full the context is,
the repository and branch it works in. It is read apart from the session, because it costs more, and at the atelier that ran the session: while that atelier is absent, it is not read.
_Avoid_: Log, history, telemetry

**Tell**:
The one act of speaking to a session. It **starts** a new session, **resumes** one at rest, **queues** the message while a run is
going, or **holds** it while a soft gate objects; creating a session is a tell with its start options.
_Avoid_: Send, spawn, resume (as an act of its own)

**Stop**:
Interrupting a session's current run; the session stays and can be told again.
_Avoid_: Kill, interrupt, close

**Archive**:
Taking a session out of the default lists and freeing its name. It is not an end: a tell on the session's id wakes it, with the
same context and the same owner. A card is archived too, never deleted: it leaves the default lists and its board, keeps its journal,
whose line says who archived it and why, and its state no longer changes; its number still answers, and its sessions stay its own.
**Unarchiving** a card brings it back: in the default lists and on its board, at the state it was archived at (a stray if its board
no longer declares it), its state free to change again; a line of its journal says who brought it back and why. French: *désarchiver*.
_Avoid_: Close, delete, remove; restore, reopen (for unarchiving)

**Outcome (of a conversation)**:
How a conversation with an agent ended: *done* or *dropped*, set on its assignment when it is closed (the assignment's sessions are archived
first), and read only while the assignment is archived. A message to the closed conversation clears it; the conversation stays archived.
French: *issue* (« faite », « abandonnée »). ADR 0092.
_Avoid_: Status, result, reason (the session's `archived_reason` is free text)

**Annotate**:
Changing a session's title, by the Director, its owner or the session itself; it never wakes the session.
_Avoid_: Rename (the name does not change), edit

**Gate**:
A check before a run starts. A **hard gate** refuses, and nothing starts. A **soft gate** holds: the message is kept, and the pass
delivers it once the gate opens, so a caller never retries.
_Avoid_: Guard, lock

**Pause**:
The hard gate the Director sets on a host (an atelier's, once there are several) to refuse every new run. A **board** can be paused too (ADR 0048): it starts no card in
line and opens no routine, the cards at work finish, and its capacity stays as it was. A board's **state** has its own pause
(ADR 0037): it places no card that was not there. A **card** can be put aside by the Director alone (ADR 0059, *paused*): Card starts
and tells nothing for it, what is told to its handler meanwhile is kept and told once, in one message, when it resumes; a run
under way finishes, and Session launches nothing for it, its delegations' sessions too: its owner's launch terms say `paused`, asked of the root of the chain of owners. It holds no place, its board's nor its state's, and no steward is summoned for it until it resumes. The **queue** can be paused too (ADR 0052, amended): the Director holds the line, what is asked is accepted and waits with its
reason, what runs goes on, and the pause is kept in the ledger, so it outlives a restart; it is not Debussy's pause, which refuses.
The five are independent and hold together; each is lifted on its own. A card put aside is **frozen** in the console, the gesture is
*freeze* (French: *gelée*; the gestures *geler*, *dégeler*): only a label, there is no second state.
_Avoid_: Freeze (for a board's, a state's, the host's or the queue's pause), maintenance mode

**Stalled**:
Said of a card whose handler stopped without a word: its activity is *idle*, *failed* or *unstarted* for longer than its board's
`[watch] stalled`, and nothing explains it, no *progress* line (nor a line of a kind its type declares) written since it stopped. The
core computes it as it computes *late*, with the Card brick's clock; it is never kept and takes no state's name (ADR 0046). It needs
no work either: none while a run, a delegation, a message waiting for a place or a job (queued or running) of the card's sessions
goes on. French:
*arrêtée*.
_Avoid_: Stuck, blocked (a gate holds a card), late (that is the Director's wait), dead

**Capacity**:
The most runs that may be going at once on a host (counted by atelier), and how many are; a full capacity is a soft gate. Its *cap* is a setting of the ledger,
the Director's to change from the console with no restart (`DEBUSSY_CAP` is only its first value, ADR 0049); lowering it stops no run.
_Avoid_: Pool, saturation, slots

**Budget**:
The dollars the runs of the instance may cost over a sliding period (24 hours, 7 days or 30 days), set by the Director with no restart; none
is set until the Director sets one. Once the runs started within the period have cost that much, a message that would start a run is held,
and the pass delivers it when the budget is raised or lifted or the period empties: a soft gate, `BUDGET`, after PAUSE and the capacity.
It counts the runs of every atelier. A run counts from its start and says its cost at its end, so what is going on is not yet spent and no run is stopped (ADR 0049).
_Avoid_: Quota (the account's, Claude Code's), limit, spend cap

**Priority**:
The order in which sessions that wait for a place are served, as the instance declares it (`[priority]` of its `debussy.toml`): by
the **kind of post** the agent a session plays holds, then by board, then by state, then by age (ADR 0038). It chooses who takes the next free place; it interrupts no run.
_Avoid_: Rank (what a brick above computes from it), preemption

### Ids and names

**Issued id** (*id émis*):
What Debussy gives a board or an agent at its birth and keeps for ever: six characters in lowercase Crockford base32, the first a letter
(`k7m2qx`), drawn by the module `ids` and recorded in the registry the moment it is made. Nobody chooses or types a new one; its value
always comes from an output of Debussy, and the file `boards/<id>.toml` or `agents/<id>.toml` is named by it. It means nothing and never
changes: only the **name** is renamed. The engine adopts only the files whose id it issued; the format alone proves nothing, as it can be
imitated by hand (ADR 0076). Cards keep their integer, sessions their uuid, vocabulary its words: those are no issued ids. French: *id émis*.
_Avoid_: Slug, key (a **party**'s key is another thing), handle, uuid

**Name** (*nom*):
What a board or an agent is called for the Director to read: a board's `name`, an agent's name (its **persona**'s, else its `title`, else the word of its template: ADR 0096). The only thing renamed, shown
beside the id in every list, deduced from by nothing; two boards may bear the same. The CLI never resolves one to an id. A session's or an
assignment's name is a different thing: a label, and the address of an assignment, composed but never read back (ADR 0076). French: *nom*.
_Avoid_: Id, label (a word of the schema's, ADR 0076, D3), title (a card's)

### Agents

**Agent**:
An identity the instance declares, one file each in its repository: a short title (one line, optional: what the Agents page shows under the name, labelled « rôle » in the console), a description (optional, same status as the title: outside the kit, the prompt and the fingerprint, ADR 0091 D5),
its instructions, its permissions (its skills, the tools it has, the tools it never has), its model and effort, its
**department** (a label: no agent reports to another, ADR 0071). The core declares none: the instance writes them, copying the **templates** the core
offers. The file is the whole of the agent: no board completes it, and it knows no template, no post and no board; a **post** names
it, and what is particular to a post is that post's **brief** (ADR 0067). A post whose agent has no file is served by the **generic agent**. An agent plays **assignments**; it keeps no memory from
one to another, and learns only when the Director asks it to read its assignments and to propose a new version of itself (ADR 0042).
Its name, face and personality are not in its file: a **persona** plays it, which the **distribution** says (ADR 0096).
French: *agent*.
_Avoid_: Role (the former word, ADR 0067), identity, worker, bot, subagent (Claude Code's)

**Persona**:
Who plays an **agent**: a name, a face (an **avatar**) and a personality, in one file of the instance, `personas/<word>.toml`, whose identity is its word, never an emitted id (ADR 0096, ADR 0076). One agent at a time. An agent plays no persona of its own file any more: the persona of the day is the one the **distribution** gives it, at each display and each launch, whatever its assignments were born under. An agent with none is shown by its title, its template's word, or « agent sans nom », and speaks without « Tu t'appelles » nor personality. A persona can be **pulled** from a **source** (its line `[[persona]]` of `library.toml`), with its avatar, at the same version; the pull writes nothing in the distribution, and « Replace » or « Keep » on an update leaves it as it is (ADR 0096). French: *persona*.
_Avoid_: Role, character, identity, profile

**Distribution** (*distribution*):
`cast.toml`, at the root of the instance: one line `<agent id> = "<word>"` per agent, saying which **persona** plays it. The instance's choice, never written in a pulled file. A line whose agent is gone (orphan), whose word has no file, or a persona two agents hold is signalled in the instance's attention and stops nothing. French: *distribution*.
_Avoid_: Casting, binding, assignment (an agent's work, ADR 0042)

**Library**:
The instance's: everything it owes to the outside, written in `library.toml` (committed; `skills.toml` is read one more version, then migrated).
It is made of **sources** and of **pulled lines**, and a **kind** is declared by whoever owns the thing (ADR 0093). A **source** is a Git repository (`owner/repo`), or one folder of it
(`owner/repo/<folder>`, on its default branch), that the instance plugs in: it offers, it gives nothing. A **pulled line** is one thing
taken from a source at a commit, a `[[skill]]`, an `[[avatar]]`, an `[[agent]]` or a `[[persona]]`, with its source, its path there and its `version`; the
file is downloaded into the runtime, or, for an avatar or an agent, written in the instance. **Upstream** is the mechanism that keeps the
copies of the sources, the lines and their versions; it is a module of its own, `debussy.library`, which names no brick (ADR 0093). An **update** is a newer version of what a line pulled, which the Director reads and
applies, in the **Library** page of the console (`/library`: a Catalogue by kind, the Sources, the Updates; the console says *Source* for a plugged
repository and *Library* only for the page and for everything the instance pulls); a pulled line outlives its source, and the file of the instance stays the reference (ADR 0077, ADR 0088).
A skill **of the instance** lives in its `skills/` folder (committed): written there, or **made its own** from a pulled one, which then
follows its source no more. The catalogue is the skills pulled and those of the instance. An agent has no access to the skills of the
repository it works in: it has those **installed** on it (`skills` in its file), taken from the catalogue (ADR 0066, ADR 0078). French:
*bibliothèque (de l'instance)*, *source*, *amont*, *ligne tirée*, *sorte*; *tirer*, *mise à jour*, *faire sien*.
_Avoid_: Pin (for a pulled line: its `version` is the commit it was pulled at, and Pin is Debussy's), lockfile as a name for the concept, registry

**Kind** (of what a library pulls):
What the library module can pull without knowing its meaning: a folder of the source (`skills/`, `avatars/`, `agents/`, `boards/`,
`palettes/`, `styles/`), a form, a rule for the name, a size limit, a check and a mode, **pinned** (downloaded into the runtime, never read by an
agent: the skill) or **copied** (written in the instance). The brick that owns the thing declares its kind; the module returns checked
content, the owner writes the file, the module writes the line. A version is the whole commit; there is no manifest (ADR 0093).
French: *sorte*.
_Avoid_: Type (a card's, an artifact's), category

**Avatar**:
An image the instance keeps as `avatars/<word>.<ext>`: one file, no metadata, no folder around it, which a **persona**'s `face` cites
as it is. A raster image only (an `.svg` from outside is refused: it can carry script), 2 MiB at most. A source offers it at the same path;
pulling it writes the file and an `[[avatar]]` line. Never overwritten (`EXISTS`). When the source moves, the Director sees both images
side by side in the Library's Updates tab (the attention only points to it) and **replaces** (writes the new image, moves the line's version) or **keeps** (leaves the file,
moves the version, so the signal ends): keeping is not ignoring a version, it records the last upstream version he saw (ADR 0088).
French: *avatar*.
_Avoid_: Picture, portrait, face (a persona's `face` is the key that cites it), skin (the console's, not an avatar)

**Collection**:
A sub-folder of a source's `avatars/` (`avatars/<collection>/<word>.png`, one level, no more): the avatars that go together, which the
catalogue shows grouped and the Director pulls in one gesture, skipping what the instance has already. It exists in the source only: the
instance stays flat (`avatars/<word>.png`) and the collection reads in the `path` of the avatar's `[[avatar]]` line. Two paths for one word
in a source are refused (`AMBIGUOUS`). French: *collection*.
_Avoid_: Theme (the palette's and the style's, in the console), set, pack, album (a collection is one folder of avatars, nothing more)

**Agent template**:
A model: an agent's file, complete (instructions, tools, **brief**), that the Debussy package carries and the instance **pulls**. Its id is the
agent it makes (`instance-steward`, `instance`, `board-steward`, `card-handler`, `stage-steward`,
`archivist`), so that a pulled file is read like any other. It names the commands it needs, the instance owning them from then on. It is
not an agent, is no layer of one and has no post: once copied, the agent keeps only its word, `template`, as a provenance with no version, and
no resolution at loading (ADR 0032, 0042, 0067, amended by 0076). French: *template d'agent*.
_Avoid_: Default agent, built-in agent, preset (a board's, ADR 0054), blueprint

**Pull** (a template):
Copy an agent template into a new agent of the instance, `agents/<id>.toml`, where the system emits the id (ADR 0076) and the file says
`template = "<word>"`: the Director's act, refused if an agent already comes from it, never done by `init` or at start. From then on the
file is the agent's alone; `diff` shows its gap with the template today. An agent with no template is born by its name (`debussy agent
create --name`). French: *tirer*.
_Avoid_: Install, apply, import

**Template** (an agent file's `template`):
The word of the **agent template** an agent's file was copied from, written at the top of the file by the pull (`template = "archivist"`): its
provenance, no version, which the agent never receives and which is none of its version. It is how the core finds the agent a post of its own
defaults to (`board-steward`, `instance-steward`, `instance`, `card-handler`): a reference that is a template's word means the agent
whose `template` it is, or the generic agent if none is. `function` stays refused (ADR 0076, amending 0067, D4). French: *modèle (`template`)*.
_Avoid_: Function (refused), role, version

**Generic agent**:
The agent a post gets when no file declares its id: no instruction, every tool Claude Code has. The instance's
attention says which posts are served by it and which template to pull. French: *agent générique*.
_Avoid_: Bare agent, default agent

**Opening message**:
What the core says to a session at its birth: the **data** that change each time (the card, its title, the Director's brief, the board and
its states, the version running), the **pointers** and, until #536, the **pushed grammars**. Never empty (a session is refused a blank
text), never an instruction. French: *message d'ouverture*.
_Avoid_: Prompt (the agent's, in its file), brief (the agent's, in its file; or a card's, the Director's)

**Instruction** (what the core no longer says):
What an agent is told to do and the commands that do it: who it is, how to work, which `debussy …` to run. It lives in the agent's file,
pulled from a template, and in no message the core sends (ADR 0017, A12). Not the Director's *brief* of a card, which is data.
French: *consigne*.
_Avoid_: Prompt, rule

**Pointer**:
A line of an opening or a living message that tells where to read, not what to do (`Relis-la : debussy card show --id n`, an issue's address). Never a git or gh command: git is the agents' (ADR 0063).
It stays in the core, in a closed list that only shrinks (`IN_RUN`, a guard of the stack). French: *pointeur*.
_Avoid_: Instruction, link (a session's)

**Pushed grammar**:
A grammar the core writes into a message (a board's, `debussy.toml`'s, the artifacts' formats) for want of documentation the agent can
read. Transitional: the computed documentation of follow-up #536 replaces it, and the list of the places that push one is emptied then.
French: *grammaire poussée*.
_Avoid_: Schema, format (the grammar's file)

**Kind of post**:
What a post is: Instance Steward, Board Steward, Stage Steward, Task Steward or Handler. It is read from the key of the
board's file (or of `debussy.toml`) that declares the post (`steward`, `handler`, a state's `steward`, the watch's `steward`), never written on
an agent: any agent may be named by any post. French: *type de poste*. In the code the word is still `function` (`Post.function`, `function_name`); its
rename is a follow-up.
Its words, and what the console shows for each: `instance-steward` (Instance Steward), `board-steward` (Board Steward),
`stage-steward` (Stage Steward), `task-steward` (Task Steward), `handler` (Handler). Each brick that gives a word gives its label. The
former words of the four stewards are read as theirs for one version, in `[priority] posts` (ADR 0074).
_Avoid_: Function (the former word, ADR 0067), type (a card's), role, master (the stewards' former word)

**Owns** (a path an agent *keeps*):
A document the instance gives to one agent, its **keeper**, in `owns` of its file (`repo:<path>`, the Product's repository, by default,
or `instance:<path>`): the keeper alone writes it, and no other agent keeps that path or one inside or around it (refused). Its **mode**,
per path, says how the others stand to it: `shared` (default: they read it, and ask the keeper for a change by a request to its post) or
`strict` (they neither read nor write it, and ask by a request). Told in the first message of each session; not yet enforced by the tools
(ADR 0068). French: *garder*, *gardien*.

**Document** (of an agent):
A Markdown file under a path an agent keeps (`owns`): the file stays the truth (`repo:` in the Product's clone, `instance:` in the instance's repository). The
Director reads it on the agent's page, edits it there (written straight in the file, traced, and the keeper told at its next assignment) and asks the
agent about it (its text goes with the question, through the agent's conversation; ADR 0068). French: *document*.
_Avoid_: Artifact (an artifact is deposited on a card)
_Avoid_: Owner (an owner is what an assignment is held for), lock

**Department**:
A label an agent bears, which groups the organisation for the Director. It gives no rank and no right: any agent may delegate to any
other (ADR 0071). French: *département*.
_Avoid_: Team, division, board (a board is a line of work, a department a group of agents)

**Post**:
A kind of post held for a scope by one agent, and the **brief** of the post: the instance (its Instance Steward), a board (its Board
Steward), a state (its Stage Steward), a board's watch (its Task Steward), a card type (its Handler). Every assignment it gives is its agent's; it takes any agent the instance declares. The posts are the organisation of the work: a board's under
its Board Steward's, the Board Stewards under the Instance Steward's (ADR 0042, 0074). French: *poste*.
_Avoid_: Role, seat, slot, position, machine (*poste* is an agent's; a Director's machine is a host)

**Recruit**:
An agent of a board's team (ADR 0079): a **holder** of one of its posts, or an agent its file lists in `[board] recruits`, which holds none and
says its department instead. The board's file declares it, the instance's agents' files say who it is. Recruiting writes the list, it fills no post;
a post is filled from the board's configuration. Its **head** is the holder of the Board Steward's post, the first recruit. A recruit gives no right: the post does. French: *recrue*, *tête*.
_Avoid_: Assigned, member

**Holder**:
A recruit that holds a post of its board. French: *titulaire*.

**Team**:
The recruits of a board, the Board Steward's holder first, then the other holders in the file's order, then the others in the order of `recruits`. It is
unbounded (`None`) when the file has no `recruits` key, the holders alone when the list is empty. French: *équipe*.

**Brief** (a post's):
The work to do at a post, in the board's words: the text of the post's long form (`handler = { agents = "…", brief = "…" }`). It enters play only at an **assignment**, told first to the agent the post draws, after the agent's own `brief` and before the data of the birth; the agent never knows it. For a task a delegation gives, the brief is the text of the delegation; for a card, the card. One mechanism: the brief always comes from the owner (ADR 0067). French: *brief du poste*.
_Avoid_: Complement (the former `[agents.<id>]` of a board), guide, instructions (the agent's)

**Assignment**:
An agent given to an owner, played by sessions: a card's handler, a **relief** of a steward, a delegation. Every session is an
assignment's. It works for one owner, given at its birth, and carries nothing from one owner to another: the handlers of card 12
and of card 15 may be the same agent, never the same memory. One of its sessions is its **current session** (the newest not archived),
the one that hears what is said to it; when that session's context reaches the **threshold**, a handler's assignment starts a new
session, a steward's is relieved. What it cost is what its sessions cost; it is archived when all its sessions are, and a message wakes
it. It keeps no journal of its own (ADR 0028, 0042). French: *affectation*, *mission* in the console (card 89).
_Avoid_: Agent (the identity it plays), session (one of its sessions), job

**Hand** (of a conversation) (*la main*):
Whose turn it is in an assignment, in one word, worked out once by the Agent brick (`AssignmentView.hand`, with `since` and, for the Director, what was said to him): `director` (its session spoke last, answering the Director; with several, the one it answered), `agent` (a run goes on, or a message waits), `queued` (a gate holds it), `failed` (its last run failed or was lost), `idle` (at rest, with nobody owed an answer: it answered the engine or another session, or has no session yet) and `closed` (archived). A session that merely *awaits* is not the Director's turn: it must also have heard him (`SessionView.heard`). French: *à qui la main*.
_Avoid_: awaits (what a session did), turn

**Thread** (of an assignment) (*fil*):
What its owner gave an assignment to hold, written when it is born (`assignments.thread`): `steward`, `stage:<state>`, `task:<n>`, `talk`
or `about:<agent>`. Opaque to everything but Agent's own words (`talk`, `about:`), and what replaces reading an assignment's name to know what
it is (`steward-<id>.2`, `talk-<id>`): a conversation is found by its thread, never by its name. Not the sessions' **thread** (the line of
work a session belongs to, named freely). French: *fil d'une affectation*.
_Avoid_: Name, kind, category, topic

**Version** (of an agent):
What an agent was when an assignment was born: its instructions and its permissions (its skills, the tools it has, the tools it never
has), a board's completion of them included. The assignments born of the same version are counted and costed together; a version is
numbered in the order of its first appearance, and an agent changed back is that version again. Its persona, its model, its effort and
the way its file is written make none (ADR 0042). French: *version d'un agent*.
_Avoid_: Version alone (a card's artifacts have theirs), revision, release

**Delegation**:
An assignment whose owner is another assignment: a subject the Director opens under the Instance Steward, a review a handler asks
for. A session of an assignment delegates to any agent declared that is not already in its chain of owners, itself included
(`debussy agent delegate`, ADR 0071); its delegation works where its own works. When a run of a delegation ends (done, failed or lost),
the Agent brick's pass tells its owner's current session, which goes on; an owner with no session (the Instance Steward) is told
nothing. On its card's page, a delegation's sessions are drawn in the card's tree, under the current session of the assignment that owns it
(`Cards.tree`). An agent's **partners** are the agents it delegates to and those that delegate to it, counted each way over its whole history in one read (`Assignments.delegations`) and shown, a line each, in the Delegation tab of its page (card 194). French: *délégation*.
_Avoid_: Sub-agent (ADR 0028's word), sub-session (a session's), child, helper

**Relief**:
An assignment of a steward's post: it holds the post until its session's context reaches the threshold, then the post hands over to a
new one, its agent drawn again. The one that leaves writes its **handover** in its owner's journal, the memory from one relief to the
next. A conversation of a board's steward is one (ADR 0039, 0042). French: *relève*, *passation*.
_Avoid_: Shift, rotation (the whole of them), term, transfer (a card given to another atelier)

**Recap**:
What a finished card keeps of itself: the words its archivist wrote, then the figures Debussy computed (cost, time, runs, artifacts),
a file of the runtime and of no repository; the last one written stands (ADR 0055). Not the **handover** of a relief, which is a
steward's memory for its successor. French: *récap*.
_Avoid_: Summary, report, post-mortem (what the archivist does, not what is kept)

**Measurement**:
The one `measured` line Debussy writes in a card's journal when `debussy test` passes whole in the session of that card: the figures it computed (lines by kind, concentration, durations), the commit, whether the tree was committed, the base, the files touched, and the **measurement report**'s numbers kept as given (ADR 0072). Neither an artifact nor a table; no agent declares a figure, a session measures its own card alone, and nothing is refused because of it. A metric the line does not hold is shown absent, never 0. French: *mesure*.
_Avoid_: Score, grade, KPI, metric (alone: the seven are the measure's rows, the measure is the line)

**Measurement report**:
A flat object `name → number` that a step of the repository writes and the core records without reading it in any tool's format (no Cobertura, JUnit, ruff): coverage, complexity, declared debts, tests. A value that is not a finite number is ignored. For Debussy it is written by a script of its own repository, outside the three packages (ADR 0072). French: *rapport de mesure*.
_Avoid_: Coverage report, JUnit file (those are what the script reads, not what the core does)

**Baseline**:
What a card's deltas are read against: the last measurement of the last card of the same board that ended in success, the measured card left out; none, and the delta is absent. Computed when the line is written and kept in it: a delta reads "against `next` as it was when measured" (ADR 0072). French: *référence*.
_Avoid_: Target (a board's figure, not what a delta is read against), threshold, benchmark

**Hotspot**:
A file heavy and often changed: its weight is the number of cards that touched it × its lines in the measured tree, over the last 50 cards of the board that ended in success; the first 5 and their share of the total are kept (ADR 0072). It says where the cost of change gathers, not that the file is wrong. French: *point chaud*.
_Avoid_: Smell, god file, debt

**Target**:
A figure a board's file sets, in `[targets]`, for what its cards should do: a cost and a delivery lead by card type, a stay by state. Indicative: nothing is refused, held back or moved for it; a card beyond one is told once to the board's steward, and the console shows the distance. The **gap** is a figure read against its target: over it, or not, and by how much (ADR 0078). It is the Director's figure; the steward may propose another, never set it. French: *cible*; the gap, *écart*.
_Avoid_: Objective, SLA, KPI, budget (the budget is Session's ceiling on spending)

**Stay**:
The time a card spends in a state, from the move that brings it in to the move that takes it out. An **entry** is one such stay that a move has closed (a card still in its state, or archived in it, has no entry yet); a **return** is an entry into a state the card has already been in. The **net** stay is the work and the system time, less the Director's wait and the pause (the one definition, a target's too); the **raw** stay is all of it. A board reads its stays state by state over the last 30 days, against the 30 before and against the state's target (ADR 0078, D11). French: *séjour*, *entrée*, *retour*, séjour *net* and *brut*.
_Avoid_: Dwell, duration (a card's lead is its whole life), residence

**Drain**:
The time a column would take to empty, in hours: the cards in it (not archived, no parent card) times the median of the **active time** (the work of the sessions and their jobs, not the Director's wait nor the wait for a place) of a pass through the column over the last 30 days, divided by its **places**, the least of its cards, its capacity (the sum of its states', none if one has no limit) and the board's. A pass is a run of consecutive phases in the column, closed by a move out of it; a move between its states is none. The column's file asks for it with `drain = true`; the console shows it in the column's head, in hours rounded to the hour whatever its size (« ≈ 18 h », « ≈ 312 h »), « < 1 h », « 0 h » for an empty column, « — » under 5 passes, never a figure from noise. It is a floor, not a forecast: the working time alone, without arrivals, returns or waits, so the calendar will be longer. Read once when the board opens, from its stays (ADR 0078, D11). French: *vidage*.

**Trend**:
The repository's figures read week after week on the final measurements of the board's cards that ended in success, in the order they ended, at no extra run: a card's last `debussy test` runs on its pull request merged with `next`, so its final measurement is `next` after the merge (ADR 0072). Observed, not enforced, for 4 weeks after it is shown. French: *tendance*.
_Avoid_: History, score, evolution

**Threshold**:
How full a session's context may get before its assignment is relieved or starts a new session, as a share of its model's context
window: the instance's, a model's over it, a post's over both (ADR 0042). French: *seuil*.
_Avoid_: Limit, quota (the account's), capacity (a host's, a board's)

### Queue

**Queue**:
The line of the long commands an instance's sessions and its Directors ask to run, one line per atelier (`pnpm e2e`, `debussy test`, a build), as its brick holds
it: each waits its turn, runs when a place is free, and is kept with its output and its return code. It names no brick: its owners are
opaque keys, and it reads neither Session's runs nor Host's machine (ADR 0052). Declared, never proven: nothing stops a session from running
a command itself (ADR 0018). French: *file*.
_Avoid_: Scheduler, pool, lock, capacity (the queue's is how many jobs run at once; a board's and Session's are theirs)

**Job**:
One command in the queue: who asked (its owner), the command and where it runs, its atelier, its state (`queued`, `running`, `done`, `cancelled`,
`expired`), when it was asked, started and ended, its return code. It is born with a memory limit (the instance's ceiling, copied), keeps the **peak** its tree weighed
(the sum of the RSS of its processes, those that left its group included) and, when the queue killed the tree for passing the limit, `stopped_by` `memory` (return code 137). A job asked with `--detach` is *detached*: its owner leaves, and the pass
tells it, once, when the job ends (a session is woken by the message). French: *travail*.
_Avoid_: Task (a card's task steward is another thing), process, run (Session's, a `claude -p`)

### Test step

**Test step**:
One command of the suite `debussy test` runs for a board's cards, declared in the board's file (`[[test]]`: an id, the command, its folder in the repository, whether it is
**heavy**), run in order, the first failure stopping the suite. A heavy step goes through the queue, as a job. French: *étape de test*.
_Avoid_: Check (the checkout's own, in `debussy test`'s default), job (what a heavy step becomes in the queue)

### Host

**Host**:
The machine a running Debussy runs on (an atelier's, the hub's included), as its brick holds it: its **measures** read now, and their history, a **reading** every
5 minutes kept 31 days (a hole where Debussy was stopped, never a zero). It names no brick: the runs going on it are Session's
(its capacity) (ADR 0020).
_Avoid_: Server, node, machine (in code)

**Reading**:
What the host says at one instant: its load and cores, its CPU pressure, its memory, its swap, the disk of the instance's state.
A number that cannot be read is missing, never a zero.
_Avoid_: Metric, snapshot

**Measure**:
One of the host's four vital signs (CPU, memory, swap, disk) as a share used, higher is worse, judged ok, warn or bad against its
limits. The host's level is its worst measure's.
_Avoid_: Gauge (what draws it), health

**Thermal**:
The host's temperatures, a family apart from its measures: **sensors** (a CPU's, an NVMe's) in degrees, never a share, each judged ok,
warn or bad against its own limits, worst first. On macOS, only the system's thermal pressure. It counts in the host's level but
not in its strain, so a hot machine holds no job in the queue. Its limits are inherited, to recalibrate.
_Avoid_: Temperature measure, heat

### Cards

**Card**:
A piece of work that will be delivered, as the core holds it: what is asked (a title and a brief, one of the two at least; a card made of a brief alone is titled with its first line, cut to 60 characters, and its title is **provisional** until its handler gives it one; a title the Director gave is only theirs to change), the **board** it sits on and its
**type** on that board (the board fixed when it is created, the type changed by framing), its **state**, its **journal**, its typed artifacts (appended, never rewritten), at most one **parent card** (fixed at its birth, one level: see *Split*), its **origin**, if any (fixed): a link it shows and the core never reads, which the agents know what to do with (the issue it was armed from), and the assignments whose owner it is, its handler (nothing about them is stored on the card). The core keeps its shape and refuses
what is malformed; what the card means is the board's, declared by the instance. A card touches the repositories of its board where its branch
`card-<n>` exists (in the clone of each, ADR 0056): the core links it to none, its handler makes its branches and its diff reads them all. A card is addressed by its number (`card:12`).
It is never destroyed: it is **archived**, and may be unarchived. French: *carte*.
_Avoid_: Ticket, task, issue, proposal

**Parent card**:
A card that was **split**: its sub-cards name it (`parent`, fixed at their birth, never changed), and nothing is stored on it (the sub-cards are read by their `parent`, in the order of their numbers). It has no mother of its own, and is split once. The core knows only that link: what a parent card does next is the board's, declared in its file (ADR 0069): a type that skips the build, which the board declares (`[split] parent`) and which `split` gives it in its transaction, and `{ children = "ended" }` to validate once its sub-cards have ended. The watch does not count it as stalled while a sub-card that is not archived has not ended. Not a lane (it has no branch, no destination, no common landing). French: *carte mère*.
_Avoid_: Family (the former word of the legacy console; `CostFamily` is another thing), epic, parent (alone: an owner's parent is another thing), meta card

**Sub-card**:
A card born of a **split**, on the board of its **parent card**, whole in its own right: its own type, handler, branch and delivery. It carries its `parent`, fixed at birth, and cannot be split. It counts in its parent's progress while it is not archived, and **ended** when it reaches an end state, whatever its outcome. French: *sous-carte*.
_Avoid_: Child, subtask, task, family member

**Split**:
The act, and its result, of cutting a card into 2 to 20 sub-cards in one transaction (`debussy card split`): all or nothing, on the parent card's board, while it is at the state it was born at, by its handler or the Director; there is no verb that creates a sub-card alone. Read back as the parent card's progress (how many of its sub-cards have ended, how many wait for the Director). French: *découpage*.
_Avoid_: Fork, breakdown, decomposition, subdivision

**Own card**:
The card a session belongs to (`Cards.home`): its owners followed up to the root, then the card that owns it, its handler's or a
delegate's (`--owner card:12`). A session writes on its own card alone: any other write verb (`state`, `type`, `archive`, `artifact`,
`decide`, `write`, `answer`, `comment`, `review`, `tell`, `relaunch`, `progress`) is refused (`NOT_YOURS`, exit 3), and nothing is written in the
refused card's journal. Reading any card, and creating or arming one, stay free; the Director, the engine and a session that belongs to
no card (a steward) are not held to one. Declared, never proven (ADR 0018, 0047): it guards against a mistake.
French: *carte propre*.
_Avoid_: Permission, scope, sandbox

**Ids**:
The registry of the ids the system emitted (ADR 0076), kept by the module Ids: its table `ids` holds, for each id, its kind (a word the owner
gives: `board`, `agent`) and when it was inscribed. An id is **emitted** (`emit`): drawn at random in the format (six characters of Crockford's
base32, lower case, the first a letter), checked against the registry and against what the caller sees (the files of a folder, the words of
a vocabulary), and inscribed, in one transaction. What a hand can imitate is the format, so only an id **known** to the registry (`known`)
was emitted. A caller **adopts** (`adopt`) the ids it holds by other means: a fixture, the files a new machine finds in its repository, a migration.
_Avoid_: Id generator, uuid

**Journal**:
The ordered, append-only list of what happened to a thing of Debussy (a card, a board, the instance, a runtime), each line typed and
naming its actor, the key of the caller who declared it, which says who and proves nothing (ADR 0018); the only truth about what it belongs to. Every journal has the same shape: what owns one writes in it by
its own rules, and the journal knows none of them. A card's journal is the richest: a decision taken is a line of it, with its data; an artifact deposited is a line of it too, thin (its type, its **place**),
whose content is a row of the artifacts' table at that same place (ADR 0060). Its **kinds** are the core's (created, renamed, state,
archived, unarchived, artifact, decision, reply, progress), written by its verbs, and those its card type declares (a phase, a question…),
written through one verb by sessions, or left by the Director's answer to a waiting line (ADR 0022, 0023, 0025). A Director writes no line themselves: a line of theirs is always what one
of their acts leaves (a decision, an answer, a demand, a comment). A kind may **answer** another (`answers`): a line of the
kind it answers is a **waiting line**, until a line of a kind that answers it names it by its place in the journal.
A card's journal keeps, on each line, the state the card was at once it was written, and is also read wider, its lines always in
the journal's order: a **board's** is the lines of its cards (archived ones too), a **state's** the lines written while a card was at
that state of the board, the **instance's** every card's line. A board has lines of its own too (ADR 0017, A11), the only memory
its assignments share, from one relief of its steward to the next (ADR 0028, 0042): it registered, each definition adopted (the states it gained and lost), each message told to its steward,
and the **notes** its steward writes in it. A runtime has a journal of its own: each start, restart and update that may
break something, and each that failed.
A card's journal is kept by the module Journal (ADR 0062): one table for the lines of any owner, known as `<kind>:<ref>`, one sequence
of places for all, a line never rewritten nor removed; what a kind means and what its data says stay its owner's.
The module reads at any **scope** (ADR 0070): `card:12`, `board:debussy` (the lines of its cards and its own) or `*` (the instance:
every card's and every board's). What it gives back is a **page**: the lines of one UTC day at a scope, in the order of their places,
at most 500; `before` a place goes back to the day of the line that precedes it, and `after` a place gives the lines written since, to
refresh. Each line is read by the **reader** of its owner's kind (Card's, Board's): it says what its owner says of it, in a closed
vocabulary the module defines, a **weight** (a *fact*, or a *trace*: a deposit, a word on where the card is), a **role** (what the line
does: opens, moves, edits, holds, keeps, attaches, reports, judges, asks, answers, says, hands, closes, which gives its icon) and a
**tone** (green or not for a decision). The sentence that says a line is the console's.
The module also gives a **digest** of a scope (`debussy journal --digest`, `GET /journal/digest`): over 1 to 31 UTC days, the most recent
first, per day its lines by hour, weight and role, the owners that **moved** (a line of the day whose state differs from the owner's
previous line, even from before the day), were judged green or not, and **ended** (first passage in an end state that day), and the
**waits** on the Director that began that day with the longest; per owner its course and its waits; and the waits open now. It ignores
the filters of a page. See **Wait** below.
_Avoid_: Log, history, card log, feed, event

**Wait** (the Director's):
The time a thing of Debussy waits on the Director (it ends as soon as a peer acts), one definition for the timeline, the digest and the console. A card's is each stretch
of its journal after which its board says it awaits a decision only he takes (the framing verdict included), from the line that opened
it to the one after which it awaits none, or to the card's end (open while the card goes on); and each **waiting line** he may answer,
from the line to its answer, open until it has one. A line only a session may answer waits on no one. The module Journal does not know
it: a reader says it, Card's through `Wait`s the digest passes on as they are.
French: *attente*.
_Avoid_: Delay, blocked

**Place**:
The number of a line in its journal, which says what came before what: the order the board judges on (a decision is fresh when it
comes after the last deposit of what it is on, a demand is filled by a deposit after it; ADR 0021, D5), never the clock. An artifact
is known by its owner and the place of its line (ADR 0060). French: *place*.
_Avoid_: Position, rank, timestamp

**Waiting line**:
A line of a card's journal of a kind another kind answers (`answers`), until a line of the kind that answers it names it by its place
(`to`; one answer to a line). The card says the lines that wait: the one the Director may answer, by the `by` of the answering kind,
counts among what the card waits for from him and makes its activity *asks*; one that only a session may answer does not. The core knows
only this form, never what a line asks, and a line opens no condition. It is not a questionnaire's question, which an answer of the
core's kind `reply` settles, an avis (ADR 0025). French: *ligne qui attend*.
_Avoid_: Question (what a type may call its kind), pending, open (said of a questionnaire's questions)

**State**:
The one word a card is at, which the core stores without understanding it. Which states exist and what it takes to enter one are the
board's (a cycle for its cards), and which of them a card goes through is its card type's (its **path**); on no board, any word is a state.
_Avoid_: Stage, step, column, status (a session's status is another thing)

**Artifact**:
A file or a link deposited on a card, of a type its card type declares (`[[types.artifacts]]`); a file is copied where Debussy keeps
its state (`<runtime>/media/cards/<id>/`). A **deposit** is two lines written at once (ADR 0060): a thin line of the card's journal, the
event (its type, its place), and a row of the table `artifacts`, the thing (its file or address, its token, what its form carries, its
commit, whether it was pruned), kept by the module Artefact, known by its owner and that place; the files are copied to the hub, from the atelier that deposited them. A deposit
replaces nothing: several files of a type are several deposits, and the last one dates the type. A type may be filed under a
**category** (`group`), which only the console reads, and has a **form**: a file shown as it is, a **questionnaire**, a **link**, **captures** (screenshots, each said by its key and its side; ADR 0033), or a **prototype** (ADR 0045). A **version** of a type is one deposit (one call, one or several files), except for captures, whose version is the commit its manifest declares (see *Captures*);
a decision closes it, and the card shows the last one (ADR 0025; a line from before, with no deposit token, joins the open version). A type the board
declares is shown on every card, even with nothing deposited, unless it is **optional**. French: *artefact*, *dépôt* (said of an
artifact; a board's *dépôt* is a Repository).
_Avoid_: Attachment (a file the Director sends with a text, ADR 0080: it accompanies his words, has no type and is no deposit), deliverable, proof

**Optional artifact**:
An artifact type its board declares with `optional = true`: a card may never carry it (screenshots, for a change with no screen). Its
page shows it from its first deposit (a category left with no type is omitted), and the board refuses that an entry (`when = { artifact }`)
asks for it, since it would be hidden and blocking at once. A decision's `on` may name it: the decision covers it once deposited (a deposit
after the verdict makes the verdict no longer fresh, the first one too) and ignores it while it is not. French: *artefact optionnel*.
_Avoid_: Facultative artifact, hidden artifact

**Link**:
An artifact whose type's form is `link`: an https address (a pull request, a ticket), deposited with `--url` where a file takes
`--file`, with a title for its journal line (by default the address). What GitHub says now of a pull request (open, merged,
closed) is read on demand and never kept: it would go stale. A link GitHub cannot say anything of is shown without a state.
For a link, a "version" is an address (a vocabulary debt, card 110): each distinct address deposited is its own item, listed with its
state, and depositing the same address again adds nothing; a card delivered in several pull requests declares each of them. French: *lien*.
_Avoid_: PR (a pull request is one kind of link, not a form of its own)

**Prototype**:
An artifact whose type's form is `prototype` (ADR 0045): one self-contained HTML page (UTF-8, 200 KB at most, its script and style inside),
which the console plays in an isolated frame with no origin (`sandbox="allow-scripts"`, never `allow-same-origin`), served with a policy
that lets it run and make no network request. The frame speaks to the page only by `postMessage`; a message it sends (a **choice**, an
answer to a question of a questionnaire deposited before, or a **note**, a line of the journal of the kind `prototype-answer`) is only a
**proposal**, which the Director confirms before anything is written; it opens nothing (ADR 0021, D4). French: *prototype*, *cadre*.
_Avoid_: Mockup, demo (a demo is a kind of artifact a board may ask for, not a form)

**Captures**:
An artifact type whose form is `captures` (ADR 0033, D2 to D4): a deposit is a **manifest** (a TOML) and the images it describes, one
**shot** per image, each with its **key** (one word: what is shown), its **description** (one line) and its **side** (`before` or `after`),
all three required; its **config** (one value per axis), its `expect` (what to see on it) and its **ref** (the commit or branch it was
taken from, a label) are optional. The **axes** are declared by the board, on the artifact (the core knows none); there is no proof plan
in the manifest: the keys are born of the shots. The **version** of a captures type is the **commit** the manifest declares (`commit`,
declared by whoever deposits, never read: ADR 0063): two deposits at the same commit are one version, a new commit opens a new one, and
a decision on the type closes it (a deposit that declares none is a version of its own). The brick pairs, in each version, the last shot of each (key, config, side) and
says what is missing; the console compares the same key, config and side of two commits, or sweeps a curtain between a pair's two sides.
A **feedback** (*retour*), a line of the journal of the core's kind `comment`, is made on one capture (so at its commit) and told to the
handler; it is a text, a **mark** (`mark`: `conform` or `adjust`, the Director's alone, for the capture's key and config at that
commit; the last one given, in the order of the journal, holds, and a line written before as `validated` reads `conform`), or both,
and the Director sends several at once, all or none, told in one message (a batch marks a capture once at most). It is no verdict: it moves
nothing, and the handler is told what to adjust. French: *captures*, *clé*, *config*, *côté*, *commentaire*, *retour*, *conforme*,
*à ajuster*; *valider* is the verdict's.
_Avoid_: Screenshot set, proof, evidence

**Zone**:
A place on a capture (ADR 0033, D5 amended, card 184): `x`, `y` (the top-left corner), `w`, `h`, proportions of the original image from 0 to 1, four decimals, inside the image;
`w = h = 0` is a point. A **feedback** may carry one (`Comment.zone`, `debussy card comment --zone x,y,w,h`): then it is a text and never a mark, and the
handler is told its coordinates and the capture's path, no cropped image. Its side and commit are the capture's, never declared. French: *zone*, *point*.
_Avoid_: Region, area, annotation, bounding box

**Review comment**:
A comment on a line, or a range of consecutive lines of one side, of the diff of a card's branch (ADR 0053): a line of the journal of the core's kind `comment`, with the file
(`path`), the line's number on a `side` (`new`: added or kept; `old`: removed), and an **anchor** (the text of its lines and the branch's last commit) that keeps it readable when the diff moves. A **review** is a batch of them (`Cards.review`): all written or none, told to the
handler in one message grouped by file, and checked against the diff as read now. It is no verdict: no gate, no change of state or
activity. French: *commentaire de revue*, *revue*, *ancre*, *côté*.
_Avoid_: Annotation, inline comment, code review (a verdict)

**Questionnaire**:
An artifact whose type's form is `questionnaire`: questions the handler puts to the Director, each with its options, and
the one it recommends and why, read and checked when it is deposited. The Director **answers** each question, an option, a note or
both (a note alone is a free answer, valid for any question), alone or in a batch; an answer is a line of the journal, a batch told to the
handler once, and moves nothing; a card whose current questionnaire has an unanswered question *asks*: a reply is due, and the verdict waits for the last one (ADR 0023, D15 and D16; ADR 0025). A
question may follow an option of an earlier one (`after`): it is **asked** only when that option was chosen; a question not asked is not
open, and an answer to it is refused (ADR 0025, D2 bis). French: *questionnaire*.
_Avoid_: Form, survey, poll

**Box** (of a DAG):
The unit of a **DAG**, an artifact whose type's form is `dag` (`node` in the file and the code; ADR 0025, D2 quater): a small group of
questions (6 at most; the questionnaire's format) with a `label`, the boxes it **needs** (`needs`, 3 asked at most, not checked) and a
`context`. A DAG has 16 boxes at most. The Director **sends** a box whole, one at a time (a note alone is an answer): it is **done**,
and the handler, woken once, deposits the whole file again. A box's **print** is its questions' `(id, text, options, after)`,
sorted by id: an answer counts only if given while the box had the same print, and a box whose print changes needs `reopen = true`
(or `dropped = ["id"]`) on a done one. Its **state**, computed once by the core: `dashed` (no question; the console says "To clarify"),
then `done`, then `blocked` (a need is not done), then `reopened` (sent already, not done any more), then `ready`. A done box stays done when a
need is reopened: no cascade. French: *boîte*, *en pointillé*, *bloquée*, *prête*, *traitée*, *rouverte*, *envoi*, *besoin*.
_Avoid_: Node (in prose), step, validated (said of a box: it is *done*)

**Course**:
A card's way through its type's path, cut by its **decisions** (ADR 0025, D4 bis), not by the board's columns: a **stage** starts at the
birth state and at each state whose entry asks for a green decision, and is named by its first state; a state entered on a deposit is its
waiting room and stays in the stage. The last decision judges the result: its stage (the **result stage**) starts at the waiting room
entered on the deposit of what it judges and runs to the end, holding the decision and the state it opens. A type with no decision has a
stage per state. The module Cycle builds that shape from the definition alone (pure, `cycle/course.py`); the card fills it: for each
state the visits, the time spent there and whether the card is there, was there, or never went (a stage is as much as its states say,
and its time is the sum of theirs); each decision awaited, taken (its option, green or not) or to come, with the stage its green option
opens; each type of artifact placed by its role (judged, to answer before (a form the Director answers, or one that may suspend the verdict; one with no deposit leaves the course once its decision is green, unless a demand names it: ADR 0025, D4 ter), required for an entry, demandable, free). A state the card
went to that the board no longer declares comes in a last stage of its own. Not a **gate**, a word kept for a session's control: say
*decision*. French: *parcours*, *étape*, *décision*.
_Avoid_: Steps, timeline, history, gate

**Timeline**:
A card's journal told as time (ADR 0035): a **phase** per visit to a state, from the line that moved the card there to the next, and
the whole, each split five ways that add up to it, each instant in the first that applies: the **Director's wait** (a decision only he
takes awaited, or the card put aside), the **work** (a run of one of its sessions, or of their sub-sessions, going), the **job
execution** (`job_run`: a job of its sessions running), the **job queue** (`job_queued`: a job of its sessions waiting its place in the
queue) and the **system** (the rest). A job that is not detached holds the session that asked for it, from its request to its end, and
that session alone: a handler waiting on its foreground job is not at work, a delegation working beside it is. The job queue is not the
wait for a place on the board (ADR 0034, 0036), which stays in the system. In each phase, what happened there (its lines, its runs, its
waits, its jobs with their two durations, never added), what its runs cost, and its **friction** (a run failed, a long wait, a decision
not green, a job that failed, a job over 20 minutes in line). It is not the **course**, which keeps the card's visits to each state in
its board's order: the timeline follows the card through time, visit after visit. French: *chronologie*.
_Avoid_: Log, history, activity

**Relations of a card**:
Who worked on a card, with whom, and what they said to each other: its **parties**, their runs and states, and the **exchanges** between them, word for word. A read of Card on the registry alone (no file, no process): the card's journal and the messages its parties' sessions received, and those they sent outside the card, never their traces. `debussy card relations`; `GET /cards/{id}/relations`. The console draws it in the *Star* view of a card's talk tab (French: *Étoile*). French: *relations d'une carte*.

**Party**:
One who takes part in a card's relations: a Director (each who acted is a party of their own), an agent under one parent (its **missions**, the assignments of the card, and their sessions; the handler at depth 0, a delegation at depth 1, 2…) a **steward** of the card's board that exchanged with one of them (kind `steward`, its `post` `stage:<state>` or `watch`; its runs, states and cost are those of its work on this card, `board_runs` counting apart what it shared with the board's other work or left unpriced, and its cost stays out of the card's) or another (the engine, a session of no card). **An agent under one parent makes one party, whatever its number of missions and sessions**; the parent of a handler is the card, and the same agent under two parents makes two parties, which name each other (`also`). Its key is its oldest mission's (`assignment:<id>`), and any mission's key or name designates it. The sessions given to the card by hand, and the sub-sessions of a ledger of before card 131, are none: they stay under « Sans agent », their cost going to their party's. A party is shown by its key and its name in every view (ADR 0089). French: *partie*.

**Off-handler contact**:
A message a mission of the card sends to anyone but its parent party and its own delegates: another card's handler, a session of no card, a brother delegate, even the Director (`lateral`, on the message, and counted on its exchange). **A steward of the card's board is not one**: it is a party of the star (see Party), and what the handler tells it is no signal. A message received from outside is none, nor a line of the journal, nor a deposit. A signal that a contact short-circuits the delegation, not a fault: it shows in the star, the summary and the frieze in `warn`, and nowhere in what needs attention. French: *contact hors handler*.

**Exchange**:
What two parties said to each other, in order, word for word: `a` is the one above (the Director, the owner), `down` counts what went from `a` to `b`, `up` what came back. A line of the card's journal signed by a party's session counts as said by that party to the Director; one that deposits an artifact is said too, and the view tells it apart (`deposit`: its type and the version the type's tab shows). A message between two sessions of one party (a relief, or two missions of it) is no exchange. French: *échange*.
_Avoid_: Link (that is Session's word, for a sub-session and its owner), edge

**Instruments**:
The tools, skills and connectors a **party** used on a card, added up over its sessions, with `Bash` told by command (the first simple command of its line: `git`, `debussy run`). A read of Card of its own, from the sessions' traces and on demand, never polled: it is dearer than the **relations of a card**, which it completes. A trace that does not read leaves `readable` false and the rest is given. The connectors are the MCP servers: those the `init` of the party's sessions declare (the status is the latest run's) and those only seen in calls. **A connector carries its tools, and an MCP call is no tool**: it is in its connector's tools, never in `tools`. A call has its own time when its stream gave one (`mcp_timed`), else the start of its run.

**Decision**:
What a Director chooses about a card, among the **options** its card type declares for it, and a Director alone, any peer: an agent asks
for it, never takes it. The type names it ("Verdict de cadrage"), says which artifacts it is taken on,
and which options are **green** (they open a condition) or ask for a note. The core knows its shape, never its meaning. A decision
is **fresh** when it comes after the last deposit of each artifact it is taken on. An option that is not green moves nothing: the
card tells its handler, who reads it and moves the card. French: *décision*.
_Avoid_: Verdict, go, approval, vote

**Card type**:
What a card carries and where it goes, declared by its board (`[[types]]`): its **path** among the board's states, its types of
artifact, its decisions, the kinds of line of its journal and who writes them, its handler. A board declares one or more; a board
that declares none takes no card. A card has one, the one named at its creation or the board's first, and framing may change it as long
as the card's state is on the new type's path. A condition of the board concerns only the cards whose type declares what it reads.
French: *type de carte*.

**Path**:
The states of its board a card type goes through, in the board's order (all of them unless it names some): a card is born at the
board's first state if it is on the path, at the path's first otherwise, and enters each from where its type, or else the board, allows.
French: *chemin*.
_Avoid_: Workflow, flow

**Outcome**:
How a card at an end state finished: a *success* or a *failure*, as its board says of the state. French: *issue*.
_Avoid_: Result, resolution, status
_Avoid_: Template, kind (a journal line's), category, label

**Handler**:
The assignment a card owns (`card:<id>`) to make it move forward, given by the post its card type declares, to an agent the post names: it delegates the work, deposits the artifacts, asks for the decisions, says the card's progress and moves the card.
Started when the card is created, if its card type has such a post; each decision taken and each journal line written by another is told
to it. It is never relieved: at its threshold, the same agent starts a new session (ADR 0042).
French: *handler* (kept as is). Its former word is read for one version in a file (ADR 0073).
_Avoid_: Orchestrator (the former word, ADR 0073), card session, worker, taskmaster

**Progress**:
A line of a card's journal, of a kind the core fixes, in which whoever works on it, its handler first, says in a few words where
the card is; the last one is what is shown of a card at work. French: *avancement*.
_Avoid_: Status, phase, note (a decision's), comment

**Activity**:
What a card is doing now, in one word the core computes from its state, what it waits for (the waiting lines the Director may answer,
the decisions he alone takes) and its assignments' sessions: *done*, *paused* (the Director put the card aside, ADR 0059: it says so even when it asks or awaits, and leaves « À vous »), *asks* (an answer from the Director), *awaits* (his verdict;
never both: a card that asks asks first, and awaits only once the last answer is in), *failed*, *running* (one of its sessions runs, or a delegation is at work), *queued* (a gate holds
its handler, a message waits a place, or its board is full), *handed* (the stage steward of its state has it in hand: the entry was told to it and its post is on; neither a stop nor « en cours », and never *stalled*; `waits_for` is *stage*, `kept_by` the steward; it yields to every word above), *unstarted*, *idle* or *manual* (ADR 0023). It is never kept, and it is not a
state. The cards that *await* the Director are those whose activity is *awaits* or
*asks*, on a board that is not paused; their number by board is the badge of its link in the console's sidebar, and the count of « À vous », which with several Directors counts only the cards that are addressed to the one who looks (the cards whose **Card's Director** they are, and those that have none). French: *activité*.
_Avoid_: Status (a session's), state, stage, health

**Receipt**:
Where the Director's answer to a question stands, once told to whoever asked it (card 188): *sent* (the line is written and routed), *read*
(a run of the recipient started at or after it), *resumed* (the recipient wrote on the card after it). The recipient is the holder of
the author's post now, after a relief. A *sent* or *read* answer is *lost* five minutes after it was given, unless its recipient is in a run;
a resumed one is shown five minutes more. Computed from the ledger, never kept; an answer to the handler has none. French: *accusé*.
_Avoid_: Acknowledgement, delivery status

**Wait**:
What moves for a card outside its handler's run, which the card tells its cycle (`cycle.Wait`, card 50): a delegation at work, a
job of the queue one of its sessions asked for (running, or in line), a message that waits a place for one of its sessions, or the atelier its work runs on, absent. It makes the card *running* or *queued*, never *idle*, and so never *stalled*; it
says who is awaited (`waits_for`), what (`waits_on`) and since when. It does not outrank *failed*. French: *attente*.
_Avoid_: Pending (a message's state), blocked

**Referral**:
What an agent asks the Director to settle, for an owner (a card): one or several questions, each with its options or none (a free
question, answered by a note), the one it recommends and why; open until he has answered each question asked, then closed for good, a
new one opened if more is needed. What he chooses is a **decision**. A module of the domain (ADR 0084, proposed). French: *saisine*.
_Avoid_: Verdict request, ask, pending decision

**Due decision**:
A decision asked by the board and not taken whose pieces the Director cannot judge yet: they are absent, or were deposited before his last
answer (*stale*: an answer makes the pieces before it obsolete). It is the handler's to deposit them (again); a decision whose pieces are
fresh is *awaited*, the Director's. There is no third case. A card that is due something stays *idle* and says so: `waits_for` is
*handler*, `waits_on` « redéposer « Le cadrage » (antérieur aux réponses) ». It is not in « À vous », and `Cycle.due` lists it. French: *décision due*.
_Avoid_: pending, blocked

**Capacity**:
How many of a board's cards may work at once, a setting of the machine the ledger keeps (0: no limit). A card is *active* when its
handler has a session and it is neither at an end state nor archived; one that asks or awaits the Director keeps its place. A card put on
a full board is created whole and waits its **line**; the core computes who works and who waits, and a capacity lowered below the
cards at work stops none (ADR 0034). A board may give a **state** one too (ADR 0036): at most that many cards at it at once, the
others stay at it in its line. A state's capacity counts while the board's file declares the state; one it no longer declares keeps its row
and counts for nothing, and comes back with the state. A state may also be **paused** (ADR 0037): no card is placed at it that was not there when it was paused,
those that were keep their places, and the others wait in its line until it is resumed. French: *capacité*, *pause*.
_Avoid_: Limit, quota (the account's), WIP

**Preset**:
A named set of a board's pace settings, declared in its file (`[[presets]]`) and applied at once (ADR 0054): the board's capacity, the
capacity of the states it names and the states paused (the others resumed). It is complete on what it names and leaves the rest, the
board's own pause included; applying it writes the machine's settings, never the file, and the ledger keeps only the last one applied,
which the board shows as *modified* once a setting it names has moved. French: *preset*.
_Avoid_: Profile, mode

**Routine**:
A card a board opens by itself, every so often, under conditions (ADR 0041): declared in the board's file (`[[routines]]`: an interval
of one minute to a week, the type, title and brief of the card, and `when`: the account's quota at worst a level, a number of free
places). The pass opens it when its interval has elapsed since the last card it opened and nothing holds it back (it is switched off
on this machine, Debussy is paused, its last card is not done, the quota, the places); never two cards of one routine in flight, and
nothing is caught up after a stop. The card keeps its routine and its journal says it was born of it. French: *routine*.
_Avoid_: Cron, schedule, job

**Line**:
The cards of a full board that wait their turn, in the order of their numbers; the first is the next to start when a place frees up,
and a card shows its place in it (*en file*, n° 1). A state with a capacity has one too, in the order the cards entered it; the
card's handler is told its rank, then its turn (ADR 0036). Nothing moves a card past another. French: *file d'attente*, *en file*.
_Avoid_: Queue (a session's messages), backlog

**Late**:
Said of a card that has awaited the Director longer than its board allows; a board that sets no threshold has no late card.
French: *en retard*.
_Avoid_: Overdue, stale

**Relaunch**:
Asking a card's handler, in Debussy's words, where its card is: it wakes the handler, or starts it when the card has none.
French: *relancer*.
_Avoid_: Retry, restart, nudge

### Boards

**Board**:
What gives a card's states their meaning, declared by the instance in a file of its repository (`boards/<id>.toml`), which the
Director edits and which drives Debussy: the states, in order, the one a card is born in, whence a card may enter each, how they
are grouped in **columns**, what it takes to enter each (its **conditions**), which are **end states**, its **card types** (what its
cards carry: artifacts, decisions, journal kinds, a handler), how long a
card may await the Director before it is **late** and which comes first between that wait and a failed handler, its look (an icon
and a colour, each among those Debussy knows, to tell it apart at a glance), its **steward**. A board has one or more **repositories**, its cards moving
forward the **default** one first (the instance's **Product** unless its file names another), and a **clone** of it on the machine. A card sits on
one board, fixed when it is created, and enters only a state its board admits. An instance is a collection
of boards, and a board exists in an instance only. A board is initiated by the **Instance Steward**; its **Board Steward** writes its
file in the instance's repository and keeps it; the board exists once that file is there and valid. French: *board*.
_Avoid_: Workflow, pipeline, project, kanban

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

**Definition**:
The text of a board's file, read whole and checked whole: a mistake is refused with its place. The ledger keeps the board's **active
definition**, the last valid text of its file, so a file edited into a mistake leaves the board as it was. An active definition that
no longer reads, once Debussy's grammar has changed, leaves the board shown with why; its cards wait (what they ask of it is
refused) until its file reads again, and its **steward**, told why, helps the Director repair it.
_Avoid_: Config, settings, schema

**Cycle**:
The rules of a board, in the words of its file, apart from the rest of the board (ADR 0065, D10): the states of a cycle, in order,
their columns, its end states and how each ends a card, its types and their paths, the conditions of each state and their judgement,
and how the board weighs a card's activity. A
module of the domain, below Board and Card, which both read it: the grammar that reads a board's file into it stays the board's, and a
card reads the cycle of its board through a function the composition root hands it. Not a **state**, the word a card is at.
French: *cycle*.
_Avoid_: Workflow, rules (what a board's whole definition gives), state machine

**Condition**:
What must hold, beyond whence it comes, for its board to admit a card at a state (`when`), in three forms (ADR 0021, 0044): an **artifact** of a
type was deposited on the card, a **decision** is green and fresh, or what the Director **demanded** for that state is deposited
(`{ demanded = true }`, a card's only). A list of conditions is
all of them. The board judges from the card's journal, once the card has moved: a card it does not admit is **stray**.
_Avoid_: Guard, rule, gate (a gate is a session's)

**Demand**:
What the Director asks for a step of a card, one step at a time: at its creation, or with a decision at a gate, the artifacts (types its
card type declares) he wants for a step ahead, each **required** or **optional**. It is a line of the card's journal (kind `demand`),
never rewritten; the last demand for a step replaces the one before, and demands for different steps stand together. A board that
names `{ demanded = true }` in a state keeps the card out of it until each required artifact is deposited after the demand; an
optional one is shown, never in the way. A demand aims only at a state that declares the types it may ask (`demandable = [...]`,
which also applies the demands there), and names only those; a state with none is asked nothing. It adds to the board's own
conditions (a note the board always asks for stays asked, and a type the board already asks for must also be deposited after the
demand), never lifts them. French: *demande*.
_Avoid_: Request (a message, a `Tell`), requirement, order

**Move**:
A card's change of state, made by its handler. Its board never refuses it: it admits it, or the card is **stray**. French:
*déplacement*.
_Avoid_: Target state (a Target is a board's figure), transition

**End state**:
A state its board marks as the end of a card's work, and how it ends: a success or a failure (its **outcome**). A card there is done,
whatever its sessions do. A board has none, one or several, French: *état de fin*.
_Avoid_: Terminal, final

**Folded state**:
A state its board marks `fold = true`: the console shows its cards folded to a line by default. The reader may unfold one card; the
board does not tie it to the end states. French: *état replié*.

**Sort**:
The order a board gives the cards at one of its states (`sort` on its `[[states]]`): first the words of their **activity** it names, in
that order, each a group of its own, the others after; then, within a group, the highest number first (`newest`, the default) or the
last entry into the state first (`entered`). A state that declares none shows its cards newest first. It reads no clock: a card changes
place only when its number, its entry or its activity changes. French: *tri*.
_Avoid_: Order, priority (who is served first, ADR 0038)

**Stray**:
A card whose place its board does not admit: moved to a state it may not enter, whoever moved it (an agent or the Director), or
left at a state its board no longer admits once its file changed (a state removed, a condition added, its type no longer declared).
For its board, stray is a step of its own: a card that enters it is told to an agent, who puts it back on its path. French: *égarée*.
_Avoid_: Put aside (a card's pause, the Director's), invalid, blocked, lost

**Column**:
How a board groups its states: a column holds one or more states, each state is in exactly one. It is the **big step** (*grande étape*)
of the board's workflow, where its states are the small steps (a card's **course** is cut by its decisions, not by columns); a board that declares no column has one per
state, and stays flat. The console also draws the columns side by side.

**Workflow**:
How the console draws a board's definition: its states and the `from` between them (the returns too), grouped by **column**, each column a
zone of the drawing that folds into one box, its links in or out then one per pair of columns. It is a drawing, not a thing a card follows
(its **path** is) nor a synonym of the **board**.
_Avoid_: Flow, pipeline

**Instance Steward**:
The post the instance gives to watch over it as a whole, held by the agents `[instance] steward` names (without it, the core's:
`instance-steward`, the template the instance pulls). The Director's subjects are its delegations; a message of the Director about an agent
is one of its conversations. French: *steward de l'instance*.
_Avoid_: Master (the former word, ADR 0074), supervisor

**Board Steward**:
The post a board gives to watch over it as a whole, held by the agents its file names (`[board] steward`; the core's:
`board-steward`): it writes and keeps the board's file, and acts on the board as a whole; its assignments, owned by the board (`board:<id>`), are reliefs, the first started by the first message told to it;
what they see or decide, they note in the board's journal. `steward = false` says a board has none. French: *steward du board*.
Its reliefs are its **conversations** (`steward-<id>`, `steward-<id>.2`…, ADR 0074): a message goes to the one it names, to a new one, or by default
to the newest not archived; archiving a conversation is archiving its session, and the threshold opens the next one in the place of the
one that fills (ADR 0039, 0042). French: *conversation du steward*.
_Avoid_: Master (the former word, ADR 0074), supervisor, taskmaster (a taskmaster watches a few cards), boardmaster, author (the Board Steward writes its file)

**Stage Steward**:
The post a board gives one of its states, held by the agents that state names (`steward = …`, and `steward_after`; the core gives none, the instance or the
board does): its assignment, owned by the board (`board:<id>`) and born by the first card that enters the state, is told each card that
enters it, with the cards already there, once per entry (the engine's pass tells a card the pause refused). A message, never a barrier:
it moves no card of itself and never holds one back (ADR 0040); it is relieved like a steward's (ADR 0042). What it does is its agent's. French: *stage steward*, *maître d'étape*.
_Avoid_: Master (the former word, ADR 0074), station agent, hook, watcher (nothing runs on its own: the card's entry tells it)

**Task Steward**:
The post a board gives its watch (`[watch]`: `steward = …`, `stalled`, `pool`, `tries`; the core gives none, the instance or the board does): its
agents, owned by the board (`board:<id>`, `task-<board>-<n>`), each keep at most `pool` cards (5 by default) and are told, once per
stop, of a card that is **stalled**. They ask the card's handler to say why and move no card, nothing waits for them (ADR 0046).
It is not a Stage Steward (that one watches a state and hears of each entry) nor a Board Steward (that one talks to the Director about the
whole board). French: *task steward*, *gardien de cartes* is avoided: *gardien* is a document's keeper alone.
_Avoid_: Master (the former word, ADR 0074), taskmaster (v4's `tm-<board>-<n>`, with its custody, its escalation and its daily cost cap: not what v5 has), supervisor, watcher

**Try**:
One telling of a **stalled** card to its **task steward**, counted per entry into a state (`[watch] tries`, 1 to 5, 2 by default; the key of
the proof is the entry, the try and the stop). At the last try the core itself writes the question to the Director, as `engine`, of the
kind his answer answers (none, if the type has none: nothing is asked); past it, once he answered and the card stopped again, only the
question is written. A new state starts the count again. ADR 0046, D5. French: *essai*.
_Avoid_: Retry, attempt, escalation (the Director is asked by the core, nothing is passed up a chain)
