"""agent: the Agent brick. An agent is a role held for an owner, played by sessions (ADR 0028): the bricks above give it its role
and its owner (a handler, a steward, the instance's steward and its sub-assignments). Its sessions are owned by `assignment:<id>`, the one kind of owner it gives Session; its
current session, the newest not archived, hears what is said to it and bears its name; once its context reached the threshold (its
post's, given at its birth, else its model's or the instance's), the next run starts a new session of the same assignment (ADR 0042, D5). It stands on Session and names no brick above it:
its owner is an opaque `<kind>:<ref>` it keeps and never reads, as Session does (ADR 0016).

`Assignments` answers for the life of an assignment; what it is asked of an agent, its page first, it asks the files that work it out. Four objects it holds have
verbs of their own, asked directly: `chains`, which sessions work for whom; `trace`, what an agent leaves by working; `connectors`, the MCP servers its agents use;
`merges`, one agent merged into another.

Its interface is this package, and nothing else may be imported from outside the brick:

    from debussy.agent import Assignments, AssignmentTell, Birth, Conversation, Delegation, Leave, Relief
    assignments.tell(AssignmentTell(name="lead-7", text="go", birth=Birth(role="lead", owner="ticket:7", brief="…")), caller)   # born, then told
    assignments.tell(AssignmentTell(name="lead-7", text="et ensuite ?"), caller)          # told through its current session
                              # `tell` is the one door to act: an `AssignmentTell`, a `Delegation`, a `Relief`, a `Leave` or a `Conversation`, each with its own refusals
    assignments.archive("lead-7", caller, reason="…")   # its sessions and its delegations' archived; with `outcome="done"|"dropped"`, the conversation closed (ADR 0092)
    assignments.birth("keeper", Birth(role="keeper", owner="ticket:7"), caller)       # an agent that owns before it speaks: no session yet
    assignments.tell(Delegation(to="satie", brief="Relis la PR 12.", text="go"), session)   # a session of an assignment asks an agent
                                  # declared (ADR 0071, D2): a delegation, owned by its assignment; refused when it is in the chain
    assignments.get("lead-7"); assignments.get("assignment:3")      # the agent, its current session, all its sessions
    assignments.list(owner="ticket:7", role="lead", thread="reword")       # the assignments not archived, newest first, narrowed by owner, role, thread
    assignments.agents()                                   # every agent declared (the instance's) or played, each completed, with its assignments
    assignments.agent("lead")         # one agent: its identity, its posts, its assignments each with the version it was born of, its versions
    assignments.face("lead")          # the image its persona names, in the instance's repository
    assignments.chains.players(sessions)                            # who plays each of these sessions (`Player`) and what it works for in the end
    assignments.persona("assignment:3")   # who speaks in a session its owner names: the name and face of the persona that plays its agent today
                                  # today; None when no agent owns it
    assignments.trace.assignments("lead", "given", limit=50, offset=0)   # a page of its assignments (`own`), the delegations they gave (`given`) or those it received
                                  # (`received`), newest first, each with its version: `AgentAssignments {assignments, total}`; its page's `counts` say the totals
    assignments.trace.delegations("lead")   # the agents it gave to and received from, counted each way over the whole history, one read, no session:
                                  # `AgentDelegations {given, received, partners}`; `trace.assignments(..., partner=)` pages one partner's
    assignments.trace.costs("lead", since="2026-11-01", version=2)   # what a session of it costs: mean, median, p90, histogram, its usual range (kernel.usual), the days' series (a session alone, whole, on the day it started)
    assignments.owned_by(["ticket:7"])["ticket:7"].current("lead")        # what an owner has through its assignments; the current session of the one in a role
    assignments.chains.labels(["assignment:3"])    what a person reads of the sessions of these owners, « Verdi · steward d'étape landing · Debussy »
    assignments.names(["id-1"]); assignments.last_said("assignment:3")   # sessions' names; what its current session said last
    assignments.handover("assignment:3")   # the end of its last run done that said something: what a relief hands over
    assignments.thread_of("assignment:3")   # the thread it was born with; `rethread(owner, was, to)` renames one, in the transaction of the brick above that renames it
    assignments.chains.reach(["ticket:7"], 8)["ticket:7"]   # what works for an owner, on eight levels, its own the first (`Reach`): the sessions given to it by hand (`direct`), its assignments,
                                  # their delegations; its `sessions`, its `assignment()`, its `current()` and the sessions `below()`. `chains.session_ids`, their ids alone
    assignments.chains.roots(["id-1"])   # the other way, up the chain of owners: whom each of these sessions works for in the end
    assignments.retire(["ticket:7"], caller)   # an owner that goes: the sessions of all that works for it stopped and archived, down the chain
    SessionView, Told, Attachment     Session's words its verbs speak (a current session, what a message did, a file attached), for a brick
                                      above that names no Session
    assignments.report()          # its pass: the end of each run of a delegation told to its owner's current session (ADR 0028)
    assignments.terms("assignment:3", "lead")   # what its sessions are told at each launch (`LaunchTerms`): their threshold (ADR 0042, D6), the tools they must have, their kit (`Kit`, worked out again each time)
    assignments.tell(Relief("keeper", AssignmentTell(name="keeper", text="…", birth=Birth(role="keeper", owner="ticket:7", relief=True)), why), caller)
                                  # a relief relieved: a new assignment born, told the text and what waited; the former one archived

    Birth(role="lead", over=Agent("lead", model="opus"))   # its declared role (ADR 0032)
    Birth(role="lead", owner="ticket:7", tuning=Tuning(model="sonnet", effort="low"))   # what its owner asked at its birth (ADR 0115):
                                  # laid over the role's harness, model and effort where the assignment is born, kept with it for every launch
    parse_agent(id, table, where)   a role a table declares (a brick above's file), `Agent`

    assignments.create(NewAgent(name="Farrenc"), caller)   # an agent born by its name (ADR 0076): the system emits its id (`AgentCreated.id`,
                                  # `k7m2qx`) and writes `agents/k7m2qx.toml` with its persona's name alone; none is typed, two may bear the same name
    assignments.tuning("lead", Tuning(harness="vibe", model="sonnet"))   # the tuning an owner of this agent would give (`Tuned`): what is retained and where each
                                  # value comes from, the harnesses offered, what is cleared and what the harness does not hold of its file; INVALID for a harness
                                  # the instance does not run, REFUSED `HARNESS` for one that cannot launch. Without a request: the defaults, what a form shows
    assignments.edit("lead", AgentEdit(model="opus", effort=""), DIRECTOR)   # the one write verb of an agent, the Director's: a field left out
                                  # is not touched, "" is the default and removes the key. Its harness, model and effort (`harness` switches it, the
                                  # model and the effort going in the same write, `AgentEdited.dropped`), its title and description, its
                                  # instructions (under the `fingerprint` of `assignments.instructions("lead")`, then recorded in the draft by
                                  # the gesture), the skills it `install`s and `uninstall`s, the `persona` that plays it (one line of `cast.toml`);
                                  # read back in `agent("lead")` (`AgentSettings`: each value and where it comes from)
    assignments.answers(["lead"], skills=["tdd"])   # what the instance has of these words, read only (`Answers`): each agent `here`, `generic`, `to_pull`, `two` or
                                  # `unknown`, each skill by `Skills.needs`, the face of each agent to pull: one rule for the screen of a brick above and an agent's
    assignments.create(FromTemplate(word, source="", version="", pins={}), caller, apply=True)   # an agent drawn from a template, in the same verb as one born by its name (ADR 0116):
                                  the package's copied into `agents/<emitted id>.toml` under `template = "<word>"`, the Director's, refused where an agent already comes
                                  from it; a library's as its screen showed it, no `template` line, its `[[agent]]` line in library.toml, INVALID `BAD_COMMAND` before any write
                                  when it cites a command the CLI lacks, REFUSED `MOVED` when the source moved since the screen. `apply=False` writes nothing and answers
                                  `AgentCreated.preview` (`AgentPreview`: what it grants, its face, the file whole)
    assignments.templates(), .template_diff(word), .cited(known=None)   the templates the package carries and the libraries offer, each pulled or not (ADR 0032, D6 bis; ADR 0088);
                                  the file of the agent from a template against it; the commands the instance's files cite, each `Citation` with `wrong` (why the CLI lacks it, read
                                  from `<runtime>/cli-commands.json`, which `debussy start` writes with `remember_commands(runtime, known)`, and `cited(known)` too; absent,
                                  every command is unverified). The `Templates` themselves are private to Assignments (ADR 0116)
    (the catalogue of the skills left for `debussy.library`, ADR 0116: `Upstream.skills`, the libraries plugged in, the skills pulled or the instance's own; Agent installs
     them in an agent's file (`edit(install=, uninstall=)`) and a session of an agent runs on those alone)

    (the avatars and the personas left for `debussy.library`, ADR 0116: `Upstream.avatars`, `Upstream.personas`, with `cast.toml`; Agent reads their names,
     for the faces a template and a page cite, and plays them: `edit(persona=)` writes the line that says who plays an agent)
    assignments.installs()            each agent that has a file, with the skills it installs: what the fonds asks of the agents, by a port `build.py` gives it

    assignments.kept("architect")     what an agent keeps (`owns`, ADR 0068): the paths of its documents, which `debussy.documents` reads and edits; the module asks it by a port `build.py` gives it

    assignments.trace.calls(day)    what the runs of a UTC day called, each under the agent that plays its session (`AgentCalls`); the ledger alone
    assignments.trace.skill_usage("lead")   what it did with its skills over all its sessions: calls, last use, never used (`SkillUsage`; reads their streams)

    assignments.unfilled()            the agents that hold posts and have no file, each with the template to pull

    assignments.declared()            the agents a post may name; assignments.filed(), those a file of the instance declares; assignments.kinds(), the kind of post each holds
    assignments.known("lead")         whether the instance declares it or an assignment plays it; assignments.miscast(), what is wrong in the instance's cast
    assignments.agent_names(["lead"]), .agent_personas(["lead"])   the name of each agent; what else a person reads of it (`AgentPersona`): a `stat` of their files,
                                  once for every name asked `with assignments.naming():`
    assignments.team_documents("ticket:7")   what the agents of that owner's team keep (`TeamDocuments`)

    PostWork(scope=, post=, owners=[OwnerWork(owner="ticket:7", outcome="…", interventions=1)])
                              a post's work as a brick above says it: how each of its owners ended

    assignments.connectors.catalogue(); assignments.connectors.page("github")   # the MCP servers of the instance as its agents use them (ADR 0098): each with its
                                  # worst state, its uses, its variables by name; one with its definition and its calls
    assignments.connectors.troubles(), .server("github"), .strict_plan("lead", ["github"])   what is wrong with them; the definition of one; what an agent
                                  keeps and loses when its file names its servers

    assignments.trace.learning_brief("lead", Learning(among="last", last=5))   # what a learning of an agent is told (ADR 0042, D8): its file now and the
                                  # assignments chosen, data only; what is opened of it is a brick above's
    assignments.tell(Conversation(agent="air", text="Crée un agent", conversation="", new=False), DIRECTOR)   # the Director talks with any agent (ADR 0050): an
                                  # assignment of its role owned by `director`, `talk-air`, `talk-air.2`…, in the instance's repository;
                                  # read in `agent("air").conversations`
    assignments.merges.merge("jb8egn", "e3vfdd", DIRECTOR, apply=True)   # the Director merges an agent into another: its assignments, their sessions,
                                  # its threads about it take the other's id in one transaction, its open threads put aside
                                  # first (`archive`), its file deleted after; the id stays in the registry and `assignments.agent` keeps the provenance

    An agent is read from a file when its id was emitted (the registry holds it) or, until the ids are migrated, when it is a word; a file at the
    form of an emitted id that nothing emitted is refused, with its reason, in `agents()`; on a ledger new on this machine the files at that form
    are adopted (ADR 0076, D7).

    wire(ledger, settings, sessions, labels=, posts=, works=)   the brick on the ledger, starting its sessions through Session,
                              the instance's agents in its `agents/` (the core declares none),
                              the kinds of post they give (labels), the posts they hold and their work as the
                              bricks above say them, the thresholds of its `[relief]`
    SCHEMA_V1…SCHEMA_V16      its tables, entries of the one ledger's migrations (`debussy.schema`), and the adoption of what was there

Behind it, the brick's own files: model.py (the words and the rules, pure), store.py (its table), service.py (`Assignments`), views.py
(what crosses the interface), identity.py (a declared agent: its grammar, its completion, its words for Claude Code, its face),
learning.py (what a learning is told: the assignments chosen, the agent's file now), templates.py (the templates of `templates/`: the files
the package carries, what the instance pulls of them). Refusals are `kernel.errors.DomainError`s.

`catalogue.py`: a file of the instance's root that defines things by name, read again when its `stat` moves (an adapter: it reads a file).
`chains.py`: which sessions work for whom through the chains of owners, both ways, and their labels (`Chains`, what `Assignments.chains` is).
`hooks.py`: the hooks the instance defines, `hooks.toml` at its root (ADR 0118; an adapter: it reads a file and checks its scripts).
`connections.py`: the MCP servers of the instance as its agents use them (`Connections`, what `Assignments.connectors` is; ADR 0098).
`connectors.py`: the MCP servers the instance defines, `mcp.toml` at its root (ADR 0097; an adapter: it reads a file).
`context.py`: the instructions a folder's `CLAUDE.md` files give, read by Debussy (an adapter: it reads files).
`conversation.py`: how a message finds its conversation, and how a conversation is named and briefed (pure).
`declarations.py`: what the instance declares of its agents today, read from their files: who keeps what, who holds which post, the name of each.
`edits.py`: the one writing of an agent's file by the Director: what can be refused beforehand is, then each part refused or written in its order.
`fiche.py`: what the instance's steward is told about an agent when the Director opens a discussion about it (pure).
`folder.py`: the instance's `agents/` folder, read once until it changes.
`harnesses.py`: what the harness an agent runs on allows, and what a switch of harness drops (ADR 0090).
`installed.py`: the skills an agent has, installed in its file, and the session that runs on them (ADR 0066, ADR 0116).
`launches.py`: what a session of an agent is launched with, worked out from the files of now: its kit, the documents it is told of, its terms.
`merges.py`: one agent merged into another (`Merges`, what `Assignments.merges` is): what refuses it, what would move, and the move.
`pages.py`: what the edges show of the instance's agents: the page of all of them, the page of one, its face, what those of a team keep.
`reading.py`: an assignment as the brick shows it, its owner by its name, the chain of owners above it and what stands below it.
`skills.py`: what an agent's skills were used for (pure; the catalogue is the library's).
`trace.py`: what an agent leaves by working (`AgentTrace`, what `Assignments.trace` is; ADR 0116): its assignments, its delegations, its costs, its skills' use, what a learning reads.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from debussy.agent.fiche import brief as agent_fiche
from debussy.agent.identity import AGENTS, Agent
from debussy.agent.identity import parse as parse_agent
from debussy.agent.service import Assignments
from debussy.agent.store import (
    SCHEMA_V1,
    SCHEMA_V2,
    SCHEMA_V3,
    SCHEMA_V4,
    SCHEMA_V5,
    SCHEMA_V6,
    SCHEMA_V7,
    SCHEMA_V8,
    SCHEMA_V9,
    SCHEMA_V10,
    SCHEMA_V11,
    SCHEMA_V12,
    SCHEMA_V13,
    SCHEMA_V14,
    SCHEMA_V15,
    SCHEMA_V16,
)
from debussy.agent.templates import remember as remember_commands
from debussy.agent.views import (
    AgentAssignments,
    AgentCalls,
    AgentConnectors,
    AgentCosts,
    AgentCreated,
    AgentDelegations,
    AgentDetail,
    AgentEdit,
    AgentEdited,
    AgentLink,
    AgentListing,
    AgentMerge,
    AgentPersona,
    AgentPost,
    AgentPreview,
    AgentRecruit,
    Answers,
    AssignmentDetail,
    AssignmentListing,
    AssignmentTell,
    AssignmentView,
    Birth,
    ConnectorCatalogue,
    ConnectorPage,
    ConnectorTrouble,
    ConnectorTroubles,
    Conversation,
    Delegation,
    FromTemplate,
    Instructions,
    Learning,
    Leave,
    NewAgent,
    OwnerWork,
    Player,
    PostWork,
    Reach,
    Relief,
    SkillUsage,
    StrictPlan,
    TeamDocuments,
    TemplateView,
    Tuned,
    Tuning,
    Unfilled,
)
from debussy.kernel.draft import Draft
from debussy.kernel.instance import Relief as ReliefRules
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.library import Upstream
from debussy.session import Attachment, Sessions, SessionView, Told


def wire(
    ledger: Ledger,
    settings: Settings,
    sessions: Sessions,
    labels: Mapping[str, str] | None = None,
    posts: Callable[[], Sequence[AgentPost]] = lambda: (),
    recruits: Callable[[], Sequence[AgentRecruit]] = lambda: (),
    works: Callable[..., Sequence[PostWork]] = lambda id: (),
    denied: Sequence[str] = (),
    reads: Sequence[str] = (),
    places: Callable[[Sequence[str]], Mapping[str, str]] = lambda owners: {},
    team: Callable[[str], Sequence[str] | None] = lambda owner: None,
    members: Callable[[str], tuple[str, Sequence[str]] | None] = lambda owner: None,
    guidance: Callable[[str, str], str] = lambda root, agent: "",
    threads: Mapping[str, str] | None = None,
    paused: Callable[[str], bool] = lambda owner: False,
    upstream: Upstream | None = None,
    draft: Draft | None = None,
) -> Assignments:
    """The brick on the ledger, its sessions run by Session, the agents the instance declares read from its `agents/`; `labels`: what a person reads for each kind of post they give (a word with none shows as itself);
    `posts`: every post they give and the agents who hold it, as they say them; `recruits`: the agents their teams list that hold no post where they do (ADR 0079); `works`: the work of those posts, as they say it (ADR
    0042, D9); `denied`: the tools no agent ever has, which they give (ADR 0065, D6). The brick names none of them: `build.py` hands
    them down; `reads`: what Bash is read as when a birth is marked read-only (ADR 0079), which they give too; `guidance`: the text the root of a chain of owners tells an agent it launches, given its root and the agent (empty for none), which they give; `threads`: what a thread their assignments are born with says, by its kind (the owners' own words; Agent adds its own); `places`: what the owners an assignment is held for are called (the owner's key to its name, none for one it does not know), which they name; `list`, `get` and an agent's page show an owner by it, one ask per page; `team`: the agents a root owner bounds a new delegation to (ADR 0079), none for one that bounds nothing; `members`: the whole team of an owner, as its key and its agents (none for an owner with no team), bounded or not, for the documents it keeps (ticket 420); `paused`: whether an owner (`<kind>:<ref>`) is put aside, asked of the root of an assignment's chain of owners, which a session's launch terms say so that Session leaves it alone after a quota cut (ADR 0094, D5). `draft`: where its verbs write the instance's files, and say what they did (ADR 0063, D3), the instance's folder itself when none; the draft also says whether a file is published (`Draft.published`)."""
    folder = settings.instance.folder / AGENTS if settings.instance else None
    relief = settings.instance.relief if settings.instance else ReliefRules()
    return Assignments(
        ledger,
        sessions,
        agents=folder,
        labels=labels,
        posts=posts,
        recruits=recruits,
        works=works,
        relief=relief,
        denied=denied,
        reads=reads,
        places=places,
        team=team,
        members=members,
        guidance=guidance,
        threads=threads,
        isolated=settings.instance is not None,
        runtime=settings.runtime,
        paused=paused,
        upstream=upstream,
        draft=draft,
    )


