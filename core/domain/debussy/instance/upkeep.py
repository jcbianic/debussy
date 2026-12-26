"""upkeep: the instance kept from the console (ADR 0015), behind `Keeper.state`, `start` and `restart`. It acts on the instance through
the Agent and Session bricks' interfaces and the instance's state, and owns no table.

Three acts, one read:

    upkeep = Upkeep(sessions, assignments, definition, runtime, folder, paused=settings.paused)
    upkeep.state()              UpkeepState: the instance's sessions (newest first) and who speaks in the newest (`speaker`), the definition as its `debussy.toml` says it now
                                (`defined`, or `problem` when it does not read), whether it differs from the one Debussy runs with
                                (`changed`) and in which fields (`changes`), where the runtime's restart and update cycle is (`phase`),
                                and whether Debussy is paused (`paused`). `Keeper.state` adds the
                                Product's last check and what waits for the Director (`attention`)
    upkeep.start(text, caller, subject=, topic=)
                                a new subject: a new conversation of the instance's steward (ADR 0050, amended for card 118), played by
                                its agent, in the instance's folder, its first session told the brief (`brief`: what the instance is made
                                of, and the skill that says what to do with it), then what the subject is about when the caller says it (its shortcuts:
                                shortcuts.py), followed by the text, which may be empty. The Director then speaks to it on its session
                                page. The steward, `instance:<id>` its owner, is born once, with the first subject, with no session of
                                its own yet, and stays the owner of every conversation
    upkeep.discuss(agent, text, caller, conversation=, new=)
                                the Director's thread with the steward about an agent: a conversation of the thread `about:<agent>`,
                                found and named by Agent (`agent-<id>`), born told the agent's fiche
    upkeep.verify()             after an update that went through: a subject of the steward, topic `VERIFY_TOPIC`, told the version and the skill that checks the
                                boards and their cards came up whole (`VERIFY`: the version that runs and the skill), for the Director to read what it found
    upkeep.resolve(url, draft)  a publication that conflicts (card 662): a message signed `engine:instance` to the steward, on a subject of
                                its own for the pull request at `url` (`conflict-<number>`), with the draft's folder and the skill that says
                                how (`CONFLICT`); nothing while it is at it
    upkeep.restart(caller)      ask the `debussy start` that runs to restart (the gateway and the console), so that it reads the
                                definition again: asked of the runtime (ADR 0064), whose cycle `debussy start` watches. Refused to a
                                session other than the instance's; invalid while the definition does not read (the restart would
                                come back with the former one)
    upkeep.may_update(caller)   what an update asks first (`Keeper.update` does the rest): the Director's alone, refused to every
                                session, the instance's too (ADR 0015 D7), and a definition that reads

    upkeep.reload()             what Debussy can take up without a restart, done now and said: the boards' folder read into the ledger
                                (`Boards.sync`, which the engine's pass does every few seconds), the agents' files read again (each
                                one's state against what Debussy has: valid, invalid with why, new, changed), the boards whose file or
                                active definition does not read (reported, nothing broken: an invalid definition never replaces the
                                active one), the `[instance]` fields that apply at once (`HOT`: name, version, icon, language) applied, and what still needs a
                                restart (`debussy.toml`: `changes`)
    upkeep.naming()             a read of the agents' names that `stat`s their files once (`Assignments.naming`): `Keeper.state`'s

How the cycle goes, and the files it is made of, is the runtime's.

The instance's sessions are the sessions not archived of the assignments its steward owns, its subjects' (those born before, of role `instance`, included): the right to restart goes with them. They may edit
the instance's repository (the instance "may edit itself", docs/GLOSSARY.md), never its state, which changes only through Debussy."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, Literal, get_args

from pydantic import Field

from debussy.account import Closed
from debussy.agent import (
    AgentPersona,
    AgentPost,
    Assignments,
    AssignmentTell,
    AssignmentView,
    Attachment,
    Birth,
    ConnectorTroubles,
    Unfilled,
    agent_fiche,
)
from debussy.agent import Conversation as AgentConversation
from debussy.board import BoardConversation, Boards, Orphan, Synced, read_post
from debussy.cycle import Post
from debussy.instance.attention import HOT, Attention, Change, changes
from debussy.instance.setup import SETUP_THREAD
from debussy.instance.updating import Updating, pr
from debussy.kernel.caller import DIRECTOR, Caller, engine, is_director, key
from debussy.kernel.clock import now, seconds
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.instance import FILE, ID, INSTANCE_KEYS, VERSION, Channel, Instance, Language, read
from debussy.kernel.text import clipped_title, opening_title
from debussy.kernel.views import View
from debussy.library import AvatarView, Miscast, PersonaView, Upstream
from debussy.runtime import Phase, Restart, Runtime
from debussy.session import Sessions, SessionView, Told

STEWARD = "instance-steward"
SHOWN = 50


class UpkeepState(View):
    steward: AgentPersona | None = None  # who holds the Instance Steward's post, born or not; none while the post does not read
    speaker: AgentPersona | None = None  # who speaks in the newest session: whom the Director speaks to, the steward or another before it
    sessions: list[SessionView] = Field(default_factory=list)
    defined: Instance | None = None
    problem: str = ""
    changed: bool = False  # the file says something else than the definition Debussy runs with: a restart applies it
    changes: list[Change] = Field(default_factory=list)
    phase: Phase = Field(default_factory=Phase)
    update: Updating | None = None
    paused: bool = False
    budget_held: bool = False
    budget_recomputed: bool = False  # the budget still counts what a migration recomputed (`Sessions.capacity`)
    pace_held: str = ""
    closed: Closed | None = None
    quota_queued: int = (
        0  # how many cards wait in line for the closed quota (`Cards.quota_queued`, handed by `build.py`); 0 while it is open
    )
    queue_held: str = ""
    ledger: int = 0  # the schema version of the ledger's file now (`Runtime.about`); another Debussy may have migrated it
    reads: int = 0
    attention: list[Attention] = Field(default_factory=list)


WINDOW_DAYS = 7  # a closed conversation stays in `conversations` this long after its closing


class Conversation(View):
    """A conversation of the instance as a person finds it (`Upkeep.conversations`): its `kind` (`talk`: the Director's with an agent;
    `steward` and `recruit`: a working board's with its steward and with one of its recruits; `instance`: a subject of the Instance
    Steward; `about`: its discussion about an agent), the board it is held at (`board`, `board_name`; empty off a board), the agent a
    discussion is about (`about`, `about_name`) and the assignment, whose `hand` says whose turn it is."""

    kind: Literal["talk", "steward", "recruit", "instance", "about"]
    board: str = ""
    board_name: str = ""
    about: str = ""
    about_name: str = ""
    assignment: AssignmentView


class Conversations(View):
    """The conversations, and the Directors' `direct` sessions: those one of them started off every agent, board and session."""

    conversations: list[Conversation] = Field(default_factory=list)
    direct: list[SessionView] = Field(default_factory=list)


