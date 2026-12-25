"""service: `Assignments`, the deep module of the Agent brick: its verbs are the package's interface, listed in `debussy.agent`.

An agent's sessions are owned by `assignment:<id>`, an opaque kind for Session (ADR 0016): the agent starts them, Session runs them. The
ledger's lock guards its connection, nothing else: `Sessions.tell` is called with it released (it launches a process once its own
transaction is committed). A birth is one transaction, its first session another: Session's, addressed by the agent's owner key and
role, which picks its current session or starts it (two first messages at once end as one session told both). Each launch of a run
reads its word (`LaunchTerms`): a session whose context reached it gives way to a new one of the same assignment, never during a
run (ADR 0042, D5)."""

from __future__ import annotations

import builtins
import contextlib
import contextvars
import hashlib
import json
import os
import re
import threading
import tomllib
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Literal, cast

from debussy.agent import identity, learning
from debussy.agent import model as d
from debussy.agent import skills as words
from debussy.agent.connectors import Connectors
from debussy.agent.conversation import free, live
from debussy.agent.conversation import pick as chosen
from debussy.agent.folder import Folder
from debussy.agent.hooks import Hooks
from debussy.agent.identity import AGENTS, FORMER, Agent
from debussy.agent.installed import Installed
from debussy.agent.model import AssignmentEntry, Listed
from debussy.agent.store import AssignmentStore
from debussy.agent.templates import Templates
from debussy.agent.views import (
    AgentAnswer,
    AgentAssignment,
    AgentAssignments,
    AgentCalls,
    AgentConnectors,
    AgentCosts,
    AgentCounts,
    AgentCreated,
    AgentDelegations,
    AgentDetail,
    AgentEdit,
    AgentEdited,
    AgentHarness,
    AgentHook,
    AgentKey,
    AgentLink,
    AgentListing,
    AgentMerge,
    AgentPersona,
    AgentPost,
    AgentPreview,
    AgentRecruit,
    AgentSettings,
    AgentUnheld,
    AgentVersion,
    AgentView,
    Answers,
    AssignmentDetail,
    AssignmentListing,
    AssignmentTell,
    AssignmentView,
    Birth,
    Citation,
    Commit,
    ConnectorCatalogue,
    ConnectorDay,
    ConnectorEntry,
    ConnectorPage,
    ConnectorSeen,
    ConnectorTally,
    ConnectorTool,
    ConnectorTrouble,
    ConnectorTroubles,
    ConnectorUsage,
    ConnectorUse,
    ConnectorVariable,
    Conversation,
    CostDay,
    CostPoint,
    DelegatedCosts,
    Delegation,
    DelegationPartner,
    DepartmentView,
    FaceAnswer,
    FromTemplate,
    Instructions,
    KeptPath,
    Learning,
    Leave,
    NewAgent,
    Owned,
    Place,
    Player,
    PostWork,
    Reach,
    Reached,
    Relief,
    RunsToSolve,
    SessionCosts,
    SkillUsage,
    StrictPlan,
    TeamDocuments,
    TeamKeeper,
    TemplateView,
    Tuned,
    TunedHarness,
    Tuning,
    Unfilled,
)
from debussy.documents import Kept, edits
from debussy.ids import Ids, is_issued
from debussy.journal import Entry, Journal
from debussy.kernel.caller import DIRECTOR, Called, Caller, Owner, is_director, key
from debussy.kernel.clock import now
from debussy.kernel.draft import Draft, Gestures, Touched
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.instance import Relief as ReliefRules
from debussy.kernel.sqlite import Ledger, Settled
from debussy.kernel.text import checked_text, clipped_title, opening_title
from debussy.kernel.usual import usual_range
from debussy.library import FILE, Miscast, Persona, SkillNeed, Upstream, flat, inverted, skills_of
from debussy.session import (
    Attachment,
    Effort,
    HarnessView,
    Kit,
    LaunchTerms,
    McpServer,
    ServerSeen,
    ServerUsage,
    Sessions,
    SessionState,
    SessionView,
    Start,
    Tell,
    Told,
)

CONNECTOR_NAME = re.compile(
    r"[A-Za-z0-9_-]{1,64}"
)  # a server's name as a view asks it: a defined one, or a key the runs saw (`claude_ai_Gmail`)
RETIRE_DEPTH = 8  # how far below an owner its assignments' delegations are followed

TALK_TITLE_BRIEF = (
    "Cette conversation porte pour titre la première ligne du message du Directeur, « {title} ». Après ta première "
    "réponse, donne-lui un titre qui dit son sujet, en quelques mots sur une ligne (pour savoir comment : "
    "`debussy session annotate --help`). Ne le fais qu'une fois, et seulement si le titre est encore celui-ci : "
    "n'y reviens pas quand le sujet dérive, et ne remplace jamais un titre que le Directeur a changé."
)


