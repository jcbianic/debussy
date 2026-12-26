"""board: what a card still reads of its board, while Card judges and runs the pass (ADR 0065, D1: Board is above Card, which names
it no more). Pure.

    Board                               the port: the verbs of the Board brick a card asks, as Card says them; the composition root
                                        hands the brick itself, which holds them all. It shrinks as the pass moves up to Board (D5)
                                        and the card becomes free (D2), and goes with the last of them
    Rules, Posts, Posting, Source…      what those verbs answer, read by their fields alone
    checked_id, checked_state           a board's id and a card's state by their form: the words a card keeps without reading them

What a card's views carry of a board (`IssueGroupView`) is in views.py: a view is no protocol."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from typing import TYPE_CHECKING, Protocol

from debussy.kernel.caller import Caller
from debussy.kernel.errors import invalid

if TYPE_CHECKING:
    from debussy.agent import Told
    from debussy.card.model import Cloned
    from debussy.card.views import IssueGroupView

BOARD_ID_MAX = 40
BOARD_ID = re.compile(rf"[a-z0-9][a-z0-9._-]{{0,{BOARD_ID_MAX - 1}}}")
WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")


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


class Posting(Protocol):
    """What a card of the board is given as its handler, or a steward as its post, from the board's rules alone (Board's `Posting`)."""

    @property
    def role(self) -> str: ...
    @property
    def brief(self) -> str: ...
    @property
    def tunable(self) -> bool: ...
    @property
    def threshold(self) -> int: ...


class Posts(Protocol):
    """What a board's posts give to the cards of each type and to each of its states."""

    def handler(self, type: str = "") -> Posting | None: ...
    def stage(self, state: str) -> Posting | None: ...


class Arms(Protocol):
    """What a routine's card may arm (card 670): an issue of the issue group `group`, into a card of `type`."""

    @property
    def group(self) -> str: ...
    @property
    def type(self) -> str: ...


class Routine(Protocol):
    """A routine a board declares (ADR 0041), as the card it opens reads it: its id and label, the type, title and brief of its card,
    and what that card may arm (None: nothing)."""

    @property
    def id(self) -> str: ...
    @property
    def type(self) -> str: ...
    @property
    def title(self) -> str: ...
    @property
    def brief(self) -> str: ...
    @property
    def label(self) -> str: ...
    @property
    def arms(self) -> Arms | None: ...


class Rules(Protocol):
    """What is a board's own on its active definition (`Boards.rules`): its name, its posts, its routines, its recipes' labels, and whether its cards move code forward (`codes`)."""

    @property
    def name(self) -> str: ...
    @property
    def icon(self) -> str: ...
    @property
    def cards(self) -> Posts: ...
    @property
    def routines(self) -> Sequence[Routine]: ...
    @property
    def recipes(self) -> Mapping[str, str]: ...
    @property
    def codes(self) -> bool: ...


class Source(Protocol):
    """Where one of a board's issue groups reads (`Boards.issue_groups.source`): the group, and the repository on GitHub."""

    @property
    def board(self) -> str: ...
    @property
    def group(self) -> IssueGroupView: ...
    @property
    def repository(self) -> str: ...


class IssueGroups(Protocol):
    """The issue groups of the boards (`Boards.issue_groups`), of which a card asks where one reads."""

    def source(self, board: str, group: str = "", kind: str = "issues") -> Source: ...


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
    """What a board has set aside for its stewards on this machine (Board's `Holding`): the stage steward that has each card in hand (its name, the state and the entry it was told), none when its post is switched off, who keeps each card, the stop it was told and the figures judged over their targets."""

    @property
    def handed(self) -> Mapping[int, tuple[str, ...]]: ...
    @property
    def kept(self) -> Mapping[int, str]: ...
    @property
    def stopped(self) -> Mapping[int, tuple[str, ...]]: ...
    @property
    def judged(self) -> Mapping[str, Mapping[int, tuple[str, ...]]]: ...


class Lot(Protocol):
    """What a card reads of a lot of its board (card 568): its name, its goal and its state, `open`, `landed` or `abandoned` (Board's `LotView`)."""

    @property
    def name(self) -> str: ...
    @property
    def goal(self) -> str: ...
    @property
    def state(self) -> str: ...


class Lots(Protocol):
    """The lots of the boards (`Boards.lots`), of which a card asks its board's."""

    def on_board(self, board: str) -> Sequence[Lot]: ...


class Pace(Protocol):
    """How much of a board's work goes on at once (`Boards.pace`): the capacities and the pauses its cards are held to."""

    def capacity(self, key: str) -> int: ...
    def state_capacity(self, key: str) -> dict[str, int]: ...
    def paused(self, key: str) -> bool: ...
    def state_pause(self, key: str) -> dict[str, str]: ...


class Board(Protocol):
    """The verbs of the Board brick a card asks. Each is Board's, said there."""

    def rules(self, board: str) -> Rules: ...
    def artifacts_first(self, board: str) -> Sequence[str]: ...
    def get(self, key: str) -> object: ...
    def own(self) -> str: ...
    def working(self) -> Sequence[Working]: ...
    def posts(self) -> Sequence[Held]: ...
    def holding(self, board: str) -> Holding: ...
    def surveying(self) -> AbstractContextManager[None]: ...
    def repositories(self, key: str) -> Sequence[Cloned]: ...
    def workdir(self, board: str) -> str: ...
    @property
    def issue_groups(self) -> IssueGroups: ...
    @property
    def lots(self) -> Lots: ...
    @property
    def pace(self) -> Pace: ...
    def tell_post(self, board: str, state: str, text: str, caller: Caller = ...) -> Told | None: ...
    def entered_state(self, board: str, caller: Caller = ...) -> None: ...
