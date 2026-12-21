"""What Board tells its stage stewards (card 410, T2), as data: which cards are due and what each is told. The producers are pure and decide on what
they are given: no ledger, no agent. Moved from `test_card_summons.py` with the rule."""

from dataclasses import dataclass

import pytest

from debussy.board.notices import Notice, due, noticed, title_of


@dataclass(frozen=True)
class Alive:
    id: int
    title: str = "T"
    state: str = "staging"
    state_at: str = "2026-11-10T10:00:00Z"
    type: str = ""
    clamped: bool = False


@dataclass(frozen=True)
class Posting:
    role: str
    brief: str
    after: int = 0
    pruning: bool = False
    archiving: bool = False
    threshold: int = 0
    pool: int = 0
    tries: int = 2
    relieve_after: int = 0


STAGE = Posting(role="promoter", brief="")
ARCHIVIST = Posting(role="archivist", brief="", archiving=True)
NOW = "2026-11-10T11:00:00Z"


def stage_of(by_state):
    return lambda state: by_state.get(state)


def test_the_title_of_a_stage_steward_says_the_name_of_the_board_and_the_archivist_its_own():
    assert title_of(STAGE, "staging", "Debussy") == "Stage Steward de l'état staging du board Debussy"
    assert title_of(ARCHIVIST, "prod", "Debussy") == "Archiviste de l'état prod du board Debussy"


def test_the_stage_steward_is_told_in_the_order_the_cards_entered_what_is_there_and_whence_each_came():
    a, b = Alive(2, state_at="2026-11-10T09:00:00Z"), Alive(1)
    waiting = due([b, a], {}, stage_of({"staging": STAGE}), NOW, [])
    assert [c.id for c, _ in waiting] == [2, 1]  # by the time they entered, then their number
    out = noticed(waiting, [b, a], {2: ["build", "staging"], 1: ["staging"]}, lambda s: "")
    assert "venue de `build`" in out[0].text and "Les cartes déjà là : 1." in out[0].text
    assert "née là" in out[1].text and not out[0].archiving
    assert isinstance(out[0], Notice) and (out[0].state, out[0].card.state_at) == ("staging", a.state_at)


def test_a_card_told_its_entry_is_not_told_again_and_a_state_that_names_no_steward_tells_nothing():
    a = Alive(1)
    stage = stage_of({"staging": STAGE})
    assert due([a], {1: ("staging", a.state_at)}, stage, NOW, []) == []
    assert due([Alive(2, "T", "build")], {}, stage, NOW, []) == []
    again = Alive(1, state_at="2026-11-10T10:30:00Z")  # entering again is another entry
    assert len(due([again], {1: ("staging", a.state_at)}, stage, NOW, [])) == 1


def test_a_card_put_aside_is_summoned_by_no_one():
    assert due([Alive(1)], {}, stage_of({"staging": STAGE}), NOW, [1]) == []


def test_a_stage_steward_that_waits_is_told_once_the_card_stayed_long_enough():
    slow = Posting(role="promoter", brief="", after=30)
    stage = stage_of({"staging": slow})
    assert due([Alive(1)], {}, stage, "2026-11-10T10:29:00Z", []) == []
    (waiting,) = due([Alive(1)], {}, stage, "2026-11-10T10:30:00Z", [])
    assert "depuis 2026-11-10T10:00:00Z" in noticed([waiting], [Alive(1)], {}, lambda s: "")[0].text


def test_the_archivist_is_told_the_data_of_a_finished_card_and_those_notices_count_on_its_budget():
    done = Alive(1, state="prod")
    waiting = due([done], {}, stage_of({"prod": ARCHIVIST}), NOW, [])
    (n,) = noticed(waiting, [done], {}, lambda s: "success")
    assert n.archiving and "livrée" in n.text


def test_a_card_brought_back_to_its_entry_is_never_due():
    assert due([Alive(1, clamped=True), Alive(2)], {}, lambda s: Posting("lander", "brief"), "2026-11-10T11:00:00Z", []) == [
        (Alive(2), Posting("lander", "brief"))
    ]


@pytest.mark.proves("583:C2")
def test_a_notice_says_where_the_steward_stands_in_the_engines_count_and_that_it_never_stops_by_itself():
    worn = Posting(role="promoter", brief="", relieve_after=5)
    waiting = [(Alive(1), worn)]
    text = noticed(waiting, [Alive(1)], {}, lambda s: "", {"staging": 3})[0].text
    assert "carte 3 sur 5" in text and "Ne refuse ni ne laisse" in text


@pytest.mark.proves("583:C2")
def test_a_batch_counts_each_card_up_to_the_engines_count_and_a_steward_to_be_born_starts_at_one():
    worn = Posting(role="promoter", brief="", relieve_after=5)
    cards = [Alive(1), Alive(2)]
    waiting = [(c, worn) for c in cards]
    both = noticed(waiting, cards, {}, lambda s: "", {"staging": 3})
    assert ["carte 2 sur 5" in both[0].text, "carte 3 sur 5" in both[1].text] == [True, True]
    born = noticed(waiting, cards, {}, lambda s: "")
    assert ["carte 1 sur 5" in born[0].text, "carte 2 sur 5" in born[1].text] == [True, True]


@pytest.mark.proves("583:C2")
def test_past_its_count_a_card_says_the_relief_comes_at_the_next_rest():
    worn = Posting(role="promoter", brief="", relieve_after=2)
    text = noticed([(Alive(1), worn)], [Alive(1)], {}, lambda s: "", {"staging": 3})[0].text
    assert "carte 3, au-delà des 2" in text and "Ne refuse ni ne laisse" in text


@pytest.mark.proves("583:C2")
def test_a_state_without_a_relief_count_is_told_as_before():
    plain = noticed([(Alive(1), STAGE)], [Alive(1)], {}, lambda s: "", {"staging": 3})[0].text
    assert "Ta relève" not in plain and "sur" not in plain
    assert plain == noticed([(Alive(1), STAGE)], [Alive(1)], {}, lambda s: "")[0].text
