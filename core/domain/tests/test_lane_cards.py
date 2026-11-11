"""The cards of a lane through `Lanes` (ADR 0024, D6, D8): the Director makes cards join, move from lane to lane, and leave; each card's
orchestrator is told; the board's condition `{ cards }` reads them."""

import pytest

from conftest import LANE_BOARD
from debussy.agent import AssignmentTell, Birth
from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.lane import NewLane

SESSION = Caller("session", "id-0099")

BOARD = (
    LANE_BOARD.format(name="flux")
    .replace('id = "carte"\n', 'id = "carte"\norchestrator = "card-orchestrator"\n', 1)
    .replace('[[states]]\nid = "building"\n', '[[states]]\nid = "draft"\n[[states]]\nid = "building"\n', 1)
    + """
[[lanes.states]]
id = "integrated"
label = "Intégrée"
from = ["building"]
when = { cards = "building" }
[agents.card-orchestrator]
model = "sonnet"
instructions = "Fais avancer la carte."
"""
)


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


def kind_of(fn):
    e = refusal(fn)
    return e.kind, e.code


@pytest.fixture
def flux(world):
    world.define("flux", BOARD)
    return world


def lane(w, id="1.8.0", board="flux", **kw):
    return w.lanes.open(NewLane(id=id, board=board, title=f"La lane {id}", **kw), DIRECTOR)


def card(w, title="Un tableau", board="flux"):
    return w.cards.create(NewCard(title=title, board=board), DIRECTOR).id


def said(w, c):
    return [m.body for m in w.sessions.get(f"card-{c}").messages]


def held(w, id):
    return w.lanes.get(id).cards


def journal(w, id):
    return [(x.kind, x.text) for x in w.lanes.get(id).journal if x.kind in ("joined", "left")]


def test_a_merge_agent_owned_by_a_lane_belongs_to_no_card_and_writes_on_any(flux):
    """The word `lane` is the Card brick's blind spot (its home reads no owner of a brick above): the agent's session is held to no card."""
    lane(flux)
    a = card(flux)
    told = flux.assignments.tell(AssignmentTell(name="merge-1", text="go", birth=Birth(role="merge", owner="lane:1.8.0", cwd="/w")))
    assert flux.cards.home(told.session).card == 0
    assert flux.cards.progress(str(a), "Fusion en cours", Caller("session", told.session)).text == "Fusion en cours"


# ---- join


def test_the_director_makes_several_cards_join_at_once_and_each_orchestrator_is_told_the_branch(flux):
    lane(flux)
    a, b = card(flux, "A"), card(flux, "B")
    done = flux.lanes.join("1.8.0", [a, b], DIRECTOR)
    assert sorted(held(flux, "1.8.0")) == [a, b] and sorted(done.cards) == [a, b]
    assert journal(flux, "1.8.0") == [("joined", str(a)), ("joined", str(b))]
    for c in (a, b):
        assert "`release/1.8.0`" in said(flux, c)[-1] and "debussy lane show --id 1.8.0" in said(flux, c)[-1]  # its branch, its lane
    assert [(t.card, t.outcome, t.why) for t in done.told] == [
        (a, "queued", ""),
        (b, "queued", ""),
    ]  # one message each, its first run asked


def test_the_messages_say_only_the_facts_and_set_no_policy_of_the_instance(flux):
    """Who merges, when and on what validation is the instance's to say, in its agents' instructions: the core says where the card is."""
    lane(flux)
    a = card(flux)
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    flux.lanes.leave("1.8.0", [a], DIRECTOR)
    told = said(flux, a)[-2:]
    assert all("fusion" not in t.lower() and "valid" not in t.lower() and "Lane Master" not in t for t in told)


def test_joining_again_changes_nothing_and_tells_nobody(flux):
    lane(flux)
    a = card(flux)
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    before = said(flux, a)
    again = flux.lanes.join("1.8.0", [a, a], DIRECTOR)
    assert again.cards == [a] and again.told == [] and said(flux, a) == before
    assert journal(flux, "1.8.0") == [("joined", str(a))]


def test_a_card_of_another_board_is_refused_and_nothing_joins(flux):
    flux.define("autre", BOARD.replace('name = "flux"', 'name = "autre"'))
    lane(flux)
    a, elsewhere = card(flux), card(flux, board="autre")
    assert kind_of(lambda: flux.lanes.join("1.8.0", [a, elsewhere], DIRECTOR)) == (Kind.REFUSED, "BOARD")
    assert held(flux, "1.8.0") == [] and journal(flux, "1.8.0") == []  # all or nothing


