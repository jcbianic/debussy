"""A card follows another (card 531): its handler, or the Director, subscribes it; each passage of the followed card is told once to the
follower's handler, a message and never a barrier. The producer is pure; the rest goes through the interface, on an in-memory ledger."""

import pytest

from debussy.card import Change, NewCard
from debussy.card import model as d
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Suivi"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""

PLAIN = "suivi"


def entry(id, state="build", at="2026-11-10T10:00:00Z", title="Sept", archived=None):
    return d.CardEntry(title, "", id=id, board="b", state=state, state_at=at, archived_at=archived)


def pair(follower, followed, told):
    return (follower, followed, told)


def test_a_follower_is_told_a_passage_once_from_what_it_was_told_to_where_the_card_is():
    follower, followed = entry(12), entry(7, "build", "2026-11-10T11:00:00Z")
    told = ("framing", "2026-11-10T09:00:00Z", "")
    (s,) = d.followed([(follower, followed, told)], aside=[])
    assert s.card.id == 12
    assert s.text == "La carte 7 « Sept » est passée de framing à build : `debussy card show --id 7`."
    assert s.proof == d.Proof("follow", ("7", "build", "2026-11-10T11:00:00Z", ""))
    assert d.followed([(follower, followed, d.position(followed))], aside=[]) == []


def test_an_archived_follower_one_put_aside_or_one_told_already_is_told_nothing():
    followed = entry(7, "build", "2026-11-10T11:00:00Z")
    old = ("framing", "2026-11-10T09:00:00Z", "")
    assert d.followed([(entry(12, archived="2026-11-11T00:00:00Z"), followed, old)], aside=[]) == []
    assert d.followed([(entry(12), followed, old)], aside=[12]) == []
    assert d.followed([(entry(12), followed, d.position(followed))], aside=[]) == []


def test_a_round_trip_says_the_card_came_back_and_an_archiving_and_a_return_say_so():
    follower = entry(12)
    back = entry(7, "build", "2026-11-10T12:00:00Z")
    (trip,) = d.followed([(follower, back, ("build", "2026-11-10T09:00:00Z", ""))], aside=[])
    assert trip.text == "La carte 7 « Sept » a changé d'état et est revenue à build : `debussy card show --id 7`."
    gone = entry(7, "build", "2026-11-10T09:00:00Z", archived="2026-11-10T13:00:00Z")
    (arch,) = d.followed([(follower, gone, ("build", "2026-11-10T09:00:00Z", ""))], aside=[])
    assert arch.text == "La carte 7 « Sept » a été archivée, à l'état build : `debussy card show --id 7`."
    assert arch.proof == d.Proof("follow", ("7", "build", "2026-11-10T09:00:00Z", "2026-11-10T13:00:00Z"))
    (out,) = d.followed(
        [(follower, entry(7, "build", "2026-11-10T09:00:00Z"), ("build", "2026-11-10T09:00:00Z", "2026-11-10T13:00:00Z"))], aside=[]
    )
    assert out.text == "La carte 7 « Sept » est sortie des archives, à l'état build : `debussy card show --id 7`."
    (bare,) = d.followed([(follower, entry(7, "", "2026-11-10T11:00:00Z"), ("build", "2026-11-10T09:00:00Z", ""))], aside=[])
    assert "de build à - :" in bare.text


@pytest.fixture
def pair_of(world):
    world.define(PLAIN, BOARD)
    world.define("libre", BOARD.replace('name = "Suivi"', 'name = "Libre"'))
    return world


def new(w, board=PLAIN):
    return w.cards.create(NewCard(title="Une carte", board=board)).id


def handler_of(w, card):
    return Caller("session", w.cards.get(str(card)).handler.id)


def said(w, card):
    return [m.body for m in w.sessions.get(f"card-{card}").messages if "est passée" in m.body or "revenue" in m.body]


