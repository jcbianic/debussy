"""upkeep: the instance kept from the console (ADR 0015), behind `Keeper.state`, `start` and `restart`. It acts on the instance through
the Agent and Session bricks' interfaces and the instance's state, and owns no table.

Three acts, one read:

    upkeep = Upkeep(sessions, assignments, definition, runtime, folder, paused=settings.paused)
    upkeep.state()              UpkeepState: the instance's sessions (newest first), the definition as its `debussy.toml` says it now
                                (`defined`, or `problem` when it does not read), whether it differs from the one Debussy runs with
                                (`changed`) and in which fields (`changes`), where the runtime's restart and update cycle is (`phase`),
                                and whether Debussy is paused (`paused`). `Keeper.state` adds the
                                Product's last check and what waits for the Director (`attention`)
    upkeep.start(text, caller, subject=, topic=)
                                a new subject: a new conversation of the instance's steward (ADR 0050, amended for card 118), played by
                                its agent, in the instance's folder, its first session told the brief (`brief`: what the instance is made
                                of, what to set up, how to restart), then what the subject is about when the caller says it (its shortcuts:
                                shortcuts.py), followed by the text, which may be empty. The Director then speaks to it on its session
                                page. The steward, `instance:<id>` its owner, is born once, with the first subject, with no session of
                                its own yet, and stays the owner of every conversation
    upkeep.discuss(agent, text, caller, conversation=, new=)
                                the Director's thread with the steward about an agent: a conversation of the thread `about:<agent>`,
                                found and named by Agent (`agent-<id>`), born told the agent's fiche
    upkeep.commit(agent, path, message, caller)
                                the Instance Steward asked to commit a file the Director wrote, that file alone, on the thread `commit:<agent>`
    upkeep.verify()             after an update that went through: a subject of the steward, topic `VERIFY_TOPIC`, told to check that the
                                boards and their cards came up whole (`VERIFY`), for the Director to read what it found
    upkeep.restart(caller)      ask the `debussy start` that runs to restart (the gateway and the console), so that it reads the
                                definition again: asked of the runtime (ADR 0064), whose cycle `debussy start` watches. Refused to a
                                session other than the instance's; invalid while the definition does not read (the restart would
                                come back with the former one)
    upkeep.update(caller, version)
                                ask the `debussy start` that runs to update Debussy, then restart on the new code, through the
                                runtime: a checkout by its commits, an installed Debussy to `version` (default: the newest its channel
                                offers; refused with no pin, or up to date). The Director's act alone (ADR 0015 D7): refused to every
                                session, the instance's too

    upkeep.reload()             what Debussy can take up without a restart, done now and said: the boards' folder read into the ledger
                                (`Boards.sync`, which the engine's pass does every few seconds), the agents' files read again (each
                                one's state against what Debussy has: valid, invalid with why, new, changed), the boards whose file or
                                active definition does not read (reported, nothing broken: an invalid definition never replaces the
                                active one), the `[instance]` fields that apply at once (`HOT`: name, version, icon, language) applied, and what still needs a
                                restart (`debussy.toml`: `changes`)

How the cycle goes, and the files it is made of, is the runtime's.

The instance's sessions are the sessions not archived of the assignments its steward owns, its subjects' (those born before, of role `instance`, included): the right to restart goes with them. They may edit
the instance's repository (the instance "may edit itself", docs/GLOSSARY.md), never its state, which changes only through Debussy."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Literal

from pydantic import Field

from debussy.account import Closed
from debussy.agent import (
    AgentPost,
    Assignments,
    AssignmentView,
    Attachment,
    AvatarView,
    Birth,
    ConnectorTroubles,
    Miscast,
    PersonaView,
    Unfilled,
    agent_fiche,
)
from debussy.board import BoardConversation, Boards, Synced, read_post
from debussy.cycle import Post
from debussy.ids import Ids
from debussy.instance import rekey
from debussy.instance.attention import HOT, Attention, Change, changes
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now, seconds
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.instance import FILE, Instance, read
from debussy.kernel.text import clipped_title, opening_title
from debussy.kernel.views import View
from debussy.runtime import Phase, Restart, Runtime
from debussy.session import Sessions, SessionView, Told

STEWARD = "instance-steward"  # the role of the instance's steward, and its name
SHOWN = 50  # the instance's sessions a state lists, newest first


class UpkeepState(View):
    sessions: list[SessionView] = Field(default_factory=list)  # the instance's sessions not archived, newest first
    defined: Instance | None = None  # the definition as its file says it now; None: no instance, or a file that does not read
    problem: str = ""  # why the file does not read
    changed: bool = False  # the file says something else than the definition Debussy runs with: a restart applies it
    changes: list[Change] = Field(default_factory=list)  # the fields that differ
    phase: Phase = Field(
        default_factory=Phase
    )  # where the restart and update cycle is (asked, going, done, failed), and how the last one went
    paused: bool = False  # <runtime>/PAUSE: nothing new starts
    budget_held: bool = False  # the sessions' budget is reached: what would start waits (`Sessions.capacity`)
    budget_recomputed: bool = False  # the budget still counts what a migration recomputed (`Sessions.capacity`)
    pace_held: str = ""  # why the quota's pace holds what would start, in words (`Sessions.capacity`); empty: it holds nothing
    closed: Closed | None = None  # the quota is closed (`Accounts.quota`, handed by `build.py`): a refused window has not started again
    quota_queued: int = (
        0  # how many cards wait in line for the closed quota (`Cards.quota_queued`, handed by `build.py`); 0 while it is open
    )
    queue_held: str = (
        ""  # why the machine holds the line of long commands, in words (`Queue.held`, handed by `build.py`); empty: it holds none
    )
    ledger: int = 0  # the schema version of the ledger's file now (`Runtime.about`); another Debussy may have migrated it
    reads: int = 0  # the schema version this code reads up to
    attention: list[Attention] = Field(default_factory=list)  # what waits for the Director, the most pressing first (`Keeper.state`)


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
    conversations: list[Conversation] = Field(default_factory=list)


class Rekeyed(View):
    """What the step that gives the boards and the agents their emitted ids did (ADR 0076): how many files it renamed, how many sessions it
    archived, the folders of the runtime it renamed, the mentions of an old id it found in the instance's texts (`<runtime>/rekey.md`
    lists them), and whether `debussy.toml` changed (`restart`: a restart applies it)."""

    boards: int = 0
    agents: int = 0
    archived: int = 0
    folders: int = 0
    mentions: int = 0
    restart: bool = False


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
    synced: Synced = Field(default_factory=Synced)  # the boards registered, adopted, and the reliefs made, by this reload
    boards: list[ReloadedBoard] = Field(default_factory=list)
    agents: list[ReloadedAgent] = Field(default_factory=list)
    problem: str = ""  # why `debussy.toml` does not read: the running definition stays
    applied: list[Change] = Field(default_factory=list)  # what `debussy.toml` said that this reload applied at once (`HOT`)
    restart: list[Change] = Field(default_factory=list)  # what `debussy.toml` says that only a restart applies


def title(i: Instance, text: str, topic: str = "") -> str:
    """The new session's title: the first line of what the Director says, cut to fit, else its subject's, else the instance's name."""
    return opening_title(text) or clipped_title(topic or f"L'instance {i.name}")