class _Preview(Exception):
    """Raised inside a merge's transaction to roll it back, carrying the view of what it did."""

    def __init__(self, merge: AgentMerge):
        super().__init__("preview")
        self.merge = merge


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
        self._posts, self._recruits, self._relief = posts, recruits, relief or ReliefRules()
        self._works, self._labels, self._denied = works, dict(labels or {}), tuple(denied)
        self._reads = tuple(reads)  # what Bash reads as in a read-only launch, given by the bricks above
        self._places = places
        self._busy = threading.local()
        self._one_read: contextvars.ContextVar[list[_Personas] | None] = contextvars.ContextVar(f"named-{id(self)}", default=None)
        self._threads = {**(threads or {}), **d.OWN_THREADS}
        # the files the agents' names are read from, their stamps, the cast's, and what they said (`_validated`)
        self._worked: tuple[Sequence[str], object, object, _Personas] = ((), None, None, _Personas())
        self._w = Gestures(draft, agents.parent if agents is not None else None)
        self._paused = paused  # whether the owner of an assignment is put aside (a work the Director paused), given by the bricks above, asked of the root of a chain of owners
        self._members = members
        self._guidance = guidance
        self._team = team
        self._connectors = Connectors(agents.parent if agents is not None else None)
        self._hooks = Hooks(agents.parent if agents is not None else None)
        self._isolated = (
            isolated  # a session of an agent runs on its own skills alone (ADR 0066), the instance's; without one, as Claude Code does
        )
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
        self._home = home
        self._ids = ids or Ids(ledger)
        self._journal = journal or Journal(ledger)
        self._folder = Folder(agents, home, self._w.at)
        self._skills = Installed(agents, self._folder, self._w, upstream)
        self._harnesses = tuple(sessions.harnesses())
        self._templates = Templates(
            agents,
            self._ids,
            folder=self._folder,
            runtime=runtime,
            upstream=upstream,
            skills=upstream.skills,
            draft=draft,
            faces=lambda: {a.name for a in upstream.avatars.list() if a.state == "offered"},
        )
        self._lock = ledger.lock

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
        kept = self._keeping(role)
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
        role = self._declared(birth)
        assert role is not None
        if self._sessions.capacity().paused:
            raise refused("PAUSED", "Debussy est en pause : la relève attend sa reprise")
        if relief.waits and (cur := self.get(key).assignment.current) and (held := self._sessions.capacity(cur.runner).pace_held):
            raise refused("PACE", held)  # the relief would be held by the same quota
        launch, kept = self._launch(role, birth), self._keeping(role)
        with self._lock, self._store.transaction():
            old = self._need(key)
            current = self._sessions.held(_own(old), old.entry.role)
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
            chain, root = self._chain(mine[0])
            name = req.name.strip()
            found = self._store.assignment(name) if name else None
            resumed = (
                found is not None and not found.archived and found.entry.name == name and found.entry.owner == d.parse_owner(_own(mine[0]))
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
            owner=_own(mine[0]),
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
        the same (see `_at_rest`): the delegation's end is told when its last word comes (ADR 0028, D2, amended 2026-11-21). How many were told.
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
            if self._sessions.held(_own(owner), owner.entry.role) is None or not self._at_rest(r.owner, r.role):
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
        return self._sessions.retire(self._below(owners), caller, reason)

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
            a = self._need(key)
        keys = self._below([_own(a)])
        for k in keys:
            with self._lock:
                at = self._need(k)
            if not self._at_rest(_own(at), at.entry.role):
                raise refused("WORKING", f"{a.entry.name} travaille, ou une de ses délégations : arrêtez d'abord son run")
        why = ("conversation faite" if word == "done" else "conversation abandonnée") if word else reason
        for s in self._sessions.find(owners=keys, archived=False):
            self._sessions.archive(s.id, caller, why)
        if word:
            with self._lock:
                assert a.entry.id is not None
                self._store.set_outcome(a.entry.id, word)
        return self.get(key, named=False).assignment

    def _below(self, owners: Sequence[str]) -> list[str]:
        """These owners, then the assignments they hold and the delegations below those, down the chain (`RETIRE_DEPTH`)."""
        keys = list(dict.fromkeys(owners))
        level = keys
        for _ in range(RETIRE_DEPTH):
            owned = self.owned_by(level)
            level = [a.key for o in level for a in owned[o].assignments if a.key not in keys]
            if not level:
                break
            keys += level
        return keys

    def _chain(self, held: Listed) -> tuple[list[str], str]:
        """Inside the lock: the agents of the chain of owners that ends at `held`, from the furthest owner to `held`'s own: each
        `assignment:<id>` owner followed up, a set of those seen guarding a loop that cannot be written; and the root, the owner
        (`director`, a brick above's…) where the climb stops."""
        chain, seen, at = [held.entry.role], {held.entry.id}, held
        while True:
            owner = at.entry.owner
            found = self._store.listed(id=int(owner.ref)) if owner.kind == "assignment" and owner.ref.isdigit() else []
            if not found or found[0].entry.id in seen:
                return chain[::-1], f"{owner.kind}:{owner.ref}" if owner.ref else owner.kind
            at = found[0]
            seen.add(at.entry.id)
            chain.append(at.entry.role)

    def _at_rest(self, owner: str, role: str) -> bool:
        """Whether the delegation `owner` (`assignment:<id>`) holds in `role` waits on nothing: its current session has no message
        pending and is not `starting` or `running` again, and none of the delegations it owns has a session `starting` or `running`.
        A session `held` by a barrier is no run going: a consultation blocked by a barrier reports all the same."""
        current = self._sessions.held(owner, role)
        if current is not None and (current.pending > 0 or current.status in _GOING):
            return False
        return not any(s.status in _GOING for s in self.owned_by([owner])[owner].sessions)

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
        kept = self._keeping(role)
        with self._lock, self._store.transaction():
            a = self._resolve(name.strip(), birth, role, caller, launch, kept)
            return self._view(a)

    def learning_brief(self, id: str, req: Learning) -> str:
        """What a learning of the agent `id` is told (ADR 0042, D8): its file now and the assignments `req` chooses, with their versions,
        as data only. INVALID for a bad id; NOT_FOUND for an agent nobody declares and no assignment plays; refused (NOTHING) when
        there is nothing to read. The ledger is read under the lock, the files outside it."""
        d.checked_agent(id)
        with self._lock:
            held = self._store.listed(role=id, archived=None)
        mine, error = self._declarations(id)
        if mine is None and not error and not held:
            raise not_found("UNKNOWN", f"pas d'agent {id!r} : l'instance ne le déclare pas, aucune affectation ne le joue")
        now = d.fingerprint((mine or Agent(id)).kept()) if mine and not error else ""
        chosen = learning.chosen(held, req.among, req.last, now)
        if not chosen:
            raise refused(
                "NOTHING",
                f"aucune affectation de {id!r} à relire"
                + (" n'est née de sa version d'aujourd'hui : relisez les dernières, ou toutes" if held else ""),
            )
        return learning.brief(id, self._persona_name(id), self._file(id), chosen, req.among, req.last)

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
        mine, error = self._declarations(id)
        owner = at.owner if at is not None else "director"
        thread = (at.thread if at is not None else "") or "talk"
        ref = d.parse_owner(owner).ref
        owned = self.list(owner=owner, role="" if playing else id, archived=None, named=False).assignments
        talks = [a for a in owned if a.thread == thread]
        lots = thread.startswith(
            "lot:"
        )  # a lot's own conversation: its name is free among those of the owner's lots, whatever their threads
        subject = thread.removeprefix("about:") if thread.startswith("about:") else ""
        prefix, place = (
            ("steward", ref)
            if thread == "steward"
            else ("agent", subject)
            if subject
            else ("stage", f"{ref}-{thread.removeprefix('stage-talk:')}")
            if thread.startswith("stage-talk:")
            else ("lot", ref)
            if lots
            else ("talk", f"{ref}-{id}" if ref else id)
        )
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
        name = free(prefix, place, [a for a in owned if a.thread.startswith("lot:")] if lots else talks)
        born = opening_title(said) or clipped_title(f"Conversation avec {self._persona_name(id)}")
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
        parsed = self._owner(owner)
        with self._lock:
            if not self._store.in_transaction():
                raise RuntimeError("threads are renamed in their caller's transaction")
            return self._store.rethread(parsed, was, to, after, rebrief)

    def merge(self, source: str, into: str, caller: Caller = DIRECTOR, apply: bool = False) -> AgentMerge:
        """The agent `source` merged into `into`: the open assignments of `source` that hold a thread, and the discussions
        about it, are put aside (`archive`: no run is stopped); then, in one transaction, its assignments, their sessions, the threads
        `about:<source>`, take `into`, and a line `merged` is written on `agent:<into>` when
        something moved; then its file is deleted, if it has one. `assignments.agent`, the provenance, and the id in the registry stay.

        Refused, in this order, in both modes: to anyone but the Director (DIRECTOR_ONLY), the same agent twice (INVALID SAME), an unknown
        one (NOT_FOUND UNKNOWN), `into` with no file (NO_FILE), a `source` that is a template's word (TEMPLATE), then, in one refusal that
        lists them all under the code of the first, a run going or a message waiting (BUSY), a post held (POSTED), documents kept (OWNS); BUSY is checked again inside the transaction. Nothing is written when refused."""
        source, into = source.strip(), into.strip()
        self._merge_allowed(source, into, caller)
        fixed = self._fixed(source)  # what files and the bricks above say, read with the lock released
        names = self.agent_names([source, into])
        with self._lock:
            self._mergeable(source)
            self._blocked(source, fixed)
            held = self._store.listed(role=source, archived=False)
            about = self._store.listed(thread=f"about:{source}", archived=False)
        put_aside = {a.entry.id: a for a in [*(a for a in held if a.entry.thread), *about]}
        retired = [self._view(a) for a in put_aside.values()]
        if apply:
            for a in put_aside.values():
                self.archive(f"assignment:{a.entry.id}", caller, f"fusionné dans {into}")
        gone = self._w.at(self._agents) / f"{source}.toml" if self._agents is not None else None
        deleted = gone is not None and gone.is_file()
        try:
            with self._lock, self._store.transaction():
                self._mergeable(source)  # the facts again, under the write lock of the ledger
                self._blocked(source, fixed)
                free = [self._view(a) for a in self._store.listed(role=source, archived=False) if not a.entry.thread]
                ids = self._store.merge(source, into)
                sessions = self._sessions.recast(source, into)
                if ids or sessions:
                    data = {"from": source, "assignments": str(len(ids)), "sessions": str(sessions)}
                    self._journal.write(
                        Entry(
                            owner=f"agent:{into}",
                            at=self._clock(),
                            actor=caller,
                            kind="merged",
                            data={**data, "retired": str(len(retired))},
                        )
                    )
                done = AgentMerge(
                    source=source,
                    source_name=names[source],
                    into=into,
                    into_name=names[into],
                    assignments=ids,
                    sessions=sessions,
                    retired=retired,
                    open=free,
                    file_deleted=deleted,
                    applied=apply,
                )
                if not apply:
                    raise _Preview(done)  # the transaction rolls back: the preview is the effect, undone
        except _Preview as p:
            return p.merge
        if gone is not None and deleted:
            with self._w.gesture(f"agent merge {source}", caller) as touched:
                gone.unlink()
                touched(f"{AGENTS}/{source}.toml")
        return done

    def _merge_allowed(self, source: str, into: str, caller: Caller) -> None:
        """The refusals of a merge that depend on the request and on nothing in flight: the caller, the two ids, the files."""
        if not is_director(caller):
            raise refused("DIRECTOR_ONLY", "seul le Directeur fusionne deux agents : une session ne le fait pas")
        if source == into:
            raise invalid("SAME", "fusionner un agent dans lui-même n'a pas de sens : donnez deux agents différents")
        with self._lock:
            self._mergeable(source)
            has_file = self._agents is not None and (self._agents / f"{into}.toml").is_file()
            if not has_file and not self._store.listed(role=into) and not self._ids.known(into, "agent"):
                raise not_found("UNKNOWN", f"pas d'agent {into!r} : l'instance ne le déclare pas, aucune affectation ne le joue")
        if not has_file:
            raise refused("NO_FILE", f"{into} n'a pas de fichier dans l'instance : l'agent qui reçoit en a un, créez-le avant de fusionner")
        if not is_issued(source):
            raise refused("TEMPLATE", f"{source} est le mot d'un modèle, pas l'id d'un agent : seul un agent de l'instance se fusionne")

    def _fixed(self, source: str) -> dict[str, str]:
        """The obstacles to merging `source` that files and the bricks above say: the posts it holds (POSTED), the documents it keeps (OWNS),
        each as a code and its sentence. A read outside the lock."""
        found: dict[str, str] = {}
        if posted := [f"{p.said()} ({p.scope_name})" for p in self._held() if p.agent == source]:
            found["POSTED"] = f"il tient des postes : {', '.join(posted)} ; confiez-les à un autre agent"
        if kept := [k.path for k in self.kept(source)]:
            found["OWNS"] = f"il garde des documents : {', '.join(kept)} ; confiez-les à un autre agent"
        return found

    def _blocked(self, source: str, fixed: Mapping[str, str]) -> None:
        """Refused, once, with every obstacle to merging `source`, under the code of the first: BUSY (a run going or a message waiting, at
        `source`, under its threads or below), then those `fixed` says (POSTED), then OWNS. Under the lock."""
        found = dict(fixed)
        roots = [f"assignment:{a.entry.id}" for a in [*self._store.listed(role=source), *self._store.listed(thread=f"about:{source}")]]
        working = [a.entry.name for k in self._below(roots) if not self._at_rest(k, (a := self._need(k)).entry.role)]
        if working:
            found["BUSY"] = f"{', '.join(working)} travaille ou a un message en attente : attendez la fin de ses runs, ou arrêtez-les"
        if found:
            first = next(code for code in ("BUSY", "POSTED", "OWNS") if code in found)
            why = " ; ".join(found[code] for code in ("BUSY", "POSTED", "OWNS") if code in found)
            raise refused(first, f"{source} ne se fusionne pas encore : {why}")

    def _mergeable(self, source: str) -> None:
        """`source` is still something to merge: it has a file or an assignment. After a merge it has neither (NOT_FOUND). Under the lock."""
        has_file = self._agents is not None and (self._agents / f"{source}.toml").is_file()
        if not has_file and not self._store.listed(role=source):
            raise not_found("UNKNOWN", f"{source} n'a ni fichier ni affectation : il n'y a rien à fusionner")

    def known(self, id: str) -> bool:
        """Whether the instance knows the agent `id`: it declares it (a file), or an assignment plays it (the rule of `learning_brief`)."""
        try:
            d.checked_agent(id)
        except DomainError:
            return False
        with self._lock:
            held = self._store.listed(role=id, archived=None)
        mine, error = self._declarations(id)
        return bool(mine is not None or error or held)

    def unfilled(self) -> list[Unfilled]:
        """The agents that hold posts and have no file in the instance, each with the template to pull (a read of files and of the bricks
        above's posts: the instance's upkeep, never a page that polls)."""
        return self._templates.unfilled(self._held())

    def installs(self) -> dict[str, list[str]]:
        """Each agent that has a file, with the skills that file installs (none for a file that does not read): what the fonds asks of the
        agents, a port `build.py` gives it (a persona is played by an agent with a file, a skill is dropped when none installs it). A file the
        draft holds and the instance does not yet counts: it is the file the Director is writing. Read by `Folder`, a `stat` each."""
        if self._agents is None:
            return {}
        drafted = self._w.seen(self._agents)  # a read: no git, no draft made
        stems = (
            {*self._files(), *(f.stem for f in drafted.glob("*.toml"))} if drafted != self._agents and drafted.is_dir() else self._files()
        )
        found: dict[str, list[str]] = {}
        for id in sorted(stems):
            try:
                found[id] = self._folder.read(id, _skills_written) or []
            except DomainError:
                found[id] = []
        return found

    def declared(self) -> list[str]:
        """The agents a post may name: those the instance declares, a file each (one that nothing emitted is none: ADR 0076), and those
        a template of the package gives (an agent with no file is generic, and the instance's attention says which template to pull:
        ADR 0042, D1 bis)."""
        origins = self._templates.referents.origins()
        return sorted({*origins, *(word for word in origins.values() if word), *self._templates.ids()})

    def filed(self) -> list[str]:
        """The agents the instance declares, each by a file of its own that reads, by id: what a caller counts, without what each of them did
        and cost (`agents`). Worked out with the names (`agent_names`)."""
        return list(self._personas().filed)

    def answers(self, agents: Iterable[str], skills: Iterable[str] = ()) -> Answers:
        """What the instance has of the words `agents` and the skills `skills` (a file at the form of an emitted id is inscribed as it is met, nothing else is written): each agent by the rule of
        its word (`here`, `generic`, `to_pull`, `two`, `unknown`), each skill by `Skills.needs` (those asked, and those an agent to pull
        brings, with the sources it says to plug), and the face of each agent to pull. One rule for the screen of a brick above and an agent's."""
        found = [self._agent_answer(w) for w in dict.fromkeys(agents)]
        pulled = [a.grants for a in found if a.grants is not None]
        need: dict[str, SkillNeed] = {}
        for n in [*self._upstream.skills.needs(list(skills)), *(n for g in pulled for n in g.skills_needed)]:
            need[n.name] = _kept(need.get(n.name), n)
        return Answers(agents=found, skills=list(need.values()), faces=self._face_answers(pulled))

    def _agent_answer(self, word: str) -> AgentAnswer:
        """The answer for one word: the rule of `Templates` (what the word resolves to, whether two agents come from it, what a source
        offers), told in a state."""
        templates = self._templates
        try:
            referred = templates.referents.resolve(word)
        except DomainError as e:
            if word in templates.referents.words():  # refuses itself when what `resolve` met is `library.toml`, not two agents
                return AgentAnswer(word=word, state="two", agent=next(iter(templates.referents.makers(word)), ""), why=e.why)
        else:
            mine = referred != word or templates.referents.adopted(word)
            return AgentAnswer(word=word, state="here", agent=referred) if mine else AgentAnswer(word=word, state="generic")
        source = next((t.source for t in templates.list() if t.source and t.id == word and t.state == "to_pull"), "")
        if not source:
            return AgentAnswer(
                word=word,
                state="unknown",
                why=f"aucune source branchée n'offre l'agent {word!r}, et ce n'est ni un agent de l'instance ni le mot d'un template du "
                "paquet : un template désigne son équipe par des mots, jamais par l'id d'une autre instance",
            )
        try:
            grants = templates.preview(word, source)
        except DomainError as e:
            return AgentAnswer(word=word, state="unknown", source=source, why=e.why)
        return AgentAnswer(word=word, state="to_pull", source=source, version=grants.version, grants=grants)

    def _face_answers(self, pulled: Sequence[AgentPreview]) -> list[FaceAnswer]:
        """The face each agent to pull wears, once each: held by the instance, offered by a source, or unknown."""
        faced = [g for g in pulled if g.face]
        offered = {a.name: a.source for a in self._upstream.avatars.list() if a.state == "offered"} if faced else {}
        faces: dict[str, FaceAnswer] = {}
        for g in faced:
            name = flat(g.face).removeprefix("avatars/")
            source = offered.get(g.face_offer, "") if g.face_offer else ""
            state = "here" if not g.face_missing else "to_pull" if source else "unknown"
            faces.setdefault(name, FaceAnswer(name=name, state=state, source=source))
        return list(faces.values())

    def kinds(self) -> dict[str, str]:
        """The kind of post each agent holds, by id, the first the bricks above give it: what the instance's `[priority]` orders sessions
        by. An agent holding no post has none."""
        found: dict[str, str] = {}
        for p in self._held():
            found.setdefault(p.agent, p.function)
        return found

    def _held(self) -> list[AgentPost]:
        """Every post the bricks above give, each held by the agent its reference names (ADR 0076, D10: a post may name it by the word
        of the template it comes from): what an agent's page, its kind and the posts no file fills are read on."""
        posts = list(self._posts())
        named = self._referents(posts)
        return [p.model_copy(update={"agent": named[p.agent]}) for p in posts]

    def _referents(self, posts: Sequence[AgentPost]) -> dict[str, str]:
        """The agent each reference of `posts` names, each read once (the files are read): an ambiguous one is left as written."""
        refs = dict.fromkeys(p.agent for p in posts)
        origins = self._templates.referents.origins() if refs else {}  # the files read once, not once a reference
        return {ref: self._seen(ref, origins) for ref in refs}

    def _files(self) -> list[str]:
        """The agents the instance declares, a file each in its `agents/`."""
        return self._folder.stems()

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
        """Every agent the instance declares, or an assignment plays, by id: the instance's declaration (a file that does not read says why), with how many assignments have it and what they cost.
        Files are read, the lock is not held for it."""
        with self._lock:
            held = self._store.by_role()
        posts = list(self._posts())
        named = self._referents(posts)
        known = self._organisation({*held, *named.values()})
        wanted = {id: mine.skills or () for id, (mine, _) in known.declared.items() if mine is not None and mine.skills}
        has = self._upstream.skills.installable() if wanted else set()  # one reading for the whole listing
        return AgentListing(
            agents=[known.view(id, *held.get(id, (0, 0.0)), [n for n in wanted.get(id, ()) if n not in has]) for id in known.declared],
            departments=[DepartmentView(department=name, agents=ids) for name, ids in d.departments(known.department, known.names)],
            places=Place.places([p.model_copy(update={"agent": named[p.agent]}) for p in posts], list(self._recruits()), self._labels),
        )

    def _kept_file(self, id: str) -> tuple[Path, bytes]:
        """The file of the agent `id` as the draft holds it (what the Director is editing), and its bytes."""
        path = self._w.at(self._agents) / f"{id}.toml" if self._agents is not None else None
        if path is None or not path.is_file():
            raise not_found("NO_FILE", f"{AGENTS}/{id}.toml n'existe pas : tirez d'abord le template de l'agent, ou écrivez son fichier")
        return path, path.read_bytes()

    def _instructions(self, id: str, path: Path, raw: bytes) -> Instructions:
        try:
            table = tomllib.loads(raw.decode())
        except tomllib.TOMLDecodeError, UnicodeDecodeError:
            raise invalid("BAD_AGENT", "le fichier de l'agent ne se lit pas : éditez-le à la main") from None
        text = table.get("instructions")
        return Instructions(
            text=text if isinstance(text, str) else "",
            fingerprint=hashlib.sha256(raw).hexdigest(),
            commit=self._commit_of(id),
        )

    def _commit_of(self, id: str) -> Commit | None:
        """Where the file of `id` stands: `published` (with its short id), or `written` while something of it waits in the draft; None when the
        draft keeps no account (a folder that is no repository of its own)."""
        found = self._w.draft.published(f"{AGENTS}/{id}.toml")
        return None if found is None else Commit(state="published", hash=found) if found else Commit(state="written")

    def instructions(self, id: str) -> Instructions:
        """The text of the instructions of the agent `id`, the fingerprint of its whole file and where its commit stands, read with the lock
        released. NOT_FOUND (`NO_FILE`) for an agent with no file, INVALID (`BAD_AGENT`) for a file that does not read."""
        path, raw = self._kept_file(id)
        return self._instructions(id, path, raw)

    def edit(self, id: str, req: AgentEdit, caller: Caller) -> AgentEdited:
        """The Director changes the agent `id`, a field of `req` left out untouched: the one write verb of an agent. Refused before anything
        is written: DIRECTOR for anyone else, NOT_FOUND (`NO_FILE`) for an agent with no file, REFUSED (`CHANGED`) for instructions whose
        `fingerprint` no longer names the file, and the refusals of the harness (`_settings`). Then each part is written in this order,
        each refused before it writes (a refusal stops the parts after it): its instructions (`_write_instructions`), its harness, model,
        effort, title and description (`Folder.write`, one key each, the rest of the file as it was: INVALID `BAD_AGENT` when it cannot be
        done so), its MCP servers (`_mcp_key`: `connect`, `disconnect`, `strict`, `account`; the key `mcp` alone, in the same write), the skills it installs and uninstalls (`Installed.install`, `uninstall`: NOT_FOUND `NO_SKILL`, `NOT_INSTALLED`), and the
        persona that plays it (`Upstream.personas.cast`: one line of `cast.toml`, HELD, NO_PERSONA). No version is made but by the instructions:
        the next assignment is born of the new one, one under way keeps its own. Files are written with the lock released."""
        if not is_director(caller):
            raise refused("DIRECTOR", "seul le Directeur modifie un agent")
        path, raw = self._kept_file(id)
        sets = req.model_fields_set
        if req.instructions is not None and hashlib.sha256(raw).hexdigest() != req.fingerprint:
            raise refused("CHANGED", f"{AGENTS}/{id}.toml a changé depuis que vous l'avez ouvert : rien n'a été écrit")
        keys, dropped = self._settings(id, req)
        self._plugins_held(id, req)
        keys.update({k: getattr(req, k) for k in ("title", "description") if k in sets})
        keys.update(self._mcp_key(id, raw, req))
        keys.update(self._hooks_key(id, raw, req))
        instructions = None
        skills, uncallable = None, {}
        with self._w.gesture(req.message.strip() or f"agent edit {id}", caller) as touched:
            if req.instructions is not None:
                instructions = self._write_instructions(id, path, raw, req.instructions, touched)
            if keys:
                self._folder.write(id, keys)
                touched(f"{AGENTS}/{id}.toml")
            if req.install:
                skills = self._skills.install(id, req.install, caller, self._denied)
                why = self._uncallable(id)
                uncallable = {n: why[n] for n in dict.fromkeys(req.install) if n in why}
            if req.uninstall:
                skills = self._skills.uninstall(id, req.uninstall, caller)
            if req.persona is not None:
                self._upstream.personas.cast(id, req.persona, caller)
        if instructions is not None and (keys or skills is not None):
            instructions = self.instructions(id)
        return AgentEdited(
            agent=next(a for a in self.agents().agents if a.id == id),
            dropped=dropped,
            instructions=instructions,
            skills=skills,
            uncallable=uncallable,
        )

    def _plugins_held(self, id: str, req: AgentEdit) -> None:
        """REFUSED (`UNHELD`) when `req` installs a plugin on an agent whose harness, the one `req` switches it to or else its own, does not
        hold plugins (ADR 0090, D7): nothing is written then. Reads `library.toml`, the lock released."""
        mine = self._read(id)
        held = self._runs_on()
        on = next((h for h in held if h.harness == (req.harness or held[0].harness)), None) if req.harness is not None else self._on(mine)
        assert on is not None  # a harness the instance does not run is `_settings`'s INVALID, raised before
        if "plugin" in on.unheld and (named := self._upstream.skills.plugins(req.install)):
            raise refused(
                "UNHELD",
                f"{on.name or on.harness} ne tient pas les plugins (trait « plugin ») : {', '.join(named)} n'est pas installé sur {id}",
            )

    def _mcp_key(self, id: str, raw: bytes, req: AgentEdit) -> dict[str, Callable[[str], list[str] | None] | None]:
        """The key `mcp` `req` writes, none when it leaves it as it is. Refused before anything is written, in this order: INVALID `MCP`
        (`account` with a `connect`, a `disconnect` or `strict`), NOT_FOUND `NO_SERVER` (a `connect` that `mcp.toml` does
        not define: it says those it does, or why it reads none), NOT_FOUND `NOT_CONNECTED` (a `disconnect` the key does not hold), REFUSED
        `STRICT` (a `connect` on an agent with no key, without `strict`: it says what the agent would lose). The write is a function of the
        text read under the lock, so two attaches lose none. `strict` alone writes `mcp = []` on an agent with no key (its sessions get no
        connector) and nothing on one that has a key."""
        if not (req.connect or req.disconnect or req.strict or req.account):
            return {}
        if req.account and (req.connect or req.disconnect or req.strict):
            raise invalid("MCP", "retirer la clé mcp (account) ne se combine ni avec connect, ni avec disconnect, ni avec strict")
        try:
            held = identity.mcp_of(raw.decode())
        except tomllib.TOMLDecodeError:
            raise invalid("BAD_AGENT", f"{AGENTS}/{id}.toml ne se lit pas : éditez-le à la main") from None
        if req.account:
            return {} if held is None else {"mcp": None}
        if req.strict and not (req.connect or req.disconnect):
            return {"mcp": lambda _: []} if held is None else {}
        defined, unreadable = self._connectors.read()
        if unknown := [n for n in req.connect if n not in defined]:
            known = f"il définit : {', '.join(sorted(defined))}" if defined else "il ne définit aucun serveur"
            raise not_found("NO_SERVER", f"{', '.join(unknown)} : mcp.toml n'en définit pas ({unreadable or known})")
        if gone := [n for n in req.disconnect if n not in (held or ())]:
            raise not_found(
                "NOT_CONNECTED", f"{', '.join(gone)} n'est pas dans la clé mcp de {id} : {', '.join(held or ()) or 'aucune clé'}"
            )
        if held is None and req.connect and not req.strict:
            raise refused("STRICT", self._loss(id, req.connect))
        made = list(dict.fromkeys([*(n for n in held or () if n not in req.disconnect), *req.connect]))
        if held is not None and made == held:
            return {}

        def servers(text: str) -> list[str]:
            current = identity.mcp_of(text) or []
            return list(dict.fromkeys([*(n for n in current if n not in req.disconnect), *req.connect]))

        return {"mcp": servers}

    def _hooks_key(self, id: str, raw: bytes, req: AgentEdit) -> dict[str, Callable[[str], list[str] | None]]:
        """The key `hooks` `req` writes, none when it leaves it as it is. Refused before anything is written: NOT_FOUND `NO_HOOK` (a `hook`
        that `hooks.toml` does not define: it says those it does, or why it reads none), NOT_FOUND `NOT_HOOKED` (an `unhook` the key does
        not hold). The write is a function of the text read under the lock; the order is kept, a name twice is one, the last one out
        removes the key."""
        if not (req.hook or req.unhook):
            return {}
        try:
            held = identity.hooks_of(raw.decode())
        except tomllib.TOMLDecodeError:
            raise invalid("BAD_AGENT", f"{AGENTS}/{id}.toml ne se lit pas : éditez-le à la main") from None
        defined, unreadable = self._hooks.read()
        if unknown := [n for n in req.hook if n not in defined]:
            known = f"il définit : {', '.join(sorted(defined))}" if defined else "il ne définit aucun hook"
            raise not_found("NO_HOOK", f"{', '.join(unknown)} : hooks.toml n'en définit pas ({unreadable or known})")
        if gone := [n for n in req.unhook if n not in held]:
            raise not_found("NOT_HOOKED", f"{', '.join(gone)} n'est pas dans la clé hooks de {id} : {', '.join(held) or 'aucune clé'}")

        def made(text: str) -> list[str] | None:
            names = list(dict.fromkeys([*(n for n in identity.hooks_of(text) if n not in req.unhook), *req.hook]))
            return names or None

        return {"hooks": made} if made(raw.decode()) != (held or None) else {}

    def _loss(self, id: str, asked: Sequence[str]) -> str:
        """What `id` would lose if `asked` were attached: the account's connectors its runs saw, those it called first."""
        plan = self.strict_plan(id, asked)
        lost = list(plan.loses) if plan is not None else []
        said = ", ".join(f"{x.server} ({x.ok + x.ko} appels)" for x in lost) or "aucun connecteur appelé"
        never = f", et {plan.never_called} jamais appelés" if plan is not None and plan.never_called else ""
        return (
            f"{id} n'a pas de clé mcp : ses sessions reçoivent les connecteurs du compte. Attacher {', '.join(asked)} la passe en mode "
            f"strict, et elle ne recevrait plus que ses serveurs. Elle perd : {said}{never}. Confirmez avec strict."
        )

    def _write_instructions(self, id: str, path: Path, raw: bytes, text: str, touched: Touched) -> Instructions:
        """The instructions of `id` written in its file, the key alone (`identity.with_instructions`: INVALID `BAD_AGENT` when it cannot be
        done so), in the draft: the gesture's commit is `message`, `agent edit <id>` by default (`edit` makes it). The same text again writes nothing."""
        if self._instructions(id, path, raw).text != text:
            raw = identity.with_instructions(raw.decode(), text).encode()
            path.write_bytes(raw)
            touched(f"{AGENTS}/{id}.toml")
        return self._instructions(id, path, raw)

    def _settings(self, id: str, req: AgentEdit) -> tuple[dict[str, Any], list[AgentKey]]:
        """The keys of the harness, the model and the effort `req` writes, and what a switch of harness removes (`dropped`): a switch
        removes the model and the effort in the same write, unless the request gives one; asking the harness in place writes nothing.
        INVALID `BAD_AGENT` for a harness the grammar refuses, REFUSED `HARNESS` for one that cannot launch (Session's words), or for a model
        or an effort given to an agent that is to run on Vibe: it has no list of models yet."""
        keys: dict[str, Any] = {k: getattr(req, k) for k in ("model", "effort") if k in req.model_fields_set}
        try:
            mine = self._folder.read(id, lambda p, text: identity.parse(id, tomllib.loads(text), str(p)))
        except DomainError, tomllib.TOMLDecodeError:
            mine = None
        held = self._runs_on()
        current = self._on(mine).harness
        target = current
        dropped: list[AgentKey] = []
        if req.harness is not None:
            target = req.harness or held[0].harness
            if target not in [h.harness for h in held]:
                raise invalid("BAD_AGENT", f"harnais parmi {', '.join(h.harness for h in held)}, pas {target!r}")
            if target != current:
                why = next(h.why for h in self._sessions.harnesses() if h.harness == target)
                if why:
                    raise refused("HARNESS", why)
                keys["harness"] = None if target == held[0].harness else target
                for k in ("model", "effort"):
                    if k not in keys:
                        keys[k] = None
                        if mine is not None and getattr(mine, k):
                            dropped.append(AgentKey(key=k, value=getattr(mine, k)))
        if identity.untaken(next(h.models for h in held if h.harness == target), keys.get("model"), keys.get("effort")):
            raise refused("HARNESS", f"{id} tourne sur {target} : son modèle et son effort restent ceux du harnais")
        return keys, dropped

    def _plugins_of(self, agent: Agent | None) -> list[str]:
        """The plugins `agent` installs (`Skills.plugins`): one read of `library.toml`, with the lock released."""
        return self._upstream.skills.plugins(agent.skills or ()) if agent is not None and agent.skills else []

    def _missing(self, agent: Agent | None) -> list[str]:
        """The skills `agent` installs that the instance does not hold (`Skills.needs`: not `here`). Read for an agent's page
        alone, with the lock released: the listing, which the console polls, asks once for all its agents (`Skills.installable`)."""
        return [n.name for n in self._upstream.skills.needs(agent.skills or ()) if n.state != "here"] if agent is not None else []

    def agent(self, id: str) -> AgentDetail:
        """One agent, as `agents` lists it, with the posts it holds (as the bricks above say them), its versions (`model.numbered`), newest
        first, and `counts`, how many each of its tabs holds (exact counts of the ledger). Its assignments are no part of it, however
        many: `agent_assignments` pages them, its delegations too. Only what an agent's conversations are made of is read of its
        assignments, those born with the thread `talk`. An agent nobody declares is read by its assignments and its posts; NOT_FOUND
        without any. The files are read with the lock released."""
        d.checked_agent(id)
        with self.naming():  # as `list`
            with self._lock:
                lineage = self._store.lineage(id)
                talked = self._store.listed(role=id, thread="talk", archived=None)
                given = self._store.counted(given_by=id)
                received = self._store.counted(role=id, delegation=True)
                of, names = self._around(talked)
                played = set(self._store.roles())
            self._known(id, bool(lineage))
            known = self._organisation({*played, id})
            mine, error = known.declared[id]
            posts = [p for p in self._held() if p.agent == id]
            versions = d.numbered(lineage)
            now = d.fingerprint((mine or Agent(id)).kept()) if mine and not error else ""
            mine_ = [a for a in talked if is_director(a.entry.owner)]
            elsewhere = [a for a in talked if not (is_director(a.entry.owner) or a.entry.owner.kind == "assignment")]
            personas = self.agent_names({id})
            shown = {a.entry.id: self._shown(a, names, d.held(of.get(_own(a), []), id), personas) for a in (*mine_, *elsewhere)}
            talks = [shown[a.entry.id] for a in mine_]  # « Converser » is the ADR 0050's: the Director's, at the instance
            every = [shown[a.entry.id] for a in talked if a.entry.id in shown]
            owners = self._owner_names({key(a.entry.owner) for a in talked})  # one ask of the port for the page, the lock released
            every = self._named(every, owners)
            places = {k: owners[k] for k in {c.owner for c in every} if k in owners} if elsewhere else {}
            about = self._discussions(id, names)
            count = sum(n for _, _, n, _, _ in lineage)
            return AgentDetail(
                agent=known.view(id, count, sum(c for *_, c in lineage), self._missing(mine)),
                settings=AgentSettings.of(mine, self._harness_model(mine)),
                harnesses=self._harnesses_of(mine, any(p.on_duty for p in posts)),
                posts=posts,
                versions=[AgentVersion.of(v, now) for v in versions],
                counts=AgentCounts(
                    missions=count,
                    versions=len(versions),
                    given=given,
                    received=received,
                ),
                conversations=every,
                places=places,
                conversation=live(talks),
                discussions=about,
                discussion=live(about),
                file=self._file(id),
                connectors=self._connectors_of(id, mine, error, known.mcp_problem),
            )

    def _harnesses_of(self, agent: Agent | None, relief: bool) -> list[AgentHarness]:
        """Each harness `agent` may be switched to: why it cannot launch, what the switch removes of its file and what that harness does
        not hold of it. The harness it is on drops and loses nothing."""
        mine = agent or Agent("")
        on = self._on(mine).harness
        return [
            AgentHarness(
                harness=h.harness,
                why=h.why,
                drops=[AgentKey(key=k, value=v) for k in ("model", "effort") if (v := getattr(mine, k))] if h.harness != on else [],
                unheld=[AgentUnheld(kind=u.kind, name=u.name) for u in identity.unheld(mine, h.unheld, relief, self._plugins_of(mine))]
                if h.harness != on
                else [],
            )
            for h in self._sessions.harnesses()
        ]

    def _runs_on(self) -> Sequence[HarnessView]:
        """The harnesses Session runs, as their adapters say them, the default first: read once, at the wiring (they are wired for the
        process's life). What is read of them here is what a harness is, never whether it can launch now (`why`, asked of
        `Sessions.harnesses` each time)."""
        return self._harnesses

    def _on(self, agent: Agent | None) -> HarnessView:
        """The harness `agent` runs on: the one its file names, the default when it names none (ADR 0090, D5)."""
        held = self._runs_on()
        named = agent.harness if agent else None
        return next((h for h in held if h.harness == named), held[0]) if named else held[0]

    def _harness_model(self, agent: Agent | None) -> str:
        """What the harness of `agent` gives its sessions when its file names no model (`Sessions.harnesses`, asked now)."""
        on = self._on(agent).harness
        return next(h.model for h in self._sessions.harnesses() if h.harness == on)

    def _connectors_of(self, id: str, mine: Agent | None, error: str, unreadable: str) -> AgentConnectors:
        """The state of `id`'s connectors (`model.connectors`): what Session kept of its runs, the servers `mcp.toml` defines now, and the
        plan of its passage to strict for the servers it called (the variables `.env.local` gives, by name). A read of the ledger and of
        the stat of `mcp.toml` and `.env.local`, the lock released for the files."""
        seen = self._sessions.servers_seen([id])[id]
        names = self._sessions.names({x.session for x in seen})
        defined, _ = self._connectors.read()
        declared = mine.mcp if mine is not None and not error else None
        found = self._state_of(mine if not error else None, defined, unreadable, seen)
        plan = self._plan(found, defined, [n for n in found.suggested if n in defined])
        return AgentConnectors.of(found, names, plan).model_copy(update={"attachable": d.attachable(declared, set(defined))})

    def _state_of(self, mine: Agent | None, defined: Mapping[str, McpServer], unreadable: str, seen: Sequence[ServerSeen]) -> d.Connectors:
        """`model.connectors` of an agent as it is declared (`mine`: None when it is not, or does not read), on its harness."""
        on = self._on(mine)
        return d.connectors(mine.mcp if mine is not None else None, set(defined), unreadable, on.harness, seen, "connector" in on.unheld)

    def _plan(self, found: d.Connectors, defined: Mapping[str, McpServer], keep: Sequence[str]) -> d.StrictPlan | None:
        """`model.strict_plan` of `found` for a key naming `keep`, with the variables `.env.local` gives."""
        return d.strict_plan(
            found, {n: s.env for n, s in defined.items()}, self._connectors.present({v for s in defined.values() for v in s.env}), keep
        )

    def strict_plan(self, id: str, keep: Sequence[str]) -> StrictPlan | None:
        """What the passage to strict of `id` does with a key naming `keep`: its servers kept and the account's connectors it loses,
        with their calls. None for an agent that has a key, or whose harness reads nothing of the connectors. A read of the ledger and of `mcp.toml`'s `stat`."""
        d.checked_agent(id)
        known = self._organisation({id})
        mine, error = known.declared[id]
        seen = self._sessions.servers_seen([id])[id]
        defined, _ = self._connectors.read()
        found = self._state_of(mine if not error else None, defined, known.mcp_problem, seen)
        plan = self._plan(found, defined, keep)
        return None if plan is None else StrictPlan.model_validate(plan)

    def _states(self, known: _Organisation) -> tuple[dict[str, McpServer], str, dict[str, d.Connectors]]:
        """The servers `mcp.toml` defines, why it is unreadable, and `model.connectors` of each agent `known` declares, by id."""
        defined, unreadable = self._connectors.read()
        states = {}
        read = {id: mine for id, (mine, error) in known.declared.items() if mine is not None and not error}
        seen = self._sessions.servers_seen(read)  # one read for every agent, not one each
        for id, mine in read.items():
            states[id] = self._state_of(mine, defined, unreadable, seen[id])
        return defined, unreadable, states

    def connectors(self) -> ConnectorCatalogue:
        """The instance's connectors (`model.catalogue`): each server's worst state, its uses by agent, its variables by name (present or
        not, never a value) and what the runs saw of the others. A read of the ledger, of `mcp.toml`'s `stat` and of `.env.local`'s."""
        known = self._organisation(set())
        defined, unreadable, states = self._states(known)
        found = d.catalogue(states, set(defined), unreadable)
        return self._catalogue_view(found, defined)

    def server(self, name: str) -> McpServer | None:
        """The server `mcp.toml` defines under `name` (None: none, or the file does not read): what the account's login declares."""
        return self._connectors.read()[0].get(name)

    def connector(self, name: str) -> ConnectorPage:
        """One server of `connectors()` with its definition: NOT_FOUND `NO_SERVER` for a name neither defined, nor named, nor seen; INVALID
        `SERVER` for a name that cannot be one."""
        if not CONNECTOR_NAME.fullmatch(name):
            raise invalid("SERVER", f"Un nom de serveur tient en lettres, chiffres, _ et -, 64 caractères au plus : {name!r}.")
        known = self._organisation(set())
        defined, unreadable, states = self._states(known)
        found = d.catalogue(states, set(defined), unreadable)
        view = self._catalogue_view(found, defined)
        entry = next((e for e in view.entries if e.server == name), None)
        if entry is None:
            if not any(x.server == name for x in view.seen):
                raise not_found("NO_SERVER", f"Aucun serveur « {name} » : ni défini, ni nommé par un agent, ni vu dans les runs.")
            entry = ConnectorEntry(server=name, state="unknown", defined=False)
        server = defined.get(name)
        usage = self._connector_usage(name)
        # one count for the page: the head says what the bars add up to (every run that called the server, by its day), while the rows
        # by agent keep each agent's own, by the mode of its key
        entry = entry.model_copy(update={"ok": sum(x.ok for x in usage.days), "ko": sum(x.ko for x in usage.days)})
        return ConnectorPage(
            entry=entry,
            command=server.command if server else "",
            args=list(server.args) if server else [],
            url=server.url if server else "",
            transport=server.transport if server and server.url else "",
            headers=dict(server.headers) if server else {},
            unreadable=unreadable,
            usage=usage,
        )

    def _connector_usage(self, name: str) -> ConnectorUsage:
        """What the runs of the last 30 days called of the server `name`, Session's `server_usage` with the roles that called each tool as links."""
        got: ServerUsage = self._sessions.server_usage(name)
        names = self.agent_names({r for t in got.tools for r in t.roles})
        personas = self._personas()
        return ConnectorUsage(
            days=[ConnectorDay(day=x.day, ok=x.ok, ko=x.ko) for x in got.days],
            tools=[
                ConnectorTool(tool=t.tool, ok=t.ok, ko=t.ko, agents=[self._link(r, names, personas) for r in t.roles], last=t.last)
                for t in got.tools
            ],
            since=got.since,
            before_ok=got.before.ok,
            before_ko=got.before.ko,
        )

    @staticmethod
    def _link(id: str, names: Mapping[str, str], personas: _Personas) -> AgentLink:
        """The agent `id` as another agent's view names it: its name (its id when it has none) and what its file writes of its role."""
        return AgentLink(id=id, name=names.get(id, id), title=personas.titles.get(id, ""), description=personas.descriptions.get(id, ""))

    def _catalogue_view(self, found: d.Catalogue, defined: Mapping[str, McpServer]) -> ConnectorCatalogue:
        """`found` shown: agents and sessions by name, each defined server's variables checked against `.env.local` by name."""
        present = self._connectors.present({n for s in defined.values() for n in s.env})
        sessions = {u.session for e in found.entries for u in e.uses if u.session} | {e.session for e in found.entries if e.session}
        session_names = self._sessions.names(sessions)
        agents = self.agent_names({u.agent for e in found.entries for u in e.uses} | {a for s in found.seen for a in s.agents})
        personas = self._personas()
        absent: dict[str, list[str]] = {}
        entries = []
        for e in found.entries:
            env = defined[e.server].env if e.server in defined else ()
            variables = d.variables(env, present)
            absent[e.server] = [v.name for v in variables if not v.present]
            uses = [
                ConnectorUse.model_validate(u).model_copy(
                    update={"agent_name": agents.get(u.agent, u.agent), "session_name": session_names.get(u.session, u.session)}
                )
                for u in e.uses
            ]
            entries.append(
                ConnectorEntry.model_validate(e).model_copy(
                    update={
                        "uses": uses,
                        "variables": [ConnectorVariable.model_validate(v) for v in variables],
                        "session_name": session_names.get(e.session, e.session),
                        "fix": d.needs_fix(e.state, absent[e.server]),
                        "kind": (kind := defined[e.server].kind if e.server in defined else ""),
                        "connectable": any(d.can_connect(kind, u.status) for u in uses),
                    }
                )
            )
        seen = [
            ConnectorSeen(
                server=x.server,
                source=x.source,
                ok=x.ok,
                ko=x.ko,
                agents=[self._link(a, agents, personas) for a in x.agents],
                at=x.at,
                failed=x.failed,
            )
            for x in found.seen
        ]
        return ConnectorCatalogue(
            entries=entries,
            seen=seen,
            to_fix=d.to_fix(found.entries, absent),
            unreadable=found.unreadable,
            tally=[ConnectorTally(state=s, n=n) for s, n in d.tally(found.entries)],
            using=d.agents_using(found.entries),
            absent=sum(len(v) for v in absent.values()),
        )

    def connector_troubles(self) -> ConnectorTroubles:
        """What is wrong with the connectors of the instance's agents, `model.troubles` of the catalogue:
        what the instance's attention says, one line a kind. A read of the ledger and of `mcp.toml`'s `stat`, the lock released for the file."""
        known = self._organisation(set())
        defined, unreadable, states = self._states(known)
        found = d.troubles(d.catalogue(states, set(defined), unreadable))

        def links(ids: Iterable[str]) -> list[AgentLink]:
            return [self._link(i, known.names, known.personas) for i in ids]

        kinds = {n: s.kind for n, s in defined.items()}

        def shown(ts: list[d.Trouble]) -> list[ConnectorTrouble]:
            return [
                ConnectorTrouble(
                    server=t.server,
                    status=t.status,
                    kind=kinds.get(t.server, ""),
                    connectable=d.can_connect(kinds.get(t.server, ""), t.status),
                    agents=links(t.agents),
                )
                for t in ts
            ]

        return ConnectorTroubles(
            failed=shown(found.failed),
            undeclared=shown(found.undeclared),
            undefined=shown(found.undefined),
            unrestricted=links(found.unrestricted),
            unreadable=found.unreadable,
        )

    def delegations(self, id: str) -> AgentDelegations:
        """The delegations of the agent `id` by partner, over the whole history: how many it gave and received, and, for each agent it gave
        to or received from, how many each way, the most delegations first. One read of the ledger, no session; refused as
        `agent_assignments` refuses (INVALID `AGENT`, NOT_FOUND for an agent nobody declares, plays or gives a post). The names are read
        with the lock released."""
        d.checked_agent(id)
        with self._lock:
            played = set(self._store.roles())
            given, received = self._store.delegations(id)
        self._known(id, id in played)
        known = self._organisation({*played, id})
        rows = d.partners(given, received, known.names)
        return AgentDelegations(
            given=sum(given.values()),
            received=sum(received.values()),
            partners=[
                DelegationPartner(
                    agent=a,
                    agent_name=n,
                    given=g,
                    received=r,
                    title=known.title(a),
                    description=known.description(a),
                    has_face=a in known.personas.faced,
                )
                for a, n, g, r in rows
            ],
        )

    def agent_assignments(
        self, id: str, among: str = "own", limit: int = 50, offset: int = 0, partner: str = "", version: int | None = None
    ) -> AgentAssignments:
        """A page of the assignments of the agent `id`, newest first, with `total`, how many there are: `among` says which, `own` the ones
        that play it, `given` the delegations those own (whatever their agent, their `version` 0: it is another agent's), `received` its own
        that are delegations. Each with its current session and the version of the agent it was born of, numbered as `agent` numbers them
        (`model.numbering`, from a grouping in SQL, no assignment loaded for it). `partner` narrows `given` to the delegations given to that
        agent and `received` to those received from it (a well-formed agent with none gives an empty page). INVALID `AMONG`, `PAGE`, `AGENT`
        (a malformed partner), `PARTNER` (one among `own`), `VERSION` for a version it never had; NOT_FOUND for an agent nobody declares, plays or gives a post. Files are read
        with the lock released."""
        d.checked_agent(id)
        if among not in ("own", "given", "received"):
            raise invalid("AMONG", f"quelles affectations ? own, given ou received, pas {among!r}")
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"page invalide : limit et offset comptent des assignments, pas {limit}, {offset}")
        if partner:
            d.checked_agent(partner)
            if among == "own":
                raise invalid("PARTNER", "un partenaire ne filtre que les délégations : given ou received, pas own")
        where: dict[str, Any] = {"given_by": id} if among == "given" else {"role": id, "delegation": among == "received"}
        if partner:
            where = {"given_by": id, "role": partner} if among == "given" else {"role": id, "given_by": partner}
        with self._lock:
            played = self._store.counted(role=id) > 0
        self._known(id, played)
        with self.naming():  # as `list`
            with self._lock:
                born = self._store.born(id)
                if version is not None and among != "given":
                    pairs = [pair for pair, n in d.numbering(born).items() if n == version]
                    if not pairs:
                        raise not_found("VERSION", f"pas de version {version} de l'agent {id!r}")
                    where["born_of"] = pairs
                found = self._store.listed(archived=None, limit=limit, offset=offset, **where)
                total = self._store.counted(archived=None, **where)
                number = d.numbering(born) if among != "given" and found else {}
                of, names = self._around(found)
            personas = self.agent_names({a.entry.role for a in found})
            views = [
                AgentAssignment(
                    **dict(self._shown(a, names, d.held(of.get(_own(a), []), a.entry.role), personas)),
                    version=number[(a.entry.agent, a.entry.args)] if number else 0,
                )
                for a in found
            ]
            return AgentAssignments(assignments=self._named(views), total=total)

    def _around(self, found: Sequence[Listed]) -> tuple[dict[str, list[SessionView]], dict[str, str]]:
        """The sessions of the assignments `found`, by owner, and the names of who asked for one; under the lock of its caller."""
        sessions = self._sessions.find(owners=[_own(a) for a in found], archived=None) if found else []
        asked = [key(a.entry.requester) for a in found]
        of: dict[str, list[SessionView]] = {}
        for s in sessions:
            of.setdefault(s.owner, []).append(s)
        return of, self._sessions.names(asked) if asked else {}

    def _discussions(self, id: str, names: Mapping[str, str]) -> list[AssignmentView]:
        """The threads about the agent `id` with a steward above (those born with the thread `about:<id>`, owned by an assignment), newest first."""
        with self._lock:
            found = [a for a in self._store.listed(thread=f"about:{id}", archived=None) if a.entry.owner.kind == "assignment"]
            sessions = self._sessions.find(owners=[_own(a) for a in found], archived=None) if found else []
        personas = self.agent_names({a.entry.role for a in found})
        return [self._shown(a, names, d.held([s for s in sessions if s.owner == _own(a)], a.entry.role), personas) for a in found]

    def _known(self, id: str, played: bool) -> None:
        """NOT_FOUND unless an assignment plays `id` (`played`), the instance has its file (one that does not read counts) or it holds a
        post: asked in that order, each read only when the one before says no."""
        if not played and self._declarations(id) == (None, "") and all(p.agent != id for p in self._held()):
            raise not_found(
                "UNKNOWN",
                f"pas d'agent {id!r} : l'instance ne le déclare pas, aucune affectation ne le joue, il ne tient aucun poste",
            )

    def costs(self, id: str, since: str | None = None, until: str | None = None, version: int | None = None) -> AgentCosts:
        """What a session of `id` costs: the mean, the median, the p90 and the histogram of the cost of its sessions, their usual range
        (kernel.usual) and their cost day by day, and what its delegations cost (given in the window, by the day they were born, the tree of each: its own sessions and
        what it delegated in its turn) beside its own sessions. A session alone (its sub-sessions and delegations are other sessions), counted whole on the day it started, in the
        window `since`..`until` (days, both included; by default the last `d.DEFAULT_DAYS` days up to today, `since=""` from the first
        session), of the assignments born of `version` (`AgentVersion.number`) when given. The ledger and the files that say an agent
        exists; the lock is not held for them."""
        d.checked_agent(id)
        first, last = d.window(since, until, self._clock())
        with self._lock:
            held = self._store.listed(role=id, archived=None)
            played = set(self._store.roles())
        self._known(id, bool(held))
        known = self._organisation({*played, id})
        if version is not None:
            number = {a.entry.id: v.number for v in d.versions(held) for a in v.assignments}
            held = [a for a in held if number[a.entry.id] == version]
            if not held:
                raise not_found("VERSION", f"pas de version {version} de l'agent {id!r}")
        with self._lock:
            sessions = self._store.session_costs([a.entry.id for a in held if a.entry.id is not None]) if held else []
            given = self._store.given([d.parse_owner(_own(a)) for a in held]) if held else []
            given = [g for g in given if g[1] != id and d.within(g[2], first, last)]
            trees = self._store.measured([g[0] for g in given])
            runs = {_own(a): 0 for a in held if d.within(a.entry.born_at, first, last)}
            for owner, _, _, n, _, _ in sessions:
                if owner in runs:
                    runs[owner] += n
        ended = {key(d.parse_owner(o.owner)): o.outcome for w in self._works(id) for o in w.owners}
        chosen = [(at, cost) for _, at, cost, _, _, _ in sessions if d.within(at, first, last)]
        points = [
            CostPoint(session=sid, at=at, cost_usd=cost, live=live)
            for _, at, cost, _, sid, live in reversed(sessions)
            if d.within(at, first, last)
        ]
        own = round(sum(c for _, c in chosen), 4)
        given_trees = d.delegated([(role, trees.get(i, (0.0, []))[0]) for i, role, _ in given], own)
        return AgentCosts(
            agent=id,
            version=version,
            since=first,
            until=last,
            sessions=SessionCosts.of(d.distribution([c for _, c in chosen]), usual_range([c for _, c in chosen])),
            points=points,
            series=[CostDay.of(x) for x in d.series(chosen, first, last)],
            own_usd=own,
            delegated_usd=round(sum(x.cost_usd for x in given_trees), 4),
            delegations=[DelegatedCosts.of(x, known.names, known.title(x.agent), known.description(x.agent)) for x in given_trees],
            runs=RunsToSolve.of(d.runs_to_solve([(ended.get(key(a.entry.owner), ""), runs[_own(a)]) for a in held if _own(a) in runs])),
        )

    def skill_usage(self, id: str) -> list[SkillUsage]:
        """The skills installed on the agent `id`, and those it called without, each with its calls over all its sessions, archived ones
        too, and the start of the run of its last call (ADR 0066). The streams of its ended runs are read once, then kept
        by Session (`skill_calls`); those of its live runs at each read, with the lock released."""
        d.checked_agent(id)
        calls = [(k.name, k.calls, k.last) for k in self._sessions.skill_calls(role=id)]
        installed = self._skills.read(id) if self._file(id) else []
        known = self._upstream.skills.installable()
        why = self._uncallable(id)
        return [
            SkillUsage(
                name=n,
                installed=n in installed,
                in_catalogue=n in known,
                calls=c,
                last_used=at,
                never_used=c == 0,
                uncallable=why.get(n, ""),
            )
            for n, c, at in words.tally(installed, calls)
        ]

    def _uncallable(self, id: str) -> dict[str, Literal["no_tool", "human_only"]]:
        """Why each skill installed on the agent `id` cannot be called by its sessions, by name (ADR 0066 §5, amended): `no_tool` when the
        agent's file of today leaves it no `Skill` tool (this instance's denied tools counted), which comes first; else `human_only` when
        the skill's `SKILL.md` reserves it to the human. A read of files alone, none downloaded: no session, no catalogue. A file that does
        not read, or a skill that does not, gives none."""
        try:
            agent = self._read(id)
        except DomainError:
            return {}
        if agent is None or not agent.skills:
            return {}
        if not agent.has_tool("Skill", self._denied):
            return dict.fromkeys(agent.skills, "no_tool")
        return dict.fromkeys(self._upstream.skills.locked(agent.skills), "human_only")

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
            root = self._chain(found[0])[1] if found else ""
        if not found or found[0].entry.role != role:
            return None
        return self._terms(found[0], self._sessions.held(owner, role), root)

    def _terms(self, a: Listed, current: SessionView | None, root: str) -> LaunchTerms:
        """The word of `a`'s sessions: its threshold (`_at`), its brief, and the agent it keeps as a kit, worked out now (a
        read of files, the lock released); no kit when it keeps no agent, its session's own stays. `paused` is the word of `root`, the
        owner where the chain of owners stops: a delegation is put aside with the work it serves."""
        e = a.entry
        reads = self._reads if e.read_only else None  # the mark is kept with the assignment: each launch is worked out under it
        kit = self._translation(Agent.from_kept(e.agent), e.cwd, reads, self._played(e.role)) if e.agent else None
        if kit is not None and root and (told := self._guidance(root, e.role)):
            kit = kit.model_copy(update={"instructions": "\n\n".join(x for x in (kit.instructions, told) if x)})
        expects = Agent.from_kept(e.agent).expects(self._denied, reads) if e.agent else ()
        refused = self._hooks.resolve(Agent.from_kept(e.agent).hooks or ())[1] if e.agent else ""
        return LaunchTerms(
            at=self._at(a, current),
            instructions=e.brief,
            hold=e.relief and not a.archived,
            paused=self._paused(root),
            refused=refused,
            expects=expects,
            kit=kit,
        )

    def _at(self, a: Listed, current: SessionView | None) -> float:
        """The threshold of `a`'s sessions as a share of their window, read for the model of its current session (`Relief.of`), or of the assignment's."""
        e = a.entry
        model = (
            current.context.model
            if current is not None and current.context is not None and current.context.model
            else (current.model if current is not None else e.model)
        )
        return self._relief.of(model, e.threshold) / 100

    def _due(self, a: Listed, current: SessionView | None) -> bool:
        """Whether `a`'s current session reached its threshold and no run of it is going: its next run starts a new session, or
        waits for its relief (never one going: ADR 0042, D5)."""
        if current is None or current.context is None or current.live:
            return False
        share = current.context.share
        return share is not None and share >= self._at(a, current)

    def face(self, id: str) -> Path:
        """The image the agent's persona names (`face`), in the instance's repository: NOT_FOUND when it names none or there is no such
        file, INVALID when it names no image, or a file outside the repository (through a link). Its file and that image alone are read."""
        _, error = self._declarations(d.checked_agent(id))
        persona = self._personas().persona.get(id)
        face = persona.face if persona is not None else None
        if not face or self._agents is None:
            raise not_found("NO_FACE", error or f"l'agent {id!r} n'a pas de visage : la persona qui le joue n'en nomme pas (face)")
        repository = self._agents.parent.resolve()
        path = (repository / face).resolve()
        if not path.is_file():  # the exact path first; a library's avatar is written flat (`flat`)
            path = (repository / flat(face)).resolve()
        if not identity.an_image(face) or not path.is_relative_to(repository):
            raise invalid("FACE", f"{face} : le visage est une image du dépôt de l'instance ({', '.join(identity.FACES)})")
        if not path.is_file():
            raise not_found("NO_FACE", f"{face} : aucun fichier de ce nom dans le dépôt de l'instance")
        return path

    def persona(self, owner: str) -> AgentPersona | None:
        """The persona of the agent that owns a session (`owner`: the session view's `owner`, `assignment:<id>`; not an assignment's
        name, which `get` also takes), read from its file today: what a conversation
        shows of who speaks. None when no agent does (the Director, a session, a brick above's own); NOT_FOUND when it names an
        assignment there is none of. A file that does not read gives a bare one. Worked out with the names (`agent_names`): once the
        files are read, a `stat` each, nothing opened, so a page the console polls can show it."""
        if not owner.startswith("assignment:"):
            return None
        with self._lock:
            role = self._need(owner).entry.role
        return self.agent_personas([role])[role]

    def get(self, key: str, *, named: bool = True) -> AssignmentDetail:
        """One assignment and its sessions. `named`: its owner is shown by the name the brick above gives it (one ask of the port); a brick
        above that reads its own assignments, often with its lock held, passes False and reads the key."""
        with self._lock:
            a = self._need(key)
            view, sessions = self._view(a), self._sessions.find(owner=_own(a), archived=None)
        return AssignmentDetail(assignment=self._named([view])[0] if named else view, sessions=sessions)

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
        o = self._owner(owner) if owner else None
        role = self._seen(role)
        with self.naming():  # its sessions, its owners and its agents name them on one `stat` of their files
            with self._lock:
                found = self._store.listed(owner=o, role=role, thread=thread, archived=archived, limit=limit, offset=offset)
                total = self._store.counted(owner=o, role=role, thread=thread, archived=archived)
                of, names = self._around(found)
            personas = self.agent_names({a.entry.role for a in found})
            views = [self._shown(a, names, d.held(of.get(_own(a), []), a.entry.role), personas) for a in found]
            return AssignmentListing(assignments=self._named(views) if named else views, total=total)

    def names(self, ids: Iterable[str]) -> dict[str, str]:
        """What a person reads of each of these parties, by key (`Sessions.names`), for a brick above that names no Session and shows a
        party (`kernel.caller.shown`)."""
        return self._sessions.names(ids)

    def labels(self, owners: Sequence[str]) -> dict[str, Called]:
        """What a person reads of the sessions each of these owners holds (`kernel.caller.Called`): their label, `<agent> · <what it holds> ·
        <where>` (`model.label`), the agent by its name, its thread by the words of its owners (`threads`), where by what `places` names; a
        delegation's by what it works for in the end (`model.placed`), the agent it was asked by apart (`for_name`), which the edges word.
        Worked out from what the assignment kept, never from a name; an owner that is not an assignment is left out. A read of the ledger
        and of the agents' files; it asks no verb that shows a party except through `places`, whose own reads may reach Session again: a
        read of labels that this very thread is making answers none (`_busy`), so the calculation never turns in a circle. The lock is not
        held while `places` is asked."""
        if getattr(self._busy, "on", False):
            return {}
        self._busy.on = True
        try:
            return self._labelled(owners)
        finally:
            self._busy.on = False

    def _labelled(self, owners: Sequence[str]) -> dict[str, Called]:
        with self._lock:  # two reads of `assignments` whatever the number of owners: the owners, then those above them
            asked = {o: int(o[11:]) for o in dict.fromkeys(owners) if o.startswith("assignment:") and o[11:].isdigit()}
            read = self._store.works_for({*asked.values()})
            found = {o: read[i] for o, i in asked.items() if i in read}
            above = self._store.above([asked[o] for o, e in found.items() if e.owner.kind == "assignment"])
        ends = {o: above[asked[o]][1] if asked[o] in above else e.owner for o, e in found.items()}
        placed = {key(p): p for p in ends.values() if p.kind != "assignment"}
        named = self._places([k for k, p in placed.items() if not is_director(p)]) if placed else {}
        agents = {e.role for e in found.values()} | {role for role, _ in above.values()}
        agents |= {e.thread.partition(":")[2] for e in found.values() if e.thread.startswith("about:")}
        who = self.agent_names(agents)
        said: dict[str, Called] = {}
        for o, e in found.items():
            end, name = ends[o], named.get(key(ends[o]), "")
            asker = above.get(asked[o])
            where = d.placed(end, name, e.title) if e.owner.kind == "assignment" else name
            said[o] = Called(
                d.label(who[e.role], d.said(e.thread, self._threads, who), where),
                who[e.role],
                who[asker[0]] if asker else "",
                key(end) if name or is_director(end) else "",
                name,
            )
        return said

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
            served = {root for root, _, _ in self.roots(s.id for s in alive).values()}
            asked_for = {text: None for text in asked_for if text in served}
        parsed = self._owners(asked_for)
        with self._lock:
            found = self._store.listed(owners=list(parsed.values()), archived=archived) if parsed else []
            of, names = self._around(found)
        by: dict[Owner, list[Listed]] = {}
        for a in found:
            by.setdefault(a.entry.owner, []).append(a)
        result = {}
        personas = self.agent_names({a.entry.role for a in found})  # once for every owner: each ask `stat`s the agents' files
        for text, o in parsed.items():
            mine = by.get(o, [])
            assignments = [self._shown(a, names, d.held(of.get(_own(a), []), a.entry.role), personas) for a in mine]
            theirs = [s for a in mine for s in of.get(_own(a), [])]
            result[text] = Owned(assignments=assignments, sessions=sorted(theirs, key=lambda s: s.started_at, reverse=True))
        return result

    def session_ids(self, owners: Sequence[str], depth: int) -> dict[str, builtins.list[str]]:
        """The ids of the sessions each of `owners` reaches, as `reach` does (given by hand, its assignments', its delegations'), newest
        first, and nothing of them: one read, no `Sessions.states`, for a caller that goes on from the ids (the runs of many owners at once)."""
        parsed = self._owners(dict.fromkeys(owners))
        with self._lock:
            links = self._store.below(list(parsed.items()), depth) if parsed else []
        found: dict[str, builtins.list[str]] = {o: [] for o in parsed}
        for root, sid in links:
            found[root].append(sid)
        return found

    def roots(self, sessions: Iterable[str]) -> dict[str, tuple[str, bool, str]]:
        """Whom each of these sessions (by id) works for in the end, whether an assignment born read-only is on the way (ADR 0079), and
        the thread of the last assignment on the way (what its owner gave it to hold; empty if none, an opaque word to Agent):
        the climb through its owners, a sub-session to the session above it, a session to the assignment that plays it, a delegation to
        the assignment that gave it, up to the first owner that is neither. A level of all the climbs per read, so the reads grow with
        the depth, never with the sessions; a session the ledger does not know, or whose chain is broken, is left out."""
        at = {s: s for s in dict.fromkeys(sessions)}
        seen = {s: {s} for s in at}
        talk = dict.fromkeys(at, False)
        held = dict.fromkeys(at, "")
        found: dict[str, tuple[str, bool, str]] = {}
        while at:
            states = self._sessions.states({p for p in at.values() if not p.startswith("assignment:")})
            ids = {int(p[11:]) for p in at.values() if p.startswith("assignment:") and p[11:].isdigit()}
            with self._lock:
                read = self._store.works_for(ids)
            for s, place in list(at.items()):
                if place.startswith("assignment:"):
                    e = read.get(int(place[11:])) if place[11:].isdigit() else None
                    owner = key(e.owner) if e is not None else None
                    talk[s] = talk[s] or bool(e and e.read_only)
                    held[s] = e.thread if e else held[s]
                else:
                    owner = states[place].owner if place in states else None
                if owner is None:
                    del at[s]
                elif owner in seen[s] or (
                    not owner.startswith("assignment:") and (":" in owner or is_director(owner) or owner == "external")
                ):
                    found[s] = (owner, talk[s], held[s])
                    del at[s]
                else:
                    seen[s].add(owner)
                    at[s] = owner
        return found

    def reach(self, owners: Sequence[str], depth: int, *, labelled: bool = True) -> dict[str, Reach]:
        """What works for each of `owners`, from the ledger alone (`Reach`): the sessions given to it by hand, its assignments and the
        delegations below them, down to `depth` levels (0 to `depth` - 1), their sessions as `Sessions.states` reads them, in a number of
        reads that depends on neither the owners nor the levels. The current session of an owner's own assignment carries its
        label (`labels`), the others their name: what a handler shows; not `labelled`, every session its name, for a caller that shows
        none (the engine's line: who works, who waits), which spares the read of the labels and of the agents' files."""
        parsed = self._owners(dict.fromkeys(owners))
        with self._lock:
            found, links = self._store.reach(list(parsed.items()), depth) if parsed else ([], [])
        states = self._sessions.states({sid for _, _, sid in links})
        held: dict[tuple[str, int | None], list[SessionState]] = {}
        for root, aid, sid in links:
            held.setdefault((root, aid), []).append(states[sid])
        beneath: dict[str, list[d.Beneath]] = {o: [] for o in parsed}
        for x in found:
            beneath[x.root].append(x)  # grouped once: not a pass over `found` per owner
        own = {x.key for x in found if x.depth == 0}
        said = self.labels(sorted(own)) if own and labelled else {}  # one ask for every owner: only the sessions its own assignments hold
        result: dict[str, Reach] = {}
        for root, reaching in beneath.items():
            reached = []
            for a in d.reached_order(reaching):
                name, sessions = a.key, held.get((root, a.id), [])
                if a.depth == 0 and name in said and (current := d.held(sessions, a.role)) is not None:
                    shown = SessionState(**{**vars(current), "label": said[name].label})
                    sessions = [shown if s is current else s for s in sessions]
                reached.append(
                    Reached(
                        depth=a.depth,
                        key=name,
                        name=a.name,
                        role=a.role,
                        archived=bool(sessions) and all(s.archived for s in sessions),
                        id=a.id,
                        born_at=a.born_at,
                        parent=a.parent,
                        sessions=tuple(sessions),
                        thread=a.thread,
                    )
                )
            result[root] = Reach(direct=tuple(held.get((root, None), ())), assignments=tuple(reached))
        return result

    def _file(self, id: str) -> str:
        """The instance's file of the agent `id`, as it is written; empty when there is none."""
        path = self._agents / f"{id}.toml" if self._agents is not None else None
        return path.read_text() if path is not None and path.is_file() else ""

    def _seen(self, ref: str, origins: Mapping[str, str | None] | None = None) -> str:
        """A reference to an agent read as the agent it names; as given when it is ambiguous (a read does not fail for it). `origins`: see
        `Referents.resolve`."""
        try:
            return self._templates.referents.resolve(ref, origins) if ref else ref
        except DomainError:
            return ref

    def _declarations(self, id: str, keepers: Mapping[str, Agent] | None = None) -> tuple[Agent | None, str]:
        """The agent `id` as the instance declares it (None: not there), and why the instance's file does not read. `keepers`: the
        instance's, read once by a caller that asks it of every agent (else read now, when the agent keeps documents)."""
        try:
            mine = self._read(id)
            if (
                mine is not None
                and mine.owns
                and (clash := identity.conflict({**(self._keepers() if keepers is None else keepers), id: mine}, of=id))
            ):
                return None, f"owns : {clash}"
            return mine, ""
        except DomainError as e:
            return None, e.why

    def _organisation(self, played: set[str]) -> _Organisation:
        """Every agent the instance declares, or an assignment plays (`played`), as declared (a read of every file)."""
        ids, keepers = sorted({*self._files(), *played}), self._keepers()
        declared = {id: self._declarations(id, keepers) for id in ids}
        return _Organisation(
            declared,
            self.agent_names(ids),
            self._personas(),
            self._connectors.read()[1],
            self._runs_on()[0].harness,
            lambda a: "connector" in self._on(a).unheld,
            self._hooks_of,
        )

    def _hooks_of(self, agent: Agent | None) -> tuple[Sequence[AgentHook], str, bool]:
        """The hooks `agent` names as `hooks.toml` defines them now, why a launch of it is refused (`Hooks.resolve`, the one rule), and
        whether its harness holds none (ADR 0118). Nothing is read for an agent that names none."""
        names = list(dict.fromkeys(agent.hooks or ())) if agent is not None else None
        if not names:
            return [], "", False
        defined, _ = self._hooks.read()
        shown = [
            AgentHook(name=n, event=h.event, matcher=h.matcher, command=h.command) if (h := defined.get(n)) else AgentHook(name=n)
            for n in names
        ]
        return shown, self._hooks.resolve(names)[1], "hook" in self._on(agent).unheld

    def agent_names(self, ids: Iterable[str]) -> dict[str, str]:
        """The name of each of these agents, by id, as a person reads it (`identity.shown_names`): worked out once for the instance, from
        its files, and again only when `agents/` or one of its files changed (a `stat`, nothing opened); the lock is not held."""
        asked = set(ids)
        if not asked:
            return {}
        shown = self._personas().names
        return {id: shown[id] if id in shown else self._unfiled(id) for id in asked}

    def agent_personas(self, ids: Iterable[str]) -> dict[str, AgentPersona]:
        """What a person reads of each of these agents, by id (`agent_names` for the name; its face, role, description and department from
        the file of today): the same cache, a `stat` each while no file changed, the lock not held and no assignment read. An id with no
        file stays bare."""
        asked = set(ids)
        if not asked:
            return {}
        w = self._personas()
        names = self.agent_names(asked)
        return {
            id: AgentPersona(
                id=id,
                name=names[id],
                has_face=id in w.faced,
                title=w.titles.get(id, ""),
                description=w.descriptions.get(id, ""),
                department=w.departments.get(id, ""),
            )
            for id in asked
        }

    def players(self, ids: Iterable[str], placed: bool = False) -> dict[str, Player]:
        """The agent that plays each of these sessions (`ids`), by session's id: a session no agent plays has no entry, archived ones are
        read too. One read of the sessions' states and one of the assignments, none when there is no id; then `agent_personas`. `placed`:
        with what each works for in the end (`labels`), which costs the names of the places."""
        asked = set(ids)
        if not asked:
            return {}
        states = self._sessions.states(asked)
        held = {s.id: int(s.owner.removeprefix("assignment:")) for s in states.values() if s.owner.startswith("assignment:")}
        with self._lock:
            entries = self._store.works_for(set(held.values()))
        personas = self.agent_personas(e.role for e in entries.values())
        called = self.labels([f"assignment:{n}" for n in held.values()]) if placed else {}
        return {
            id: Player(personas[entries[n].role], c.place if c else "", c.place_name if c else "")
            for id, n in held.items()
            if n in entries
            for c in [called.get(f"assignment:{n}")]
        }

    def calls(self, day: str) -> builtins.list[AgentCalls]:
        """What the runs of the UTC day `day` called (`Sessions.calls`), each under the agent that plays its session; a session no
        agent plays is left out."""
        ran = self._sessions.calls(day)
        players = self.players(r.session for r in ran)
        return [
            AgentCalls(
                player=p.persona.id, player_name=p.persona.name, has_face=p.persona.has_face, at=r.at, skills=r.skills, servers=r.servers
            )
            for r in ran
            if (p := players.get(r.session))
        ]

    @contextlib.contextmanager
    def naming(self) -> Iterator[None]:
        """One read that names agents many times (once for each owner it reads): their files are `stat`ed at its first name and not
        again until it ends, so that a read costs one `stat` of each file, not one for each time it names; a file changed during it is
        seen at the next. A scope opened inside another is the outer one."""
        if self._one_read.get() is not None:
            yield
            return
        token = self._one_read.set([])
        try:
            with self._templates.referents.reading():
                yield
        finally:
            self._one_read.reset(token)

    def miscast(self) -> Miscast:
        """What is wrong in the instance's cast (`cast.toml`, `personas/`), for the instance's attention: worked out with the names, a
        `stat` each while no file changed. Nothing in it stops a launch."""
        return self._personas().miscast

    def _persona_name(self, id: str) -> str:
        """What a person reads of the agent `id` (`agent_names`)."""
        return self.agent_names([id])[id]

    def _unfiled(self, id: str) -> str:
        """The name of an agent with no file: its id when that is a word (vocabulary), never an id the registry emitted (a word, even one at the form of an id, is vocabulary)."""
        return identity.UNNAMED if is_issued(id) and self._templates.referents.adopted(id) else id

    def _personas(self) -> _Personas:
        """The instance's agents as a person reads them, worked out from their files and again only when one changed (`_validated`);
        inside `naming`, as its first name found them."""
        if self._agents is None:
            return _Personas()
        held = self._one_read.get()
        if held:
            return held[0]
        worked = self._validated()
        if held is not None:
            held.append(worked)
        return worked

    def _validated(self) -> _Personas:
        """`_personas`, its files `stat`ed now, nothing opened: the cached one while `agents/`, the library's lockfile (which says where a
        pulled agent comes from), each agent's file, the cast and the personas have not changed."""
        assert self._agents is not None
        paths, stamp, cast_stamp, worked = self._worked
        if paths and [_stat(p) for p in paths] == stamp and self._upstream.personas.stamp() == cast_stamp:
            return worked
        files = self._files()
        paths = [str(p) for p in (self._agents, self._agents.parent / FILE, *(self._agents / f"{n}.toml" for n in files))]
        # taken before the files are read: a change during the read is seen at the next call
        stamp, cast_stamp = [_stat(p) for p in paths], self._upstream.personas.stamp()
        agents: dict[str, Agent] = {}
        origins = self._templates.referents.origins()
        for id in files:
            try:
                agents[id] = self._read(id) or Agent(id)
            except DomainError, tomllib.TOMLDecodeError:
                agents[id] = Agent(id)
        day, keepers = self._upstream.personas.of(agents), self._keepers()
        shown = {id: self._unfiled(id) if n == identity.UNNAMED else n for id, n in identity.shown_names(agents, day, origins).items()}
        worked = _Personas(
            shown,
            frozenset(id for id, p in day.items() if p is not None and p.face),
            {id: a.title for id, a in agents.items() if a.title},
            {id: a.description for id, a in agents.items() if a.description},
            {id: p for id, p in day.items() if p is not None},
            {id: p.word for id, p in day.items() if p is not None and p.word},
            self._upstream.personas.miscast(agents),
            {id: a.department for id, a in agents.items() if a.department},
            tuple(id for id in files if self._declarations(id, keepers)[0] is not None),
        )
        self._worked = (paths, stamp, cast_stamp, worked)
        return worked

    def _declared(self, birth: Birth | None) -> Agent | None:
        """The agent a birth gives, read before the lock (a file): the instance's declaration, and nothing completes it. An agent
        declared nowhere is a bare one: Claude Code's defaults."""
        if birth is None:
            return None
        instance = self._read(birth.role)
        if (
            instance is not None
            and instance.owns
            and (clash := identity.conflict({**self._keepers(), birth.role: instance}, of=birth.role))
        ):
            raise invalid("BAD_AGENT", f"{self._agents}/{birth.role}.toml owns : {clash}")
        return self._tuned(instance or Agent(birth.role), birth.tuning)

    def tuning(self, role: str, asked: Tuning | None = None, *, check: bool = True) -> Tuned:
        """The tuning an owner of `role` would give (ADR 0115): the defaults and where each comes from, as the form shows them, or, given
        `asked`, what is retained of it: unknown harness INVALID (`BAD_AGENT`), one that cannot launch REFUSED (`HARNESS`, Session's words),
        and what the harness clears (`cleared`) or does not hold of the agent's file (`unheld`, its relief counted: an owner's assignment has a
        threshold). Reads the agent's file, the lock released. `check=False`: a harness that cannot launch is not refused (a page that shows what an owner was given
        says it, whatever the account is now)."""
        d.checked_role(role)
        file = self._read(role)
        agent = file or Agent(role)
        laid = self._tuned(agent, asked)
        views = self._sessions.harnesses()
        on = next(h for h in views if h.harness == self._on(laid).harness)
        if check and asked and asked.harness and on.why:
            raise refused("HARNESS", on.why)
        merged = replace(agent, model=(asked.model if asked else "") or agent.model, effort=(asked.effort if asked else "") or agent.effort)
        asked = asked or Tuning()

        def origin(value: str | None, chosen: str, kept: str | None, fallback: str) -> str:
            return "asked" if value and chosen else "agent" if value and kept else fallback

        return Tuned(
            harness=on.harness,
            harness_from="asked" if asked.harness else "agent" if agent.harness else "instance",
            model=laid.model or on.model,
            model_from=origin(laid.model, asked.model, agent.model, "instance" if on.model else "harness"),
            effort=laid.effort or "",
            effort_from=origin(laid.effort, asked.effort, agent.effort, "harness"),
            harnesses=[TunedHarness(harness=h.harness, name=h.name, default=h.default, models=h.models, why=h.why) for h in views],
            unheld=[
                AgentUnheld(kind=u.kind, name=u.name) for u in identity.unheld(laid, on.unheld, relief=True, plugins=self._plugins_of(laid))
            ],
            cleared=[AgentKey(key=k, value=v) for k in ("model", "effort") if (v := getattr(merged, k)) and not getattr(laid, k)],
            agent_file=file is not None,
        )

    def _tuned(self, agent: Agent, tuning: Tuning | None) -> Agent:
        """`agent` with the tuning its owner asked laid over it (ADR 0115, D4), before the assignment keeps it: its kept agent, its model, its
        effort, its harness and every launch's kit then carry it, never a `Start` (a kit is worked out again from the agent kept)."""
        if not tuning:
            return agent
        held = self._runs_on()
        if tuning.harness and tuning.harness not in [h.harness for h in held]:
            raise invalid("BAD_TUNING", f"harnais parmi {', '.join(h.harness for h in held)}, pas {tuning.harness!r}")
        asked = None if not tuning.harness else "" if tuning.harness == held[0].harness else tuning.harness
        on = tuning.harness or self._on(agent).harness
        models = next(h.models for h in held if h.harness == on)
        return identity.tuned(agent, asked, tuning.model, tuning.effort, models)

    def _read(self, id: str) -> Agent | None:
        """The agent `agents/<id>.toml` declares (None: no instance, or no such file); INVALID when it does not read, or when its id has the
        form of an emitted one that nothing emitted (ADR 0076: a hand cannot make an agent)."""
        if self._agents is None:
            return None
        if (self._agents / f"{id}.toml").is_file() and (
            why := self._templates.referents.refusal(id)
        ):  # a file first: an id with none inscribes nothing
            raise invalid("NOT_EMITTED", why)
        d.checked_role(id)
        if (self._agents.parent / FORMER / f"{id}.toml").is_file():
            raise invalid("BAD_AGENT", f"{FORMER}/{id}.toml ne se lit plus : l'agent s'écrit {AGENTS}/{id}.toml")
        mine = self._folder.read(id, _declared_by)
        if mine is not None and mine.harness and mine.harness not in (known := [h.harness for h in self._runs_on()]):
            raise invalid("BAD_AGENT", f"{self._agents / f'{id}.toml'}.harness : parmi {', '.join(known)}, pas {mine.harness!r}")
        return mine

    def _keepers(self) -> dict[str, Agent]:
        """The agents of the instance that keep documents (`owns`), each as its file declares it; a file that does not read keeps none
        (it says why elsewhere). A read of files, before the lock."""
        found = {}
        for id in self._files():
            try:
                agent = self._read(id)
            except DomainError:
                continue
            if agent is not None and agent.owns:
                found[id] = agent
        return found

    def team_documents(self, owner: str = "", caller: Caller = DIRECTOR) -> TeamDocuments:
        """What the agents of a team keep (ticket 420): the team of `owner` (`<kind>:<ref>`), else of the root of the caller's chain (the one
        `OUT_OF_TEAM` reads). The keepers are the team's agents that keep a path, sorted by name. A team that keeps nothing answers with
        none. Refused as invalid when no owner is given and the caller has no team, as not found for an owner no team answers to. The
        ports and the files are read with the lock released."""
        given = owner.strip()
        root = given or (self.roots([caller.ref]).get(caller.ref, ("", False, ""))[0] if caller.kind == "session" else "")
        found = self._members(root) if root else None
        if found is None:
            if given:
                raise not_found("OWNER", f"{given} n'a pas d'équipe : donnez un propriétaire connu, `--owner <kind>:<ref>`")
            raise invalid("OWNER", "aucune équipe pour cet appelant : donnez le propriétaire de l'équipe, `--owner <kind>:<ref>`")
        key, agents = found
        keepers = self._keepers()
        mine = [id for id in dict.fromkeys(agents) if id in keepers]
        names = self.agent_names(mine)
        rows = [
            TeamKeeper(agent=id, agent_name=names[id], kept=[KeptPath(path=k.path, mode=k.mode) for k in keepers[id].owns or ()])
            for id in mine
        ]
        rows.sort(key=lambda r: (r.agent_name.casefold(), r.agent))
        return TeamDocuments(owner=key, owner_name=self._places([key]).get(key, key), keepers=rows)

    def kept(self, id: str) -> tuple[Kept, ...]:
        """What the agent `id` keeps, as its file declares it (none for a file that does not read or that keeps nothing)."""
        mine, _ = self._declarations(id)
        return mine.owns or () if mine is not None else ()

    def _edited(self, id: str) -> str:
        """What the Director edited of the documents `id` keeps since its latest assignment was born, told to a new one; empty when none."""
        with self._lock:
            born = max((a.entry.born_at for a in self._store.listed(role=id, archived=None)), default="")
        told = edits(self._home, id, born)
        if not told:
            return ""
        return "Le Directeur a modifié depuis ta dernière affectation, dans les documents que tu gardes (relis-les) :\n" + "\n".join(
            f"- {path} ({at})" for path, at in told
        )

    def _keeping(self, role: Agent | None) -> str:
        """What the first message of a session of `role` tells, after its mission, of the documents kept (`identity.owning`), read before the lock; empty when none is."""
        if role is None:
            return ""
        keepers = self._keepers()
        if role.owns is not None:
            keepers[role.id] = role
        else:
            keepers.pop(role.id, None)
        told = identity.owning(role.id, {role.id: role, **keepers}) if keepers else ""
        return "\n\n".join(x for x in (told, self._edited(role.id) if role.owns else "") if x)

    def _launch(self, role: Agent | None, birth: Birth | None) -> Kit | None:
        """Read before the lock (files): the kit a birth gives its assignment, kept as the fallback of one that keeps no agent
        (`_translation`)."""
        if role is None or birth is None:
            return None
        return self._translation(role, birth.cwd, self._reads if birth.read_only else None, self._played(role.id))

    def _played(self, id: str) -> Persona | None:
        """Who plays the agent `id` today (`Personas.of`): the files of now, never what an assignment kept (ADR 0096)."""
        return self._personas().persona.get(id)

    def _translation(self, role: Agent, cwd: str, reads: Sequence[str] | None = None, persona: Persona | None = None) -> Kit:
        """The kit of `role`, in the words of no harness: its own skills alone when the brick isolates its sessions (ADR 0066: its `skills`
        are then the folders of those installed, not a list of names), what its definition says otherwise. Files are read, and written
        when what they say changed: never with the lock held. `reads`: given, the agent is read-only (`Agent.kit`); `persona`: who plays it
        now."""
        servers, hooks = self._servers(role), self._hooks.resolve(role.hooks or ())[0]
        if not self._isolated:
            return role.kit(self._denied, reads, persona).model_copy(update={"mcp": servers, "hooks": hooks})
        where = cwd or (str(self._agents.parent) if self._agents is not None else "")
        isolation = self._skills.isolation(role, where)
        return (
            replace(role, skills=None)
            .kit(self._denied, reads, persona)
            .model_copy(
                update={
                    "isolated": True,
                    "folders": isolation.folders,
                    "plugins": isolation.plugins,
                    "context": isolation.context,
                    "mcp": servers,
                    "hooks": hooks,
                }
            )
        )

    def _servers(self, role: Agent) -> dict[str, McpServer] | None:
        """The MCP servers a launch gives `role` (ADR 0097): none said when it names none (the account's connectors stay); else those it
        names that `mcp.toml` defines now, the others left out, all of them when the file is unreadable (closed, not open)."""
        if role.mcp is None:
            return None
        defined, _ = self._connectors.read()
        return {n: defined[n] for n in role.mcp if n in defined}

    def _born_of(self, name: str, birth: Birth | None) -> tuple[Agent | None, Kit | None]:
        """What a request that may make an assignment born reads before the lock: the declared agent and its kit, none when the
        assignment it names is there already (its launches work the agent it keeps out themselves: a file declared badly since stops
        no one's work, only a birth)."""
        with self._lock:
            owner = self._owner(birth.owner) if birth is not None else None
            if d.target(name, self._store.assignment(name) if name else None, owner) is not None:
                return None, None
        role = self._declared(birth)
        return role, self._launch(role, birth)

    def _resolve(self, name: str, birth: Birth | None, role: Agent | None, caller: Caller, launch: Kit | None, kept: str = "") -> Listed:
        """Inside a transaction: the agent a request names, or the one it makes born (`model.target`) with its declared `role`."""
        found = self._store.assignment(name) if name else None
        owner = self._owner(birth.owner) if birth is not None else None
        a = d.target(name, found, owner)
        if a is not None:
            return a
        if birth is None or role is None:
            raise refused("GONE", f"l'affectation {name!r} a été archivée pendant la demande : à refaire")
        return self._born(name, birth, role, caller, launch, kept)

    def _born(self, name: str, birth: Birth, role: Agent, caller: Caller, launch: Kit | None, kept: str = "") -> Listed:
        """Inside a transaction: an assignment born of `birth`, named `name` (none: by the brick), with its declared `role`."""
        owner = self._owner(birth.owner)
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
        return Tell(owner=_own(a), role=e.role, name=e.name, text=text, files=list(files), start=start)

    def _owner(self, text: str) -> Owner:
        """The owner a request names; an agent owner by `assignment:<id>` or by its name, kept by its id."""
        o = d.parse_owner(text)
        if o.kind != "assignment":
            return o
        with self._lock:
            found = self._store.assignment(o.ref) or self._store.assignment(f"assignment:{o.ref}")
        if found is None:
            raise not_found("OWNER", f"pas d'agent {o.ref!r} pour owner")
        return Owner("assignment", str(found.entry.id))

    def _owners(self, texts: Iterable[str]) -> dict[str, Owner]:
        """`_owner` of each of `texts`, an agent owner by its id checked in one read for them all; one by its name, or that names no
        agent, read as `_owner` reads it."""
        parsed = {t: d.parse_owner(t) for t in texts}
        refs = [o.ref for o in parsed.values() if o.kind == "assignment"]
        with self._lock:
            names, ids = self._store.bearing(refs) if refs else (set(), set())
        found = {}
        for t, o in parsed.items():
            if o.kind == "assignment" and o.ref not in names and o.ref.isdigit() and int(o.ref) in ids:
                found[t] = Owner("assignment", str(int(o.ref)))
            else:
                found[t] = self._owner(t)
        return found

    def _need(self, key: str) -> Listed:
        a = self._store.assignment(key.strip())
        if a is None:
            raise not_found("UNKNOWN", f"pas d'agent {key!r}")
        return a

    def _view(self, a: Listed) -> AssignmentView:
        r = a.entry.requester
        names = self._sessions.names([key(r)])
        return self._shown(a, names, self._sessions.held(_own(a), a.entry.role), self.agent_names([a.entry.role]))

    def _owner_names(self, owners: Iterable[str]) -> dict[str, str]:
        """What the brick above says of these owners (its port, asked once for all of them, never under the lock): those the Director, an
        agent or a session owns need no ask, and an owner the port does not know is left out, so it keeps its key."""
        asked = sorted({o for o in owners if not is_director(o) and not o.startswith("assignment:")})
        return {k: v for k, v in self._places(asked).items() if v} if asked else {}

    def _named[V: AssignmentView](self, views: Sequence[V], names: Mapping[str, str] | None = None) -> builtins.list[V]:
        """These views, each owner shown by the name the brick above gives it (`names`, or one ask of the port for them all), a delegation
        with what it works for in the end, a thread with what its owner calls what it holds."""
        with self._lock:
            above = self._store.above([v.id for v in views if v.owner.startswith("assignment:")])
        ends = {id: end for id, (_, end) in above.items() if end.kind != "assignment"}
        asked = [key(e) for e in ends.values()] + ([v.owner for v in views] if names is None else [])
        asked += [f"{v.owner}#{v.thread}" for v in views if ":" in v.thread]
        names = {**self._owner_names(asked), **(names or {})}
        shown = []
        for v in views:
            end = key(ends[v.id]) if v.id in ends else ""
            place = {"place": end, "place_name": names.get(end, "")} if end in names or is_director(end) else {}
            told = {"owner_name": names.get(v.owner, v.owner_name), "thread_name": names.get(f"{v.owner}#{v.thread}", "")}
            shown.append(v.model_copy(update=told | place))
        return shown

    def _shown(self, a: Listed, names: Mapping[str, str], current: SessionView | None, personas: Mapping[str, str]) -> AssignmentView:
        """An assignment as it is read; `personas`: what a person reads of its agents, `agent_names` asked once by the caller for all it
        shows (each ask `stat`s the instance's agents' files)."""
        return AssignmentView.of(a, names, current, self._due(a, current), personas[a.entry.role])