class ConversationCounts(View):
    """How many of the conversations wait for the Director: those whose turn is theirs."""

    director: int


class ReloadedAgent(View):
    """An agent's file read again: `valid` (the version Debussy has), `invalid` (`why`: the agent is then bare), `new` (declared, no
    assignment was born of it yet), `changed` (its file is no longer the version of its latest assignment: the next assignment is born
    of the new one)."""

    id: str
    state: Literal["valid", "invalid", "new", "changed"]
    why: str = ""


class ReloadedBoard(View):
    """A board that did not come up clean: its `file` does not read (`invalid`: it stays on its active definition), its active definition
    no longer reads (`unreadable`), or a file of the folder is no board yet (`unloaded`)."""

    id: str
    state: Literal["invalid", "unreadable", "unloaded"]
    why: str


class Reloaded(View):
    synced: Synced = Field(default_factory=Synced)
    boards: list[ReloadedBoard] = Field(default_factory=list)
    agents: list[ReloadedAgent] = Field(default_factory=list)
    problem: str = ""
    applied: list[Change] = Field(default_factory=list)
    restart: list[Change] = Field(default_factory=list)


def title(i: Instance, text: str, topic: str = "") -> str:
    """The new session's title: the first line of what the Director says, cut to fit, else its subject's, else the instance's name."""
    return opening_title(text) or clipped_title(topic or f"L'instance {i.name}")