STAGE_STEWARD = "stage-steward"  # the post the archivist holds at the final states
INSTANCE_STEWARD = "instance-steward"  # the post the instance gives, its steward's (ADR 0042, 0074)
FUNCTIONS = {INSTANCE_STEWARD: "Instance Steward"}  # the posts the instance gives, an agent's function among them, with its label

VERIFY_TOPIC = "Vérification après la mise à jour"
VERIFY = """Debussy vient d'être mis à jour et il a redémarré sur le nouveau code. Certains déploiements cassent les boards : vérifie que tout est reparti, avant que le Directeur ne s'en aperçoive.

1. `debussy instance show` : la version de Debussy qui tourne, et la définition de l'instance.
2. `debussy board list`, puis pour chaque board `debussy board show --id <id>` : sa définition se lit-elle, son steward répond-il, son clone est-il là ? `debussy board sync` relit les boards et le dit s'il en trouve un qui casse.
3. `debussy card list` et `debussy card awaiting` : les cartes sont-elles là, dans des états que leur board connaît, aucune bloquée par la mise à jour ?
4. `debussy session list` : aucune session en erreur depuis le redémarrage.

Ne corrige rien dans l'état de Debussy. Si la définition de l'instance ou un board en est la cause, corrige son fichier et dis-le. Conclus en une ligne par board : « ok », ou ce qui casse et ce que le Directeur doit décider. Aucun board : dis-le simplement."""


