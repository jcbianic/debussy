"""`Cards.create(NewRequest(…))`: a request for an evolution is a card of the instance's own board, asked from a place (`board:<id>`, `agent:<id>`,
`card:<n>` or `instance`), born at the board's first type, its text its brief, its handler started (ADR 0101). Through the interface, on
the world's ledger (a FakeAgent runs nothing)."""

import pytest

from conftest import write_agent
from debussy.board import HANDLER_ROLE, SetCapacity
from debussy.card import Change, NewCard, NewRequest
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

SELF = """
[board]
name = "Auto-amélioration"
self = true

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

OTHER = """
[board]
name = "Autre"

[[types]]
id = "work"

[[states]]
id = "todo"

[[states]]
id = "done"
end = "success"
"""


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


@pytest.fixture
def instance(world):
    """An instance whose own board is `own`, and another board `other`."""
    world.define("own", SELF)
    world.define("other", OTHER)
    return world


def test_a_request_is_a_card_of_the_own_board_at_its_first_type_that_says_where_it_was_asked_from(instance):
    w = instance
    got = w.cards.create(NewRequest(text="Ajoute un filtre\n\nSur la liste.", asked_from="board:other"))
    card = got.card
    assert (card.board, card.board_name, card.type, card.state) == ("own", "Auto-amélioration", "work", "framing")
    assert (card.requester, card.brief, card.asked_from) == ("director", "Ajoute un filtre\n\nSur la liste.", "board:other")
    assert card.title == "Ajoute un filtre"
    created = w.journal.last([f"card:{card.id}"], ["created"])[f"card:{card.id}"]
    assert created.data["asked_from"] == "board:other"


def test_the_handler_is_started_and_its_work_is_the_card_s(instance):
    w = instance
    got = w.cards.create(NewRequest(text="Ajoute un filtre", asked_from="instance"))
    detail = w.cards.get(str(got.card.id))
    assert detail.handler is not None and detail.handler.role == HANDLER_ROLE
    assert got.session and got.session == detail.handler.id
    assert "Ajoute un filtre" in w.sessions.get(got.session).messages[0].body
    assert w.cards.trace.timeline(str(got.card.id)).runs == 1  # the conversation is in the card's timeline, and so in its cost
    assert w.cards.trace.cost(str(got.card.id)).card == got.card.id


def test_no_session_is_given_while_the_board_s_capacity_holds_the_handler_back(instance):
    w = instance
    w.boards.pace.set_capacity("own", SetCapacity(value=1))
    first = w.cards.create(NewRequest(text="Première"))
    second = w.cards.create(NewRequest(text="Seconde"))
    assert first.session and second.session == ""
    assert w.cards.get(str(second.card.id)).handler is None


def test_a_session_may_ask_for_an_evolution(instance):
    w = instance
    w.define("work", OTHER.replace('[[types]]\nid = "work"\n', '[[types]]\nid = "work"\nhandler = "card-handler"\n'))
    mine = w.cards.create(NewCard(title="Un travail", board="work"))
    session = w.cards.get(str(mine.id)).handler.id
    got = w.cards.create(NewRequest(text="Il manque un filtre", asked_from=f"card:{mine.id}"), Caller("session", session))
    assert got.card.requester == session and got.card.asked_from == f"card:{mine.id}"


def test_without_an_own_board_nothing_is_born(world):
    world.define("a", OTHER)
    e = refusal(lambda: world.cards.create(NewRequest(text="Une évolution")))
    assert (e.kind, e.code) == (Kind.REFUSED, "NO_SELF_BOARD") and "self = true" in e.why
    assert world.cards.list().cards == []


@pytest.mark.parametrize(
    "origin", ["", "nowhere", "board:", "board:Un Board", "card:abc", "card:0", "card:" + "9" * 30, "agent:", "instance:x", "BOARD:other"]
)
def test_an_origin_of_a_wrong_form_is_refused(instance, origin):
    e = refusal(lambda: instance.cards.create(NewRequest(text="Une évolution", asked_from=origin)))
    assert (e.kind, e.code) == (Kind.INVALID, "ORIGIN")
    assert instance.cards.list().cards == []


@pytest.mark.parametrize("origin", ["board:ghost", "agent:ghost", "card:99"])
def test_an_origin_that_does_not_exist_is_refused(instance, origin):
    e = refusal(lambda: instance.cards.create(NewRequest(text="Une évolution", asked_from=origin)))
    assert (e.kind, e.code) == (Kind.NOT_FOUND, "ORIGIN") and origin.split(":")[1] in e.why
    assert instance.cards.list().cards == []


def test_a_known_origin_of_each_kind_is_taken(instance):
    w = instance
    mine = w.cards.create(NewCard(title="Un travail", board="other"))
    (w.folder.parent / "agents").mkdir(exist_ok=True)
    (w.folder.parent / "agents" / "lead.toml").write_text('instructions = "Tu mènes."\n')
    w.registry.adopt(["lead"], "agent")
    for origin in ("instance", "board:other", "board:own", f"card:{mine.id}", "agent:lead"):
        assert w.cards.create(NewRequest(text="Une évolution", asked_from=origin)).card.asked_from == origin


def test_a_request_with_no_text_is_refused(instance):
    e = refusal(lambda: instance.cards.create(NewRequest(text="  \n ")))
    assert (e.kind, e.code) == (Kind.INVALID, "TEXT")
    assert instance.cards.list().cards == []


def test_the_requests_of_a_place_are_listed_while_they_are_open(instance):
    w = instance
    mine = w.cards.create(NewRequest(text="Un filtre", asked_from="board:other")).card
    gone = w.cards.create(NewRequest(text="Un tri", asked_from="board:other")).card
    elsewhere = w.cards.create(NewRequest(text="Un tableau", asked_from="instance")).card
    plain = w.cards.create(NewCard(title="À la main", board="own"))
    asked = lambda **kw: [c.id for c in w.cards.list(**kw).cards]  # noqa: E731
    assert asked(asked_from="board:other") == [gone.id, mine.id]
    assert asked(asked_from="instance") == [elsewhere.id]
    assert asked(asked_from="board:other", open=True) == [gone.id, mine.id]
    w.cards.set(str(gone.id), Change.to_state("done"))
    assert asked(asked_from="board:other", open=True) == [mine.id]
    assert asked(asked_from="board:other") == [gone.id, mine.id]  # not narrowed to the open ones unless asked
    w.cards.set(str(mine.id), Change.archived())
    assert asked(asked_from="board:other", open=True) == []
    assert asked(asked_from="board:other", archived=True, open=True) == []
    assert plain.id in asked(open=True) and elsewhere.id in asked(open=True)
    assert gone.id not in asked(open=True)


def test_a_wrong_origin_filter_matches_nothing_and_is_refused_by_form(instance):
    e = refusal(lambda: instance.cards.list(asked_from="nowhere"))
    assert (e.kind, e.code) == (Kind.INVALID, "ORIGIN")


def test_a_request_is_shown_where_it_was_asked_from_by_name(instance):
    w = instance
    mine = w.cards.create(NewCard(title="Un travail", board="other"))
    (w.folder.parent / "agents").mkdir(exist_ok=True)
    write_agent(w.folder.parent / "agents", "lead", 'instructions = "Tu mènes."\n', persona='name = "Ravel"\n')
    w.registry.adopt(["lead"], "agent")
    names = {}
    for origin in ("instance", "board:other", f"card:{mine.id}", "agent:lead"):
        card = w.cards.create(NewRequest(text="Une évolution", asked_from=origin)).card
        names[origin] = (card.asked_from_name, w.cards.get(str(card.id)).card.asked_from_name)
    assert names == {
        "instance": ("instance", "instance"),
        "board:other": ("Autre", "Autre"),
        f"card:{mine.id}": ("Un travail", "Un travail"),
        "agent:lead": ("Ravel", "Ravel"),
    }
    gone = w.cards.create(NewRequest(text="Encore", asked_from="board:other")).card
    w.boards.delete("other", DIRECTOR)
    assert w.cards.get(str(gone.id)).card.asked_from_name == "board:other"
    assert w.cards.create(NewCard(title="À la main", board="own")).asked_from_name == ""


def ended(w, title, born, at, to="done", board="other"):
    """A card of `board` born at `born` and brought to `to` at `at`."""
    w.at = born
    n = w.cards.create(NewCard(title=title, board=board)).id
    w.at = at
    w.cards.set(str(n), Change.to_state(to))
    return n


def day(d, hour=12):
    return f"2026-11-{d:02d}T{hour:02d}:00:00Z"


REVIEWED = """
[board]
name = "Relu"

