"""service: `Keeper`, the instance as Debussy acts on it from its edges. One object for the console, the gateway and the CLI; behind
it, its upkeep (`upkeep`: its session, who may restart and update it); what runs on this host is the runtime's, which it reads
(`debussy.runtime`, ADR 0064).

    about()             which Debussy runs (the runtime's: its version, the checkout it runs from and its commit, the mode here;
                        whether the console may update it), for which instance (None: bare), its state's folder; and how its
                        extensions loaded (ADR 0057)
    state()             the instance's sessions, the definition as its file says it now and what a restart would
                        change, a restart asked and how the last one went, the pause, and what waits for the
                        Director (`attention`, computed from all of it and the last update check: nothing here touches the network)
    curtain()           the scene of the waiting screen the instance declares (`curtain`), read at each ask, checked and rewritten (curtain.py)
    repository(fresh)   where the instance's folder stands against its followed branch (repository.py); `fresh` fetches first
    stamp()             where the instance's files `state`, `draft` and the boards' list read stand, by `stat` alone, no process: the root's
                        `*.toml` (`debussy.toml`, `library.toml`, `cast.toml`, `mcp.toml`), the definition's folders (their entries), the
                        personas, the pause, the runtime's cycle, the draft; what `build.py` adds to the ledger's mark, so that the console reads
                        them again when they move, as it does a read of the ledger (ADR 0087, amended)
    icon()              the file of the instance's icon (`icon` in its definition), inside its folder
    favicon()           the favicon drawn from that icon (an SVG: the icon on a white tile)
    set_icon(content)   the Director's new icon, from the console: written over the declared one when of the same kind, else beside
                        it (or `icon.<kind>` when none is declared) and named in `debussy.toml`, which a restart then applies
    set_name(name)      the instance's new name, written in `debussy.toml` (its `id` stays): what the console shows after a restart
    palettes(), preview_palette(word, source), pull_palette(word, source, version, caller)
                        the kind `palette` of the library, data only (ADR 0093, D3): see copied.py
    styles(), preview_style(word, source), pull_style(word, source, version, caller)
                        the kind `style` of the library, data only (ADR 0093, D12): the same mechanism, the grammar of style.py
    setup()             where the instance stands in its setup: seven steps worked out from what exists, `next`, and whether the console shows
                        the region (setup.py, ADR 0117)
    start(text, caller) a new session of the instance, its first message the brief and the text
    posts()             the Instance Steward's post, each agent that holds it, its weight, its share and the one on duty (ADR 0042):
                        what the Organisation and an agent's page show
    artifacts_first()   the artifact types the instance's `[artifacts] first` puts first on every board, as its file says them now, or why it does not
                        read (`ArtifactsFirst`, card 556; read at each ask: no restart; none when Debussy runs bare)
    shortcuts()         the console's shortcuts the instance chooses, as its file says them now (read at each ask: no restart)
    set_shortcuts(chosen)
                        the Director's shortcuts, written in `debussy.toml` (its `[shortcuts]` tables), as the file now says them
    start_shortcuts(text, commands, caller)
                        a new session of the instance on its shortcuts: told their grammar, the console's commands and their keys
    start_setup(text, caller, files)
                        the steward's proposal for a new instance: a subject on the thread `setup`, told the Product, the sources and the
                        steps' states, and pointed to the skill `onboard-instance` (ADR 0117); NOT_FOUND `NO_INSTANCE` when bare
    start_extensions(text, extension, caller)
                        a new session of the instance on its extensions, or on one of them (`extension`: its name): told how they are
                        declared and their state now; the session edits `debussy.toml`, never the console. NOT_FOUND for a name the
                        instance does not declare
    discuss(agent, text, caller, conversation=, new=)
                        a message to the instance's steward about an agent, in one of its threads (`agent-<id>`, `agent-<id>.2`…): a new
                        thread is told the agent's fiche; the steward edits nothing, an evolution is a card. The Director's alone
    verify()            after an update, a new session of the instance told to check that the boards and their cards came up whole
    align(caller, follow)
                        the root brought up to its remote (a fast-forward alone, after a check), then the definition taken up: reloaded,
                        or, when the pin moved, `follow(version)` the caller's (align.py)
    draft()             what waits in the draft, the subjects of the gestures not published yet (empty: none; `armed=False`: the instance
                        keeps no draft, its definition is written in place)
    ask_publication(caller)
                        the Director asks the draft's publication: the request left for the publisher (the loop of `debussy start`); the Director's
                        alone; REFUSED `NO_DRAFT`, `NOTHING_TO_PUBLISH`. A gesture of the Director asks it by itself (`Worktree.record`)
    publish_asked(follow)
                        the publisher's: the publication asked, done (published, the root aligned, `follow` asks the update and never waits),
                        how it went kept in `draft().outcome`; None when nothing was asked; REFUSED `NO_DRAFT` once for a request where the
                        instance keeps no draft, which is removed
    publish(caller, follow)
                        the draft published, as a pull request merged in a squash, then the root aligned (`align`): the Director's alone;
                        REFUSED `NO_DRAFT`, `NOTHING_TO_PUBLISH`, `CONFLICT` (the draft stays, untouched), `DRAFT_BUSY`. A conflict,
                        here or in `publish_asked`, calls the Instance Steward (card 662)
    reload()            what needs no restart, done now and said: the boards' folder synced, the agents' files read again (valid,
                        invalid, new, changed), the boards that do not read, and what `debussy.toml` still has for a restart
    restart(caller)     ask the runtime to restart: the Director, or a session of the instance
    ensure_aligned()    REFUSED `ROOT_BEHIND` when the root is behind its remote: `update` asks it first
    update(caller, version)
                        ask the runtime to update Debussy and restart on the new code: a checkout pulled and synced, an installed
                        Debussy moved to `version` of its channel (default: the last); the Director's alone"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, computed_field

from debussy import git
from debussy.agent import AgentPost, Assignments, AssignmentTell, Attachment, Birth
from debussy.board import Orphan
from debussy.instance import align as aligning
from debussy.instance import curtain, equip, palette, rename, rewording, setup, style, updating
from debussy.instance import draft as drafts
from debussy.instance import extensions as talk
from debussy.instance import icon as icons
from debussy.instance import shortcuts as keys
from debussy.instance.align import DEFINITION, Aligned
from debussy.instance.attention import attention
from debussy.instance.copied import Copied
from debussy.instance.curtain import CurtainView
from debussy.instance.draft import Outcome, Worktree
from debussy.instance.equip import Equipped
from debussy.instance.palette import PaletteView
from debussy.instance.repository import InstanceRepository, Watch
from debussy.instance.rewording import Reworded, Rewording
from debussy.instance.scaffold import DEFAULT_LIBRARY
from debussy.instance.setup import SETUP_THREAD, SETUP_TOPIC, Setup
from debussy.instance.shortcuts import ConsoleCommand, Shortcuts
from debussy.instance.style import StyleView
from debussy.instance.upkeep import STEWARD, ConversationCounts, Conversations, Reloaded, Upkeep, UpkeepState
from debussy.kernel.caller import DIRECTOR, Caller, engine, is_director
from debussy.kernel.clock import now
from debussy.kernel.director import FILE as LOGINS
from debussy.kernel.draft import Gestures
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.extension import Extension
from debussy.kernel.instance import FILE, ArtifactsFirst, Instance, artifacts_first, read
from debussy.kernel.sqlite import Settled
from debussy.kernel.stamp import stat_stamp
from debussy.kernel.text import checked_text, clipped_title
from debussy.kernel.views import View
from debussy.library import Upstream
from debussy.runtime import Restart, Runtime
from debussy.session import Sessions, Told


class Waiting(View):
    """What waits in the draft: the subjects of the gestures not published yet, oldest first."""

    armed: bool
    subjects: list[str] = Field(default_factory=list)
    asked: bool = False
    outcome: Outcome | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def count(self) -> int:
        return len(self.subjects)


class Published(View):
    """What a publication did: the pull request merged, and the alignment that followed."""

    url: str
    title: str
    aligned: Aligned


class About(View):
    """What runs: Debussy's version, and the instance it runs for (None: Debussy runs bare, as for its own tests), in which mode."""

    debussy: str
    checkout: Path | None = None  # Debussy runs from this checkout (Debussy's own work: its tests); None: installed
    commit: str | None = None
    instance: Instance | None
    runtime: Path | None = None
    claude_dir: Path | None = None  # Claude Code's folder for this instance: its login (one account per instance) and its transcripts
    vibe_dir: Path | None = None
    pinned: str | None = None  # the version of Debussy the instance pins (its pyproject.toml's tag), which an update moves; None: no tag
    extensions: tuple[Extension, ...] = ()

    @computed_field  # type: ignore[prop-decorator]
    @property
    def updatable(self) -> bool:
        """The console may update this Debussy (`Keeper.update`): it runs for an instance, pinned on a tag (its pin moved, ADR 0064 D4),
        and not from a checkout, which is never updated (ADR 0064 D2)."""
        return self.instance is not None and self.checkout is None and self.pinned is not None


