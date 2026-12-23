"""A card's Director (ADR 0102): the Director of a card is fixed at its birth (`cards.director`, a login; empty: a shared card), and
what awaits the Director counts, for a named Director, his cards and the shared ones. Through the interface, on an in-memory ledger."""

import pytest

from debussy.card import SCHEMA_V24, Answer, NewCard, Split, SubCard
from debussy.kernel.caller import DIRECTOR, Caller, director, engine
from debussy.kernel.director import Login
from debussy.kernel.errors import DomainError
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger

ACT = """
[board]
name = "Act"

[[types]]
id = "idea"
handler = "card-handler"
label = "Idée"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "build"
when = [{ decision = "framing" }, { children = "ended" }]
"""


def _every_placed(on):
    return [p for col in on.columns for s in col.states for p in s.cards]


ALICE, BOB = director("alice"), director("bob")


@pytest.fixture
def act(world):
    world.define("act", ACT)
    return world


def born(w, by: Caller) -> int:
    return int(w.cards.create(NewCard(title="Une carte", board="act"), by).id)


def director_of(w, id: int) -> str:
    return str(w.cards.get(str(id)).card.director)


def session_of(w, card: int) -> Caller:
    return Caller("session", w.cards.get(str(card)).handler.id)


def put_to_the_director(w, id: int, tmp_path, by: Caller) -> None:
    """The card's handler deposits its framing: the card awaits the Director's verdict."""
    f = tmp_path / f"cadrage-{id}.md"
    f.write_text("le cadrage")
    w.cards.deposits.deposit(str(id), "framing", [f], by)


def awaiting(w, caller: Caller) -> list[int]:
    return sorted(a.card.id for a in w.cards.reads.awaiting(caller=caller).cards)


def test_a_card_a_named_director_creates_is_his(act):
    assert director_of(act, born(act, ALICE)) == "alice"


def test_a_card_a_session_of_a_card_creates_is_its_cards_director(act):
    mother = born(act, BOB)
    assert director_of(act, born(act, session_of(act, mother))) == "bob"


def test_a_sub_card_is_its_mothers_director_whoever_splits_it(act):
    mother = born(act, BOB)
    act.cards.split(str(mother), Split(cards=[SubCard(title="a"), SubCard(title="b")]), DIRECTOR)
    assert [director_of(act, n) for n in (mother + 1, mother + 2)] == ["bob", "bob"]


def test_a_sub_card_of_a_shared_card_is_shared_though_a_named_director_splits_it(act):
    mother = born(act, DIRECTOR)
    act.cards.split(str(mother), Split(cards=[SubCard(title="a"), SubCard(title="b")]), ALICE)
    assert [director_of(act, n) for n in (mother + 1, mother + 2)] == ["", ""]


@pytest.mark.parametrize("by", [DIRECTOR, engine("sweep"), Caller("session", "id-0099")], ids=["anonymous", "engine", "session of no card"])
def test_a_card_nobody_signs_is_shared(act, by):
    assert director_of(act, born(act, by)) == ""


@pytest.mark.proves("424:C1")
@pytest.mark.parametrize("by", [ALICE, DIRECTOR], ids=["named", "anonymous"])
def test_a_card_a_director_creates_in_another_s_name_is_that_one_s(act, by):
    id = act.cards.create(NewCard(title="Pour Bob", board="act", director="bob"), by).id
    assert director_of(act, id) == "bob"


@pytest.mark.proves("424:C2")
def test_a_session_that_names_a_director_is_refused_and_no_card_is_born(act):
    mother = born(act, BOB)
    before = act.cards.get(str(mother)).journal
    with pytest.raises(DomainError) as refused:
        act.cards.create(NewCard(title="Détournée", board="act", director="alice"), session_of(act, mother))
    assert refused.value.code == "DIRECTOR"
    assert born(act, DIRECTOR) == mother + 1
    assert act.cards.get(str(mother)).journal == before


@pytest.mark.proves("424:C6")
def test_a_card_that_names_no_director_is_born_as_before(act):
    assert director_of(act, act.cards.create(NewCard(title="Comme avant", board="act"), ALICE).id) == "alice"


@pytest.fixture
def three(act, tmp_path):
    """A card of alice, one of bob, a shared one, each awaiting a verdict."""
    ids = {name: born(act, who) for name, who in (("alice", ALICE), ("bob", BOB), ("shared", DIRECTOR))}
    for n in ids.values():
        put_to_the_director(act, n, tmp_path, session_of(act, n))
    act.ids = ids
    return act


def test_a_named_director_is_awaited_on_his_cards_and_the_shared_ones(three):
    i = three.ids
    assert awaiting(three, BOB) == sorted([i["bob"], i["shared"]])
    assert awaiting(three, ALICE) == sorted([i["alice"], i["shared"]])


@pytest.mark.parametrize("caller", [DIRECTOR, engine("sweep")], ids=["anonymous", "engine"])
def test_the_anonymous_director_is_awaited_on_every_card(three, caller):
    assert awaiting(three, caller) == sorted(three.ids.values())


def test_the_session_of_a_card_sees_every_card_wait(three):
    assert awaiting(three, session_of(three, three.ids["alice"])) == sorted(three.ids.values())


def test_the_counts_and_the_lines_follow_the_caller(three):
    assert three.cards.reads.counts(BOB).awaiting == {"act": 2}
    assert three.cards.reads.counts().awaiting == {"act": 3}
    assert [b.awaiting for b in three.cards.reads.lines(BOB).boards] == [2]
    assert [b.awaiting for b in three.cards.reads.lines().boards] == [3]