DISCUSSION = """Le Directeur discute avec toi de l'agent « {id} » : ce qu'il fait bien ou mal, ce qu'il faudrait lui changer. Tu ne modifies rien : ni `agents/{id}.toml`, ni un autre fichier du dépôt. {evolution} La fiche ci-dessous est celle de la naissance de ce fil : relis l'agent, au pointeur qui la clôt, avant de conclure."""

EVOLUTION = "Une évolution décidée avec le Directeur devient une carte du board « {name} » (`{board}`), demandée par `card request --from agent:{id}` et énoncée avec le diff voulu de `agents/{id}.toml` ; elle sera exécutée plus tard, pas par toi."
NO_OWN_BOARD = "L'instance n'a pas de board self (aucun `boards/<id>.toml` ne dit `self = true`) : une évolution décidée avec le Directeur ne peut pas encore devenir une carte ; énonce-la au Directeur avec le diff voulu de `agents/{id}.toml`."


def discussion(agent: str, board: tuple[str, str] | None) -> str:
    """What a discussion about `agent` is for, pure: an evolution becomes a card of the instance's own board `(id, name)`, or, with none, is
    said to the Director."""
    said = EVOLUTION.format(id=agent, board=board[0], name=board[1]) if board else NO_OWN_BOARD.format(id=agent)
    return DISCUSSION.format(id=agent, evolution=said)


OWN_BOARD = "Le board de l'instance : `{board}`. Une demande d'évolution faite d'ici porte l'origine `instance`."