def refused(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def test_the_handler_of_a_card_or_the_director_subscribes_it_and_the_journal_says_who(pair_of):
    a, b, c = new(pair_of), new(pair_of), new(pair_of)
    pair_of.cards.set(str(b), Change.following(str(a)), handler_of(pair_of, b))
    pair_of.cards.set(str(c), Change.following(str(a)))
    assert pair_of.cards.get(str(b)).follows == [a] and pair_of.cards.get(str(a)).followed_by == [b, c]
    (mine,) = [e for e in pair_of.cards.get(str(b)).journal if e.kind == "follow"]
    (his,) = [e for e in pair_of.cards.get(str(c)).journal if e.kind == "follow"]
    assert (mine.actor, his.actor) == (pair_of.cards.get(str(b)).handler.id, "director")
    assert str(a) in mine.text


@pytest.mark.parametrize("board", [PLAIN, ""])
def test_a_passage_of_the_followed_card_is_told_once_to_the_follower_s_handler(pair_of, board):
    a = pair_of.cards.create(NewCard(title="Une carte", board=board)).id
    b = new(pair_of)
    pair_of.cards.set(str(b), Change.following(str(a)))
    pair_of.cards.set(str(a), Change.to_state("build"))
    (text,) = said(pair_of, b)
    assert text.startswith(f"La carte {a} « Une carte » est passée de ")
    assert text.endswith(f"à build : `debussy card show --id {a}`.")
    pair_of.sweep()
    assert len(said(pair_of, b)) == 1


def test_the_passages_before_the_subscription_are_not_told(pair_of):
    a, b = new(pair_of), new(pair_of)
    pair_of.cards.set(str(a), Change.to_state("build"))
    pair_of.cards.set(str(b), Change.following(str(a)))
    assert said(pair_of, b) == []
    pair_of.cards.set(str(a), Change.to_state("done"))
    assert len(said(pair_of, b)) == 1


def test_off_stops_the_messages_and_the_journal_keeps_both_lines_with_their_author(pair_of):
    a, b = new(pair_of), new(pair_of)
    me = handler_of(pair_of, b)
    pair_of.cards.set(str(b), Change.following(str(a)), me)
    pair_of.cards.set(str(b), Change.following(str(a)), me)
    pair_of.cards.set(str(b), Change.following(str(a), on=False), DIRECTOR)
    pair_of.cards.set(str(b), Change.following(str(a), on=False), DIRECTOR)
    lines = [e for e in pair_of.cards.get(str(b)).journal if e.kind == "follow"]
    assert [e.actor for e in lines] == [me.ref, "director"]
    assert pair_of.cards.get(str(b)).follows == []
    pair_of.cards.set(str(a), Change.to_state("build"))
    assert said(pair_of, b) == []


def test_a_card_does_not_follow_itself_and_two_cards_may_follow_each_other(pair_of):
    a, b = new(pair_of), new(pair_of)
    n = len(pair_of.cards.get(str(a)).journal)
    assert refused(lambda: pair_of.cards.set(str(a), Change.following(str(a)))) == (Kind.INVALID, "SELF_FOLLOW")
    assert len(pair_of.cards.get(str(a)).journal) == n
    pair_of.cards.set(str(a), Change.following(str(b)))
    pair_of.cards.set(str(b), Change.following(str(a)))
    assert pair_of.cards.get(str(a)).follows == [b] and pair_of.cards.get(str(a)).followed_by == [b]
    assert refused(lambda: pair_of.cards.set(str(a), Change.following("99"))) == (Kind.NOT_FOUND, "UNKNOWN")


def test_the_handler_of_another_card_may_not_subscribe_it_nor_unsubscribe_it_the_director_may(pair_of):
    a, b = new(pair_of), new(pair_of)
    other = handler_of(pair_of, a)
    assert refused(lambda: pair_of.cards.set(str(b), Change.following(str(a)), other)) == (Kind.REFUSED, "NOT_YOURS")
    pair_of.cards.set(str(b), Change.following(str(a)))
    assert refused(lambda: pair_of.cards.set(str(b), Change.following(str(a), on=False), other)) == (Kind.REFUSED, "NOT_YOURS")
    pair_of.cards.set(str(b), Change.following(str(a), on=False))
    assert pair_of.cards.get(str(b)).follows == []


def test_a_message_refused_is_told_at_the_next_passage_from_the_first_state(pair_of):
    a, b = new(pair_of), new(pair_of)
    pair_of.cards.set(str(b), Change.following(str(a)))
    pair_of.paused = True
    pair_of.cards.set(str(a), Change.to_state("build"))
    assert said(pair_of, b) == []
    pair_of.paused = False
    pair_of.cards.set(str(a), Change.to_state("done"))
    (text,) = said(pair_of, b)
    assert " de framing à done " in text


def test_purging_a_board_drops_the_subscriptions_of_its_cards_both_ways(pair_of):
    a, b, c = new(pair_of), new(pair_of, "libre"), new(pair_of, "libre")
    pair_of.cards.set(str(b), Change.following(str(a)))
    pair_of.cards.set(str(a), Change.following(str(c)))
    pair_of.cards._store.purge(PLAIN)
    assert pair_of.cards._store.follows(b) == ([], []) and pair_of.cards._store.follows(c) == ([], [])


def told(w, card):
    return [m.body for m in w.sessions.get(f"card-{card}").messages if "archivée" in m.body or "sortie des archives" in m.body]


@pytest.mark.parametrize("board", [PLAIN, ""])
def test_archiving_the_followed_card_tells_a_last_message_and_its_return_one_more(pair_of, board):
    a = pair_of.cards.create(NewCard(title="Une carte", board=board)).id
    b = new(pair_of)
    pair_of.cards.set(str(b), Change.following(str(a)))
    pair_of.cards.set(str(a), Change.archived())
    (text,) = told(pair_of, b)
    assert (
        text
        == f"La carte {a} « Une carte » a été archivée, à l'état {pair_of.cards.get(str(a)).card.state or '-'} : `debussy card show --id {a}`."
    )
    pair_of.cards.set(str(a), Change.archived(on=False))
    assert len(told(pair_of, b)) == 2 and "est sortie des archives" in told(pair_of, b)[1]
    pair_of.sweep()
    assert len(told(pair_of, b)) == 2


def test_passages_while_the_follower_is_put_aside_are_told_once_at_its_resumption_from_the_first_to_the_last(pair_of):
    a, b = new(pair_of), new(pair_of)
    pair_of.cards.set(str(b), Change.following(str(a)))
    pair_of.cards.set(str(b), Change.aside())
    pair_of.cards.set(str(a), Change.to_state("build"))
    pair_of.cards.set(str(a), Change.to_state("done"))
    pair_of.cards.set(str(b), Change.aside(on=False))
    pair_of.sweep()
    (text,) = said(pair_of, b)
    assert " de framing à done " in text
    pair_of.sweep()
    assert len(said(pair_of, b)) == 1


def test_a_message_the_pause_refused_is_told_by_the_next_sweep_once(pair_of):
    a, b = new(pair_of), new(pair_of)
    pair_of.cards.set(str(b), Change.following(str(a)))
    pair_of.paused = True
    pair_of.cards.set(str(a), Change.to_state("build"))
    assert said(pair_of, b) == []
    pair_of.paused = False
    pair_of.sweep()
    pair_of.sweep()
    (text,) = said(pair_of, b)
    assert " de framing à build " in text


# ── what the tile says of the cards it follows (card 640) ──────────────────────────

SHOWN = """
[board]
name = "Suivi"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "build"
label = "Construction"

[[states]]
id = "done"
label = "Livrée"
end = "success"

[[states]]
id = "closed"
label = "Fermée"
end = "failure"
"""


@pytest.fixture
def shelf(world):
    world.define(PLAIN, SHOWN)
    world.define("marketing", SHOWN.replace('name = "Suivi"', 'name = "Marketing"').replace('"Construction"', '"Relecture"'))
    return world


def follows(w, card, board=PLAIN):
    """What the board's page says `card` follows, as (card, state, board, lost)."""
    on = w.cards.reads.on_board(board)
    placed = [p for col in on.columns for s in col.states for p in s.cards] + on.strays
    (mine,) = [p for p in placed if p.card.id == card]
    return [(f.id, f.state, f.board_name, f.lost) for f in mine.follows]


def following(w, card, *others):
    for other in others:
        w.cards.set(str(card), Change.following(str(other)))


def to(w, card, state):
    w.cards.set(str(card), Change.to_state(state))


@pytest.mark.proves("640:C1", "640:C2", "640:C3")
def test_the_board_says_the_card_a_card_follows_and_the_state_it_is_at(shelf):
    a, b = new(shelf), new(shelf)
    following(shelf, b, a)
    assert follows(shelf, b) == [(a, "Cadrage", "", "")] and follows(shelf, a) == []
    to(shelf, a, "build")
    assert follows(shelf, b) == [(a, "Construction", "", "")]
    shelf.cards.set(str(b), Change.following(str(a), on=False))
    assert follows(shelf, b) == []


@pytest.mark.proves("640:C4")
def test_a_card_followed_on_another_board_is_said_in_that_board_s_words(shelf):
    a, b = new(shelf, "marketing"), new(shelf)
    to(shelf, a, "build")
    following(shelf, b, a)
    assert follows(shelf, b) == [(a, "Relecture", "Marketing", "")]


@pytest.mark.proves("640:C5")
def test_the_lost_cards_come_first_then_the_least_advanced_then_the_lowest_number(shelf):
    late, early, early_too, gone, me = (new(shelf) for _ in range(5))
    to(shelf, late, "build")
    to(shelf, gone, "closed")
    following(shelf, me, late, early_too, early, gone)
    assert [f[0] for f in follows(shelf, me)] == [gone, early, early_too, late]


@pytest.mark.proves("640:C6")
def test_a_card_done_with_success_leaves_the_line_one_closed_or_archived_before_its_end_stays(shelf):
    done, closed, shelved, delivered_then_shelved, closed_then_shelved, me = (new(shelf) for _ in range(6))
    to(shelf, done, "done")
    to(shelf, closed, "closed")
    to(shelf, delivered_then_shelved, "done")
    to(shelf, closed_then_shelved, "closed")
    following(shelf, me, done, closed, shelved, delivered_then_shelved, closed_then_shelved)
    for card in (shelved, delivered_then_shelved, closed_then_shelved):
        shelf.cards.set(str(card), Change.archived())
    assert follows(shelf, me) == [
        (shelved, "Cadrage", "", "archived"),
        (closed, "Fermée", "", "failed"),
        (closed_then_shelved, "Fermée", "", "failed"),
    ]


def test_a_card_that_has_finished_says_nothing_of_what_it_follows(shelf):
    a, b = new(shelf), new(shelf)
    following(shelf, b, a)
    to(shelf, b, "done")
    assert follows(shelf, b) == []


def test_a_followed_card_on_a_board_that_does_not_read_is_said_by_its_state_s_id(shelf, monkeypatch):
    a, b = new(shelf, "marketing"), new(shelf)
    following(shelf, b, a)
    read = shelf.cards._placing._cycle_for

    def unreadable(board):
        if board == "marketing":
            raise DomainError(Kind.INVALID, "BROKEN", "illisible")
        return read(board)

    monkeypatch.setattr(shelf.cards._placing, "_cycle_for", unreadable)
    assert follows(shelf, b) == [(a, "framing", "Marketing", "")]


@pytest.mark.proves("640:C8")
def test_the_board_is_read_on_as_many_statements_for_ten_followers_as_for_one(world):
    def statements(n: int) -> int:
        w = type(world)()
        w.define(PLAIN, SHOWN)
        a = new(w)
        for _ in range(n):
            following(w, new(w), a)
        for _ in range(10 - n):
            new(w)
        with w.ledger.metered() as took:
            w.cards.reads.on_board(PLAIN)
        w.close()
        return int(took.statements)

    assert statements(1) == statements(10)


def test_what_reads_the_cards_in_progress_alone_reads_no_subscription(shelf, monkeypatch):
    a, b = new(shelf), new(shelf)
    following(shelf, b, a)

    def read(*args, **kwargs):
        raise AssertionError("the subscriptions were read")

    monkeypatch.setattr(shelf.cards._store, "following", read, raising=False)
    shelf.cards.reads.lines()