STAGE_STEWARD = "stage-steward"
INSTANCE_STEWARD = "instance-steward"
FUNCTIONS = {INSTANCE_STEWARD: "Instance Steward"}

VERIFY_TOPIC = "Vérification après la mise à jour"
VERIFY = "Debussy a redémarré en version {version} (la version d'avant la mise à jour n'est pas gardée : seule celle-ci est connue). Le skill `fix-instance` dit comment vérifier que les boards et leurs cartes sont repartis."


def verify_subject(version: str) -> str:
    """What the check after an update is told, pure: the version that runs (the one before is kept nowhere: card 456), and the skill that says how to check."""
    return VERIFY.format(version=version)


DISCUSSION = "Le Directeur discute avec toi de l'agent « {id} » : ce qu'il fait bien ou mal, ce qu'il faudrait lui changer. {own} La fiche ci-dessous est celle de la naissance de ce fil. Le skill `manage-agent` dit comment mener cette discussion."

OWN_BOARD = "Le board de l'instance : {board}. Une demande d'évolution faite d'ici porte l'origine `{origin}`."
NO_OWN_BOARD = "L'instance n'a pas de board self (aucun `boards/<id>.toml` ne dit `self = true`)."


CONFLICT = """Conflit du brouillon : PR #{pr}

- Pull request : {url}
- Brouillon : {draft}

Résous le conflit en gardant les réglages du Directeur, puis dis ici que le brouillon peut être publié. Ne publie pas, ne fusionne pas. Le skill `fix-instance` dit comment."""


def discussion(agent: str, board: tuple[str, str] | None) -> str:
    """What a discussion about `agent` is told, pure, data only: the agent, the instance's own board `(id, name)` and the origin a request
    from here carries (`agent:<id>`), or that there is none. How to hold it is the skill's (`manage-agent`)."""
    own = OWN_BOARD.format(board=f"`{board[0]}` (« {board[1]} »)", origin=f"agent:{agent}") if board else NO_OWN_BOARD
    return DISCUSSION.format(id=agent, own=own)


def instance_table() -> str:
    """The grammar of the `[instance]` table, drawn from what `kernel.instance.read` accepts: its keys, the form each one takes, and the
    choices it offers. A key `read` accepts that is not said here fails (`KeyError`), so that the two do not drift."""
    said = {
        "id": f"`id` (stable : il nomme le dossier de l'état de l'instance), de la forme `{ID.pattern}`",
        "name": "`name`, ce que montre la console",
        "version": f"`version`, la version de l'instance elle-même, de la forme `{VERSION.pattern}` (X.Y.Z)",
        "channel": f"`channel` (facultatif), {' ou '.join(f'`{c}`' for c in get_args(Channel))} : les tags de Debussy que l'instance prend",
        "icon": "`icon` (facultatif), le chemin relatif d'un fichier du dépôt",
        "product": "`product` (facultatif), le dépôt `owner/name` que l'instance fait avancer",
        "language": f"`language` (facultatif), {' ou '.join(f'`{c}`' for c in get_args(Language))} : la langue de la console pour un navigateur qui n'a rien choisi",
        "steward": "`steward` (facultatif), les agents du poste d'Instance Steward : un agent, une liste, ou des poids `{ ravel = 2, satie = 1 }` ; sans, l'agent `instance-steward`",
        "curtain": "`curtain` (facultatif), la scène du rideau de la console",
    }
    return "\n".join(f"  - {said[k]}" for k in INSTANCE_KEYS)


