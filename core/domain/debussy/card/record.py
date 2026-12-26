"""record: `Record`, one field of a card's record changed: its rule, its one line of journal, and what follows, private to the brick (neither
exported nor pinned). `Cards.set` judges who may ask it and its value; here is the rule of each field, in one table: it refuses, finds nothing to
change, or writes the field, in one transaction. The links a card is born with are held to the same rules, in the transaction of its birth.

    change(key, change, caller)      the field changed, its line written, then, the lock released, what follows it; the card as the transaction left it
    link(c, other, caller, at)       the link from a card to one that blocks it, posed in the caller's transaction once its rules hold
    attachable(c, to)                the card `to` can be the parent card of `c`, or refused, in the caller's transaction"""

from __future__ import annotations

import builtins
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from debussy.card import change as ch
from debussy.card import journal as j
from debussy.card import model as d
from debussy.card.board import Board as Boards
from debussy.card.change import Change
from debussy.card.model import CardEntry
from debussy.card.pass_ import Pass
from debussy.card.reading import Reading
from debussy.card.store import CardStore
from debussy.cycle import Cycles
from debussy.journal import Entry, Journal
from debussy.kernel.caller import Caller, is_director
from debussy.kernel.errors import invalid, not_found, refused
from debussy.worksite import Worksites


@dataclass(frozen=True)
class _Made:
    """A change made to a card's record (`Cards.set`), as its rule hands it back once the field is written: when, the line its journal
    takes (its kind, its text, its data), and what follows with the lock released, given the card as it is then."""

    at: str
    kind: str
    text: str = ""
    data: dict[str, str] | None = None
    then: Callable[[CardEntry], object] | None = None