[[types]]
id = "medium"

[[types]]
id = "small"

[[states]]
id = "todo"

[[states]]
id = "delivered"
label = "Livrée"
end = "success"

[[states]]
id = "published"
label = "Publiée"
end = "success"

[[states]]
id = "closed"
label = "Fermée"
end = "failure"
"""


def listed(brief):
    return [line for line in brief.splitlines() if line.startswith("- carte ")]


@pytest.mark.proves("669:C3")
def test_a_request_on_the_last_cards_lists_them_with_type_outcome_duration_and_cost(instance):
    w = instance
    w.define("reviewed", REVIEWED)
    ids = [ended(w, f"Travail {i}", day(1), day(2 + i), "delivered", "reviewed") for i in range(12)]
    got = w.cards.create(NewRequest(asked_from="board:reviewed", last=10)).card
    assert got.board == "own" and got.asked_from == "board:reviewed"
    assert got.title == "Apprendre de ses 10 dernières cartes : Relu"
    assert got.brief.splitlines()[0] == "Le board à relire : « Relu » (`boards/reviewed.toml`)"
    lines = listed(got.brief)
    assert [int(x.split()[2]) for x in lines] == ids[:1:-1]
    assert lines[0] == f"- carte {ids[-1]} « Travail 11 » : medium, réussie (Livrée), 12d00h, $0.00"


@pytest.mark.proves("669:C3")
def test_the_director_s_words_come_first_and_give_the_title(instance):
    w = instance
    ended(w, "Un travail", day(1), day(2))
    got = w.cards.create(NewRequest(text="Ça traîne", asked_from="board:other", last=10)).card
    assert got.brief.startswith("Ça traîne\n\nLe board à relire : « Autre »") and got.title == "Ça traîne"


def test_past_the_ended_cards_all_are_reviewed_and_the_title_says_how_many(instance):
    w = instance
    ended(w, "Un travail", day(1), day(2))
    w.cards.create(NewCard(title="En cours", board="other"))
    got = w.cards.create(NewRequest(asked_from="board:other", last=10)).card
    assert got.title == "Apprendre de sa dernière carte : Autre" and len(listed(got.brief)) == 1
    ended(w, "Un autre", day(1), day(3))
    got = w.cards.create(NewRequest(asked_from="board:other", last=100)).card
    assert got.title == "Apprendre de ses 2 dernières cartes : Autre"


@pytest.mark.proves("669:C4")
def test_the_last_cards_are_the_last_ended_not_the_last_published(instance):
    w = instance
    w.define("reviewed", REVIEWED)
    a = ended(w, "A", day(1), day(2), "delivered", "reviewed")
    b = ended(w, "B", day(1), day(3), "closed", "reviewed")
    w.at = day(4)
    w.cards.set(str(a), Change.to_state("published"))
    after = ended(w, "Rangée après sa fin", day(1), day(1, 18), "delivered", "reviewed")
    w.cards.set(str(after), Change.archived())
    before = w.cards.create(NewCard(title="Rangée avant sa fin", board="reviewed")).id
    w.cards.set(str(before), Change.archived())
    lines = listed(w.cards.create(NewRequest(asked_from="board:reviewed", last=10)).card.brief)
    assert [int(x.split()[2]) for x in lines] == [b, a, after]
    assert "en échec (Fermée)" in lines[0] and "réussie (Publiée)" in lines[1]


@pytest.mark.proves("669:C5")
@pytest.mark.parametrize(
    ("req", "kind", "code"),
    [
        (NewRequest(text=" ", asked_from="board:other"), Kind.INVALID, "TEXT"),
        (NewRequest(asked_from="board:other", last=10), Kind.REFUSED, "NOTHING"),
        (NewRequest(text="Une évolution", asked_from="instance", last=10), Kind.INVALID, "ORIGIN"),
        (NewRequest(asked_from="card:1", last=10), Kind.INVALID, "ORIGIN"),
        (NewRequest(asked_from="board:ghost", last=10), Kind.NOT_FOUND, "ORIGIN"),
    ],
)
def test_a_request_that_cannot_be_made_creates_no_card(instance, req, kind, code):
    e = refusal(lambda: instance.cards.create(req))
    assert (e.kind, e.code) == (kind, code)
    assert instance.cards.list().cards == []