def brief(i: Instance, runtime: Path, own: str = "") -> str:
    """What the instance's session is told before anything else, its role saying what it is: data only, the instance's folder, its id, its
    Product, whether `pyproject.toml` pins Debussy, where its state lives and its own board when it has one (`own`: its id, ADR 0101). What
    to do with them is the skill `manage-instance`'s."""
    product = i.product or "(aucun : à demander au Directeur)"
    told = f"""L'instance « {i.name} », c'est son dépôt, le dossier où tu travailles ({i.folder}) :
- `{FILE}`, sa définition : `id` « {i.id} » ; son Product : {product}. Sa définition, telle que Debussy la lit : `debussy instance show`. Sa table `[instance]` dit, et n'accepte que :
{instance_table()}
  Qu'elle tourne en instance de dev (Debussy tiré d'un checkout) ou en production n'y est pas : c'est le choix de la machine, gardé dans son registre.
- `pyproject.toml` épingle la version de Debussy qu'elle fait tourner.
- Son état (le registre, les journaux des sessions) vit hors du dépôt, dans {runtime}.

Le skill `manage-instance` dit comment la mettre en place et la modifier."""
    return f"{told}\n\n{OWN_BOARD.format(board=f'`{own}`', origin='instance')}" if own else told


def _at_board(c: BoardConversation) -> Conversation:
    return Conversation(kind=c.kind, board=c.board, board_name=c.board_name, assignment=c.assignment)


