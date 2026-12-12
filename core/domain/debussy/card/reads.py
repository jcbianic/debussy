"""reads: `BoardReads`, the reads of a board, what `Cards.reads` is (card 469), on the model of `Servers`: an interface of its own,
the edges' (the gateway, the CLI), and no `Cards` behind it. It reads through `Reading`, the core `Cards` shares with it.

    on_board(board, query, only, agent)   a board's cards not archived in its columns, each with its activity and the states it may be moved to"""

from __future__ import annotations

from collections.abc import Sequence

from debussy.card.views import CardsOnBoard
from debussy.card.reading import Reading


class BoardReads:
    def __init__(self, reading: Reading):
        """`reading`: the core of reading `Cards` holds, the same instance."""
        self._reading = reading

    def on_board(self, board: str, query: str = "", only: Sequence[int] | None = None, agent: str = "") -> CardsOnBoard:
        """A board's cards not archived (all those in progress, and the first `ENDED_SHOWN` of each end state in its order, which `total` counts; `only` names the cards wanted, those of the board among them, none cut), placed in its columns at their state, each with the states it may be moved to
        and why its board refuses the others (`moves`, asked for each card on what its journal holds) and the decisions it awaits
        (`awaited`); those off their type's path (a state it does not go through, or the board does not declare) or off their type
        are `strays`, which the board's steward puts back. Its board's cycles are asked once (`cycle_for`), from
        the ledger alone: the console polls it. `query` keeps only the cards whose title, brief or number it matches (`total` counts them);
        `agent`, only the cards that agent serves (`only` narrowed to what `served` says, before the query and the count)."""
        return self._reading.board(board, query, only, agent, receipts=True)
