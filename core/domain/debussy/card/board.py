"""board: what a card still reads of its board, while Card judges and runs the pass (ADR 0065, D1: Board is above Card, which names
it no more). Pure.

    Board                               the port: the verbs of the Board brick a card asks, as Card says them; the composition root
                                        hands the brick itself, which holds them all. It shrinks as the pass moves up to Board (D5)
                                        and the card becomes free (D2), and goes with the last of them
    Rules, Posts, Posting, Source…      what those verbs answer, read by their fields alone
    checked_id, checked_state           a board's id and a card's state by their form: the words a card keeps without reading them
    steward_name, post_of               the one rule of the names and of the posts of a board's stewards, which Board reads from here

What a card's views carry of a board (`IssueGroupView`) is in views.py: a view is no protocol."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol

from debussy.kernel.caller import Caller
from debussy.kernel.errors import invalid

if TYPE_CHECKING:
    from debussy.agent import Told
    from debussy.card.model import Cloned, Declared
    from debussy.card.views import IssueGroupView

BOARD_ID_MAX = 40
BOARD_ID = re.compile(rf"[a-z0-9][a-z0-9._-]{{0,{BOARD_ID_MAX - 1}}}")  # a board: its file's name, `board:<id>` as an owner
WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")  # a state, a column, an artifact type, a decision, an option (a card's word)


def checked_id(text: str) -> str:
    """A new board's id, or refused: it names its file and its owner (`board:<id>`)."""
    text = text.strip()
    if not BOARD_ID.fullmatch(text):
        raise invalid("ID", f"id de board invalide {text!r} : minuscules, chiffres, . _ - ({BOARD_ID_MAX} au plus)")
    return text


def checked_state(text: str) -> str:
    """A card's state by its form, trimmed, or refused: one word (`WORD`). Which states exist is each board's; on no board, any word."""
    text = text.strip()
    if not WORD.fullmatch(text):
        raise invalid("STATE", f"état invalide {text!r} : un mot, minuscules, chiffres, _ - (40 au plus)")
    return text


def steward_name(board: str, state: str = "", n: int = 1) -> str:
    """The name of the assignment a steward has on `board`, the one rule of the names: `stage-<board>-<state>` for a stage steward (`state`),
    `task-<board>-<n>` for the n-th task steward. Nothing else composes one."""
    return f"stage-{board}-{state}" if state else f"task-{board}-{n}"


def post_of(thread: str) -> str | None:
    """The post a steward holds by the thread it was born with (ADR 0076, H6): `watch` for `task:<n>`, `stage:<state>` itself; None for
    the Board Steward's or a recruit's. A name is never cut."""
    return "watch" if thread.startswith("task:") else thread if thread.startswith("stage:") else None


class Posting(Protocol):
    """What a card of the board is given as its handler, or a steward as its post, from the board's rules alone (Board's `Posting`)."""

    @property
    def role(self) -> str: ...
    @property
    def brief(self) -> str: ...
    @property
    def tunable(self) -> bool: ...
    @property
    def after(self) -> int: ...
    @property
    def pruning(self) -> bool: ...
    @property
    def archiving(self) -> bool: ...
    @property
    def threshold(self) -> int: ...
    @property
    def pool(self) -> int: ...
    @property
    def stalled(self) -> int: ...
    @property
    def tries(self) -> int: ...


class Posts(Protocol):
    """What a board's posts give to the cards of each type and to each of its states."""

    def handler(self, type: str = "") -> Posting | None: ...
    def stage(self, state: str) -> Posting | None: ...
    def stewards(self) -> Sequence[Declared]: ...
    def watch(self) -> Posting | None: ...


class Routine(Protocol):
    """A routine a board declares (ADR 0041), as the card it opens reads it: its id, and the type, title and brief of its card."""

    @property
    def id(self) -> str: ...
    @property
    def type(self) -> str: ...
    @property
    def title(self) -> str: ...
    @property
    def brief(self) -> str: ...


class Rules(Protocol):
    """What is a board's own on its active definition (`Boards.rules`): its name, its posts, its routines, its recipes' labels."""

    @property
    def name(self) -> str: ...
    @property
    def icon(self) -> str: ...
    @property
    def cards(self) -> Posts: ...
    @property
    def routines(self) -> Sequence[Routine]: ...
    @property
    def steward(self) -> bool: ...
    @property
    def recipes(self) -> Mapping[str, str]: ...


class Source(Protocol):
    """Where one of a board's issue groups reads (`Boards.issue_group`): the group, and the repository on GitHub."""

    @property
    def board(self) -> str: ...
    @property
    def group(self) -> IssueGroupView: ...
    @property
    def repository(self) -> str: ...


class Working(Protocol):
    """A board that does work, as the ledger keeps it (`Boards.working`)."""

    @property
    def id(self) -> str: ...
    @property
    def name(self) -> str: ...
    @property
    def paused(self) -> bool: ...
    @property
    def problem(self) -> str: ...


class Held(Protocol):
    """A post an agent holds on a board (`Boards.posts`)."""

    @property
    def agent(self) -> str: ...
    @property
    def scope(self) -> str: ...


class Holding(Protocol):
    """What a board has set aside for its stewards on this machine (Board's `Holding`): the posts switched off, since when, the entry each card was told to its stage steward, who keeps each card, the stop it was told and the figures judged over their targets."""

    @property
    def off(self) -> Mapping[str, str]: ...
    @property
    def staged(self) -> Mapping[int, tuple[str, ...]]: ...
    @property
    def kept(self) -> Mapping[int, str]: ...
    @property
    def stopped(self) -> Mapping[int, tuple[str, ...]]: ...
    @property
    def judged(self) -> Mapping[str, Mapping[int, tuple[str, ...]]]: ...


class Board(Protocol):
    """The verbs of the Board brick a card asks. Each is Board's, said there."""

    def rules(self, board: str) -> Rules: ...
    def get(self, key: str) -> object: ...
    def own(self) -> str: ...
    def working(self) -> Sequence[Working]: ...
    def posts(self) -> Sequence[Held]: ...
    def holding(self, board: str) -> Holding: ...
    def repositories(self, key: str) -> Sequence[Cloned]: ...
    def workdir(self, board: str) -> str: ...
    def issue_group(self, board: str, group: str = "") -> Source: ...
    def capacity(self, key: str) -> int: ...
    def state_capacity(self, key: str) -> dict[str, int]: ...
    def paused(self, key: str) -> bool: ...
    def state_pause(self, key: str) -> dict[str, str]: ...
    def tell_post(self, board: str, state: str, text: str, caller: Caller = ...) -> Told | None: ...
    def entered_state(self, board: str, caller: Caller = ...) -> None: ...
    def relieve(self, key: str, name: str, why: str, text: str, caller: Caller = ...) -> Told: ...