def test_the_tally_counts_the_cards_that_are_listed(three):
    got = three.cards.reads.awaiting(caller=BOB)
    assert got.boards["act"].total == len(got.cards) == 2


def test_the_cards_view_says_its_director(three):
    assert [c.director for c in three.cards.list().cards if c.id == three.ids["alice"]] == ["alice"]


def logged(w, *people: tuple[str, str]) -> None:
    w.logins = [Login(login, name, "active", False, False) for login, name in people]


def test_a_view_names_the_director_and_labels_the_state_and_the_type(three):
    logged(three, ("alice", "Alice Martin"))
    mine, bobs, shared = (three.cards.get(str(three.ids[n])).card for n in ("alice", "bob", "shared"))
    assert (mine.director, mine.director_name, mine.requester_name) == ("alice", "Alice Martin", "Alice Martin")
    assert (bobs.director, bobs.director_name) == ("bob", "bob")  # a login the instance does not know reads as it is
    assert (shared.director, shared.director_name) == ("", "")
    assert (mine.state, mine.state_label, mine.type, mine.type_label) == ("framing", "Cadrage", "idea", "Idée")
    listed = {c.id: c for c in three.cards.list().cards}
    placed = {p.card.id: p.card for p in _every_placed(three.cards.reads.on_board("act"))}
    for read in (listed, placed):
        assert (read[mine.id].director_name, read[mine.id].state_label, read[mine.id].type_label) == ("Alice Martin", "Cadrage", "Idée")


def test_a_card_on_a_board_that_no_longer_reads_is_labelled_by_its_ids(three):
    (three.folder / "act.toml").write_text("[[types]")
    three.boards.sweep()
    [mine] = [c for c in three.cards.list().cards if c.id == three.ids["alice"]]
    assert mine.state_label and mine.type_label


def test_the_card_of_another_director_does_not_count_for_the_reader(three):
    def read(caller: Caller) -> dict[str, bool]:
        on = {p.card.id: p.for_reader for p in _every_placed(three.cards.reads.on_board("act", caller=caller))}
        assert on == {n: three.cards.get(str(n), caller).for_reader for n in three.ids.values()}
        return {name: on[n] for name, n in three.ids.items()}

    assert read(ALICE) == {"alice": True, "bob": False, "shared": True}
    assert read(DIRECTOR) == {"alice": True, "bob": True, "shared": True}


def test_what_waits_on_a_board_says_whose_it_is_the_readers_first(three):
    logged(three, ("alice", "Alice Martin"), ("bob", "Bob Roy"))
    waits = three.cards.reads.waiting("act", BOB).cards
    assert [(w.card, w.director_name, w.for_reader) for w in waits] == [
        (three.ids["bob"], "Bob Roy", True),
        (three.ids["shared"], "", True),
        (three.ids["alice"], "Alice Martin", False),
    ]
    assert sum(w.for_reader for w in waits) == three.cards.reads.counts(BOB).awaiting["act"]  # one figure, the sidebar's
    assert all(w.for_reader for w in three.cards.reads.waiting("act").cards)


def test_the_messages_and_the_lines_a_director_signs_name_them(three):
    logged(three, ("alice", "Alice Martin"))
    c = str(three.ids["alice"])
    three.cards.tell(c, "Bonjour", ALICE)
    detail = three.cards.get(c)
    [m] = [m for m in three.sessions.get(detail.handler.id).messages if m.text == "Bonjour"]
    assert (m.sender, m.sender_name) == ("director:alice", "Alice Martin")
    assert "Alice Martin" in {x.actor_name for x in detail.journal}


QUESTIONS = """
[[questions]]
id = "theme"
text = "Quel thème par défaut ?"
context = "La boutique en a deux."
options = [{ id = "system", label = "Celui du système" }, { id = "light", label = "Le clair" }]
"""


def test_an_answer_is_signed_by_the_name_of_the_director_who_gave_it(world, tmp_path):
    asked = '[[types.artifacts]]\nid = "questions"\nlabel = "Questions"\nform = "questionnaire"\n\n[[types.decisions]]'
    world.define("act", ACT.replace("[[types.decisions]]", asked))
    logged(world, ("alice", "Alice Martin"))
    c = str(born(world, ALICE))
    (tmp_path / "questions.toml").write_text(QUESTIONS)
    [q] = world.cards.deposits.deposit(c, "questions", [tmp_path / "questions.toml"], ALICE)
    world.cards.write(c, Answer(artifact=q.id, question="theme", option="system"), ALICE)
    shelf = next(t for g in world.cards.get(c).groups for t in g.types if t.type == "questions")
    answer = shelf.versions[-1].deposits[0].questions[0].answer
    assert (answer.actor, answer.actor_name) == ("director:alice", "Alice Martin")


def test_the_cards_of_a_ledger_before_it_are_shared(tmp_path):
    old = Ledger(tmp_path / "old.sqlite", MIGRATIONS[: MIGRATIONS.index(SCHEMA_V24)], migrate=True)
    old.db.execute(
        "INSERT INTO cards (title, created_at, updated_at, requester_kind, requester_ref)"
        " VALUES ('Avant', '2026-11-01T00:00:00Z', '2026-11-01T00:00:00Z', 'director', '')"
    )
    old.db.commit()
    old.db.close()
    migrated = open_ledger(tmp_path / "old.sqlite", migrate=True)
    assert [r["director"] for r in migrated.db.execute("SELECT director FROM cards")] == [""]