class _Organisation:
    """The agents known, each as the instance declares it,"""

    def __init__(
        self,
        declared: dict[str, tuple[Agent | None, str]],
        names: Mapping[str, str],
        personas: _Personas | None = None,
        mcp_problem: str = "",
        harness: str = "",
        unread: Callable[[Agent | None], bool] = lambda a: False,
        hooks: Callable[[Agent | None], tuple[Sequence[AgentHook], str, bool]] = lambda a: ([], "", False),
    ):
        self.hooks = hooks
        self.unread = unread
        self.declared = declared
        self.harness = harness
        self.mcp_problem = mcp_problem
        self.personas = personas or _Personas()
        agents = {id: mine or Agent(id) for id, (mine, _) in declared.items()}
        self.department = {id: a.department or "" for id, a in agents.items()}
        self.names = dict(names)

    def title(self, id: str) -> str:
        """What the file of the agent `id` writes of its role: empty when it writes none, or the agent is no file."""
        return self.personas.titles.get(id, "")

    def description(self, id: str) -> str:
        return self.personas.descriptions.get(id, "")

    def view(self, id: str, assignments: int, cost_usd: float, missing: Sequence[str] = ()) -> AgentView:
        """The agent `id` as declared, with how many assignments play it and what they cost."""
        mine, error = self.declared[id]
        return AgentView.of(
            id,
            mine,
            error,
            assignments,
            cost_usd,
            self.names[id],
            missing,
            self.mcp_problem,
            self.personas.persona.get(id),
            self.personas.cast.get(id, ""),
            self.harness,
            self.unread(mine),
            *self.hooks(mine),
        )