def chosen_shortcuts(instance: Instance | None) -> Shortcuts:
    """The console's shortcuts the instance chooses, as its file says them now; none when Debussy runs bare."""
    return keys.read(instance.folder) if instance is not None else Shortcuts()


class Keeper:
    def __init__(
        self,
        definition: Instance | None,
        runtime: Runtime,
        upkeep: Upkeep,
        *,
        sessions: Sessions | None = None,
        assignments: Assignments | None = None,
        folder: Path | None = None,
        claude_dir: Path | None = None,
        vibe_dir: Path | None = None,
        extensions: Callable[[], tuple[Extension, ...]] = lambda: (),
        upstream: Upstream | None = None,
        draft: Worktree | None = None,
        watch: Watch | None = None,
        carded: Callable[[], bool] = lambda: False,
        mark: Callable[[], str],
        pause: Path | None = None,
    ):
        """`folder`: the runtime's folder, where the instance's state is kept; `runtime`: the Debussy that runs here, which it reads;
        `mark`: where the ledger stands (`Ledger.mark`), which `sweep` reads to run again only once it moved; `pause`: the file whose presence
        pauses Debussy (`Settings.pause`), which `stamp` holds."""
        self._settled = Settled(mark)  # what `sweep` decides on is the ledger's alone (ADR 0087, D7)
        self.definition, self._runtime, self._upkeep, self._extensions = definition, runtime, upkeep, extensions
        self._folder, self._claude_dir, self._vibe_dir, self._draft = folder, claude_dir, vibe_dir, draft
        self._repo, self._lib, self._carded = watch, upstream, carded
        self._sessions, self._assignments, self._pause = sessions, assignments, pause
        here = definition.folder if definition else None
        self._w = Gestures(draft, here)
        self._palettes = self._styles = None
        if upstream is not None:
            self._palettes = Copied(
                upstream, here, "palette", "palettes", palette.fields, PaletteView, a="une palette", the="la palette", adr="D3", draft=draft
            )
            self._styles = Copied(
                upstream, here, "style", "styles", style.fields, StyleView, a="un style", the="le style", adr="D10", draft=draft
            )

    def reword(self, req: Rewording, caller: Caller = DIRECTOR) -> Told:
        """A draft the Director asks an agent to reword (ADR 0081): an assignment of the agent the word `reword` names (its file, else the
        generic agent served under it), owned by `reword:<surface>`, one session each, told the draft, the surface and what it points at.
        It proposes and sends nothing; `reworded` reads the proposal. The Director's act alone, refused while Debussy is paused; the
        ceilings of the runs hold it like any run (outcome `held`). INVALID for a blank draft."""
        sessions, assignments = self._need_bricks()
        if not is_director(caller):
            raise refused("DIRECTOR", "seul le Directeur fait reformuler un brouillon (ADR 0081)")
        checked_text(req.draft)
        if sessions.capacity().paused:
            raise refused("PAUSED", "Debussy est en pause : la reformulation attend sa reprise")
        birth = Birth(
            role=rewording.REWORD,
            owner=rewording.owner(req.surface),
            title=clipped_title(f"Reformuler : {req.surface}"),
            cwd=str(self.definition.folder) if self.definition is not None else "",
            brief=rewording.brief(req.draft, req.surface, req.about),
            thread=rewording.THREAD,
        )
        return assignments.tell(AssignmentTell(birth=birth), caller)

    def reworded(self, session: str) -> Reworded:
        """The proposal of a rewording's session: its state, the text its last run gave and why it failed or waits. The ledger alone, cheap
        to read in a loop; an archived session still answers. NOT_FOUND `REWORD` for a session that is no rewording's."""
        sessions, assignments = self._need_bricks()
        detail = sessions.get(session)
        kind, _, ref = detail.session.owner.partition(":")
        if kind != "assignment" or not ref.isdigit() or assignments.thread_of(detail.session.owner) != rewording.THREAD:
            raise not_found("REWORD", f"la session {session!r} ne reformule aucun brouillon")
        last = detail.runs[-1] if detail.runs else None
        state, text, why = rewording.settle(
            detail.session.status, last.result if last else "", detail.session.failure, last is not None and last.status == "stopped"
        )
        if state == "held":
            cap = sessions.capacity(detail.session.runner)
            why = rewording.held_why(cap.budget_held, bool(cap.pace_held), cap.running, cap.cap)
        return Reworded(state=state, text=text, why=why)

    def sweep(self) -> int:
        """The instance's pass over its rewordings: a rewording's session leaves the living ones once its run ended, done, failed or
        stopped (it stays read in Observabilité with its cost). How many were archived. A run's end is written by Session's pass: while
        nothing was written since it last ran whole, it does nothing (an archive refused raises out of it, and it runs again)."""
        if (at := self._settled.due()) is None:
            return 0
        sessions, assignments = self._need_bricks()
        held = assignments.list(thread=rewording.THREAD, named=False).assignments
        archived = 0
        for s in sessions.find(owners=[a.key for a in held], archived=False) if held else []:
            if not s.live and s.status != "held":
                sessions.archive(s.id, engine("instance"), "reformulation finie")
                archived += 1
        self._settled.ran(at)
        return archived

    def _need_bricks(self) -> tuple[Sessions, Assignments]:
        assert self._sessions is not None and self._assignments is not None, "the keeper was wired without its sessions"
        return self._sessions, self._assignments

    def about(self) -> About:
        return self._about(self._runtime.about())

    def _about(self, runs: Any) -> About:  # `runs`: a `RuntimeView`, which its module does not export
        return About(
            debussy=runs.debussy,
            checkout=runs.checkout,
            commit=runs.commit,
            pinned=runs.pinned,
            instance=self.definition,
            runtime=self._folder,
            claude_dir=self._claude_dir,
            vibe_dir=self._vibe_dir,
            extensions=self._extensions(),
        )

    def state(self) -> UpkeepState:
        with self._upkeep.naming():  # the attention reads the agents five times: one `stat` of their files for them all
            return self._state()

    def _state(self) -> UpkeepState:
        st = self._upkeep.state()
        runs = self._runtime.about()  # read once: the ledger's version and the rest are of the same moment
        taker = self._runtime.taker()
        d = self._draft
        asked = len(d.waiting()) if not taker and d is not None and d.asked() else 0  # git is read only for a dead start with a request
        waits = attention(
            instance=self.definition,
            taker=taker,
            asked=asked,
            updatable=self._about(runs).updatable,
            problem=st.problem,
            changed=st.changes,
            sessions=st.sessions,
            cycle=st.phase,
            paused=st.paused,
            budget_held=st.budget_held,
            budget_recomputed=st.budget_recomputed,
            pace_held=st.pace_held,
            queue_held=st.queue_held,
            closed=st.closed,
            queued=st.quota_queued,
            update=self._runtime.last(),
            repository=self._repo.last() if self._repo else None,
            unfilled=self._upkeep.unfilled(),
            avatars=self._upkeep.avatars(),
            personas=self._upkeep.personas(),
            miscast=self._upkeep.miscast(),
            connectors=self._upkeep.connectors(),
            ledger=runs.ledger,
            reads=runs.reads,
        )
        request = updating.read(self._folder) if self._folder is not None else None
        followed = updating.progress(request, self._draft.outcome() if self._draft is not None else None, st.phase, runs.debussy, taker)
        return st.model_copy(update={"attention": waits, "ledger": runs.ledger, "reads": runs.reads, "update": followed})

    def stamp(self) -> str:
        here = self.definition.folder if self.definition else None
        root = (
            sorted(here.glob("*.toml")) if here else []
        )  # the root's files of the definition: debussy.toml, library.toml, cast.toml, mcp.toml
        cast = self._lib.personas.stamp() if self._lib is not None else ()  # the cast and the personas, whose names the teams show
        ours = [f for f in (self._pause, self._folder and self._folder / LOGINS) if f]  # the pause, and the Directors' names
        own = stat_stamp([*root, *ours], [here / d for d in DEFINITION] if here else [], cast)
        return own + self._runtime.stamp() + (self._draft.stamp() if self._draft is not None else "")

    def repository(self, fresh: bool = False) -> InstanceRepository:
        """Where the instance's folder stands against the branch it follows: a local reading each time; `fresh` fetches first, at most once
        a minute. `none` when Debussy runs bare."""
        return self._repo.read(fresh) if self._repo else InstanceRepository()

    def icon(self) -> Path:
        i = self._need()
        if i.icon is None:
            raise not_found("NO_ICON", "l'instance ne déclare pas d'icône (icon dans debussy.toml)")
        folder = i.folder.resolve()
        path = (folder / i.icon).resolve()
        if not path.is_relative_to(folder) or not path.is_file():
            raise not_found("NO_ICON", f"{i.icon}: aucun fichier de ce nom dans le dossier de l'instance")
        return path

    def favicon(self) -> str:
        return icons.favicon(self.icon().read_bytes())

    def curtain(self) -> CurtainView:
        """The scene the instance's waiting screen draws (`[instance] curtain`, read at each ask: no restart), checked and rewritten;
        `scene=None` when it declares none or Debussy runs bare (the lake, not an error). INVALID `BAD_CURTAIN` when the file is
        absent, outside the folder, unreadable or refused: the console draws the lake for all of them."""
        if self.definition is None:
            return CurtainView()
        folder = self.definition.folder.resolve()
        try:
            name = curtain.declared((folder / FILE).read_text())
        except OSError:
            name = None
        if name is None:
            return CurtainView()
        path = (folder / name).resolve()
        if not path.is_relative_to(folder) or not path.is_file():
            raise invalid("BAD_CURTAIN", f"{name} : aucun fichier de ce nom dans le dossier de l'instance")
        try:
            curtain.fits(path.stat().st_size)  # before the read: a huge file is refused unread
            text = path.read_bytes().decode()  # not read_text: a carriage return is not turned into a line end
        except (OSError, UnicodeDecodeError) as e:
            raise invalid("BAD_CURTAIN", f"{name} : illisible ({e.__class__.__name__})") from None
        scene = curtain.read(text)
        return CurtainView(file=name, scene=scene.text, layers=scene.layers, bytes=scene.bytes)

    def set_icon(self, content: bytes) -> Instance:
        """The definition as its file says it once the icon is written; INVALID for what is no image, or while the file does not read."""
        root = self._need().folder
        folder = self._w.at(root)
        suffix = icons.checked(content)
        name = icons.target(read(folder).icon, suffix)
        text = icons.with_icon((folder / FILE).read_text(), name)
        path = (folder / name).resolve()
        if not path.is_relative_to(folder.resolve()):
            raise refused("ICON_OUTSIDE", f"{name} : hors du dossier de l'instance")
        with self._w.gesture(f"instance icon {name}", DIRECTOR) as touched:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            (folder / FILE).write_text(text)
            touched(str(path.relative_to(folder.resolve())))
            touched(FILE)
        return read(folder)

    def set_name(self, name: str) -> Instance:
        """The definition as its file says it once the name is written; INVALID for an empty name or while the file does not read, REFUSED
        for the name it already has."""
        folder = self._w.at(self._need().folder)
        name = name.strip()
        if not name or "\n" in name:
            raise invalid("BAD_NAME", "un nom, sur une ligne, d'au moins un caractère")
        if read(folder).name == name:
            raise refused("SAME_NAME", f"l'instance s'appelle déjà « {name} »")
        with self._w.gesture("instance name", DIRECTOR) as touched:
            (folder / FILE).write_text(rename.with_name((folder / FILE).read_text(), name))
            touched(FILE)
        return read(folder)

    def palettes(self) -> list[PaletteView]:
        """The palettes pulled and those the plugged libraries offer, with their tokens by mode (a read of the copies, never polled)."""
        return self._library(self._palettes).list()

    def preview_palette(self, word: str, source: str) -> PaletteView:
        """The screen of a palette of `source`, written nowhere. NOT_FOUND (NO_SOURCE, NO_PALETTE); INVALID (BAD_PALETTE)."""
        return self._library(self._palettes).preview(word, source)

    def pull_palette(self, word: str, source: str, version: str = "", caller: Caller = DIRECTOR) -> PaletteView:
        """The palette copied as `palettes/<word>.toml`, its line `[[palette]]` kept: the Director's alone; MOVED, EXISTS."""
        return self._library(self._palettes).pull(word, caller, source, version)

    def styles(self) -> list[StyleView]:
        """The styles pulled and those the plugged libraries offer, with their base and values (a read of the copies, never polled)."""
        return self._library(self._styles).list()

    def preview_style(self, word: str, source: str) -> StyleView:
        """The screen of a style of `source`, written nowhere. NOT_FOUND (NO_SOURCE, NO_STYLE); INVALID (BAD_STYLE)."""
        return self._library(self._styles).preview(word, source)

    def pull_style(self, word: str, source: str, version: str = "", caller: Caller = DIRECTOR) -> StyleView:
        """The style copied as `styles/<word>.toml`, its line `[[style]]` kept: the Director's alone; MOVED, EXISTS."""
        return self._library(self._styles).pull(word, caller, source, version)

    @staticmethod
    def _library[V: View](kind: Copied[V] | None) -> Copied[V]:
        if kind is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucune bibliothèque d'où tirer une palette ou un style")
        return kind

    def setup(self) -> Setup:
        """Where the instance stands in its setup (setup.py): seven steps worked out from what exists, nothing stored (ADR 0117). NOT_FOUND
        `NO_INSTANCE` when Debussy runs bare."""
        i = self._need()
        with self._upkeep.naming():  # as `state`
            return setup.steps(
                product=i.product or "",
                sources=self._lib.skills.refs() if self._lib is not None else [],
                source=DEFAULT_LIBRARY,
                card=self._carded(),
                **self._upkeep.setup_facts(),
            )

    def start_setup(self, text: str, caller: Caller = DIRECTOR, files: Sequence[Attachment] = ()) -> Told:
        """The steward's proposal (ADR 0117 D3): a subject on the thread `setup`, told the Product, the sources and the seven steps'
        states, and the skill that says how. Open to whoever may start an extensions subject."""
        i = self._need()
        sources = self._lib.skills.refs() if self._lib is not None else []
        subject = setup.brief(self.setup(), i.product or "", sources)
        return self._upkeep.start(text, caller, subject=subject, topic=SETUP_TOPIC, thread=SETUP_THREAD, files=files)

    def equip(self, caller: Caller) -> Equipped:
        """What the default library gives the instance (equip.py): its copy, the steward's agent, its persona and the cast's line, each step
        skipped when done. A source that does not answer stops it there and says why, raising nothing. REFUSED `DIRECTOR` to a session
        and NOT_FOUND `NO_INSTANCE` when Debussy runs bare."""
        self._need()
        if self._lib is None or self._assignments is None:
            raise not_found("NO_INSTANCE", "Debussy tourne sans instance : aucune bibliothèque à brancher")
        return equip.equip(self._lib, self._assignments, caller, DEFAULT_LIBRARY, STEWARD)

    def start(self, text: str = "", caller: Caller = DIRECTOR, files: Sequence[Attachment] = ()) -> Told:
        return self._upkeep.start(text, caller, files=files)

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
        return self._upkeep.discuss(agent, text, caller, conversation=conversation, new=new, files=files)

    def verify(self) -> Told:
        return self._upkeep.verify()

    def conversations(self, caller: Caller = DIRECTOR) -> Conversations:
        return self._upkeep.conversations(caller)

    def conversation_counts(self) -> ConversationCounts:
        return self._upkeep.conversation_counts()

    def posts(self) -> list[AgentPost]:
        return self._upkeep.posts()

    def shortcuts(self) -> Shortcuts:
        return chosen_shortcuts(self.definition)

    def artifacts_first(self) -> ArtifactsFirst:
        return artifacts_first(self.definition.folder) if self.definition is not None else ArtifactsFirst()

    def set_shortcuts(self, chosen: dict[str, list[str]]) -> Shortcuts:
        with self._w.gesture("instance shortcuts", DIRECTOR) as touched:
            done = keys.write(self._w.at(self._need().folder), chosen)
            touched(FILE)
        return done

    def start_shortcuts(
        self, text: str, commands: list[ConsoleCommand], caller: Caller = DIRECTOR, files: Sequence[Attachment] = ()
    ) -> Told:
        subject = keys.brief(commands, keys.read(self._w.at(self._need().folder)))
        return self._upkeep.start(text, caller, subject=subject, topic="Les raccourcis clavier", files=files)

    def start_extensions(
        self, text: str, extension: str | None = None, caller: Caller = DIRECTOR, files: Sequence[Attachment] = ()
    ) -> Told:
        self._need()
        every = self._extensions()
        focus = None
        if extension is not None:
            focus = next((e for e in every if e.name == extension), None)
            if focus is None:
                raise not_found("NO_EXTENSION", f"l'instance ne déclare pas d'extension {extension!r}")
        return self._upkeep.start(text, caller, subject=talk.brief(every, focus), topic=talk.title(focus), files=files)

    def reload(self) -> Reloaded:
        return self._upkeep.reload()

    def orphans(self) -> list[Orphan]:
        return self._upkeep.orphans()

    def align(self, caller: Caller, follow: Callable[[str], Literal["asked", "moved"]] | None = None) -> Aligned:
        """The instance's root brought up to its remote and what the new definition says taken up (ADR 0064 D5, card 331): open to the Director
        and to a session (the lander). REFUSED `ALIGN_BLOCKED` (the root is not in a state to be aligned, each cause named), `ALIGN_BUSY`,
        `ALIGN_FETCH`, `NO_REPOSITORY`. When the pin moved, `follow(version)` is the caller's: it asks the `debussy start` that runs for the update, or
        does it here; with none, the update is asked of that `start`, and REFUSED `NO_TAKER` comes before anything is written when it is gone;
        nothing is reloaded then, the restart does it. The draft's outcome speaks of publications alone (card 652): an alignment
        writes it only to settle the publication an earlier refusal was waiting on, which stays named."""
        if follow is None:
            self._taken()
            follow = self._asks
        waiting = self._draft.outcome() if self._draft is not None else None
        kept = waiting if waiting is not None and waiting.state == "align_refused" else None
        return self._aligned(follow, git.Published(kept.url, kept.title) if kept else None)

    def _asks(self, version: str) -> Literal["asked"]:
        self._runtime.update(version, agreed=True)  # the merge was the agreement
        return "asked"

    def _aligned(self, follow: Callable[[str], Literal["asked", "moved"]], merged: git.Published | None) -> Aligned:
        i = self._need()
        try:
            done = aligning.align(i.folder, self._folder or i.folder, lambda: self._runtime.pin(), self._upkeep.reload, follow)
        except DomainError as e:
            if e.code == "ALIGN_BLOCKED" and self._draft is not None and merged is not None:
                blockers = aligning.blockers(git.standing(i.folder))
                self._draft.keep(Outcome(state="align_refused", title=merged.title, url=merged.url, why=e.why, blockers=blockers))
            raise
        except Exception as e:  # the follow-up stopped (typer.Exit after a failed sync): the request must not stay under way
            self._update_failed(e)
            raise
        if self._draft is not None and merged is not None:
            restart = done.reloaded.restart if done.reloaded is not None else []
            self._draft.keep(
                Outcome(
                    state="published",
                    title=merged.title,
                    url=merged.url,
                    invalid=done.invalid,
                    restart=restart,
                    following=done.following,
                )
            )
        if self._draft is not None and done.following == "asked" and self._folder is not None:
            updating.stamp(self._folder, self._runtime.phase().asked_at, done.pin_after)
        return done

    def draft(self) -> Waiting:
        d = self._draft
        if d is None:
            return Waiting(armed=False)
        return Waiting(armed=True, subjects=d.waiting(), asked=d.asked(), outcome=d.outcome())

    def _taken(self) -> None:
        """REFUSED `NO_TAKER` when the `debussy start` that launched the gateway is gone: the request would wait for a loop that does not run.
        Asked before anything is written."""
        if not self._runtime.taker():
            raise refused("NO_TAKER", "rien ne prend les demandes : le `debussy start` qui a lancé Debussy ne tourne plus. Relancez-le")

    def ask_publication(self, caller: Caller) -> Waiting:
        """The Director asks for the draft to be published: the request is left for the publisher (the loop of `debussy start`), which does it.
        REFUSED `DIRECTOR_ONLY`, `NO_DRAFT`, `NOTHING_TO_PUBLISH`, `NO_TAKER`."""
        if not is_director(caller):
            raise refused("DIRECTOR_ONLY", "seul le Directeur publie le brouillon")
        if self._draft is None:
            raise refused("NO_DRAFT", "l'instance n'a pas de brouillon : sa définition s'écrit sur place")
        if not self._draft.waiting():
            raise refused("NOTHING_TO_PUBLISH", "le brouillon est vide : rien n'attend")
        self._taken()
        self._draft.ask()
        return self.draft()

    def publish(self, caller: Caller, follow: Callable[[str], Literal["asked", "moved"]]) -> Published:
        """What waits in the draft published, then the root aligned: the Director's alone (a session writes the draft, it does not publish what
        it wrote). The alignment's refusals come after a merge that stays: the pull request is merged, the root is not aligned."""
        if not is_director(caller):
            raise refused("DIRECTOR_ONLY", "seul le Directeur publie le brouillon")
        if self._draft is None:
            raise refused("NO_DRAFT", "l'instance n'a pas de brouillon : sa définition s'écrit sur place")
        done = self._publish_draft()
        self._draft.take()  # what a gesture asked is done: no request outlives it (the next `debussy start` would publish nothing and say it failed)
        return Published(url=done.url, title=done.title, aligned=self._aligned(follow, done))

    def publish_asked(self, follow: Callable[[str], Literal["asked", "moved"]]) -> Outcome | None:
        """The publication a gesture of the Director asked, done by the one publisher (the loop of `debussy start`): published, the root aligned
        (`follow` asks the update, it never waits for it), and how it went kept for `draft().outcome`. None when nothing was asked. REFUSED
        `NO_DRAFT`, once, for a request the instance cannot take (it keeps no draft): removed, else the publisher wakes for it on every turn."""
        if self._draft is None:
            if self._folder is not None and drafts.take(self._folder):
                raise refused("NO_DRAFT", "une publication était demandée, mais l'instance n'a pas de brouillon : la demande est retirée")
            return None
        if not self._draft.take() or not self._draft.waiting():
            return None
        self._draft.keep(Outcome(state="publishing"))
        return self._draft.keep(self._published(follow))

    def _published(self, follow: Callable[[str], Literal["asked", "moved"]]) -> Outcome:
        assert self._draft is not None
        try:
            merged = self._publish_draft()
        except DomainError as e:
            if e.code == "CONFLICT" and (kept := self._draft.outcome()) is not None:
                return kept
            return Outcome(state="failed", why=e.why)
        try:
            self._aligned(follow, merged)
        except DomainError as e:
            refused_by_root = self._draft.outcome()
            if e.code == "ALIGN_BLOCKED" and refused_by_root is not None:
                return refused_by_root
            return Outcome(state="align_refused", title=merged.title, url=merged.url, why=e.why)
        done = self._draft.outcome()
        assert done is not None
        return done

    def _publish_draft(self) -> git.Published:
        """The draft published. A conflict calls the Instance Steward (`Upkeep.resolve`) and keeps the outcome `conflict`, its `why` empty
        when the steward is at it, else why it could not be called; the request is taken (the next `debussy start` would publish the
        resolution with no gesture of the Director), and REFUSED `CONFLICT` says the same."""
        assert self._draft is not None
        try:
            return self._draft.publish()
        except DomainError as e:
            if e.code != "CONFLICT":
                raise
            url = getattr(e, "url", "")
            why = ""
            try:
                self._upkeep.resolve(url, self._draft.folder)
            except DomainError as failed:  # never hides the conflict, never stops `debussy start`
                why = f"L'Instance Steward n'a pas pu être appelé : {failed.why.rstrip('.')}."
            self._draft.take()
            self._draft.keep(Outcome(state="conflict", url=url, why=why))
            raise refused("CONFLICT", f"{e.why}. {why or "L'Instance Steward le résout et vous dit quand republier."}") from None

    def restart(self, caller: Caller = DIRECTOR) -> Restart:
        """REFUSED `NO_TAKER` when no `debussy start` is there to restart."""
        self._taken()
        return self._upkeep.restart(caller)

    def _need(self) -> Instance:
        if self.definition is None:
            raise not_found("NO_INSTANCE", "Debussy tourne nu : aucune instance n'est définie (debussy.toml)")
        return self.definition

    def ensure_aligned(self) -> None:
        """REFUSED `ROOT_BEHIND` when the instance's root is behind its remote: what an update asks first (`update` does), and the CLI's
        `update apply` where nothing runs, which does not go through `update`."""
        if self.definition is not None:
            aligning.ensure_not_behind(self.definition.folder)

    def update(
        self,
        caller: Caller = DIRECTOR,
        version: str | None = None,
        lock: Callable[[Path], object] | None = None,
        follow: Callable[[str], object] | None = None,
    ) -> Waiting:
        """Update Debussy to `version` (default: the newest its channel offers): the pin and its lock (`lock(folder)`, the caller's: it
        needs the network) written in the draft, recorded as « Pin Debussy N+1 » and, as any gesture of the Director, asked for
        publication; the alignment that follows the merge asks the update (ADR 0064 D4 amended). REFUSED `DIRECTOR_ONLY`, `FROM_CHECKOUT`,
        `NO_PIN`, `UP_TO_DATE`, `BAD_VERSION`, `ROOT_BEHIND`, `NO_TAKER`, `DRAFT_BUSY`; a lock that fails (the network) leaves the draft as it was.
        An instance that keeps no draft has the pin written in place, and `follow(version)` called at once (default: the update asked of
        the `debussy start` that runs)."""
        self._upkeep.may_update(caller)
        self._taken()
        if caller.kind != "session":
            self.ensure_aligned()
        folder = self._w.root
        before = self._draft.outcome() if self._draft is not None else None  # read before `record`: only a different outcome is news
        others = len(self._draft.waiting()) if self._draft is not None else 0
        moved = self._runtime.repin(folder, lock or (lambda _: None), version)
        if self._draft is None:
            self._ask_update(moved.after, others, before)
            try:
                (follow or self._asks)(moved.after)
            except Exception as e:
                self._update_failed(e)
                raise
            if self._folder is not None:
                updating.stamp(self._folder, self._runtime.phase().asked_at, moved.after)
            return self.draft()
        self._draft.record(["pyproject.toml", "uv.lock"], f"Pin Debussy {moved.after}", caller)
        self._ask_update(moved.after, others, before)
        return self.draft()

    def _update_failed(self, e: Exception) -> None:
        if self._folder is not None:
            updating.fail(self._folder, str(e) or "le suivi de la mise à jour s'est arrêté : voir la sortie de la commande qui l'a lancée")

    def _ask_update(self, target: str, others: int, outcome: Outcome | None) -> None:
        if self._folder is not None:
            updating.ask(self._folder, target, now(), others, outcome)