__all__ = [
    "SCHEMA_V1",
    "SCHEMA_V2",
    "SCHEMA_V3",
    "SCHEMA_V4",
    "SCHEMA_V5",
    "SCHEMA_V6",
    "SCHEMA_V7",
    "SCHEMA_V8",
    "SCHEMA_V9",
    "SCHEMA_V10",
    "SCHEMA_V11",
    "SCHEMA_V12",
    "SCHEMA_V13",
    "SCHEMA_V14",
    "SCHEMA_V15",
    "SCHEMA_V16",
    "Agent",
    "AgentAssignments",
    "AgentCalls",
    "AgentConnectors",
    "AgentCosts",
    "AgentCreated",
    "AgentDelegations",
    "AgentDetail",
    "AgentEdit",
    "AgentEdited",
    "AgentLink",
    "AgentListing",
    "AgentMerge",
    "AgentPersona",
    "AgentPost",
    "AgentPreview",
    "AgentRecruit",
    "Answers",
    "AssignmentDetail",
    "AssignmentListing",
    "AssignmentTell",
    "AssignmentView",
    "Assignments",
    "Attachment",
    "Birth",
    "ConnectorCatalogue",
    "ConnectorPage",
    "ConnectorTrouble",
    "ConnectorTroubles",
    "Conversation",
    "Delegation",
    "FromTemplate",
    "Instructions",
    "Learning",
    "Leave",
    "NewAgent",
    "OwnerWork",
    "Player",
    "PostWork",
    "Reach",
    "Relief",
    "SessionView",
    "SkillUsage",
    "StrictPlan",
    "TeamDocuments",
    "TemplateView",
    "Told",
    "Tuned",
    "Tuning",
    "Unfilled",
    "agent_fiche",
    "parse_agent",
    "remember_commands",
    "wire",
]