class Upkeep:
    def __init__(
        self,
        sessions: Sessions,
        assignments: Assignments,
        instance: Instance | None,
        runtime: Runtime,
        folder: Path,
        *,
        boards: Boards | None = None,
        upstream: Upstream | None = None,
        paused: Callable[[], bool] = lambda: False,
        queue_held: Callable[[], str] = lambda: "",
        closed: Callable[[], Closed | None] = lambda: None,
        quota_queued: Callable[[], int] = lambda: 0,
        clock: Callable[[], str] = now,
    ):
        """`runtime`: the Debussy that runs here, asked to restart and to update; `folder`: its folder, where the instance's state is
        kept."""
        self._sessions, self._agents, self._instance, self._runtime, self._paused = sessions, assignments, instance, runtime, paused
        self._folder, self._queue_held, self._boards = folder, queue_held, boards
        self._closed, self._quota_queued, self._clock = closed, quota_queued, clock
        self._upstream = upstream

    def naming(self) -> AbstractContextManager[None]:
        """A read of the agents' names that `stat`s their files once (`Assignments.naming`): the attention's, which asks them often."""
        return self._agents.naming()

    def unfilled(self) -> list[Unfilled]:
        """The agents that hold posts with no file in the instance, each with its template to pull (what the attention says)."""
        return self._agents.unfilled()

    def conversations(self, caller: Caller = DIRECTOR) -> Conversations:
        """The conversations the Director may take up, in one read from the ledger and the agents' names alone: theirs with any agent
        (`talk`), the working boards' (`Boards.conversations`) and the Instance Steward's own subjects and discussions, its commits left
        out (they are the steward's, never the Director's to answer). Open ones, and those closed for less than `WINDOW_DAYS`: a
        conversation closed is dated by its `hand.since`. Newest first within each kind, no other order is told. With them, the sessions
        a Director started themselves (`_direct`)."""
        today = self._clock()
        recent = [c for c in self._held() if not c.assignment.archived or seconds(c.assignment.hand.since, today) < WINDOW_DAYS * 86400]
        names = self._agents.agent_names({c.about for c in recent if c.about})
        return Conversations(
            conversations=[c.model_copy(update={"about_name": names[c.about]}) if c.about else c for c in recent],
            direct=self._direct(caller, today),
        )

    def conversation_counts(self) -> ConversationCounts:
        """Those of `conversations` that wait for the Director, counted: what the console says of them on every page. The open ones alone are
        read: one closed waits for no one, and an instance closes hundreds."""
        turns = Counter({c.assignment.key: c.assignment.hand.who for c in self._held(archived=False)}.values())
        return ConversationCounts(director=turns["director"])

    def _held(self, archived: bool | None = None) -> list[Conversation]:
        """The conversations a Director may have taken up, however long ago they were closed (`archived=False`: the open ones alone)."""
        talks = [
            Conversation(kind="talk", assignment=a)
            for a in self._agents.list(owner="director", archived=archived, named=False).assignments
            if a.thread == "talk"
        ]
        boards = [_at_board(c) for c in self._boards.conversations(archived)] if self._boards is not None else []
        return [*talks, *boards, *self._own_conversations(archived)]

    def _direct(self, caller: Caller, today: str) -> list[SessionView]:
        """The sessions a Director started that nothing above owns (no agent, board, card nor session), newest first among the last
        `SHOWN`: a named Director's own and the anonymous one's, all of them for the anonymous one. Those over for more than `WINDOW_DAYS` are out."""
        mine = {key(DIRECTOR), key(caller)}
        return [
            s
            for s in self._sessions.find(owner=key(DIRECTOR), archived=None, limit=SHOWN)
            if is_director(s.requester)
            and (not caller.ref or s.requester in mine)
            and (s.busy or seconds(s.archived_at or s.ended_at or s.started_at, today) < WINDOW_DAYS * 86400)
        ]

    def avatars(self) -> list[AvatarView]:
        """The avatars pulled whose image changed in their library (what the attention says, one line each)."""
        return self._upstream.avatars.updates() if self._upstream is not None else []

    def personas(self) -> list[PersonaView]:
        """The personas pulled whose file changed in their library (what the attention says with the avatars', one line each)."""
        return self._upstream.personas.updates() if self._upstream is not None else []

    def miscast(self) -> Miscast:
        """What is wrong in the instance's cast (what the attention says, one line)."""
        return self._agents.miscast()

    def connectors(self) -> ConnectorTroubles:
        """What is wrong with the agents' MCP connectors (what the attention says, a line a kind of problem)."""
        return self._agents.connectors.troubles()

    def state(self) -> UpkeepState:
        sessions = self._sessions.find(owners=subjects, limit=SHOWN) if (subjects := self._subjects()) else []
        st = UpkeepState(
            sessions=sessions,
            speaker=self._agents.persona(sessions[0].owner) if sessions else None,
            phase=self._runtime.phase(),
            paused=self._paused(),
            budget_held=(capacity := self._sessions.capacity()).budget_held,
            budget_recomputed=capacity.budget_recomputed,
            pace_held=capacity.pace_held,
            queue_held=self._queue_held(),
            closed=(closed := self._closed()),
            quota_queued=self._quota_queued() if closed is not None else 0,
        )
        if self._instance is None:
            return st
        st = st.model_copy(update={"steward": self._persona(self._instance)})
        try:
            defined = self._defined(self._instance.folder)
        except DomainError as e:
            return st.model_copy(update={"problem": str(e)})
        return st.model_copy(update={"defined": defined, "changed": defined != self._instance, "changes": changes(self._instance, defined)})

    def reload(self) -> Reloaded:
        """What a restart is not needed for, done and said (see the module's docstring). Nothing is written but what the engine's pass would
        write: the boards' sync; an agent's file is only read."""
        done = Reloaded()
        if self._boards is not None:
            done = done.model_copy(update={"synced": self._boards.sync(), "boards": self._unclean()})
        state = self.state()
        applied = [c for c in state.changes if c.field in HOT]
        if applied and state.defined is not None and self._instance is not None:
            for c in applied:  # the one `Instance` the bricks hold: a file that does not read never gets here, and replaces nothing
                setattr(self._instance, c.field, getattr(state.defined, c.field))
        restart = [c for c in state.changes if c.field not in HOT]
        return done.model_copy(update={"agents": self._reread(), "problem": state.problem, "applied": applied, "restart": restart})

    def orphans(self) -> list[Orphan]:
        """The references that lead nowhere: the boards' (`Boards.orphans`), then `debussy.toml`'s (`[instance] steward`, `[archive] agent`,
        `[priority] boards`) and the cast's (a line whose agent is gone, by its persona). It says, corrects nothing; one that does not read
        is `state`'s to say."""
        found = self._boards.orphans() if self._boards is not None else []
        agents, i = {STEWARD, *self._agents.declared()}, self._instance
        if i is not None:
            try:
                steward = read_post(i.steward or STEWARD, "instance.steward", INSTANCE_STEWARD).agent
            except DomainError:
                steward = STEWARD
            if steward not in agents:
                found.append(Orphan(file=FILE, key="[instance] steward", target=steward))
            if i.archive is not None and i.archive.agent not in agents:
                found.append(Orphan(file=FILE, key="[archive] agent", target=i.archive.agent))
            found += [Orphan(file=FILE, key="[priority] boards", target=b) for b in i.priority.boards if not self._there(b)]
        return found + [Orphan(file="cast.toml", key="cast", target=w) for w in self._agents.miscast().orphans]

    def setup_facts(self) -> dict[str, Any]:
        """What the setup (setup.py) reads of the agents, the cast, the steward's assignments and the boards, as `setup.steps` takes it."""
        i = self._need()
        held = self._agents.answers([self._post(i).agent]).agents[0]
        own, agent = held.state == "here", held.agent or held.word
        played = self._upstream.personas.of([agent])[agent] if own and self._upstream is not None else None
        steward = self._steward_assignment()
        owned = self._agents.list(owner=steward.key, archived=None, named=False).assignments if steward is not None else []
        asked = next((a for a in owned if a.thread == SETUP_THREAD), None)
        boards = self._boards.list().boards if self._boards is not None else []
        mine = self._own()
        return {
            "steward_own": own,
            "persona": played.word if played is not None else "",
            "plays": "" if steward is None else "own" if steward.role == agent else "core",
            "proposal": (asked.current.id if asked.current is not None else asked.key) if asked is not None else "",
            "boards": sum(b.id != mine for b in boards),
            "agents": sum(id != agent for id in self._agents.filed()),
        }

    def _steward_assignment(self) -> AssignmentView | None:
        i = self._need()
        return self._agents.owned_by([f"instance:{i.id}"])[f"instance:{i.id}"].assignment(name=STEWARD)

    def _there(self, board: str) -> bool:
        try:
            return self._boards is not None and bool(self._boards.get(board))
        except DomainError:
            return False

    def _own(self) -> str:
        """The id of the instance's own board, empty when it has none (or no Board to ask)."""
        return self._boards.own() if self._boards is not None else ""

    def start(
        self,
        text: str,
        caller: Caller = DIRECTOR,
        *,
        subject: str = "",
        topic: str = "",
        thread: str = "steward",
        files: Sequence[Attachment] = (),
    ) -> Told:
        """A new subject of the instance: a new conversation of its steward, played by the steward's agent; `subject`: what it is about,
        told after the brief and before the text (the shortcuts'), and `topic`, its title when the text says none; `files`: attached to
        the first message (ADR 0043); `thread`: what it holds (the setup's, ADR 0117, `setup`)."""
        i, text = self._need(), text.strip()
        steward = self._steward(i, caller)
        told = "\n\n---\n\n".join(part for part in (brief(i, self._folder, self._own()), subject) if part)
        born = Birth(role=steward.role, owner=steward.key, title=title(i, text, topic), cwd=str(i.folder), brief=told, thread=thread)
        return self._agents.tell(AgentConversation(text=text, at=born, new=True, director_only=False, files=list(files)), caller)

    def discuss(
        self,
        agent: str,
        text: str,
        caller: Caller = DIRECTOR,
        *,
        conversation: str = "",
        new: bool = False,
        files: Sequence[Attachment] = (),
    ) -> Told:
        """A message from the Director to the instance's steward, about the agent `agent`, in one of its conversations: the thread
        `about:<id>`, named `agent-<id>`, `agent-<id>.2`…, the one named (woken even archived: NOT_FOUND `CONVERSATION`), a new one if
        `new`, else the newest not archived. A thread is born told the brief of the instance, then the agent's fiche and what the discussion
        is for. The Director's act alone, refused while Debussy is paused (Agent's refusals); NOT_FOUND `UNKNOWN` for an agent nobody
        declares or plays."""
        i = self._need()
        detail = self._agents.agent(agent)
        steward = self._steward(i, caller)
        own = self._own()
        board = (own, self._boards.rules(own).name) if own and self._boards is not None else None
        told = "\n\n---\n\n".join(
            (
                brief(i, self._folder),
                discussion(agent, board),
                agent_fiche(detail, self._agents.trace.assignments(agent, "own", limit=10).assignments),
            )
        )
        born = Birth(
            role=steward.role,
            owner=steward.key,
            title=clipped_title(f"À propos de {detail.agent.name or agent}"),
            cwd=str(i.folder),
            brief=told,
            thread=f"about:{agent}",
        )
        return self._agents.tell(AgentConversation(text=text, at=born, conversation=conversation, new=new, files=list(files)), caller)

    def verify(self) -> Told:
        """The check after an update: a subject of the steward, started by the Director's own act (the update they asked)."""
        return self.start("", DIRECTOR, subject=verify_subject(self._runtime.about().debussy), topic=VERIFY_TOPIC)

    def resolve(self, url: str, draft: Path) -> Told | None:
        """A conflict of the draft told to the steward, on the subject of its pull request (`conflict-<number>`); None when it is already at
        it (its turn is the agent's, or a run of it waits in line)."""
        i, caller = self._need(), engine("instance")
        steward = self._steward(i, caller)
        text = CONFLICT.format(pr=pr(url), url=url, draft=draft)
        born = Birth(role=steward.role, owner=steward.key, title=title(i, text), cwd=str(i.folder), thread="conflict")
        subject = self._agents.birth(f"conflict-{pr(url)}", born, caller)
        if subject.hand.who in ("agent", "queued"):
            return None
        return self._agents.tell(AssignmentTell(name=subject.key, text=text), caller)

    def restart(self, caller: Caller = DIRECTOR) -> Restart:
        i = self._need()
        if caller.kind == "session" and not self._is_instance_session(caller.ref):
            raise refused("NOT_YOURS", "seuls le Directeur et la session de l'instance redémarrent Debussy")
        self._defined(i.folder)  # INVALID while the file does not read: fix it first
        return self._runtime.restart()

    def may_update(self, caller: Caller) -> None:
        """What an update asks first: the Director's alone, and a definition that reads (the restart after it would keep the former one)."""
        i = self._need()
        if caller.kind == "session":
            raise refused("DIRECTOR_ONLY", "seul le Directeur met Debussy à jour")
        self._defined(i.folder)

    def posts(self) -> list[AgentPost]:
        """The Instance Steward's post in the definition Debussy runs with, its agent, and
        whether it is on duty: the agent of the instance's steward, while it is not archived (ADR 0042). What the Agent brick shows of the
        organisation; a post that does not read shows none (the agents' files are read)."""
        if self._instance is None:
            return []
        try:
            post = self._post(self._instance)
        except DomainError:
            return []
        i = self._instance
        requests = self._requests() if self._boards is not None else ""
        steward = self._agents.owned_by([f"instance:{i.id}"])[f"instance:{i.id}"].assignment(name=STEWARD)
        duty = steward.role if steward is not None and not steward.archived else ""
        return [
            AgentPost(
                agent=post.agent,
                scope=f"instance:{i.id}",
                scope_name=i.name,
                post="",
                function=post.function,
                on_duty=post.agent == duty,
                requests=requests,
            )
        ]

    def _requests(self) -> str:
        """The board that holds the Instance Steward's requests: the instance's own board when it has one (ADR 0101), else the board of
        post whose `for` names it; empty when there is none yet."""
        assert self._boards is not None
        if own := self._boards.own():
            return own
        return next((b.id for b in self._boards.list().boards if self._boards.addressee(b.id) == ("instance", "")), "")

    def _unclean(self) -> list[ReloadedBoard]:
        """The boards whose file does not read, or whose active definition no longer does, and the files that are no board yet."""
        assert self._boards is not None
        listing = self._boards.list()
        found = [ReloadedBoard(id=u.id, state="unloaded", why=u.problem) for u in listing.unloaded]
        for b in listing.boards:
            if b.problem:
                found.append(ReloadedBoard(id=b.id, state="unreadable", why=b.problem))
            elif (f := self._boards.file(b.id)).status == "invalid":
                found.append(ReloadedBoard(id=b.id, state="invalid", why=f.problem))
        return found

    def _reread(self) -> list[ReloadedAgent]:
        """Each agent the instance's files declare, read again: a file that does not read, one nothing was born of, one that is no longer
        the version of the latest assignment."""
        found: list[ReloadedAgent] = []
        for a in self._agents.agents().agents:
            if a.error:
                found.append(ReloadedAgent(id=a.id, state="invalid", why=a.error))
            elif "instance" in a.declared_by:
                versions = self._agents.agent(a.id).versions
                state: Literal["valid", "new", "changed"] = "new" if not versions else "valid" if versions[0].declared else "changed"
                found.append(ReloadedAgent(id=a.id, state=state))
        return found

    def _defined(self, folder: Path) -> Instance:
        """The definition as its file says it now, its Instance Steward's post and its archivist read and checked; INVALID when one does not."""
        defined = read(folder)
        self._post(defined)
        self._archivist(defined)
        return defined

    def _archivist(self, i: Instance) -> None:
        """`[archive] agent` is an agent the instance or the core declares: the archivist holds the Stage Steward's post at the final
        states (ADR 0055); one nobody declares would never archive a card, with nothing to say so. INVALID saying so, as the Instance
        Steward's post does."""
        if i.archive is None:
            return
        try:
            read_post(i.archive.agent, "archive.agent", STAGE_STEWARD, self._agents.declared())
        except DomainError as e:
            raise invalid("BAD_INSTANCE", f"{i.folder / FILE} : {e.why}") from None

    def _post(self, i: Instance) -> Post:
        """The Instance Steward's post of `i` (`[instance] steward`; `instance-steward` when unwritten), in the grammar of a board's
        post, its agents declared by the instance or the core; INVALID saying why, as a board, at the key the file says."""
        try:
            return read_post(i.steward or STEWARD, "instance.steward", INSTANCE_STEWARD, [STEWARD, *self._agents.declared()])
        except DomainError as e:
            raise invalid("BAD_INSTANCE", f"{i.folder / FILE} : {e.why}") from None

    def _persona(self, i: Instance) -> AgentPersona | None:
        try:
            agent = self._post(i).agent
        except DomainError:
            return None
        return self._agents.agent_personas([agent])[agent]

    def _steward(self, i: Instance, caller: Caller) -> AssignmentView:
        """The instance's steward, born once: its agent drawn when it is born (from the instance's post); once born, it keeps its own."""
        born = Birth(
            role=self._post(i).agent,
            owner=f"instance:{i.id}",
            title=clipped_title(f"Steward de l'instance {i.name}"),
            cwd=str(i.folder),
        )
        return self._agents.birth(STEWARD, born, caller)

    def _need(self) -> Instance:
        if self._instance is None:
            raise not_found("NO_INSTANCE", "Debussy tourne nu : aucune instance n'est définie (debussy.toml)")
        return self._instance

    def _subjects(self) -> list[str]:
        """The keys of the assignments the instance's steward owns, archived ones too: its conversations and its former subjects."""
        if self._instance is None:
            return []
        steward = self._agents.owned_by([f"instance:{self._instance.id}"])[f"instance:{self._instance.id}"].assignment(name=STEWARD)
        return [a.key for a in self._agents.list(owner=steward.key, archived=None, named=False).assignments] if steward is not None else []

    def _own_conversations(self, archived: bool | None = None) -> list[Conversation]:
        """The conversations of the Instance Steward: `about:<agent>` its discussions, any other its subjects (those born before the
        threads too)."""
        if self._instance is None:
            return []
        steward = self._agents.owned_by([f"instance:{self._instance.id}"])[f"instance:{self._instance.id}"].assignment(name=STEWARD)
        if steward is None:
            return []
        owned = self._agents.list(owner=steward.key, archived=archived, named=False).assignments
        return [
            Conversation(kind="about", about=a.thread.removeprefix("about:"), assignment=a)
            if a.thread.startswith("about:")
            else Conversation(kind="instance", assignment=a)
            for a in owned
        ]

    def _is_instance_session(self, ref: str) -> bool:
        try:
            return self._sessions.get(ref).session.owner in self._subjects()
        except DomainError:
            return False
