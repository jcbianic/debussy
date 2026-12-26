"""service: `Assignments`, the deep module of the Agent brick: its verbs are the package's interface, listed in `debussy.agent`.

An agent's sessions are owned by `assignment:<id>`, an opaque kind for Session (ADR 0016): the agent starts them, Session runs them. The
ledger's lock guards its connection, nothing else: `Sessions.tell` is called with it released (it launches a process once its own
transaction is committed). A birth is one transaction, its first session another: Session's, addressed by the agent's owner key and
role, which picks its current session or starts it (two first messages at once end as one session told both). Each launch of a run
reads its word (`LaunchTerms`): a session whose context reached it gives way to a new one of the same assignment, never during a
run (ADR 0042, D5).

Its own rules are the life of an assignment. Of the agents themselves it is the door: each verb is asked of the private module that holds it,
but `create`, which writes the birth of one. Four interfaces of their own are asked directly: `chains` (`Chains`),
`connectors` (`Connections`), `trace` (`AgentTrace`) and `merges` (`Merges`). The rest it asks itself, private to the brick: `Declarations`
(what the files say), `Harnesses`, `Reading` (an assignment as it is shown), `Pages` (what the edges show of the agents), `Launches`,
`Edits`, `Installed`, `Templates`."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager
from pathlib import Path
from typing import cast

from debussy.agent import identity
from debussy.agent import model as d
from debussy.agent.chains import Chains
from debussy.agent.connections import Connections
from debussy.agent.connectors import Connectors
from debussy.agent.conversation import TALK_TITLE_BRIEF, free
from debussy.agent.conversation import pick as chosen
from debussy.agent.conversation import place as named_on
from debussy.agent.declarations import Declarations
from debussy.agent.edits import Edits
from debussy.agent.folder import Folder
from debussy.agent.harnesses import Harnesses
from debussy.agent.hooks import Hooks
from debussy.agent.identity import AGENTS, Agent
from debussy.agent.installed import Installed
from debussy.agent.launches import Launches
from debussy.agent.merges import Merges
from debussy.agent.model import AssignmentEntry, Listed
from debussy.agent.pages import Pages
from debussy.agent.reading import Reading
from debussy.agent.store import AssignmentStore
from debussy.agent.templates import Templates
from debussy.agent.trace import AgentTrace
from debussy.agent.views import (
    AgentCreated,
    AgentDetail,
    AgentEdit,
    AgentEdited,
    AgentListing,
    AgentPersona,
    AgentPost,
    AgentRecruit,
    Answers,
    AssignmentDetail,
    AssignmentListing,
    AssignmentTell,
    AssignmentView,
    Birth,
    Citation,
    Conversation,
    Delegation,
    FromTemplate,
    Instructions,
    Leave,
    NewAgent,
    Owned,
    PostWork,
    Relief,
    TeamDocuments,
    TemplateView,
    Tuned,
    Tuning,
    Unfilled,
)
from debussy.documents import Kept
from debussy.ids import Ids
from debussy.journal import Journal
from debussy.kernel.caller import DIRECTOR, Caller, is_director
from debussy.kernel.clock import now
from debussy.kernel.draft import Draft, Gestures
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.instance import Relief as ReliefRules
from debussy.kernel.sqlite import Ledger, Settled
from debussy.kernel.text import checked_text, clipped_title, opening_title
from debussy.library import FILE, Miscast, Upstream, inverted
from debussy.session import (
    Attachment,
    Effort,
    Kit,
    LaunchTerms,
    Sessions,
    Start,
    Tell,
    Told,
)


class Assignments:
    def __init__(
        self,
        ledger: Ledger,
        sessions: Sessions,
        *,
        agents: Path | None = None,
        labels: Mapping[str, str] | None = None,
        posts: Callable[[], Sequence[AgentPost]] = lambda: (),
        recruits: Callable[[], Sequence[AgentRecruit]] = lambda: (),
        works: Callable[..., Sequence[PostWork]] = lambda id: (),
        relief: ReliefRules | None = None,
        denied: Sequence[str] = (),
        reads: Sequence[str] = (),
        places: Callable[[Sequence[str]], Mapping[str, str]] = lambda owners: {},
        team: Callable[[str], Sequence[str] | None] = lambda owner: None,
        members: Callable[[str], tuple[str, Sequence[str]] | None] = lambda owner: None,
        guidance: Callable[[str, str], str] = lambda root, agent: "",
        threads: Mapping[str, str] | None = None,
        isolated: bool = False,
        runtime: Path | None = None,
        paused: Callable[[str], bool] = lambda owner: False,
        clock: Callable[[], str] = now,
        ids: Ids | None = None,
        upstream: Upstream | None = None,
        journal: Journal | None = None,
        draft: Draft | None = None,
    ):
        """`agents`: the instance's `agents/` folder, where it declares its agents (None: Debussy runs bare, no instance declares any);
        `labels`: what a person reads for each kind of post the bricks above give (a word with none is read as itself); `posts`: every post they give and the agents who hold
        it, read by the bricks above (a read of their ledger: this brick names none of them); `recruits`: the agents their teams list that hold no post where they do (ADR 0079), read as `posts` is, so never by asking this brick; `works`: the work of the posts an agent
        holds, as a brick above says it (ADR 0042, D9); `places`: what the owners of a conversation held elsewhere are called (an owner's key
        to its name, none for one it does not know), by the brick above that names them, and what a thread
        of one holds (`<owner>#<thread>`) by the brick that gave it; `relief`: the instance's thresholds (none: the default one's);
        `ids`: the registry that emits an agent's id (ADR 0076; default: the ledger's own).
        A file of `agents/` at the form of an emitted id is adopted when it is read (`Ids.admits`, ADR 0076 amended)."""
        self._store, self._sessions, self._agents, self._clock = AssignmentStore(ledger), sessions, agents, clock
        self._reported = Settled(ledger.mark)  # what `report` decides on is the ledger's alone, the pause aside (ADR 0087, D7)
        denied, reads = tuple(denied), tuple(reads)
        self._w = Gestures(draft, agents.parent if agents is not None else None)
        self._team = team
        mcp = Connectors(agents.parent if agents is not None else None)
        hooks = Hooks(agents.parent if agents is not None else None)
        home = runtime or (agents.parent / "runtime" if agents is not None else Path("runtime"))
        upstream = (
            upstream
            or Upstream(
                agents.parent / FILE if agents is not None else None,
                home / "skills",
                draft=draft,
                names=lambda ids: self.agent_names(ids),
                files=lambda: self.installs(),
                holders=lambda: inverted(self.installs()),
            )
        )  # one for every kind; the ports the fonds asks of the agents (`names`, `files`, `holders`), `build.py` gives them to the instance's
        self._upstream = upstream
        self._ids = ids or Ids(ledger)
        folder = Folder(agents, home, self._w.at)
        self._harnesses = Harnesses(sessions, upstream)
        self._templates = Templates(
            agents,
            self._ids,
            folder=folder,
            runtime=runtime,
            upstream=upstream,
            skills=upstream.skills,
            draft=draft,
            faces=lambda: {a.name for a in upstream.avatars.list() if a.state == "offered"},
        )
        self._declarations = Declarations(agents, folder, self._templates, upstream, self._harnesses, mcp, hooks, posts=posts)
        # the servers its agents use, an interface of its own: the edges', the attention's and the accounts'
        self.connectors = Connections(mcp, sessions, self._declarations, self._harnesses)
        self._skills = Installed(agents, folder, self._w, upstream, self._declarations.read, denied)
        self._lock = ledger.lock
        self._reading = Reading(self._store, self._lock, sessions, self._declarations, places=places, relief=relief or ReliefRules())
        # who works for whom, both ways, an interface of its own: the bricks above's
        self.chains = Chains(
            self._store,
            self._lock,
            sessions,
            self._declarations,
            self._reading,
            places=places,
            threads={**(threads or {}), **d.OWN_THREADS},
        )
        # what an agent leaves by working, an interface of its own: the edges', the fiche's and a learning's
        self.trace = AgentTrace(
            self._store,
            self._lock,
            sessions,
            self._declarations,
            self._reading,
            self._skills,
            upstream,
            players=self.chains.players,
            works=works,
            clock=clock,
        )
        self._launches = Launches(
            agents,
            home,
            self._store,
            self._lock,
            self._declarations,
            self._harnesses,
            self._reading,
            self._skills,
            mcp,
            hooks,
            denied=denied,
            reads=reads,
            guidance=guidance,
            paused=paused,
            isolated=isolated,
        )
        self._edits = Edits(
            agents, folder, self._w, self._declarations, self._harnesses, self.connectors, mcp, hooks, self._skills, upstream
        )
        # an agent merged into another, an interface of its own: the CLI's
        self.merges = Merges(
            agents,
            self._store,
            self._lock,
            sessions,
            self._ids,
            journal or Journal(ledger),
            self._w,
            self._declarations,
            self._reading,
            clock=clock,
            archive=self.archive,
        )
        self._pages = Pages(
            agents,
            self._store,
            self._lock,
            sessions,
            self._declarations,
            self._harnesses,
            self._reading,
            self.connectors,
            self.chains,
            upstream,
            labels=dict(labels or {}),
            posts=posts,
            recruits=recruits,
            members=members,
            places=places,
        )

    def _referred(self, birth: Birth | None) -> Birth | None:
        """`birth` with its role, a reference, resolved to the agent it names."""
        return birth.model_copy(update={"role": self._templates.referents.resolve(birth.role)}) if birth is not None else None

    def tell(self, req: AssignmentTell | Delegation | Relief | Leave | Conversation, caller: Caller = DIRECTOR) -> Told:
        """The one door to act on an agent, whoever asks: what `req` is says how. An `AssignmentTell`: a message to the assignment
        `req.name`, born of `req.birth` when none is. A `Relief`: the assignment relieved (`_relieve`). A `Leave`: its current session asked for
        its last run (`Sessions.leave`, with its refusals). A `Delegation`: a session asks an
        agent for a piece of work (`_delegate`). A `Conversation`: a message in one of an agent's conversations (`_converse`). Each
        keeps its own refusals, in its own order. A message to a closed conversation erases its outcome once it is told (ADR 0092, D4):
        it stays archived, and a message refused before `Told` leaves the outcome as it was."""
        if isinstance(req, Relief):
            return self._relieve(req, caller)
        if isinstance(req, Leave):
            current = self.get(req.key).assignment.current
            if current is None:
                raise not_found("NOT_FOUND", f"l'affectation {req.key} n'a pas de session à relever")
            if self._sessions.capacity().paused:  # as a relief: the pass asks again and again, its trail keeps nothing of it
                raise refused("PAUSED", "Debussy est en pause : la relève attend sa reprise")
            return self._sessions.leave(current.id, req.text, caller)
        if isinstance(req, Delegation):
            return self._delegate(req, caller)
        if isinstance(req, Conversation):
            return self._converse(req, caller)
        return self._tell(req, caller)

    def _tell(self, req: AssignmentTell, caller: Caller) -> Told:
        """A message to the assignment `req.name`, born of `req.birth` when none is (see `tell`)."""
        req = req.model_copy(update={"birth": self._referred(req.birth)})
        role, launch = self._born_of(req.name.strip(), req.birth)
        kept = self._launches.documents(role)
        # the line to `debussy help` is no brief: a blank text still needs one
        if (
            role is not None
            and req.birth is not None
            and not req.files
            and not any(((role.brief or "").strip(), kept, req.birth.brief.strip()))
        ):
            checked_text(req.text)
        with self._lock, self._store.transaction():
            a = self._resolve(req.name.strip(), req.birth, role, caller, launch, kept)
        told = self._speak(a, req.text.strip(), caller, req.files)
        if a.entry.outcome:
            assert a.entry.id is not None
            with self._lock:
                self._store.set_outcome(a.entry.id, "")
        return told

    def _relieve(self, relief: Relief, caller: Caller) -> Told:
        """The assignment `relief.key` relieved (ADR 0042, D5): a new one born of `req.birth` (by `req.name`, its own by default: the name
        passes to it), told `req.text` then what waited for the former one, whose current session is archived with `why` (so is it,
        then). Refused while Debussy is paused (PAUSED) or while a run of the current session goes on (WORKING), before anything is born.
        The brick above that gives the post says when."""
        key, req, why = relief.key, relief.tell, relief.why
        if req.birth is None:
            raise invalid("BIRTH", "une relève naît : donnez sa naissance")
        birth = self._referred(req.birth)
        assert birth is not None
        req = req.model_copy(update={"birth": birth})
        role = self._launches.role(birth)
        assert role is not None
        if self._sessions.capacity().paused:
            raise refused("PAUSED", "Debussy est en pause : la relève attend sa reprise")
        if relief.waits and (cur := self.get(key).assignment.current) and (held := self._sessions.capacity(cur.runner).pace_held):
            raise refused("PACE", held)  # the relief would be held by the same quota
        launch, kept = self._launches.kit(role, birth), self._launches.documents(role)
        with self._lock, self._store.transaction():
            old = self._reading.need(key)
            current = self._sessions.held(d.own(old), old.entry.role)
            # read where the birth is written: what the brick above saw at rest may have started since, from another process
            if current and self._sessions.states([current.id])[current.id].live:
                raise refused("WORKING", f"{old.entry.name} travaille : arrêtez d'abord son run")
            birth = birth.model_copy(update={"runner": birth.runner or old.entry.runner})  # a relief stays where the relieved was
            new = self._born(req.name.strip() or old.entry.name, birth, role, caller, launch, kept)
        tell = self._address(new, req.text.strip(), req.files)
        return self._sessions.hand_over(current.id, tell, why, caller) if current else self._sessions.tell(tell, caller)

    def _delegate(self, req: Delegation, caller: Caller) -> Told:
        """A delegation: an assignment of `req.to` owned by the caller's, born if none of `req.name` is (then told its brief, then
        the text), working in `req.cwd`, else in the folder the caller's works in. It is open to any agent declared (`declared`) and bounded by the chain:
        an agent already in the chain of owners of the caller's assignment, the caller's own included, is refused, so that a chain
        always ends (ADR 0071, D2); a declared right, never a security boundary (ADR 0018). What a brick above gives an assignment
        (the Instance Steward's subjects) is no delegation and goes through `tell`."""
        if caller.kind != "session":
            raise refused("NOT_A_SESSION", "seule la session d'une affectation délègue (DEBUSSY_SESSION_ID)")
        session = self._sessions.get(caller.ref).session
        kind, _, ref = session.owner.partition(":")
        with self._lock:
            mine = self._store.listed(id=int(ref)) if kind == "assignment" and ref.isdigit() else []
        if not mine:
            raise refused("NO_ASSIGNMENT", f"la session {session.name} n'est celle d'aucune affectation : elle n'a pas d'où déléguer")
        known = self.declared()
        if req.to not in known:
            raise refused("UNKNOWN_AGENT", f"l'agent {req.to} n'est déclaré nulle part : les agents connus sont {', '.join(known)}")
        with self._lock:
            chain, root = self._reading.chain(mine[0])
            name = req.name.strip()
            found = self._store.assignment(name) if name else None
            resumed = (
                found is not None and not found.archived and found.entry.name == name and found.entry.owner == d.parse_owner(d.own(mine[0]))
            )
        if req.to in chain:
            raise refused(
                "IN_CHAIN", f"{req.to} est déjà dans la chaîne ({' → '.join(chain)}) : il ne peut pas la rejoindre une seconde fois"
            )
        if req.cwd and not Path(req.cwd).is_absolute():
            raise invalid("CWD", f"le dossier d'une délégation est un chemin absolu, pas {req.cwd!r}")
        team = None if resumed else self._team(root)  # the lock released: the port reads the bricks above
        if team is not None and req.to not in team:
            allowed = [a for a in team if a not in chain]
            raise refused(
                "OUT_OF_TEAM",
                f"{req.to} n'est pas de l'équipe de {root} : les agents permis sont "
                f"{', '.join(allowed) or 'aucun'}. Pour un autre agent, pose la question au Directeur.",
            )
        birth = Birth(
            role=req.to,
            owner=d.own(mine[0]),
            title=req.title,
            cwd=req.cwd or mine[0].entry.cwd,
            brief=req.brief,
            runner=session.runner,
        )
        return self._tell(AssignmentTell(name=req.name, text=req.text, birth=birth), caller)

    def report(self) -> int:
        """The brick's pass (ADR 0028, « Ce qui suit », 2; ADR 0016, D2): each run of a delegation that ended since the last pass
        (`Sessions.ended`, from the cursor kept in its table), told to its owner's current session, which goes on; the sender is the
        delegation's session (the end of its run is its last word). Its first pass reads from then on. An owner that has no session is
        told nothing: it never spoke (the Instance Steward, whose subjects the Director opens and reads). The cursor moves before the
        telling: a pass that dies in between loses a word rather than says it twice. While Debussy is paused it reads nothing (a tell
        would be refused): what ended waits for its resumption. A run whose delegation is not at rest is skipped, its cursor moved all
        the same (see `Reading.at_rest`): the delegation's end is told when its last word comes (ADR 0028, D2, amended 2026-11-21). How many were told.
        A run's end is written by Session's pass: while nothing was written since it last read, it reads nothing (ADR 0087, D7)."""
        if (at := self._reported.due()) is None:
            return 0
        if self._sessions.capacity().paused:
            return 0  # not settled: read again once the pause is lifted, which writes nothing
        with self._lock, self._store.transaction():
            ended = self._sessions.ended(self._store.cursor())
            self._store.save_cursor(ended.cursor)
            pairs = [(r, pair) for r in ended.runs if (pair := self._delegation(r.owner, r.role)) is not None]
        told = 0
        for r, (owner, agent) in pairs:
            if self._sessions.held(d.own(owner), owner.entry.role) is None or not self._reading.at_rest(r.owner, r.role):
                continue
            try:
                self._speak(owner, d.reported(r.name, agent, r.n, r.status, r.result), Caller("session", r.session), ended=r.n)
            except DomainError:  # paused meanwhile (a hard barrier): this word is lost, the owner reads its delegation's session itself
                continue
            told += 1
        self._reported.ran(at)
        return told

    def retire(self, owners: Sequence[str], caller: Caller = DIRECTOR, reason: str = "") -> int:
        """The sessions of these owners (`<kind>:<ref>`), of the assignments they hold and of the delegations below those, down the
        chain, stopped if they run and archived, for a brick above whose owner goes (one deleted): how many sessions. The agents stay,
        archived with their sessions; nothing is destroyed."""
        return self._sessions.retire(self._reading.below(owners), caller, reason)

    def archive(self, key: str, caller: Caller = DIRECTOR, reason: str = "", outcome: str | None = None) -> AssignmentView:
        """The sessions of the assignment `key` and of its delegations, down the chain, archived and no run stopped. Refused while one of
        them runs or has a message waiting (WORKING), before any is archived; nothing to archive is nothing done, so a second ask is
        harmless. The agents stay, readable by `get`, out of `list`. With an `outcome` (None: none; an empty one is INVALID), `done` or `dropped`, it is the closing of a
        conversation (ADR 0092): the sessions archived as above, then the outcome kept on the assignment (INVALID before anything for
        another word; the reason is then the outcome's). The two steps share no transaction (Session opens its own): the view gives an
        outcome only to an archived assignment, so a stop between them shows only « archived », and a second ask ends the job. The last
        word stands: `done` may become `dropped`."""
        word = d.checked_outcome(outcome) if outcome is not None else ""
        with self._lock:
            a = self._reading.need(key)
        keys = self._reading.below([d.own(a)])
        for k in keys:
            with self._lock:
                at = self._reading.need(k)
            if not self._reading.at_rest(d.own(at), at.entry.role):
                raise refused("WORKING", f"{a.entry.name} travaille, ou une de ses délégations : arrêtez d'abord son run")
        why = ("conversation faite" if word == "done" else "conversation abandonnée") if word else reason
        for s in self._sessions.find(owners=keys, archived=False):
            self._sessions.archive(s.id, caller, why)
        if word:
            with self._lock:
                assert a.entry.id is not None
                self._store.set_outcome(a.entry.id, word)
        return self.get(key, named=False).assignment

    def _delegation(self, owner: str, role: str) -> tuple[Listed, str] | None:
        """Inside the lock: the owner of the delegation whose sessions `owner` holds in `role` (`assignment:<id>`), and the
        delegation's agent; None when it is no delegation's session."""
        kind, _, ref = owner.partition(":")
        found = self._store.listed(id=int(ref)) if kind == "assignment" and ref.isdigit() else []
        if not found or found[0].entry.role != role or found[0].entry.owner.kind != "assignment":
            return None
        parent = self._store.listed(id=int(found[0].entry.owner.ref))
        return (parent[0], role) if parent else None

    def birth(self, name: str, birth: Birth, caller: Caller = DIRECTOR) -> AssignmentView:
        birth = self._referred(birth) or birth
        role, launch = self._born_of(name.strip(), birth)
        kept = self._launches.documents(role)
        with self._lock, self._store.transaction():
            a = self._resolve(name.strip(), birth, role, caller, launch, kept)
            return self._reading.view(a)

    def _converse(self, req: Conversation, caller: Caller) -> Told:
        """The one door of a conversation (ADR 0050, as the steward's: ADR 0039), whoever opens it: a message to the agent `req.agent`, in one
        of their conversations. By default the Director's, with the agent: an assignment of its role owned by the Director, named
        `talk-<id>`, `talk-<id>.2`…, working in the instance's repository, so that it acts there with its own tools. The conversation named
        (woken even archived: NOT_FOUND `CONVERSATION` when unknown); a new one if `new`; by default the newest not archived, else a new
        one. A message to a closed conversation erases its outcome (through `tell`, ADR 0092, D4). Files may go with the message, and then the text may be empty. `preface`: a datum that opens the message before the
        Director's words, and that the title is never born of.

        `at`: where the conversation is held when it is not the Director's in the instance (a brick above's, ADR 0079). Its owner, its
        folder, its title, its brief, its mark (`Birth.read_only`) and its thread are `at`'s, and its post's (role, threshold, relief) when
        it is one. An `agent` left empty is `at.role`, and the conversation is then found by its owner and its thread alone, whoever plays
        it (a steward's: `steward-<ref>`, `steward-<ref>.2`…); with an `agent`, by its owner, its thread and that agent
        (`talk-<ref>-<id>`, `talk-<ref>-<id>.2`…). Brick above or not, the names are made here, never read.

        `director_only`: the Director's act alone, refused to anyone else (`DIRECTOR`), while Debussy is paused (`PAUSED`), and for an
        agent nobody declares (`UNKNOWN`). False for a conversation of a post, which the engine and the sessions hold as well: the
        pause is then the session's, a message held."""
        id, text, at, director_only, files = req.agent, req.text, req.at, req.director_only, req.files
        conversation, new, preface = req.conversation, req.new, req.preface
        playing = not id  # no agent named: the one `at` says, found by its owner and its thread alone, whoever plays it
        id = id or (at.role if at is not None else "")
        if director_only and not is_director(caller):
            raise refused("DIRECTOR", "seul le Directeur converse avec un agent (ADR 0050)")
        d.checked_agent(id)
        if director_only and not files:
            checked_text(text)  # a post's first message may be empty: its brief says it all
        said = text  # the Director's words alone: the title is born of them
        if preface:
            text = f"{preface}\n\n{text}"
        mine, error = self._declarations.declaration(id)
        owner = at.owner if at is not None else "director"
        thread = (at.thread if at is not None else "") or "talk"
        ref = d.parse_owner(owner).ref
        owned = self.list(owner=owner, role="" if playing else id, archived=None, named=False).assignments
        talks = [a for a in owned if a.thread == thread]
        lots = thread.startswith(
            "lot:"
        )  # a lot's own conversation: its name is free among those of the owner's lots, whatever their threads
        subject = thread.removeprefix("about:") if thread.startswith("about:") else ""
        if director_only:
            if mine is None and not error and not self.list(role=id, archived=None).total:
                raise not_found("UNKNOWN", f"pas d'agent {id!r} : l'instance ne le déclare pas, aucune affectation ne le joue")
            if self._sessions.capacity().paused:
                raise refused("PAUSED", "Debussy est en pause : la conversation reprendra avec lui")
        held = None
        if not new:
            held = chosen(
                talks,
                conversation,
                False,
                f"le steward de {owner}" if thread == "steward" else f"l'agent {subject!r}" if subject else f"l'agent {id!r}",
            )
        if held is not None:
            return self._tell(AssignmentTell(name=held.key, text=text, files=list(files)), caller)
        name = free(*named_on(thread, ref, id), [a for a in owned if a.thread.startswith("lot:")] if lots else talks)
        born = opening_title(said) or clipped_title(f"Conversation avec {self._declarations.name(id)}")
        birth = (
            at.model_copy(update={"role": id, "thread": thread})
            if at is not None
            else Birth(
                role=id,
                owner="director",
                title=born,
                cwd=str(self._agents.parent) if self._agents is not None else "",
                brief=TALK_TITLE_BRIEF.format(title=born),
                thread="talk",
            )
        )
        return self._tell(AssignmentTell(name=name, text=text, birth=birth, files=list(files)), caller)

    def rethread(self, owner: str, was: str, to: str, after: int = 0, rebrief: Callable[[str], str] | None = None) -> int:
        """The assignments of `owner` born with the thread `was`, of an id above `after`, hold `to` from now: how many. A thread is an opaque
        word to Agent. `rebrief` rewrites the brief each was born with, which every later session of theirs is told. Written in the transaction the caller holds open (a brick above that renames what a thread says), never in one of its
        own: it refuses outside one."""
        parsed = self._reading.owner(owner)
        with self._lock:
            if not self._store.in_transaction():
                raise RuntimeError("threads are renamed in their caller's transaction")
            return self._store.rethread(parsed, was, to, after, rebrief)

    def known(self, id: str) -> bool:
        """Whether the instance knows the agent `id`: it declares it (a file), or an assignment plays it (the rule of `AgentTrace.learning_brief`)."""
        try:
            d.checked_agent(id)
        except DomainError:
            return False
        with self._lock:
            held = self._store.listed(role=id, archived=None)
        mine, error = self._declarations.declaration(id)
        return bool(mine is not None or error or held)

    def unfilled(self) -> list[Unfilled]:
        """The agents that hold posts and have no file in the instance, each with the template to pull (a read of files and of the bricks
        above's posts: the instance's upkeep, never a page that polls)."""
        return self._templates.unfilled(self._declarations.posts())

    def installs(self) -> dict[str, list[str]]:
        """Each agent that has a file, with the skills that file installs (`Installed.installs`): what the fonds asks of the agents, a port
        `build.py` gives it."""
        return self._skills.installs()

    def declared(self) -> list[str]:
        """The agents a post may name: those the instance declares, a file each (one that nothing emitted is none: ADR 0076), and those
        a template of the package gives (an agent with no file is generic, and the instance's attention says which template to pull:
        ADR 0042, D1 bis)."""
        origins = self._templates.referents.origins()
        return sorted({*origins, *(word for word in origins.values() if word), *self._templates.ids()})

    def filed(self) -> list[str]:
        """The agents the instance declares, each by a file of its own that reads, by id: what a caller counts, without what each of them did
        and cost (`agents`). Worked out with the names (`agent_names`)."""
        return list(self._declarations.today().filed)

    def answers(self, agents: Iterable[str], skills: Iterable[str] = ()) -> Answers:
        """What the instance has of the words `agents` and the skills `skills` (`Templates.answers`): one rule for the screen of a brick above and
        an agent's."""
        return self._templates.answers(agents, skills)

    def kinds(self) -> dict[str, str]:
        """The kind of post each agent holds, by id, the first the bricks above give it: what the instance's `[priority]` orders sessions
        by. An agent holding no post has none."""
        found: dict[str, str] = {}
        for p in self._declarations.posts():
            found.setdefault(p.agent, p.function)
        return found

    def create(self, req: NewAgent | FromTemplate, caller: Caller = DIRECTOR, apply: bool = True) -> AgentCreated:
        """An agent born (ADR 0076): by its name (`NewAgent`: its id is emitted now and its file, `agents/<id>.toml`, written empty and a
        persona of its name cast on it (`cast.toml`), in the draft; two agents may bear the same name), or drawn from a template
        (`FromTemplate`: the file copied under `template = "<word>"`, or, from a source, as its screen showed it, its `[[agent]]` line
        written; the Director's act). With `apply=False` nothing is written: of a library's template, `AgentCreated.preview` says what
        would be (what it grants, its face, the file whole). INVALID for a name that is empty, on several lines or too long, and for a
        template that does not read; REFUSED `NO_INSTANCE` where no instance holds files; `DIRECTOR`, `EXISTS`, `MOVED`, `BAD_COMMAND` and
        NOT_FOUND for a template."""
        if isinstance(req, FromTemplate):
            return self._from_template(req, caller, apply)
        name = req.name.strip()
        if not name or "\n" in name or len(name) > identity.NAME_MAX:
            raise invalid("NAME", f"un agent se crée par son nom : un texte d'une ligne, {identity.NAME_MAX} caractères au plus")
        if self._agents is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucun dépôt où écrire l'agent")
        if not apply:
            return AgentCreated(id="", name=name)
        id = self._templates.referents.issue()  # the id is the registry's, never the caller's
        with self._w.gesture(f"agent create {id}", caller) as touched:
            folder = self._w.at(self._agents)
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{id}.toml").write_text("")
            touched(f"{AGENTS}/{id}.toml")
            persona = self._upstream.personas.write("", name, "", "", DIRECTOR)
            self._upstream.personas.cast(id, persona.word, DIRECTOR)
        return AgentCreated(id=id, name=name)

    def _from_template(self, req: FromTemplate, caller: Caller, apply: bool) -> AgentCreated:
        if not apply:
            return AgentCreated(id="", name=req.word, preview=self._templates.preview(req.word, req.source))
        pulled = self._templates.pull(req.word, caller, source=req.source, version=req.version, pins=req.pins)
        return AgentCreated(id=pulled.agent, name=req.word)

    def templates(self) -> list[TemplateView]:
        """The templates the package carries and the libraries plugged in offer, each with whether the instance has pulled it."""
        found = self._templates.list()
        names = self.agent_names(t.agent for t in found if t.agent)
        return [t.model_copy(update={"agent_name": names.get(t.agent, "")}) for t in found]

    def template_diff(self, word: str) -> list[str]:
        """The file of the agent that comes from the template `word` against it, unified, line by line (empty: identical). NOT_FOUND
        `NO_FILE` when no agent comes from it; INVALID when two do."""
        return self._templates.diff(word)

    def cited(self, known: Mapping[str, Sequence[str]] | None = None) -> list[Citation]:
        """The commands the instance's agent files cite, each with `wrong`, why the CLI lacks it (read from `<runtime>/cli-commands.json`);
        `known`, the commands the CLI has, is written there first (`debussy agent templates check`); absent, the list already written is read."""
        if known is not None:
            self._templates.know(known)
        return self._templates.cited()

    def agents(self) -> AgentListing:
        """Every agent the instance declares, or an assignment plays, by id, with how many assignments have it and what they cost
        (`Pages.agents`)."""
        return self._pages.agents()

    def instructions(self, id: str) -> Instructions:
        """The text of the instructions of the agent `id`, the fingerprint of its whole file and where its commit stands (`Edits.instructions`)."""
        return self._edits.instructions(id)

    def edit(self, id: str, req: AgentEdit, caller: Caller) -> AgentEdited:
        """The Director changes the agent `id`, a field of `req` left out untouched: the one write verb of an agent. `Edits.write` says what it
        refuses and in which order it writes; the agent is then read back as `agents` lists it."""
        written = self._edits.write(id, req, caller)
        return AgentEdited(
            agent=next(a for a in self.agents().agents if a.id == id),
            dropped=written.dropped,
            instructions=written.instructions,
            skills=written.skills,
            uncallable=written.uncallable,
        )

    def agent(self, id: str) -> AgentDetail:
        """One agent, as `agents` lists it, with its posts, its versions, its conversations and how many of the rest each of its tabs holds
        (`Pages.agent`). NOT_FOUND for one nobody declares, plays or gives a post."""
        return self._pages.agent(id)

    def terms(self, owner: str, role: str) -> LaunchTerms | None:
        """What the sessions `owner` holds in `role` are told at each launch: an assignment's (`assignment:<id>`, in its own role), its
        threshold and brief, and the tools its run must have, read from the agent it keeps, with this instance's denied tools; None for
        any other owner. None expected when it keeps no agent. It answers before the assignment has a session: the default threshold,
        without effect. Session reads it, the lock released, before every act that may launch a run."""
        kind, _, ref = owner.partition(":")
        if kind != "assignment" or not ref.isdigit():
            return None
        with self._lock:
            found = self._store.listed(id=int(ref))
            root = self._reading.chain(found[0])[1] if found else ""
        if not found or found[0].entry.role != role:
            return None
        return self._launches.terms(found[0], self._sessions.held(owner, role), root)

    def face(self, id: str) -> Path:
        """The image the agent's persona names, in the instance's repository (`Pages.face`): NOT_FOUND without one, INVALID for one that is
        no image of that repository."""
        return self._pages.face(id)

    def persona(self, owner: str) -> AgentPersona | None:
        """The persona of the agent that owns a session (`owner`: the session view's `owner`, `assignment:<id>`; not an assignment's
        name, which `get` also takes), read from its file today: what a conversation
        shows of who speaks. None when no agent does (the Director, a session, a brick above's own); NOT_FOUND when it names an
        assignment there is none of. A file that does not read gives a bare one. Worked out with the names (`agent_names`): once the
        files are read, a `stat` each, nothing opened, so a page the console polls can show it."""
        if not owner.startswith("assignment:"):
            return None
        with self._lock:
            role = self._reading.need(owner).entry.role
        return self.agent_personas([role])[role]

    def get(self, key: str, *, named: bool = True) -> AssignmentDetail:
        """One assignment and its sessions. `named`: its owner is shown by the name the brick above gives it (one ask of the port); a brick
        above that reads its own assignments, often with its lock held, passes False and reads the key."""
        with self._lock:
            a = self._reading.need(key)
            view, sessions = self._reading.view(a), self._sessions.find(owner=d.own(a), archived=None)
        return AssignmentDetail(assignment=self._reading.named([view])[0] if named else view, sessions=sessions)

    def thread_of(self, key: str) -> str | None:
        """The thread the assignment `key` was born with, None when there is none such: one read of the ledger, for what a page that
        polls asks of an assignment's kind alone."""
        with self._lock:
            a = self._store.assignment(key.strip())
        return a.entry.thread if a is not None else None

    def list(
        self,
        *,
        owner: str = "",
        role: str = "",
        thread: str = "",
        archived: bool | None = False,
        limit: int = 0,
        offset: int = 0,
        named: bool = True,
    ) -> AssignmentListing:
        """The assignments, newest first, narrowed by what is given (`thread`: those born with that thread; `archived`: by default the assignments not archived, True the archived ones,
        None all; `named`: see `get`). A page: `limit` assignments (0: all) after `offset` skipped; `total` says how many match, whatever the page."""
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"page invalide : limit et offset comptent des assignments, pas {limit}, {offset}")
        o = self._reading.owner(owner) if owner else None
        role = self._declarations.seen(role)
        with self.naming():  # its sessions, its owners and its agents name them on one `stat` of their files
            with self._lock:
                found = self._store.listed(owner=o, role=role, thread=thread, archived=archived, limit=limit, offset=offset)
                total = self._store.counted(owner=o, role=role, thread=thread, archived=archived)
                of, names = self._reading.around(found)
            personas = self.agent_names({a.entry.role for a in found})
            views = [self._reading.shown(a, names, d.held(of.get(d.own(a), []), a.entry.role), personas) for a in found]
            return AssignmentListing(assignments=self._reading.named(views) if named else views, total=total)

    def names(self, ids: Iterable[str]) -> dict[str, str]:
        """What a person reads of each of these parties, by key (`Sessions.names`), for a brick above that names no Session and shows a
        party (`kernel.caller.shown`)."""
        return self._sessions.names(ids)

    def last_said(self, key: str) -> str:
        """What the current session of the assignment `key` said at the end of its last run ("" before one, or with no current session):
        what a relief hands over (ADR 0042, D5)."""
        a = self.get(key).assignment
        if a.current is None:
            return ""
        runs = self._sessions.get(a.current.id).runs
        return runs[-1].result if runs else ""

    def handover(self, key: str) -> str:
        """The end of the last run of `key`'s current session that is done and said something ("" with none, or with no current
        session): what a relief hands over when the one that leaves wrote none (ADR 0042, D5)."""
        a = self.get(key).assignment
        if a.current is None:
            return ""
        runs = self._sessions.get(a.current.id).runs
        return next((r.result for r in reversed(runs) if r.status == "done" and r.result.strip()), "")

    def owned_by(self, owners: Sequence[str], *, archived: bool | None = None, working: bool = False) -> dict[str, Owned]:
        """What each of `owners` has through its assignments (archived ones too, newest first) and all their sessions, newest first: what a
        brick above shows of the assignments it owns, and through `Owned.current`, the session of the one in a role. Two
        reads of the ledger whatever the number of owners: what a page that polls many owners at once reads. Each agent's current session is the pick `Sessions.held` makes, applied to the sessions read.
        `archived=False`: the agents on duty alone (with all their sessions, archived ones too); without it, the cost grows with the owner's history.
        `working=True`: only the owners a live session works for are read and answered: the others are left out, one that does not read or is gone too."""
        asked_for = dict.fromkeys(owners)
        if working:  # outside the lock; `archived=None`: a session at rest is at work by a sub-session, archived or not
            alive = self._sessions.find(statuses=("held", "starting", "running"), archived=None)
            served = {root for root, _, _ in self.chains.roots(s.id for s in alive).values()}
            asked_for = {text: None for text in asked_for if text in served}
        return self._reading.owned(asked_for, archived=archived)

    def agent_names(self, ids: Iterable[str]) -> dict[str, str]:
        """The name of each of these agents, by id, as a person reads it (`Declarations.names`): a `stat` of their files, nothing opened while
        none changed; the lock is not held."""
        return self._declarations.names(ids)

    def agent_personas(self, ids: Iterable[str]) -> dict[str, AgentPersona]:
        """What a person reads of each of these agents, by id: its name, its face, its role (`Declarations.personas`). A `stat` of their files,
        nothing opened while none changed; the lock is not held."""
        return self._declarations.personas(ids)

    def naming(self) -> AbstractContextManager[None]:
        """One read that names agents many times: their files are `stat`ed once, whatever the names it asks (`Declarations.naming`)."""
        return self._declarations.naming()

    def miscast(self) -> Miscast:
        """What is wrong in the instance's cast (`cast.toml`, `personas/`), for the instance's attention: worked out with the names, a
        `stat` each while no file changed. Nothing in it stops a launch."""
        return self._declarations.today().miscast

    def tuning(self, role: str, asked: Tuning | None = None, *, check: bool = True) -> Tuned:
        """The tuning an owner of `role` would give (ADR 0115): the defaults and where each comes from, as the form shows them, or, given
        `asked`, what is retained of it: unknown harness INVALID (`BAD_AGENT`), one that cannot launch REFUSED (`HARNESS`, Session's words),
        and what the harness clears (`cleared`) or does not hold of the agent's file (`unheld`, its relief counted: an owner's assignment has a
        threshold). Reads the agent's file, the lock released. `check=False`: a harness that cannot launch is not refused (a page that shows what an owner was given
        says it, whatever the account is now)."""
        d.checked_role(role)
        return self._harnesses.tuning(role, self._declarations.read(role), asked, check=check)

    def team_documents(self, owner: str = "", caller: Caller = DIRECTOR) -> TeamDocuments:
        """What the agents of the team of `owner` (`<kind>:<ref>`) keep, else of the team the caller works for (`Pages.team_documents`):
        NOT_FOUND for an owner no team answers to, INVALID when no owner is given and the caller has no team."""
        return self._pages.team_documents(owner, caller)

    def kept(self, id: str) -> tuple[Kept, ...]:
        """The documents the agent `id` keeps (`Declarations.kept`)."""
        return self._declarations.kept(id)

    def _born_of(self, name: str, birth: Birth | None) -> tuple[Agent | None, Kit | None]:
        """What a request that may make an assignment born reads before the lock: the declared agent and its kit, none when the
        assignment it names is there already (its launches work the agent it keeps out themselves: a file declared badly since stops
        no one's work, only a birth)."""
        with self._lock:
            owner = self._reading.owner(birth.owner) if birth is not None else None
            if d.target(name, self._store.assignment(name) if name else None, owner) is not None:
                return None, None
        role = self._launches.role(birth)
        return role, self._launches.kit(role, birth)

    def _resolve(self, name: str, birth: Birth | None, role: Agent | None, caller: Caller, launch: Kit | None, kept: str = "") -> Listed:
        """Inside a transaction: the agent a request names, or the one it makes born (`model.target`) with its declared `role`."""
        found = self._store.assignment(name) if name else None
        owner = self._reading.owner(birth.owner) if birth is not None else None
        a = d.target(name, found, owner)
        if a is not None:
            return a
        if birth is None or role is None:
            raise refused("GONE", f"l'affectation {name!r} a été archivée pendant la demande : à refaire")
        return self._born(name, birth, role, caller, launch, kept)

    def _born(self, name: str, birth: Birth, role: Agent, caller: Caller, launch: Kit | None, kept: str = "") -> Listed:
        """Inside a transaction: an assignment born of `birth`, named `name` (none: by the brick), with its declared `role`."""
        owner = self._reading.owner(birth.owner)
        entry = AssignmentEntry(
            name=name or self._store.free_name(birth.role),
            born_at=self._clock(),
            role=birth.role,
            owner=owner,
            requester=caller,
            title=birth.title,
            model=role.model or "",
            effort=role.effort or "",
            cwd=birth.cwd,
            brief="\n\n".join(x for x in ((role.brief or "").strip(), birth.brief.strip(), kept, identity.HELP) if x),
            kit=launch.model_dump_json() if launch is not None else "",
            agent=role.kept(),
            threshold=birth.threshold,
            relief=birth.relief,
            thread=birth.thread,
            read_only=birth.read_only,
            runner=birth.runner,
        )
        return Listed(self._store.add(entry))

    def _speak(self, a: Listed, text: str, caller: Caller, files: Sequence[Attachment] = (), ended: int = 0) -> Told:
        """`text` told to the agent's current session, the one it holds in its role (`Sessions.held`); while it has none, Session starts
        it in the same transaction, bearing the agent's name when it is free, its brief told before the text. A current session whose
        context reached the threshold gives way to a new one, at the launch of its next run, or holds what it is told for its relief
        (`LaunchTerms`). `ended`: the run of `caller` whose end `text` tells, 0 for none."""
        return self._sessions.tell(self._address(a, text, files).model_copy(update={"ended": ended}), caller)

    def _address(self, a: Listed, text: str, files: Sequence[Attachment] = ()) -> Tell:
        """The tell to the agent's current session, with how to start it and when it gives way (its threshold, read now)."""
        e = a.entry
        start = Start(
            title=e.title,
            model=e.model,
            effort=cast(Effort, e.effort),
            harness=(Agent.from_kept(e.agent).harness or "") if e.agent else "",
            cwd=e.cwd,
            runner=e.runner,
            instructions=e.brief,
            kit=Kit.model_validate_json(e.kit) if e.kit else None,
            args=[] if e.kit else json.loads(e.args) if e.args else [],
        )
        return Tell(owner=d.own(a), role=e.role, name=e.name, text=text, files=list(files), start=start)
