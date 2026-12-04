"""agent: the Agent brick. An agent is a role held for an owner, played by sessions (ADR 0028): the bricks above give it its role
and its owner (a handler, a steward, the instance's steward and its sub-assignments). Its sessions are owned by `assignment:<id>`, the one kind of owner it gives Session; its
current session, the newest not archived, hears what is said to it and bears its name; once its context reached the threshold (its
post's, given at its birth, else its model's or the instance's), the next run starts a new session of the same assignment (ADR 0042, D5). It stands on Session and names no brick above it:
its owner is an opaque `<kind>:<ref>` it keeps and never reads, as Session does (ADR 0016).

Its interface is this package, and nothing else may be imported from outside the brick:

    from debussy.agent import Assignments, AssignmentTell, Birth
    assignments.tell(AssignmentTell(name="lead-7", text="go", birth=Birth(role="lead", owner="ticket:7", brief="…")), caller)   # born, then told
    assignments.tell(AssignmentTell(name="lead-7", text="et ensuite ?"), caller)          # told through its current session
    assignments.birth("keeper", Birth(role="keeper", owner="ticket:7"), caller)       # an agent that owns before it speaks: no session yet
    assignments.delegate(Delegation(to="satie", brief="Relis la PR 12.", text="go"), session)   # a session of an assignment asks an agent
                                  # declared (ADR 0071, D2): a delegation, owned by its assignment; refused when it is in the chain
    assignments.get("lead-7"); assignments.get("assignment:3")      # the agent, its current session, all its sessions
    assignments.list(owner="ticket:7", role="lead")       # the assignments not archived, newest first
    assignments.agents()                                   # every agent declared (the instance's) or played, each completed, with its assignments
    assignments.agent("lead")         # one agent: its identity, its posts, its assignments each with the version it was born of, its versions
    assignments.face("lead")          # the image its persona names, in the instance's repository
    assignments.persona("assignment:3")   # who speaks in a session its owner names: the name and face of the persona that plays its agent today
                                  # today; None when no agent owns it
    assignments.agent_assignments("lead", "given", limit=50, offset=0)   # a page of its assignments (`own`), the delegations they gave (`given`) or those it received
                                  # (`received`), newest first, each with its version: `AgentAssignments {assignments, total}`; its page's `counts` say the totals
    assignments.delegations("lead")   # the agents it gave to and received from, counted each way over the whole history, one read, no session:
                                  # `AgentDelegations {given, received, partners}`; `agent_assignments(..., partner=)` pages one partner's
    assignments.costs("lead", since="2026-11-01", version=2)   # what a session of it costs: mean, median, p90, histogram, its usual range (kernel.usual), the days' series (a session alone, whole, on the day it started)
    assignments.owned("ticket:7").current("lead")        # what an owner has through its assignments; the current session of the one in a role
    assignments.labels(["assignment:3"])    what a person reads of the sessions of these owners, « Verdi · steward d'étape landing · Debussy »
    assignments.names(["id-1"]); assignments.last_said("assignment:3")   # sessions' names; what its current session said last (a handover)
    SessionView, Told, Attachment     Session's words its verbs speak (a current session, what a message did, a file attached), for a brick
                                      above that names no Session
    assignments.report()          # its pass: the end of each run of a delegation told to its owner's current session (ADR 0028)
    assignments.terms("assignment:3", "lead")   # what its sessions are told at each launch (`LaunchTerms`): their threshold (ADR 0042, D6), the tools they must have, their kit (`Kit`, worked out again each time)
    assignments.relieve("keeper", AssignmentTell(name="keeper", text="…", birth=Birth(role="keeper", owner="ticket:7", relief=True)), why)
                                  # a relief relieved: a new assignment born, told the text and what waited; the former one archived

    Birth(role="lead", over=Agent("lead", model="opus"))   # its declared role (ADR 0032)
    Birth(role="lead", owner="card:7", tuning=Tuning(model="sonnet", effort="low"))   # what a card asked at its creation (card 353, ADR 0115):
                                  # laid over the role's harness, model and effort where the assignment is born, kept with it for every launch
    parse_agent(id, table, where)   a role a table declares (a brick above's file), `Agent` and its `Persona`

    assignments.create(NewAgent(name="Farrenc"), caller)   # an agent born by its name (ADR 0076): the system emits its id (`AgentCreated.id`,
                                  # `k7m2qx`) and writes `agents/k7m2qx.toml` with its persona's name alone; none is typed, two may bear the same name
    assignments.tuning("lead", Tuning(harness="vibe", model="sonnet"))   # the tuning a card of this agent would have (`Tuned`): what is retained and where each
                                  # value comes from, the harnesses offered, what is cleared and what the harness does not hold of its file; INVALID for a harness
                                  # the instance does not run, REFUSED `HARNESS` for one that cannot launch. Without a request: the defaults, what a form shows
    assignments.edit("lead", AgentEdit(model="opus", effort=""), DIRECTOR)   # the one write verb of an agent, the Director's: a field left out
                                  # is not touched, "" is the default and removes the key. Its harness, model and effort (`harness` switches it, the
                                  # model and the effort going in the same write, `AgentEdited.dropped`), its title and description, its
                                  # instructions (under the `fingerprint` of `assignments.instructions("lead")`, then recorded in the draft by
                                  # the gesture), the skills it `install`s and `uninstall`s, the `persona` that plays it (one line of `cast.toml`);
                                  # read back in `agent("lead")` (`AgentSettings`: each value and where it comes from)
    assignments.answers(["lead"], skills=["tdd"])   # what the instance has of these words, read only (`Answers`): each agent `here`, `generic`, `to_pull`, `two` or
                                  # `unknown`, each skill by `Library.needs`, the face of each agent to pull: one rule for the screen of a brick above and an agent's
    assignments.templates             the agent templates the package carries (ADR 0032, D6 bis; the instance pulls them, never at start):
                                  .list(), .pull(id, caller) (copied into `agents/<emitted id>.toml` under `template = "<id>"`: the Director's, refused
                                  where an agent already comes from it), .diff(id), .cited() (each `Citation` with `wrong`: why the CLI lacks the command, read
                                  from `<runtime>/cli-commands.json`, which `debussy start` writes with `remember_commands(runtime, known)` and
                                  `.know(known)` too; absent, every command is unverified), and the templates of a library plugged in (ADR 0088):
                                  .preview(word, source) (`AgentPreview`: what it grants, its face, the file whole; written nowhere) then
                                  .pull(word, caller, source=) (the file as shown, no `template` line, its `[[agent]]` line in library.toml; INVALID `BAD_COMMAND` before any write when it
                                  cites a command the CLI lacks)
    assignments.skills                the libraries of skills the instance plugs in, the skills it pulls from them or owns, and what an agent
                                  has installed (ADR 0066, ADR 0077): `.sources()`, `.add(ref, caller)`, `.remove`, `.update`, `.catalogue()`,
                                  `.show(name)`, `.pull(names, caller)`, `.upgrade`, `.drop`, `.own(name, caller)`, `.write`, `.edit`, `.uninstall`; a session of an agent runs on those alone

    assignments.avatars               the avatars the libraries offer in `avatars/` and the instance pulls (ADR 0088): `.list()` (`AvatarView`),
                                  `.pull(names, caller)` (`avatars/<name>`, the Director's, no .svg, 2 MiB at most, nothing written over),
                                  `.updates()` (those changed in their library: the instance's attention), `.replace(name, caller)`, `.keep(name, caller)` (ADR 0088)

    assignments.documents             the documents an agent keeps (`owns`, ADR 0068), read and edited from its page: `.listing(id)`, `.read(id, path)`,
                                  `.write(id, path, text, caller)` (the Director's, traced; its keeper is told at its next session)

    assignments.skill_usage("lead")   what it did with its skills over all its sessions: calls, last use, never used (`SkillUsage`; reads their streams)

    assignments.unfilled()            the agents that hold posts and have no file, each with the template to pull

    assignments.declared()            the agents a post may name; assignments.kinds(), the kind of post each holds

    PostWork(scope=, post=, owners=[OwnerWork(owner="ticket:7", outcome="…", interventions=1)])
                              a post's work as a brick above says it: how each of its owners ended

    assignments.learning_brief("lead", Learning(among="last", last=5))   # what a learning of an agent is told (ADR 0042, D8): its file now and the
                                  # assignments chosen, data only; what is opened of it is a brick above's
    assignments.reword(Rewording(draft="…", surface="brief-form", about="ticket:7"))   # the Director asks an agent to reword a draft (ADR 0081):
                                  # an assignment of the agent `reword` names, owned by `reword:brief-form`, archived by `report` once its run ended
    assignments.reworded(session)   # its proposal: working, held, done with its text, failed with why (the ledger alone)
    assignments.converse("air", "Crée un agent", DIRECTOR, conversation="", new=False)   # the Director talks with any agent (ADR 0050): an
                                  # assignment of its role owned by `director`, `talk-air`, `talk-air.2`…, in the instance's repository;
                                  # read in `agent("air").conversations`
    assignments.merge("jb8egn", "e3vfdd", DIRECTOR, apply=True)   # the Director merges an agent into another: its assignments, their sessions,
                                  # its threads about it take the other's id in one transaction, its open threads put aside
                                  # first (`archive`), its file deleted after; the id stays in the registry and `assignments.agent` keeps the provenance

    An agent is read from a file when its id was emitted (the registry holds it) or, until the ids are migrated, when it is a word; a file at the
    form of an emitted id that nothing emitted is refused, with its reason, in `agents()`; on a ledger new on this machine the files at that form
    are adopted (ADR 0076, D7).

    wire(ledger, settings, sessions, labels=, posts=, works=)   the brick on the ledger, starting its sessions through Session,
                              the instance's agents in its `agents/` (the core declares none),
                              the kinds of post they give (labels), the posts they hold and their work as the
                              bricks above say them, the thresholds of its `[relief]`
    SCHEMA_V1…SCHEMA_V15      its tables, entries of the one ledger's migrations (`debussy.schema`), and the adoption of what was there

Behind it, the brick's own files: model.py (the words and the rules, pure), store.py (its table), service.py (`Assignments`), views.py
(what crosses the interface), identity.py (a declared agent: its grammar, its completion, its words for Claude Code, its face),
learning.py (what a learning is told: the assignments chosen, the agent's file now), templates.py (the templates of `templates/`: the files
the package carries, what the instance pulls of them). Refusals are `kernel.errors.DomainError`s.

`avatars.py`: the images an instance pulls from a library (ADR 0088).
`connectors.py`: the MCP servers the instance defines, `mcp.toml` at its root (ADR 0097; an adapter: it reads a file).
`context.py`: the instructions a folder's `CLAUDE.md` files give, read by Debussy (an adapter: it reads files).
`conversation.py`: how a message finds its conversation (pure).
`documents.py`: the documents an agent keeps (`owns`, ADR 0068), read and edited from its page.
`fiche.py`: what the instance's steward is told about an agent when the Director opens a discussion about it (pure).
`folder.py`: the instance's `agents/` folder, read once until it changes.
`library.py`: the skills an agent can have (ADR 0066, ADR 0077).
`personas.py`: who plays each agent of the instance, read (ADR 0096).
`rewording.py`: an agent rewords a draft when the Director asks it, and only proposes (ADR 0081).
`skills.py`: the words and the rules of an agent's skills (pure; the library reads the files).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from debussy.agent.avatars import Avatars
from debussy.agent.documents import DocumentList, DocumentRead
from debussy.agent.fiche import brief as agent_fiche
from debussy.agent.identity import AGENTS, Agent, Persona
from debussy.agent.identity import parse as parse_agent
from debussy.agent.library import Library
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
)
from debussy.agent.templates import remember as remember_commands
from debussy.agent.views import (
    AgentAssignments,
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
    AvatarView,
    Birth,
    ConnectorCatalogue,
    ConnectorPage,
    ConnectorTrouble,
    ConnectorTroubles,
    Delegation,
    Instructions,
    Learning,
    LibrarySkill,
    Miscast,
    NewAgent,
    NewPersona,
    OwnerWork,
    PersonaView,
    PostWork,
    Reach,
    Reworded,
    Rewording,
    SkillDetail,
    SkillSource,
    SkillUsage,
    StrictPlan,
    TemplateView,
    Tuned,
    Tuning,
    Unfilled,
)
from debussy.kernel.draft import Draft
from debussy.kernel.instance import Relief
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
    threads: Mapping[str, str] | None = None,
    repo: Callable[[], Path | None] = lambda: None,
    paused: Callable[[str], bool] = lambda owner: False,
    upstream: Upstream | None = None,
    committed: Callable[[str], str | None] = lambda path: None,
    draft: Draft | None = None,
) -> Assignments:
    """The brick on the ledger, its sessions run by Session, the agents the instance declares read from its `agents/`; `labels`: what a person reads for each kind of post they give (a word with none shows as itself);
    `posts`: every post they give and the agents who hold it, as they say them; `recruits`: the agents their teams list that hold no post where they do (ADR 0079); `works`: the work of those posts, as they say it (ADR
    0042, D9); `denied`: the tools no agent ever has, which they give (ADR 0065, D6). The brick names none of them: `build.py` hands
    them down; `reads`: what Bash is read as when a birth is marked read-only (ADR 0079), which they give too; `threads`: what a thread their assignments are born with says, by its kind (the owners' own words; Agent adds its own); `places`: what the owners an assignment is held for are called (the owner's key to its name, none for one it does not know), which they name; `list`, `get` and an agent's page show an owner by it, one ask per page; `team`: the agents a root owner bounds a new delegation to (ADR 0079), none for one that bounds nothing; `paused`: whether an owner (`<kind>:<ref>`) is put aside, asked of the root of an assignment's chain of owners, which a session's launch terms say so that Session leaves it alone after a quota cut (ADR 0094, D5). `draft`: where its verbs write the instance's files, and say what they did (ADR 0063, D3), the instance's folder itself when none; `committed`: the short id of a file's last commit in the draft when it is recorded there, else None (`debussy.git.committed`): handed by `build.py`, Agent naming neither Git nor Instance."""
    folder = settings.instance.folder / AGENTS if settings.instance else None
    relief = settings.instance.relief if settings.instance else Relief()
    library = Library(folder, settings.runtime, upstream=upstream, draft=draft) if settings.instance else None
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
        threads=threads,
        skills=library,
        runtime=settings.runtime,
        repo=repo,
        paused=paused,
        upstream=upstream,
        committed=committed,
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
    "Agent",
    "AgentAssignments",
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
    "AvatarView",
    "Avatars",
    "Birth",
    "ConnectorCatalogue",
    "ConnectorPage",
    "ConnectorTrouble",
    "ConnectorTroubles",
    "Delegation",
    "DocumentList",
    "DocumentRead",
    "Instructions",
    "Learning",
    "Library",
    "LibrarySkill",
    "Miscast",
    "NewAgent",
    "NewPersona",
    "OwnerWork",
    "Persona",
    "PersonaView",
    "PostWork",
    "Reach",
    "Reworded",
    "Rewording",
    "SessionView",
    "SkillDetail",
    "SkillSource",
    "SkillUsage",
    "StrictPlan",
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
