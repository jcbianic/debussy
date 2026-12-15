"""A demand (ADR 0044): the Director asks, at the card's creation or at a gate, for artifacts for a step ahead, each required or
optional. It is a line of the journal that the board reads to judge the entry into that step. Through `Cards`, on an in-memory ledger."""

import pytest

from conftest import seen_of
from debussy.card import Ask, Change, Decide, NewCard
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Demandes"

[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.artifacts]]
id = "proto"
label = "Le prototype"
[[types.artifacts]]
id = "shots"
label = "Les captures"
[[types.artifacts]]
id = "demo"
label = "La démo"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

[[states]]
id = "framing"

[[states]]
id = "build"
from = ["framing", "review"]
when = { decision = "framing" }
demandable = ["framing", "shots", "proto"]

[[states]]
id = "review"
from = ["build"]
when = [{ artifact = "demo" }, { demanded = true }]
demandable = ["shots", "proto"]

[[states]]
id = "delivered"
from = ["review"]

"""

HANDLER = Caller("session", "id-0001")


def code(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def world_(world):
    world.define("dem", BOARD)
    return world


def new(w, ask=None, board="dem"):
    return str(w.cards.create(NewCard(title="Un tableau", board=board, ask=ask)).id)


def deposit(w, c, type, tmp_path, caller=HANDLER):
    f = tmp_path / f"{type}.txt"
    f.write_text("x")
    return w.cards.deposits.deposit(c, type, [f], caller)[0]


def kinds(w, c):
    return [x.kind for x in w.cards.get(c).journal]


def test_a_card_created_with_a_demand_has_its_line_right_after_its_birth_aimed_at_the_next_step(world_):
    c = new(world_, Ask(required=["framing"], optional=["proto"]))
    d = world_.cards.get(c)
    assert [x.kind for x in d.journal] == ["created", "state", "demand"]
    assert [(x.state, x.type, x.required, x.deposited, x.always) for x in d.demands] == [
        ("build", "framing", True, False, False),
        ("build", "proto", False, False, False),
    ]
    assert d.demands[0].state_label == "build" and d.demands[0].type_label == "Le cadrage" and d.demands[0].missing
    assert d.journal[2].text == "pour « build » : « Le cadrage » (obligatoire), « Le prototype » (facultatif)"


def test_a_demand_that_is_wrong_leaves_no_card(world_):
    assert code(lambda: new(world_, Ask(required=["plan"]))) == (Kind.INVALID, "ARTIFACT")
    assert code(lambda: new(world_, Ask())) == (Kind.INVALID, "DEMAND")
    assert world_.cards.list().total == 0


def test_the_director_alone_demands(world_):
    c = new(world_)
    assert code(lambda: world_.cards.write(c, Ask(required=["demo"]), HANDLER)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert code(lambda: world_.cards.create(NewCard(title="x", board="dem", ask=Ask(required=["demo"])), HANDLER)) == (
        Kind.REFUSED,
        "DIRECTOR_ONLY",
    )
    assert kinds(world_, c) == ["created", "state"]


def test_a_demand_is_written_and_told_to_the_handler(world_):
    c = new(world_)
    w = world_.cards.write(c, Ask(to="review", required=["shots"], optional=["proto"]))
    assert w.entry.kind == "demand" and w.entry.state == "framing" and w.told in ("resumed", "queued", "started")
    last = world_.sessions.get("card-1").messages[-1].body
    assert "pour « review » : « Les captures » (obligatoire), « Le prototype » (facultatif)" in last


def test_the_last_demand_of_a_step_replaces_the_one_before_and_those_of_other_steps_stay(world_):
    c = new(world_)
    world_.cards.write(c, Ask(to="build", required=["framing"]))
    world_.cards.write(c, Ask(to="review", required=["shots"]))
    world_.cards.write(c, Ask(to="build", optional=["proto"]))
    got = [(x.state, x.type, x.required) for x in world_.cards.get(c).demands]
    assert got == [("build", "proto", False), ("review", "shots", True)]
    assert kinds(world_, c).count("demand") == 3  # the journal keeps what was asked, it never rewrites


@pytest.mark.parametrize(
    ("ask", "expected"),
    [
        (Ask(required=["plan"]), (Kind.INVALID, "ARTIFACT")),
        (Ask(to="framing", required=["shots"]), (Kind.INVALID, "STEP")),
        (Ask(to="mars", required=["shots"]), (Kind.INVALID, "STATE")),
        (Ask(required=["shots"], optional=["shots"]), (Kind.INVALID, "DEMAND")),
        (Ask(to="review", required=["framing"]), (Kind.INVALID, "DEMAND")),  # declared by the type, not demandable for `review`
    ],
)
def test_a_demand_is_refused_when_the_board_cannot_serve_it(world_, ask, expected):
    c = new(world_)
    assert code(lambda: world_.cards.write(c, ask)) == expected
    assert kinds(world_, c) == ["created", "state"]


def test_a_demand_for_a_step_that_never_applies_it_is_refused(world_):
    c = new(world_)
    assert code(lambda: world_.cards.write(c, Ask(to="delivered", required=["demo"]))) == (Kind.INVALID, "DEMAND")


def test_the_right_is_checked_before_the_board(world_):
    loose = new(world_, board="")
    assert code(lambda: world_.cards.write(loose, Ask(required=["demo"]), HANDLER)) == (Kind.REFUSED, "DIRECTOR_ONLY")


def test_a_card_on_no_board_or_archived_is_not_asked_anything(world_):
    loose = new(world_, board="")
    assert code(lambda: world_.cards.write(loose, Ask(required=["demo"]))) == (Kind.INVALID, "NO_BOARD")
    c = new(world_)
    world_.cards.set(c, Change.archived())
    assert code(lambda: world_.cards.write(c, Ask(required=["demo"]))) == (Kind.REFUSED, "ARCHIVED")


def test_a_step_is_entered_once_what_was_demanded_for_it_is_deposited_after_the_demand_and_an_optional_never_stops_it(world_, tmp_path):
    c = new(world_)
    deposit(world_, c, "framing", tmp_path)
    world_.cards.write(c, Decide(seen=seen_of(world_.cards, c), decision="framing", option="go"))
    world_.cards.set(c, Change.to_state("build"))
    deposit(world_, c, "shots", tmp_path)  # before the demand: it does not answer it
    deposit(world_, c, "demo", tmp_path)
    world_.cards.write(c, Ask(required=["shots"], optional=["proto"]))
    with pytest.raises(DomainError) as e:
        world_.cards.set(c, Change.to_state("review"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "CONDITION")
    assert e.value.why == "pour entrer dans review, il faut les artefacts demandés : « Les captures »"
    assert [m.refused for m in world_.cards.get(c).moves if m.state == "review"] == [e.value.why]
    deposit(world_, c, "shots", tmp_path)  # after it: the optional prototype is still missing, and does not matter
    assert world_.cards.set(c, Change.to_state("review")).state == "review"
    d = world_.cards.get(c)
    assert [(x.type, x.deposited, x.missing) for x in d.demands] == [("shots", True, False), ("proto", False, False)]


def test_a_decision_and_a_demand_are_one_gesture_and_neither_is_written_when_one_fails(world_, tmp_path):
    c = new(world_)
    deposit(world_, c, "framing", tmp_path)
    before = kinds(world_, c)
    bad = Decide(seen=seen_of(world_.cards, c), decision="framing", option="go", ask=Ask(required=["plan"]))
    assert code(lambda: world_.cards.write(c, bad)) == (Kind.INVALID, "ARTIFACT")
    assert kinds(world_, c) == before and world_.cards.get(c).decisions == []  # an invalid demand: no decision either
    refused = Decide(seen=seen_of(world_.cards, c), decision="framing", option="revise", ask=Ask(required=["shots"]))
    assert code(lambda: world_.cards.write(c, refused)) == (Kind.INVALID, "NOTE")
    assert kinds(world_, c) == before  # a decision refused by its board: no demand
    ok = world_.cards.write(
        c, Decide(seen=seen_of(world_.cards, c), decision="framing", option="go", ask=Ask(required=["shots"], to="review"))
    )
    assert ok.taken.green and kinds(world_, c)[-2:] == ["decision", "demand"]
    assert "pour « review »" in world_.sessions.get("card-1").messages[-1].body


def test_a_session_may_not_ask_through_a_decision_either(world_, tmp_path):
    c = new(world_)
    deposit(world_, c, "framing", tmp_path)
    d = Decide(seen=seen_of(world_.cards, c), decision="framing", option="go", ask=Ask(required=["shots"]))
    assert code(lambda: world_.cards.write(c, d, HANDLER)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert "decision" not in kinds(world_, c)


def test_a_card_says_which_steps_a_demand_may_aim_at(world_):
    c = new(world_)
    assert [(s.state, s.label) for s in world_.cards.get(c).ask_steps] == [("build", "build"), ("review", "review")]
    assert [s.demandable for s in world_.cards.get(c).ask_steps] == [
        ["framing", "shots", "proto"],
        ["shots", "proto"],
    ]  # what each step offers
    states = {s.id: s.demandable for s in world_.boards.get("dem").board.states}
    assert states == {"framing": [], "build": ["framing", "shots", "proto"], "review": ["shots", "proto"], "delivered": []}
    assert world_.cards.get(new(world_, board="")).ask_steps == []  # a card on no board offers none


def tile(w, c):
    """What the card's tile shows of its types (board's reading) and what its page shows: the same."""
    on = w.cards.reads.on_board("dem")
    board = next(p for col in on.columns for st in col.states for p in st.cards if str(p.card.id) == c).activity.deposited
    page = w.cards.get(c).activity.deposited
    assert board == page
    return [(x.id, x.count, x.asked) for x in board]


def test_a_tile_shows_only_what_is_deposited_and_what_the_director_asked_for_and_is_still_missing(world_, tmp_path):
    c = new(world_)
    assert tile(world_, c) == []
    deposit(world_, c, "framing", tmp_path)
    assert tile(world_, c) == [("framing", 1, "")]
    world_.cards.write(c, Ask(required=["proto"]))
    assert tile(world_, c) == [("framing", 1, ""), ("proto", 0, "required")]  # asked, in the order the type declares
    deposit(world_, c, "proto", tmp_path)  # after the demand: an ordinary deposit again
    assert tile(world_, c) == [("framing", 1, ""), ("proto", 1, "")]


def test_an_optional_demand_says_so_and_a_deposit_made_before_the_demand_keeps_its_count_and_stays_asked(world_, tmp_path):
    c = new(world_)
    world_.cards.write(c, Ask(optional=["proto"]))
    assert tile(world_, c) == [("proto", 0, "optional")]
    deposit(world_, c, "framing", tmp_path)
    deposit(world_, c, "shots", tmp_path)
    world_.cards.write(c, Ask(required=["shots"]))  # the last demand of a step replaces the one before
    assert tile(world_, c) == [("framing", 1, ""), ("shots", 1, "required")]


def test_an_optional_demand_never_served_is_forgotten_once_the_card_is_past_its_step(world_, tmp_path):
    c = new(world_)
    deposit(world_, c, "framing", tmp_path)
    world_.cards.write(c, Decide(seen=seen_of(world_.cards, c), decision="framing", option="go"))
    world_.cards.set(c, Change.to_state("build"))
    deposit(world_, c, "demo", tmp_path)
    world_.cards.write(c, Ask(optional=["proto"], to="review"))
    assert ("proto", 0, "optional") in tile(world_, c)
    world_.cards.set(c, Change.to_state("review"))
    assert all(t != "proto" for t, _, _ in tile(world_, c))


# ---- the wish: a demand with no step, never in the way (card 536, ADR 0044 D1 bis)


def wish(*types, note=""):
    return Ask(anytime=True, optional=list(types), note=note)


@pytest.mark.proves("536:C2")
def test_536_c2_a_wish_for_avant_apres_is_listed_with_no_step_and_told_to_the_handler(world_):
    c = new(world_)
    w = world_.cards.write(c, wish("demo"))
    assert w.entry.kind == "demand" and w.entry.state == "framing" and w.told in ("resumed", "queued", "started")
    assert [(x.state, x.state_label, x.type, x.required, x.deposited, x.missing) for x in world_.cards.get(c).demands] == [
        ("", "", "demo", False, False, False)
    ]
    assert world_.cards.get(c).journal[-1].text == "sans étape : « La démo » (facultatif)"
    assert "sans étape : « La démo » (facultatif)" in world_.sessions.get("card-1").messages[-1].body


@pytest.mark.proves("536:C4")
def test_536_c4_a_card_at_landing_may_still_be_given_a_wish(world_, tmp_path):
    c = new(world_)
    deposit(world_, c, "framing", tmp_path)
    world_.cards.write(c, Decide(seen=seen_of(world_.cards, c), decision="framing", option="go"))
    world_.cards.set(c, Change.to_state("build"))
    deposit(world_, c, "demo", tmp_path)
    world_.cards.set(c, Change.to_state("review"))
    world_.cards.set(c, Change.to_state("delivered"))
    assert code(lambda: world_.cards.write(c, Ask(optional=["shots"]))) == (Kind.INVALID, "STEP")  # a demand has no step left to aim at
    world_.cards.write(c, wish("shots"))
    assert [x.type for x in world_.cards.get(c).demands] == ["shots"]


@pytest.mark.proves("536:C5")
def test_536_c5_the_note_is_in_the_line_and_in_the_handlers_message_on_one_line(world_):
    c = new(world_)
    world_.cards.write(c, wish("demo", note="  avant,\n  après   côte à côte  "))
    line = world_.cards.get(c).journal[-1].text
    assert line.splitlines() == ["sans étape : « La démo » (facultatif)", "Note : avant, après côte à côte"]
    assert "Note : avant, après côte à côte" in world_.sessions.get("card-1").messages[-1].body


@pytest.mark.proves("536:C6")
def test_536_c6_a_deposit_after_the_wish_marks_it_deposited_and_pending_lets_it_go(world_, tmp_path):
    c = new(world_)
    world_.cards.write(c, wish("demo"))
    assert [(x.id, x.asked) for x in world_.cards.get(c).activity.deposited] == [("demo", "optional")]
    deposit(world_, c, "demo", tmp_path)
    assert [(x.type, x.deposited, x.missing) for x in world_.cards.get(c).demands] == [("demo", True, False)]
    assert [(x.id, x.count, x.asked) for x in world_.cards.get(c).activity.deposited] == [("demo", 1, "")]


@pytest.mark.proves("536:C7")
def test_536_c7_a_sessions_wish_is_refused(world_):
    c = new(world_)
    assert code(lambda: world_.cards.write(c, wish("demo"), HANDLER)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert kinds(world_, c) == ["created", "state"]


@pytest.mark.proves("536:C7")
def test_536_c7_a_wish_with_a_step_or_a_required_type_is_refused(world_):
    c = new(world_)
    assert code(lambda: world_.cards.write(c, Ask(anytime=True, to="review", optional=["shots"]))) == (Kind.INVALID, "DEMAND")
    assert code(lambda: world_.cards.write(c, Ask(anytime=True, required=["shots"]))) == (Kind.INVALID, "DEMAND")
    assert kinds(world_, c) == ["created", "state"]


def test_536_wishes_add_up_a_second_wish_does_not_replace_the_first(world_):
    c = new(world_)
    world_.cards.write(c, wish("demo"))
    world_.cards.write(c, wish("framing"))
    world_.cards.write(c, Ask(to="review", required=["shots"]))  # a demand for a step, beside the wishes
    got = {(x.state, x.type) for x in world_.cards.get(c).demands}
    assert got == {("", "demo"), ("", "framing"), ("review", "shots")}
    assert {x.id: x.asked for x in world_.cards.get(c).activity.deposited} == {
        "demo": "optional",
        "framing": "optional",
        "shots": "required",
    }