_GOING = ("starting", "running")


def _own(a: Listed) -> str:
    """The owner its sessions are given: the agent itself."""
    return f"assignment:{a.entry.id}"


@dataclass(frozen=True)
class _Personas:
    """What a person reads of the instance's agents, by id: their names (`identity.shown_names`), those with a face to fetch, their role and its description.
    And those whose file reads (`filed`)."""

    names: dict[str, str] = field(default_factory=dict)
    faced: frozenset[str] = frozenset()
    titles: dict[str, str] = field(default_factory=dict)
    descriptions: dict[str, str] = field(default_factory=dict)
    persona: dict[str, Persona] = field(default_factory=dict)
    cast: dict[str, str] = field(default_factory=dict)
    miscast: Miscast = field(default_factory=Miscast)
    departments: dict[str, str] = field(default_factory=dict)
    filed: tuple[str, ...] = ()


def _stat(path: str) -> tuple[int, int] | None:
    try:
        st = os.stat(path)
    except OSError:
        return None
    return st.st_mtime_ns, st.st_size


def _skills_written(path: Path, text: str) -> list[str]:
    """The skills the file `path` installs, its key `skills` alone: the rest of the file may not read (that is its own matter), and
    the guard that refuses to drop an installed skill must still see it."""
    try:
        return skills_of(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_AGENT", f"{path} : {e}") from None


def _declared_by(path: Path, text: str) -> Agent:
    """The agent the file `path` declares (`agents/<id>.toml`) in its `text`; INVALID when it does not read."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_AGENT", f"{path} : {e}") from None
    return identity.parse(path.stem, data, str(path))


def _kept(had: SkillNeed | None, now: SkillNeed) -> SkillNeed:
    """Two readings of one skill, one: `here` or `to_pin` as soon as one says so (the catalogue is the same for both), else the sources
    to plug of both."""
    if had is None or now.state in ("here", "to_pin"):
        return now
    if had.state in ("here", "to_pin"):
        return had
    sources = list(dict.fromkeys([*had.sources, *now.sources]))
    return SkillNeed(name=now.name, state="to_plug" if sources else "unknown", sources=sources)
