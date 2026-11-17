"""What the pass tells about a card, as data (`Summons`) and how it is told (`Pass.deliver`). The producers are pure and decide on what
they are given: no ledger, no agent. The contract of the telling, once per entry and retried by the next pass when it was refused, is
proven here once, through the interface, for the two proofs it keeps (a card's place in a line, an entry told to a master)."""

from debussy.board import Orchestration, SetCapacity
from debussy.card import NewCard
from debussy.card import model as d

LANDING = """
[board]
name = "Livraison"

[[types]]
id = "work"
orchestrator = "card-orchestrator"

[agents.card-orchestrator]
instructions = "Fais avancer la carte."

[[states]]
id = "build"

[[states]]
id = "landing"
"""

STAGE = Orchestration(role="promoter", brief="", after=0)
ARCHIVIST = Orchestration(role="archivist", brief="", archiving=True)


def card(id, state="staging", at="2026-11-10T10:00:00Z", title="T"):
    return d.CardEntry(title, "", id=id, board="b", state=state, state_at=at)


# ---------------------------------------------------------------------------------------------------------- the producers, pure


def test_a_card_in_line_is_told_its_rank_once_and_one_told_already_or_put_aside_is_not():
    cards = {1: card(1, "landing"), 2: card(2, "landing"), 3: card(3, "landing"), 4: card(4, "landing")}
    lines = {"landing": d.lined(1, [(i, c.state_at) for i, c in cards.items()])}
    told = {3: ("landing", cards[3].state_at)}
    out = d.announced(cards, lines, told, aside=[4])
    assert [s.card.id for s in out] == [2]  # 1 holds the place, 3 was told, 4 is aside
    assert "n° 1" in out[0].text and "la carte 1 y a sa place" in out[0].text
    assert out[0].proof == d.Proof("line", ("landing", cards[2].state_at)) and out[0].master is None


def test_a_card_told_it_waits_is_told_its_turn_once_it_has_a_place():
    c = card(1, "landing")
    lines = {"landing": d.lined(1, [(1, c.state_at)])}
    (turn,) = d.announced({1: c}, lines, {1: ("landing", c.state_at)}, aside=[])
    assert turn.text.startswith("À toi") and turn.proof == d.Proof("line", None)
    assert d.announced({1: c}, lines, {}, aside=[]) == []  # never told it waited: no turn to announce


def stage_of(by_state):
    return lambda state: by_state.get(state)


def test_the_stage_master_is_told_in_the_order_the_cards_entered_what_is_there_and_whence_each_came():
    a, b = card(2, at="2026-11-10T09:00:00Z"), card(1, at="2026-11-10T10:00:00Z")
    out = d.staged("b", [b, a], {}, stage_of({"staging": STAGE}), "2026-11-10T11:00:00Z", lambda s: "", lambda n: ["build", "staging"])
    assert [s.card.id for s in out] == [2, 1]  # by the time they entered, then their number
    assert "venue de `build`" in out[0].text and "Les cartes déjà là : 1." in out[0].text
    assert out[0].master == d.Master("b", "stage-b-staging", "Stage master de l'état staging du board b", STAGE)
    assert out[0].proof == d.Proof("stage", ("staging", a.state_at)) and not out[0].archiving


def test_a_card_told_its_entry_is_not_told_again_and_a_state_that_names_no_master_tells_nothing():
    a = card(1)
    stage = stage_of({"staging": STAGE})
    assert d.staged("b", [a], {1: ("staging", a.state_at)}, stage, "2026-11-10T11:00:00Z", lambda s: "", lambda n: []) == []
    assert d.staged("b", [card(2, "build")], {}, stage, "2026-11-10T11:00:00Z", lambda s: "", lambda n: []) == []
    # entering again is another entry
    again = card(1, at="2026-11-10T10:30:00Z")
    assert len(d.staged("b", [again], {1: ("staging", a.state_at)}, stage, "2026-11-10T11:00:00Z", lambda s: "", lambda n: [])) == 1


def test_a_stage_master_that_waits_is_told_once_the_card_stayed_long_enough():
    slow = Orchestration(role="promoter", brief="", after=30)
    c = card(1, at="2026-11-10T10:00:00Z")
    stage = stage_of({"staging": slow})
    assert d.staged("b", [c], {}, stage, "2026-11-10T10:29:00Z", lambda s: "", lambda n: []) == []
    (s,) = d.staged("b", [c], {}, stage, "2026-11-10T10:30:00Z", lambda s: "", lambda n: [])
    assert "depuis 2026-11-10T10:00:00Z" in s.text


def test_the_archivist_is_told_the_data_of_a_finished_card_and_those_summons_count_on_its_budget():
    done = card(1, "prod")
    (s,) = d.staged("b", [done], {}, stage_of({"prod": ARCHIVIST}), "2026-11-10T11:00:00Z", lambda st: "success", lambda n: [])
    assert s.archiving and "livrée" in s.text and s.master is not None and s.master.title.startswith("Archiviste")


# --------------------------------------------------------------------------------------------------------------------- deliver


def test_a_summons_is_proved_only_once_told_and_the_next_pass_tells_what_the_pause_refused(world):
    world.define("land", LANDING)
    world.boards.set_capacity("land", SetCapacity(value=1, state="landing"))
    a, b = (world.cards.create(NewCard(title="Une carte", board="land")).id for _ in range(2))
    world.cards.set_state(str(a), "landing")
    world.paused = True
    world.cards.set_state(str(b), "landing")  # its rank is refused by the pause
    world.cards.sweep()

    def ranks():
        try:
            return [m for m in (m.body for m in world.sessions.get(f"card-{b}").messages) if "n°" in m]
        except Exception:  # no session yet: nothing told
            return []

    assert ranks() == []
    world.paused = False
    world.cards.sweep()
    assert len(ranks()) == 1 and "n° 1" in ranks()[0]
    world.cards.sweep()
    assert len(ranks()) == 1  # proved: not told again