def test_a_card_that_is_none_an_archived_card_or_no_card_at_all_does_not_join(flux):
    lane(flux)
    a = card(flux)
    flux.cards.archive(str(a))
    assert kind_of(lambda: flux.lanes.join("1.8.0", [a], DIRECTOR)) == (Kind.REFUSED, "ARCHIVED")
    assert kind_of(lambda: flux.lanes.join("1.8.0", [999], DIRECTOR)) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: flux.lanes.join("1.8.0", [], DIRECTOR)) == (Kind.INVALID, "CARDS")
    assert kind_of(lambda: flux.lanes.join("nulle", [a], DIRECTOR)) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_session_may_neither_make_cards_join_nor_leave(flux):
    lane(flux)
    a = card(flux)
    assert kind_of(lambda: flux.lanes.join("1.8.0", [a], SESSION)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    assert kind_of(lambda: flux.lanes.leave("1.8.0", [a], SESSION)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert held(flux, "1.8.0") == [a]


def test_an_archived_lane_takes_no_card(flux):
    lane(flux)
    flux.lanes.archive("1.8.0", DIRECTOR, "finie")
    assert kind_of(lambda: flux.lanes.join("1.8.0", [card(flux)], DIRECTOR)) == (Kind.REFUSED, "ARCHIVED")


# ---- a card in another lane


def test_a_card_of_another_live_lane_is_refused_without_move_and_moved_with_it(flux):
    lane(flux, "1.8.0")
    lane(flux, "1.9.0")
    a = card(flux)
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    e = refusal(lambda: flux.lanes.join("1.9.0", [a], DIRECTOR))
    assert (e.kind, e.code) == (Kind.REFUSED, "IN_LANE") and "1.8.0" in e.why
    assert held(flux, "1.9.0") == [] and held(flux, "1.8.0") == [a]
    done = flux.lanes.join("1.9.0", [a], DIRECTOR, move=True)
    assert done.cards == [a] and held(flux, "1.8.0") == [] and held(flux, "1.9.0") == [a]
    assert journal(flux, "1.8.0") == [("joined", str(a)), ("left", str(a))] and journal(flux, "1.9.0") == [("joined", str(a))]
    assert "release/1.9.0" in said(flux, a)[-1] and "1.8.0" in said(flux, a)[-1]  # one message: where it goes, where it leaves


def test_a_card_of_an_archived_lane_joins_another_without_move(flux):
    lane(flux, "1.8.0")
    lane(flux, "1.9.0")
    a = card(flux)
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    flux.lanes.archive("1.8.0", DIRECTOR, "finie")
    flux.lanes.join("1.9.0", [a], DIRECTOR)
    assert held(flux, "1.9.0") == [a] and held(flux, "1.8.0") == [a]  # the archived lane keeps it until it leaves
    flux.lanes.leave("1.8.0", [a], DIRECTOR)  # leaving an archived lane is still allowed
    assert held(flux, "1.8.0") == []


# ---- leave


def test_a_card_leaves_and_its_orchestrator_is_told_to_aim_at_the_trunk_again(flux):
    lane(flux)
    a, b = card(flux, "A"), card(flux, "B")
    flux.lanes.join("1.8.0", [a, b], DIRECTOR)
    done = flux.lanes.leave("1.8.0", [a], DIRECTOR)
    assert done.cards == [b] and held(flux, "1.8.0") == [b]
    assert journal(flux, "1.8.0")[-1] == ("left", str(a))
    assert "de nouveau la branche par défaut" in said(flux, a)[-1] and "1.8.0" in said(flux, a)[-1]
    assert kind_of(lambda: flux.lanes.leave("1.8.0", [a], DIRECTOR)) == (Kind.NOT_FOUND, "NOT_IN_LANE")


# ---- a card with no orchestrator


def test_a_card_with_no_orchestrator_still_joins_and_the_reason_is_told(world):
    world.add_lane_board("nu")  # its cards have no orchestrator
    lane(world, board="nu")
    a = card(world, board="nu")
    done = world.lanes.join("1.8.0", [a], DIRECTOR)
    assert held(world, "1.8.0") == [a]
    [t] = done.told
    assert (t.card, t.outcome) == (a, "") and "orchestrateur" in t.why


# ---- what the lane reads of its cards


def test_the_condition_cards_reads_the_cards_of_the_lane(flux):
    lane(flux)
    flux.lanes.set_state("1.8.0", "building", DIRECTOR)
    a = card(flux)
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    flux.cards.set_state(str(a), "building")
    assert {m.state: m.refused for m in flux.lanes.get("1.8.0").moves}["integrated"] == ""
    b = card(flux, "B")  # born in the board's first state, not `building`
    flux.cards.set_state(str(b), "building")
    c = card(flux, "C")
    flux.lanes.join("1.8.0", [b, c], DIRECTOR)
    assert kind_of(lambda: flux.lanes.set_state("1.8.0", "integrated", DIRECTOR)) == (Kind.REFUSED, "CONDITION")
    flux.cards.archive(str(c))  # an archived card is not waited for
    assert flux.lanes.set_state("1.8.0", "integrated", DIRECTOR).state == "integrated"


def test_the_lane_shows_its_cards_in_the_columns_of_its_board(flux):
    lane(flux)
    a, b = card(flux, "A"), card(flux, "B")
    card(flux, "Hors lane")
    flux.lanes.join("1.8.0", [a, b], DIRECTOR)
    on = flux.lanes.cards("1.8.0")
    assert on.board == "flux" and on.total == 2
    assert sorted(p.card.title for col in on.columns for s in col.states for p in s.cards) == ["A", "B"]


def test_a_card_a_lane_holds_is_watched_like_any_other_and_the_lane_is_never_told(flux):
    """ADR 0046: a lane is no card; a card it holds is a card of the board, which Card cannot tell apart (it names no lane)."""
    flux.define(
        "flux",
        BOARD + '[agents.gardien]\nfunction = "task-master"\ninstructions = "Relance."\n[watch]\nmaster = "gardien"\nstalled = "1m"\n',
    )
    lane(flux)
    c = card(flux)
    flux.lanes.join("1.8.0", [c], DIRECTOR)
    for _ in range(2):  # the join told its orchestrator: its run, then the one that message woke
        flux.agent.finish(flux.sessions.get(f"card-{c}").runs[-1].id)
        flux.sessions.sweep()
    for _ in range(60):
        flux.clock()
    flux.cards.sweep()
    names = [a.name for a in flux.assignments.list(owner="board:flux").assignments]
    assert names == ["task-flux-1"]  # the card's task master, and none for the lane
    (gardien,) = flux.assignments.list(owner="board:flux").assignments
    assert f"La carte {c} « Un tableau »" in flux.sessions.get(gardien.current.id).messages[-1].body