class Record:
    def __init__(
        self,
        store: CardStore,
        lock: Any,
        journals: Journal,
        reading: Reading,
        boards: Boards,
        pass_: Pass,
        worksite: Worksites,
        *,
        cycle_for: Callable[[str], Cycles],
        clock: Callable[[], str],
    ):
        """The objects `Cards` holds: `boards`, a board's lots, and told of a state entered; `pass_`, which tells the handlers what a change makes
        them know; `worksite`, where the servers of an archived card are stopped."""
        self._store, self._lock, self._journals, self._reading, self._boards = store, lock, journals, reading, boards
        self._pass, self._worksite, self._cycle_for, self._clock = pass_, worksite, cycle_for, clock

    def change(self, key: str, change: Change, caller: Caller) -> CardEntry:
        """The change `change`, permitted and checked, made to the card: in ONE transaction the card read, the change's own rule (`_to_state`,
        `_to_type`, `_titled`, `_themed`, `_lotted`, `_archived`, `_aside`, `_following`, `_blocked`, `_parented`: it refuses, or finds nothing
        to change, or writes the field) and ONE line of the journal that says who and why; then, the lock released, what follows that change,
        given the card as the transaction left it, which is the answer."""
        rule = {
            "state": self._to_state,
            "type": self._to_type,
            "title": self._titled,
            "theme": self._themed,
            "lot": self._lotted,
            "archived": self._archived,
            "aside": self._aside,
            "following": self._following,
            "blocked": self._blocked,
            "parent": self._parented,
        }
        with self._lock, self._store.transaction():
            made = rule[change.field](self._reading.need(key), change, caller)
            c = self._reading.need(key)
            if made is not None:
                self._journals.write(Entry(d.owner(c.id), made.at, caller, made.kind, made.text, data=made.data or {}, state=c.state))
        if made is not None and made.then is not None:
            made.then(c)
        return c

    def link(self, c: CardEntry, other: int, caller: Caller, at: str) -> str:
        """The link from `c` to the card `other` that blocks it, posed inside the caller's transaction (`CardStore.block`), once its
        rules hold: both on one board, never itself, no loop."""
        target = self._blocker(c, other)
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, elle n'en attend aucune")
        if target.board != c.board:
            raise invalid("OTHER_BOARD", f"carte {c.id} : la carte {other} n'est pas sur son board ({c.board})")
        if self._store.waits_on(other, c.id):
            raise refused("BLOCK_LOOP", f"carte {c.id} : la carte {other} l'attend déjà, le lien fermerait une boucle")
        return self._store.block(c.id, other, is_director(caller), at)

    def attachable(self, c: CardEntry, to: int) -> None:
        """The card `to` can be named as the parent card of `c` (`_parent_of`) and the link posed (`_linkable`), or refused: what a birth asks before
        it poses it, inside its transaction."""
        self._parent_of(c, to)
        self._linkable(c, to)

    def _to_state(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card's state becomes a word its board admits, from where the card is (any well-formed word on no board); refused on an
        archived card. Then the board's pass: who is announced, the stage's steward, who is woken, a parent card's reunion."""
        if c.archived_at is not None:
            raise refused("ARCHIVED", f"carte {c.id} archivée : son état ne change plus")
        if c.state == change.to:
            return None
        if c.board:
            self._cycle_for(c.board).cards.admit(self._reading.facts(c, *self._reading.journal(c.id)), change.to)
        at = self._clock()
        self._store.set_state(c.id, change.to, at)

        def moved(now: CardEntry) -> None:
            if now.board:
                self._pass.announce(now.board, caller)
                self._pass.wakes(now.board, caller)
                with self._lock:
                    blocks = self._store.links(now.id)[1]
                if now.parent or blocks:
                    # any open gate that reads the linked cards (`children`, ADR 0069 D7 bis; `blockers`, card 641) is told, not only the last
                    self._pass.reunions(now.board, caller)
                self._boards.entered_state(now.board, caller)  # then Board's: the stage steward of the state, or the archivist
            self._pass.follows(now.id, caller)  # then whoever follows the card, on a board or not

        return _Made(at, "state", change.to, then=moved)

    def _to_type(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card's type becomes one its board declares whose path holds the card's state, any for a card off its type (its board's
        rules, `retype`). What it carries already stays (never rewritten); its new type says what may be added. Told to its handler,
        unless it changed it itself."""
        d.unarchived(c)
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, elle n'a pas de type")
        if (c.type or self._cycle_for(c.board).cards.type().id) == change.to:
            return None
        t = self._cycle_for(c.board).cards.retype(self._reading.facts(c, *self._reading.journal(c.id)), change.to)
        at = self._clock()
        self._store.set_type(c.id, t.id, at)
        told = f"Ta carte {c.id} « {c.title} » est désormais une carte « {t.label} » (`{t.id}`)."
        return _Made(at, "type", t.id, then=lambda now: self._pass.tells(now, told, caller))

    def _titled(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card's title becomes one line (as at its creation); the journal keeps the old one in its `renamed` line, and its
        `created` line is never rewritten. The title is a label: nothing is derived from it. A title the Director gave is his alone
        to change. Told to its handler, unless it renamed it."""
        d.unarchived(c)
        if not is_director(caller) and j.directors_title(self._journals.last([d.owner(c.id)], j.TITLED).get(d.owner(c.id))):
            raise refused("DIRECTOR_TITLE", "le Directeur a donné ce titre : lui seul le change")
        if c.title == change.to:
            return None
        at = self._clock()
        self._store.set_title(c.id, change.to, at)
        told = f"Ta carte {c.id} a été renommée : « {c.title} » devient « {change.to} »."
        return _Made(at, "renamed", change.to, {"from": c.title}, then=lambda now: self._pass.tells(now, told, caller))

    def _themed(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card's theme becomes one short line (ADR 0111); the journal's `theme` line keeps the old one. A theme the Director gave
        is his alone to change. Unlike every other change it is made on an archived card too: the card was delivered, and its theme
        is how it is found. A theme that folds like one the board's cards carry takes that spelling. Its handler is not told: the
        card is done, and a message would wake a session for nothing."""
        owner = d.owner(c.id)
        if not is_director(caller) and j.directors(self._journals.last([owner], ("theme",)).get(owner)):
            raise refused("DIRECTOR_THEME", "le Directeur a donné ce thème : lui seul le change")
        to = next((t for t in self._store.themes(c.board) if ch.fold(t) == ch.fold(change.to)), change.to) if change.to else ""
        if c.theme == to:
            return None
        at = self._clock()
        self._store.set_theme(c.id, to, at)
        return _Made(at, "theme", to, {"from": c.theme})

    def _lotted(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card's lot becomes one of its board's open lots (card 568), found by its name folded and kept as the board spells it; empty
        detaches it. INVALID `LOT` for a lot its board does not have, naming the open ones; REFUSED `LOT_NOT_OPEN` for a landed or abandoned one. A lot the
        Director gave is his alone to change. Its handler is told, unless it changed it itself: its card is aimed elsewhere."""
        d.unarchived(c)
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, elle n'a pas de lot")
        owner = d.owner(c.id)
        if not is_director(caller) and j.directors(self._journals.last([owner], ("lot",)).get(owner)):
            raise refused("DIRECTOR_LOT", "le Directeur a donné ce lot : lui seul le change")
        to, goal = "", ""
        if change.to:
            found = self._boards.lots.on_board(c.board)
            lot = next((x for x in found if ch.fold(x.name) == ch.fold(change.to)), None)
            if lot is None:
                open_ = ", ".join(x.name for x in found if x.state == "open") or "aucun"
                raise invalid("LOT", f"le board {c.board} n'a pas de lot {change.to!r} ; ses lots ouverts : {open_}")
            if lot.state != "open" and lot.name != c.lot:
                why = "a atterri" if lot.state == "landed" else "est abandonné"
                raise refused("LOT_NOT_OPEN", f"le lot {lot.name!r} {why} : une carte n'y entre plus")
            to, goal = lot.name, lot.goal
        if c.lot == to:
            return None
        at = self._clock()
        self._store.set_lot(c.id, to, at)
        told = f"Ta carte {c.id} « {c.title} » change de lot : {c.lot or 'aucun'} devient {to or 'aucun'}."
        if goal:
            told += f" Objectif du lot : {goal}"
        return _Made(at, "lot", to, {"from": c.lot}, then=lambda now: self._pass.tells(now, told, caller))

    def _archived(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """Archived: out of the default lists and off its board; the card and its journal are kept. Idempotent: the first archiving
        stays, with its reason. Its assignments and their sessions stay its own and run on; its servers (ADR 0097) are stopped once
        the archiving is made, the lock released; its followers are told of the archiving and of the return (card 531). Back: in the lists and on its board, at the state it was archived at (a stray if
        its board no longer declares it), its state free to change again; a card not archived is left as it is."""
        if change.on == (c.archived_at is not None):
            return None
        at = self._clock()
        self._store.archive(c.id, at if change.on else None, at)

        def mother(now: CardEntry) -> None:
            with self._lock:
                blocks = self._store.links(now.id)[1]
            # a sub-card in or out of the count, or a blocker gone or back
            if (now.parent or blocks) and now.board:
                self._pass.reunions(now.board, caller)

        if not change.on:

            def back(now: CardEntry) -> None:
                self._pass.follows(now.id, caller)
                mother(now)

            return _Made(at, "unarchived", change.reason, then=back)

        def then(now: CardEntry) -> None:
            self._worksite.stop(str(now.id), why="archive")
            self._pass.follows(now.id, caller)  # its followers are told last, once the servers are stopped
            mother(now)

        return _Made(at, "archived", change.reason, then=then)

    def _aside(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """Put aside by the Director (ADR 0059): no run starts for the card and Card tells its handler nothing until it is back (what
        it is told is kept); a run under way finishes, nothing is killed, and Session, which knows no card, holds nothing back. It
        holds no place of its board, and is neither asked of the Director nor late. Back at work: its handler is told, in one
        message, what was said to it meanwhile, and a card that waited for a place takes its turn by its number, never the place it
        had. Idempotent: a card already put aside keeps its first pause. Refused on an archived card."""
        d.unarchived(c)
        if change.on == (c.id in self._store.paused([c.id])):
            return None
        if change.on:
            at = self._clock()
            self._store.set_pause(c.id, at, change.reason)
            return _Made(at, "paused", change.reason)
        held = self._store.clear_pause(c.id)
        return _Made(self._clock(), "resumed", then=lambda now: self._pass.tells(now, d.resumed(now, held), caller))

    def _following(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card follows another, or no more (card 531): its handler is told each passage of the one it follows, a message and never a
        barrier. Its own handler may ask it for its own card, the Director for any (`Cards.set`'s guard); a card does not follow itself
        (INVALID), the followed card exists (NOT_FOUND) and the follower is not archived. Idempotent: a subscription made, or absent, writes
        no line. The position of the followed card is kept at the subscription: only the passages after it are told."""
        d.unarchived(c)
        other = int(change.to)
        if other == c.id:
            raise invalid("SELF_FOLLOW", f"carte {c.id} : une carte ne se suit pas elle-même")
        target = self._store.card(other)
        if target is None:
            raise not_found("UNKNOWN", f"pas de carte {other!r}")
        if change.on:
            if not self._store.follow(c.id, other, d.position(target)):
                return None
        elif not self._store.unfollow(c.id, other):
            return None
        text = f"suit la carte {other}" if change.on else f"ne suit plus la carte {other}"
        return _Made(self._clock(), "follow", text, {"card": str(other), "on": "yes" if change.on else "no"})

    def _blocked(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """A card waits for another that blocks it, or no more (card 641). Both on one board (`NO_BOARD`, `OTHER_BOARD`), never itself
        nor a card that waits on it (`BLOCK_LOOP`, a parent card waits on its sub-cards); a link the Director posed is his alone to
        take off, and an agent's
        becomes his when he poses it again. Idempotent: a link posed, or absent, writes no line. Told to the card's handler, unless it did it."""
        d.unarchived(c)
        other = int(change.to)
        self._blocker(c, other)
        at = self._clock()
        said, data = f"n'attend plus la carte {other}", {"card": str(other), "on": "no"}
        told = f"Ta carte {c.id} « {c.title} » n'attend plus la carte {other}"
        if change.on:
            done = self.link(c, other, caller, at)
            if not done:
                return None
            data["on"] = "yes"
            said = f"attend la carte {other}"
            told = f"Ta carte {c.id} « {c.title} » attend désormais la carte {other}"
            if done == "taken":
                said += " : le lien est désormais au Directeur"
                told = f"Le lien de ta carte {c.id} « {c.title} » vers la carte {other} est désormais au Directeur"
        else:
            if not is_director(caller) and self._store.directors_block(c.id, other):
                raise refused("DIRECTOR_LINK", f"carte {c.id} : le Directeur a posé le lien vers la carte {other}, lui seul le retire")
            if not self._store.unblock(c.id, other):
                return None
        told += f" : `debussy card show --id {c.id}`."
        return _Made(at, "block", said, data, then=lambda now: self._pass.tells(now, told, caller))

    def _parented(self, c: CardEntry, change: Change, caller: Caller) -> _Made | None:
        """The card becomes a sub-card of another, changes parent card or is detached (card 642), at any state: the journal's `parent`
        line says from which to which. A link the Director posed is his alone to change, and an agent's becomes his when he poses it
        again. Idempotent: a link posed, or absent, writes no line. A link that changes is told to the handlers of the card, of the parent
        card it had and of the one it has (`linked_told`), never to the caller; then the board's reunions are asked, the gates of the new
        parent card that read its sub-cards no more told (`Pass.untold`)."""
        d.unarchived(c)
        to = int(change.to or 0)
        told: builtins.list[tuple[CardEntry, str]] = []  # a link the Director takes as his tells nobody
        if to:
            self._parent_of(c, to)
        if c.parent == to:
            if not to or not is_director(caller) or self._reading.directors_parent(c):
                return None
            said = f"sous-carte de la carte {to} : le lien est désormais au Directeur"
        else:
            if to:
                self._linkable(c, to)
            if c.parent and not is_director(caller) and self._reading.directors_parent(c):
                raise refused("DIRECTOR_LINK", f"carte {c.id} : le Directeur a posé le lien vers la carte {c.parent}, lui seul le change")
            said = f"sous-carte de la carte {to}" if to else f"n'est plus sous-carte de la carte {c.parent}"
            if to and c.parent:
                said += f", et non plus de la carte {c.parent}"
            told = d.linked_told(c, self._store.card(c.parent), self._store.card(to))
        at = self._clock()
        self._store.set_parent(c.id, to, at)
        if to and to != c.parent:
            self._pass.untold(self._reading.need(str(to)))

        def linked(now: CardEntry) -> None:
            for card, text in told:
                self._pass.tells(card, text, caller)
            if now.board:
                self._pass.reunions(now.board, caller)

        return _Made(at, "parent", said, {"card": str(to or ""), "from": str(c.parent or "")}, then=linked)

    def _parent_of(self, c: CardEntry, to: int) -> None:
        """The card `to` can be named as the parent of `c`: another card, known, of its board, not archived."""
        if to == c.id:
            raise invalid("SELF_PARENT", f"carte {c.id} : une carte n'est pas sa propre mère")
        if (target := self._store.card(to)) is None:
            raise not_found("UNKNOWN", f"pas de carte {to}")
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, elle n'a pas de carte mère")
        if target.board != c.board:
            raise invalid("OTHER_BOARD", f"carte {c.id} : la carte {to} n'est pas sur son board ({c.board})")
        d.unarchived(target)

    def _linkable(self, c: CardEntry, to: int) -> None:
        """A new link from `c` to its parent card `to` keeps one level of sub-cards and closes no loop."""
        above = self._reading.need(str(to)).parent
        if above:
            raise refused("ONE_LEVEL", f"carte {c.id} : la carte {to} est déjà une sous-carte de la carte {above} ; un seul niveau")
        if self._store.sub_cards(c.id):
            raise refused("ONE_LEVEL", f"carte {c.id} : elle a ses propres sous-cartes ; un seul niveau")
        if self._store.waits_on(c.id, to):
            raise refused("PARENT_LOOP", f"carte {c.id} : elle attend déjà la carte {to}, le lien fermerait une boucle")

    def _blocker(self, c: CardEntry, other: int) -> CardEntry:
        """The card `other`, another than `c` and known: what a link, posed or taken off, names."""
        if other == c.id:
            raise invalid("SELF_BLOCK", f"carte {c.id} : une carte ne s'attend pas elle-même")
        if (target := self._store.card(other)) is None:
            raise not_found("UNKNOWN", f"pas de carte {other!r}")
        return target