def brief(i: Instance, runtime: Path, own: str = "") -> str:
    """What the instance's session is told before anything else, its role saying what it is: what it works on, what to set up, what not
    to touch, how to restart, and the instance's own board when it has one (`own`: its id, ADR 0101)."""
    product = i.product or "(aucun : à demander au Directeur)"
    told = f"""L'instance « {i.name} », c'est son dépôt, le dossier où tu travailles ({i.folder}) :
- `{FILE}`, sa définition, table `[instance]` (et, facultatives, ses tables `[shortcuts]` : les raccourcis clavier de la console qu'elle choisit, appliqués sans redémarrage) : `id` (« {i.id} », stable : il nomme le dossier de son état, ne le change pas), `name` (ce que montre la console), `version` (X.Y.Z, la version de l'instance elle-même), `icon` (facultatif : le chemin relatif d'un fichier du dépôt), `language` (facultatif : `fr`, par défaut, ou `en` : la langue de la console pour un navigateur qui n'a rien choisi), `product` (le Product, le dépôt `owner/name` que l'instance fait avancer ; aujourd'hui : {product}), `steward` (facultatif : les agents de son poste d'Instance Steward, le poste `instance-steward` : un agent, une liste, ou des poids `{{ ravel = 2, satie = 1 }}` ; sans : l'agent `instance-steward`, générique tant que l'instance n'a pas tiré son template). Qu'elle tourne en instance de dev (Debussy tiré d'un checkout, mis à jour par ses commits) ou en production n'y est pas : c'est le choix de chaque machine, gardé dans son registre (`debussy instance show` le dit) et que seul le Directeur change.
- `pyproject.toml` : la version de Debussy qu'elle fait tourner, épinglée par un tag (une instance de dev : le checkout de Debussy). N'y touche pas : mettre Debussy à jour est un acte du Directeur.
- `README.md` (ce qu'est l'instance, pour un humain) et `CLAUDE.md` (pour les sessions qui y travailleront) : à écrire s'ils manquent.
Son état (le registre, les journaux des sessions) vit hors du dépôt, dans {runtime} : n'y touche jamais, il ne change que par la commande `debussy`.

Pour la mettre en place :
1. Lis sa définition (`debussy instance show`) et dis au Directeur ce qui manque ou paraît faux ; ne devine pas ce qu'il n'a pas dit.
2. Vérifie que le Product est accessible et dis ce qui bloque.
3. Écris ou complète `README.md` et `CLAUDE.md`.

Un changement de `{FILE}` ne prend effet qu'au redémarrage de Debussy (sauf ses tables `[shortcuts]`, que la console relit seule). Après l'avoir vérifié (`debussy instance show` relit le fichier, et refuse un fichier faux), redémarre-le avec `debussy instance restart`, ou dis au Directeur qu'il peut le faire depuis la console : la passerelle et la console reviennent en quelques secondes, et ta session continue."""
    return f"{told}\n\n{OWN_BOARD.format(board=own)}" if own else told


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
        ids: Ids | None = None,
        paused: Callable[[], bool] = lambda: False,
        queue_held: Callable[[], str] = lambda: "",
        closed: Callable[[], Closed | None] = lambda: None,
        quota_queued: Callable[[], int] = lambda: 0,
        clock: Callable[[], str] = now,
    ):
        """`runtime`: the Debussy that runs here, asked to restart and to update; `folder`: its folder, where the instance's state is
        kept."""
        self._sessions, self._agents, self._instance, self._runtime, self._paused = sessions, assignments, instance, runtime, paused
        self._folder, self._queue_held, self._boards, self._ids = folder, queue_held, boards, ids
        self._closed, self._quota_queued, self._clock = closed, quota_queued, clock

    def unfilled(self) -> list[Unfilled]:
        """The agents that hold posts with no file in the instance, each with its template to pull (what the attention says)."""
        return self._agents.unfilled()

    def conversations(self) -> Conversations:
        """The conversations the Director may take up, in one read from the ledger and the agents' names alone: theirs with any agent
        (`talk`), the working boards' (`Boards.conversations`) and the Instance Steward's own subjects and discussions, its commits left
        out (they are the steward's, never the Director's to answer). Open ones, and those closed for less than `WINDOW_DAYS`: a
        conversation closed is dated by its `hand.since`. Newest first within each kind, no other order is told."""
        talks = [
            Conversation(kind="talk", assignment=a)
            for a in self._agents.list(owner="director", archived=None, named=False).assignments
            if a.thread == "talk"
        ]
        boards = [_at_board(c) for c in self._boards.conversations()] if self._boards is not None else []
        found = [*talks, *boards, *self._own_conversations()]
        today = self._clock()
        recent = [c for c in found if not c.assignment.archived or seconds(c.assignment.hand.since, today) < WINDOW_DAYS * 86400]
        names = self._agents.agent_names({c.about for c in recent if c.about})
        return Conversations(conversations=[c.model_copy(update={"about_name": names[c.about]}) if c.about else c for c in recent])

    def avatars(self) -> list[AvatarView]:
        """The avatars pulled whose image changed in their library (what the attention says, one line each)."""
        return self._agents.avatars.updates()

    def personas(self) -> list[PersonaView]:
        """The personas pulled whose file changed in their library (what the attention says with the avatars', one line each)."""
        return self._agents.personas.updates()

    def miscast(self) -> Miscast:
        """What is wrong in the instance's cast (what the attention says, one line)."""
        return self._agents.miscast()

    def connectors(self) -> ConnectorTroubles:
        """What is wrong with the agents' MCP connectors (what the attention says, a line a kind of problem)."""
        return self._agents.connector_troubles()

    def state(self) -> UpkeepState:
        st = UpkeepState(
            sessions=self._sessions.find(owners=subjects, limit=SHOWN) if (subjects := self._subjects()) else [],  # no owners asks for all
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
        try:
            defined = self._defined(self._instance.folder)
        except DomainError as e:
            return st.model_copy(update={"problem": str(e)})
        return st.model_copy(update={"defined": defined, "changed": defined != self._instance, "changes": changes(self._instance, defined)})

    def rekey(self) -> Rekeyed:
        """The one migration that gives the boards and the agents emitted ids, past the ledger (ADR 0076): it runs only while the ledger holds
        the correspondence (`id_rekey`) and empties it last, so that a step that stopped is done again whole, and changes nothing the second
        time. The agents' files, then the boards' (they cite the agents'), `debussy.toml`; the sessions that keep an old id archived (the
        stewards', the stage and task stewards', the talks and discussions: every assignment that holds a thread; the card handlers stay);
        the runtime's folders; `<runtime>/rekey.md`. `restart`: `debussy.toml` changed, and only a restart applies it."""
        if self._ids is None or not (found := self._ids.rekeyed()):
            return Rekeyed()
        boards, drawn = found.get("board", {}), found.get("agent", {})
        files = self._agents.rekey(drawn)  # the files that moved, and the ids emitted for the ones the ledger never cited
        agents = {**drawn, **files}
        renamed = len(self._boards.rekey(boards, files)) if self._boards is not None else 0
        restart = False
        if self._instance is not None:
            path = self._instance.folder / FILE
            text = path.read_text(encoding="utf-8")
            if (said := rekey.translated(text, boards, files)) != text:
                path.write_text(said, encoding="utf-8")
                restart = True
        held = [a.key for a in self._agents.list(archived=False, named=False).assignments if a.thread]
        archived = self._agents.retire(held, reason="ids émis (ADR 0076) : cette session garde un ancien id en mémoire") if held else 0
        moves = rekey.moved(self._folder, files)
        listed = rekey.mentions(self._instance.folder, boards, agents) if self._instance is not None else []
        self._folder.mkdir(parents=True, exist_ok=True)
        (self._folder / "rekey.md").write_text(rekey.report(boards, agents, listed, moves), encoding="utf-8")
        self._ids.settle()
        return Rekeyed(boards=renamed, agents=len(files), archived=archived, folders=len(moves), mentions=len(listed), restart=restart)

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

    def _own(self) -> str:
        """The id of the instance's own board, empty when it has none (or no Board to ask)."""
        return self._boards.own() if self._boards is not None else ""

    def start(self, text: str, caller: Caller = DIRECTOR, *, subject: str = "", topic: str = "", files: Sequence[Attachment] = ()) -> Told:
        """A new subject of the instance: a new conversation of its steward, played by the steward's agent; `subject`: what it is about,
        told after the brief and before the text (the shortcuts'), and `topic`, its title when the text says none; `files`: attached to
        the first message (ADR 0043)."""
        i, text = self._need(), text.strip()
        steward = self._steward(i, caller)
        told = "\n\n---\n\n".join(part for part in (brief(i, self._folder, self._own()), subject) if part)
        born = Birth(role=steward.role, owner=steward.key, title=title(i, text, topic), cwd=str(i.folder), brief=told, thread="steward")
        return self._agents.converse("", text, caller, at=born, new=True, director_only=False, files=files)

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
        detail = self._agents.agent(agent)  # NOT_FOUND `UNKNOWN`
        steward = self._steward(i, caller)
        own = self._own()
        board = (own, self._boards.rules(own).name) if own and self._boards is not None else None
        told = "\n\n---\n\n".join(
            (
                brief(i, self._folder, self._own()),
                discussion(agent, board),
                agent_fiche(detail, self._agents.agent_assignments(agent, "own", limit=10).assignments),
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
        return self._agents.converse("", text, caller, at=born, conversation=conversation, new=new, files=files)

    def commit(self, agent: str, path: str, message: str, caller: Caller = DIRECTOR) -> Told:
        """The Director has written the file `path` of the instance (an agent's): the steward is asked to commit that file alone, with
        `message`, in the conversation of the thread `commit:<agent>`, named by Agent (`commit-<id>`…), one per file, found again by a retry,
        which adds a message to it. The message carries the path and the message, never a command (the template says how). Not the
        Director's act: the one who wrote the file asks, so the steward's refusals (the pause, an archived agent) are Agent's and the caller's."""
        i = self._need()
        steward = self._steward(i, caller)
        text = f"Commit demandé pour le fichier `{path}`, ce fichier seul.\n\nMessage du commit :\n\n````\n{message}\n````"
        born = Birth(
            role=steward.role,
            owner=steward.key,
            title=clipped_title(f"Commit de {path}"),
            cwd=str(i.folder),
            brief=brief(i, self._folder, self._own()),
            thread=f"commit:{agent}",
        )
        return self._agents.converse("", text, caller, at=born, director_only=False)

    def verify(self) -> Told:
        """The check after an update: a subject of the steward, started by the Director's own act (the update they asked)."""
        return self.start("", DIRECTOR, subject=VERIFY, topic=VERIFY_TOPIC)

    def restart(self, caller: Caller = DIRECTOR) -> Restart:
        i = self._need()
        if caller.kind == "session" and not self._is_instance_session(caller.ref):
            raise refused("NOT_YOURS", "seuls le Directeur et la session de l'instance redémarrent Debussy")
        self._defined(i.folder)  # INVALID while the file does not read: fix it first
        return self._runtime.restart()

    def update(self, caller: Caller = DIRECTOR, version: str | None = None) -> Restart:
        i = self._need()
        if caller.kind == "session":
            raise refused("DIRECTOR_ONLY", "seul le Directeur met Debussy à jour")
        self._defined(i.folder)  # INVALID while the file does not read: the restart after the update would keep the former one
        return self._runtime.update(version)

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
        steward = self._agents.owned(f"instance:{i.id}").assignment(name=STEWARD)
        duty = steward.role if steward is not None and not steward.archived else ""
        return [
            AgentPost(
                agent=post.agent,
                scope=f"instance:{i.id}",
                scope_name=i.name,
                post="Instance Steward",
                function=post.function,
                on_duty=post.agent == duty,
                requests=requests,
            )
        ]

    # ------------------------------------------------------------------------------------------------------------------ internals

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
        """The Instance Steward's post of `i` (`[instance] steward`, or its former `master`; `instance-steward` when unwritten), in the grammar
        of a board's post, its agents declared by the instance or the core; INVALID saying why, as a board, at the key the file says."""
        key = "master" if any(f.place == "instance.master" for f in i.former) else "steward"
        try:
            return read_post(i.steward or STEWARD, f"instance.{key}", INSTANCE_STEWARD, [STEWARD, *self._agents.declared()])
        except DomainError as e:
            raise invalid("BAD_INSTANCE", f"{i.folder / FILE} : {e.why}") from None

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
        steward = self._agents.owned(f"instance:{self._instance.id}").assignment(name=STEWARD)
        return [a.key for a in self._agents.list(owner=steward.key, archived=None, named=False).assignments] if steward is not None else []

    def _own_conversations(self) -> list[Conversation]:
        """The conversations of the Instance Steward: `about:<agent>` its discussions, any other its subjects (those born before the
        threads too), `commit:<agent>` none."""
        if self._instance is None:
            return []
        steward = self._agents.owned(f"instance:{self._instance.id}").assignment(name=STEWARD)
        if steward is None:
            return []
        owned = self._agents.list(owner=steward.key, archived=None, named=False).assignments
        return [
            Conversation(kind="about", about=a.thread.removeprefix("about:"), assignment=a)
            if a.thread.startswith("about:")
            else Conversation(kind="instance", assignment=a)
            for a in owned
            if not a.thread.startswith("commit:")
        ]

    def _is_instance_session(self, ref: str) -> bool:
        try:
            return self._sessions.get(ref).session.owner in self._subjects()
        except DomainError:
            return False
