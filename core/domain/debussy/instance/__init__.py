"""instance: what Debussy does for the instance it runs for (ADR 0015). Not a brick: every brick runs for the instance, which owns no
table; its definition (`debussy.toml`, read by `Settings`) is in the kernel (`debussy.kernel.instance`), and what runs on this host is
the runtime's (`debussy.runtime`, ADR 0064), which it reads. Everything else is here, and nothing else may be imported from outside
the module (the CLI, the gateway, `debussy.build`):

    from debussy.instance import Keeper, wire, create
    keeper = wire(settings, sessions, assignments, runtime)  # `Debussy.instance`, wired by `debussy.build`
    keeper.about()                            # which Debussy runs (the runtime's: its version, its commit, the mode here), for
                                              # which instance, and how its extensions loaded
    keeper.state(); keeper.start(text, caller); keeper.restart(caller); keeper.update(caller)
                                              # the instance's subjects (assignments of role `instance`, under its steward); who may
                                              # ask the runtime to restart (the Director, a session of the instance) and to update (the
                                              # Director); the state also says what waits for the Director (`attention`)
    keeper.align(caller, follow=None)         # the root brought up to its remote: checked, fetched, fast-forwarded, then reloaded (or the pin followed by `follow`, else asked of the `start`); align.py
    keeper.draft(); keeper.publish(caller, follow)  # what waits in the draft (ADR 0063 D3 amended), and its publication, the Director's alone: a pull request merged, then `align`
    keeper.reload()                           # what needs no restart, done and said: the boards synced, the agents' files read again,
                                              # what still waits for `restart` (upkeep.py)
    keeper.conversations(caller)              # the conversations the Director may take up in one read (`Conversations`): theirs with an agent, the working
                                              # boards', the steward's subjects and discussions (not its commits); the open ones and those closed for under 7 days;
                                              # and the sessions a Director started that nothing above owns (`direct`)
    keeper.conversation_counts()              # how many of them wait for the Director: what the console says on every page
    keeper.palettes(); keeper.preview_palette(word, source); keeper.pull_palette(word, source, version)
                                              # the kind `palette` of the library (ADR 0093, D3): the palettes pulled and offered, a screen written
                                              # nowhere, and the file copied under `palettes/<word>.toml`; the Director's alone
    keeper.styles(); keeper.preview_style(word, source); keeper.pull_style(word, source, version)
                                              # the kind `style` (ADR 0093, D12), the same way under `styles/<word>.toml`: a base and
                                              # typed, bounded values, no CSS
    keeper.reword(Rewording(draft=, surface=, about=), caller); keeper.reworded(session); keeper.sweep()
                                              # a draft the Director has an agent reword (ADR 0081; moved from Agent, card 385): an assignment of the
                                              # agent `reword` names, owned by `reword:<surface>`, one session each; its proposal (the ledger alone);
                                              # and the pass that archives the sessions whose run ended (`build.py`'s step `rewordings`)
    keeper.curtain()                          # the scene of the waiting screen the instance declares (`[instance] curtain`, read at each ask,
                                              # checked and rewritten by curtain.py: a file refused is refused whole), or none: the lake
    keeper.icon()                             # the file of the instance's icon
    keeper.repository(fresh)                  # where the folder stands against its followed branch (a fetch first with `fresh`)
    keeper.stamp()                            # where the files `state`, `draft` and the boards' list read stand (the root's `*.toml`, the
                                              # definition's folders, the personas, the pause, the Directors' names, the cycle's, the
                                              # draft's), by `stat` alone:
                                              # what `build.py` adds to the ledger's mark (ADR 0087, amended)
    keeper.favicon()                          # the favicon drawn from it (an SVG)
    keeper.set_icon(content)                  # the Director's new icon, written in the instance's folder and named in debussy.toml
    keeper.shortcuts(); keeper.set_shortcuts(chosen); keeper.start_shortcuts(text, commands, caller)
                                              # the console's shortcuts the instance chooses (`[shortcuts]` in debussy.toml, read at
                                              # each ask: no restart), written by the Director, or edited by a session of the instance
    keeper.equip(caller)                      # what the default library gives it: its copy, the steward's agent, its persona, the cast's line (equip.py, ADR 0117 D2)
    keeper.setup()                            # where the instance stands in its setup: seven steps worked out from what exists (setup.py, ADR 0117)
    keeper.start_extensions(text, extension, caller)
                                              # a session of the instance on the extensions (`about().extensions` says how they loaded) (or on one), which edits
                                              # debussy.toml: the console never does
    chosen_shortcuts(definition)              # what `keeper.shortcuts()` says, without a ledger
    create(folder, name, product, settings, dev=False)
                                              # a new instance: its debussy.toml, a pyproject.toml that pins this Debussy (with `dev`,
                                              # its checkout; the mode is then said to the runtime), files only;
                                              # `entries(folder)` counts what it holds,
                                              # `inside_checkout(folder, settings)` says where `create` refuses

Behind it: curtain.py (the grammar of a scene, pure), palette.py and style.py (the grammars of a palette and of a style, pure), copied.py (their files and their pull, one mechanism), scaffold.py (a new instance's files), equip.py (what the default library gives it), icon.py (its icon as the console changes it, the favicon drawn from it), shortcuts.py
(the console's shortcuts the instance chooses: their grammar, their tables), extensions.py (what a session on the extensions is told), align.py (the root brought up to its remote: the rule that stops it, the order), draft.py (the draft: a worktree where the definition's writes wait, and their publication), upkeep.py (the instance's sessions, who may restart and
update), attention.py (what waits for the Director, pure), repository.py (where the folder stands against its followed branch, card 343), updating.py (the update asked: its request `<runtime>/UPDATING` and `UpkeepState.update`, composed by `progress`, card 567), service.py (`Keeper`).

`rewording.py`: the request and the proposal of a draft reworded by an agent, and what it is told (pure).
`rename.py`: the instance's name, as `debussy.toml` writes it (`debussy instance rename`).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from debussy import git
from debussy.account import Closed
from debussy.agent import Assignments
from debussy.board import Boards
from debussy.git import Position, position
from debussy.instance.align import Aligned
from debussy.instance.curtain import CurtainView
from debussy.instance.draft import Worktree
from debussy.instance.equip import Equipped
from debussy.instance.palette import PaletteView
from debussy.instance.repository import InstanceRepository, Watch, followed
from debussy.instance.rewording import Reworded, Rewording
from debussy.instance.scaffold import DEFAULT_LIBRARY, Created
from debussy.instance.scaffold import entries as _entries
from debussy.instance.scaffold import in_checkout as _in_checkout
from debussy.instance.scaffold import init as _init
from debussy.instance.service import About, Keeper, Waiting, chosen_shortcuts
from debussy.instance.setup import Setup
from debussy.instance.shortcuts import ConsoleCommand, Shortcuts
from debussy.instance.style import StyleView
from debussy.instance.upkeep import FUNCTIONS, ConversationCounts, Conversations, Reloaded, Upkeep, UpkeepState
from debussy.kernel.clock import now
from debussy.kernel.extension import Extension
from debussy.kernel.instance import debussy_version
from debussy.kernel.settings import Settings
from debussy.library import Upstream
from debussy.runtime import Runtime, upstream
from debussy.session import Sessions


def wire(
    settings: Settings,
    sessions: Sessions,
    assignments: Assignments,
    runtime: Runtime,
    *,
    mark: Callable[[], str],
    boards: Boards | None = None,
    upstream: Upstream | None = None,
    queue_held: Callable[[], str] = lambda: "",
    closed: Callable[[], Closed | None] = lambda: None,
    quota_queued: Callable[[], int] = lambda: 0,
    carded: Callable[[], bool] = lambda: False,
    extensions: Callable[[], tuple[Extension, ...]] = lambda: (),
    draft: Worktree | None = None,
    clock: Callable[[], str] = now,
    look: Callable[[Path], Position] = position,
    fetch: Callable[[Path], bool] = followed,
) -> Keeper:
    """The instance's module on the settings (its definition), the instance's sessions and assignments, and the runtime that runs it
    here. `mark`: where the ledger stands (`Ledger.mark`), which the pass over the rewordings reads to run again only once it moved; `queue_held`: why the machine holds the line of long commands, which `build.py` reads from Queue for it; `closed`: the quota's, closed or not, which `build.py` reads from Account for it; `quota_queued`: how many cards wait in line for it, which `build.py` reads from Card for it; `boards`: the boards, which `reload` syncs (the instance's page
    says it); `carded`: whether a card exists, which `build.py` reads from Card for it (the setup's last step); `extensions`: how the instance's extensions loaded, which `build.py` reads from the kernel's for it once they are wired.
    It keeps nothing in the ledger (ADR 0064: its mode on this machine went to the runtime)."""
    upkeep = Upkeep(
        sessions,
        assignments,
        settings.instance,
        runtime,
        settings.runtime,
        boards=boards,
        upstream=upstream,
        paused=settings.paused,
        queue_held=queue_held,
        closed=closed,
        quota_queued=quota_queued,
        clock=clock,
    )
    return Keeper(
        settings.instance,
        runtime,
        upkeep,
        sessions=sessions,
        assignments=assignments,
        folder=settings.runtime,
        claude_dir=settings.claude_dir,
        vibe_dir=settings.vibe_dir,
        extensions=extensions,
        upstream=upstream,
        carded=carded,
        draft=draft,
        mark=mark,
        pause=settings.pause,
        watch=Watch(settings.instance.folder, look=look, fetch=fetch, clock=clock) if settings.instance else None,
    )


def drafting(settings: Settings) -> Worktree | None:
    """The draft of the instance's repository (ADR 0063 D3 amended, card 331), or None when its folder is no repository's root with a
    remote (the tests, a new instance, the bac): its definition is then written in place. What `build.py` hands to Board and to `wire`."""
    inst = settings.instance
    if inst is None or not git.armed(inst.folder):
        return None
    return Worktree(inst.folder, settings.runtime, git.Gh(settings.env.get("DEBUSSY_GH", git.GH)))


def create(
    folder: Path, name: str, product: str, settings: Settings, *, dev: bool = False, language: str = "fr", library: bool = True
) -> Created:
    """A new instance in `folder`, pinned to the Debussy that runs: its published version, or with `dev` its checkout. Refused in
    Debussy's checkout (INVALID `IN_CHECKOUT`); a dev instance needs one (NOT_FOUND `NO_CHECKOUT`). It writes files only: it never touches
    the ledger."""
    return _init(
        folder,
        name,
        product,
        debussy=debussy_version(),
        upstream=upstream(settings),
        home=settings.home,
        dev=dev,
        language=language,
        library=library,
    )


def inside_checkout(folder: Path, settings: Settings) -> bool:
    """Whether `folder` is in Debussy's checkout: what a caller asks before offering to create an instance there (`create` refuses it)."""
    return _in_checkout(folder, settings.home)


def entries(folder: Path) -> int:
    """How many entries a folder holds (0 when it does not exist): what a caller asks before creating an instance there."""
    return _entries(folder)


__all__ = [
    "DEFAULT_LIBRARY",
    "FUNCTIONS",
    "About",
    "Aligned",
    "ConsoleCommand",
    "ConversationCounts",
    "Conversations",
    "Created",
    "CurtainView",
    "Equipped",
    "InstanceRepository",
    "Keeper",
    "PaletteView",
    "Reloaded",
    "Reworded",
    "Rewording",
    "Setup",
    "Shortcuts",
    "StyleView",
    "UpkeepState",
    "Waiting",
    "chosen_shortcuts",
    "create",
    "drafting",
    "entries",
    "inside_checkout",
    "wire",
]
