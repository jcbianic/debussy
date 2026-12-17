"""What a card's marks say (`card.marks`): where each deposit of the card falls in its handler's thread. A pure rule, on bare values: the
card's artifact groups, and the runs of its handler."""

from types import SimpleNamespace as Bare

import pytest

from debussy.card import NewCard
from debussy.card import marks as mk
from debussy.card import relations as rel
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.session import Tell

NOW = "2026-11-08T12:00:00Z"


def run(n, started, ended="", status="done"):
    return rel.Run(id=f"r{n}", session="s", n=n, status=status, started_at=started, ended_at=ended or None)


def deposit(id, at, name="cadrage.md", actor="s", actor_name="Vivaldi", pruned=False):
    return Bare(id=id, type="framing", label="Cadrage", name=name, at=at, actor=actor, actor_name=actor_name, pruned=pruned)


def shelves(*types):
    """Groups of bare types, as the domain reads them."""
    return list(types)


def groups(*versions):
    """One group, one type `framing`, a version per list of deposits."""
    kept = [Bare(n=i + 1, deposits=list(v)) for i, v in enumerate(versions)]
    return [Bare(types=[Bare(type="framing", label="Cadrage", form="file", cite=True, versions=kept)])]


TWO_RUNS = [run(1, "2026-11-08T10:00:00Z", "2026-11-08T10:30:00Z"), run(2, "2026-11-08T11:00:00Z", "2026-11-08T11:30:00Z")]


@pytest.mark.proves("555:C1")
def test_a_deposit_made_during_the_second_run_is_a_mark_of_that_run_before_its_reply():
    got = mk.marks(groups([deposit(41, "2026-11-08T11:10:00Z")]), TWO_RUNS, NOW)
    [m] = got
    assert (m.kind, m.where, m.run, m.type, m.label, m.version, m.latest, m.state) == (
        "deposit",
        "during",
        2,
        "framing",
        "Cadrage",
        1,
        1,
        "current",
    )
    assert [(f.id, f.name, f.pruned) for f in m.files] == [(41, "cadrage.md", False)]
    assert (m.actor, m.actor_name, m.at) == ("s", "Vivaldi", "2026-11-08T11:10:00Z")


@pytest.mark.proves("555:C2")
def test_a_deposit_between_two_runs_goes_under_the_reply_of_the_last_run_that_ended_whoever_made_it():
    delegate = deposit(42, "2026-11-08T10:45:00Z", actor="d1", actor_name="Chopin")
    director = deposit(43, "2026-11-08T10:50:00Z", actor="director", actor_name="Directeur")
    got = mk.marks(groups([delegate], [director]), TWO_RUNS, NOW)
    assert [(m.where, m.run, m.actor_name, m.version) for m in got] == [("reply", 1, "Chopin", 1), ("reply", 1, "Directeur", 2)]


@pytest.mark.proves("555:C3")
def test_a_deposit_made_during_a_run_that_has_not_ended_is_during_it():
    going = [run(1, "2026-11-08T10:00:00Z", status="running")]
    [m] = mk.marks(groups([deposit(41, "2026-11-08T11:59:00Z")]), going, NOW)
    assert (m.where, m.run) == ("during", 1)


def test_a_lost_run_lasts_until_the_next_one_begins():
    lost = [run(1, "2026-11-08T10:00:00Z", status="lost"), run(2, "2026-11-08T11:00:00Z", "2026-11-08T11:30:00Z")]
    [m] = mk.marks(groups([deposit(41, "2026-11-08T10:50:00Z")]), lost, NOW)
    assert (m.where, m.run) == ("during", 1)


@pytest.mark.proves("555:C6")
def test_a_deposit_before_the_first_run_or_with_no_handler_is_a_lead_mark():
    [early] = mk.marks(groups([deposit(41, "2026-11-08T09:00:00Z")]), TWO_RUNS, NOW)
    [bare] = mk.marks(groups([deposit(41, "2026-11-08T11:10:00Z")]), [], NOW)
    assert [(early.where, early.run), (bare.where, bare.run)] == [("lead", 0), ("lead", 0)]


@pytest.mark.proves("555:C6")
def test_two_files_of_one_version_by_one_author_are_one_mark_with_two_files():
    got = mk.marks(groups([deposit(41, "2026-11-08T11:10:00Z", "a.md"), deposit(42, "2026-11-08T11:11:00Z", "b.md")]), TWO_RUNS, NOW)
    assert [[(f.id, f.name) for f in m.files] for m in got] == [[(41, "a.md"), (42, "b.md")]]


@pytest.mark.proves("555:C6")
def test_two_versions_are_two_marks_and_the_first_is_replaced_by_the_latest():
    got = mk.marks(groups([deposit(41, "2026-11-08T10:10:00Z")], [deposit(50, "2026-11-08T11:10:00Z")]), TWO_RUNS, NOW)
    assert [(m.version, m.latest, m.state, m.run) for m in got] == [(1, 2, "replaced", 1), (2, 2, "current", 2)]


@pytest.mark.proves("555:C6")
def test_a_pruned_file_keeps_its_mark_and_says_it_is_pruned():
    [m] = mk.marks(groups([deposit(41, "2026-11-08T11:10:00Z", pruned=True)]), TWO_RUNS, NOW)
    assert [(f.id, f.pruned) for f in m.files] == [(41, True)]


def test_the_marks_follow_the_order_of_the_journal():
    got = mk.marks(groups([deposit(60, "2026-11-08T11:10:00Z")], [deposit(50, "2026-11-08T11:20:00Z")]), TWO_RUNS, NOW)
    assert [m.files[0].id for m in got] == [50, 60]


def said(run, text, message=0, at="2026-11-08T11:20:00Z"):
    """A bubble of the handler's thread: a message a run read (`message` its place), or, with none, the reply of the run."""
    return mk.Bubble(run=run, message=message, at=at, text=text)


def cites(text, *versions, bubbles=None, card=12, runs=TWO_RUNS, now=NOW):
    got = mk.marks(groups(*versions), runs, now, card, bubbles if bubbles is not None else [said(2, text)])
    return [m for m in got if m.kind == "cite"]


V1 = [deposit(41, "2026-11-08T10:10:00Z")]
V2 = [deposit(50, "2026-11-08T10:45:00Z")]
DURING = [deposit(51, "2026-11-08T11:10:00Z")]


@pytest.mark.proves("555:C4")
def test_a_reply_that_names_a_type_by_id_label_or_address_cites_it():
    for text in ("voir framing", "voir Cadrage", "voir http://h/cards/12/artifacts/framing/2"):
        [m] = cites(text, V1, V2)
        assert (m.kind, m.where, m.run, m.type, m.files) == ("cite", "reply", 2, "framing", []), text
    [by_address] = cites("http://h/cards/12/artifacts/framing/2?f=50", V1, V2)
    assert (by_address.version, by_address.latest, by_address.at) == (2, 2, "2026-11-08T10:45:00Z")


@pytest.mark.proves("555:C4")
def test_the_article_of_a_label_is_not_part_of_the_word_and_a_bubble_cites_a_type_once():
    labelled = shelves(Bare(types=[Bare(type="framing", label="Le cadrage", form="file", cite=True, versions=[Bare(n=1, deposits=V1)])]))
    got = mk.marks(labelled, TWO_RUNS, NOW, 12, [said(2, "le cadrage, puis cadrage, et framing")])
    assert [(m.kind, m.type) for m in got if m.kind == "cite"] == [("cite", "framing")]


@pytest.mark.proves("555:C5")
def test_a_word_that_is_no_type_of_the_card_cites_nothing():
    assert cites("voir le plan, framings, un autre card /cards/99/artifacts/framing/1", V1) == []


@pytest.mark.proves("555:C4")
def test_an_address_beats_the_word_and_two_versions_by_address_are_two_marks():
    [m] = cites("framing, voir /boards/b/cards/12/artifacts/framing/1", V1, V2)
    assert m.version == 1 and m.state == "replaced"
    got = cites("/cards/12/artifacts/framing/1 puis /cards/12/artifacts/framing/2", V1, V2)
    assert [x.version for x in got] == [1, 2]


@pytest.mark.proves("555:C6")
def test_a_type_with_no_deposit_is_absent_then_v1_once_deposited_and_an_unknown_version_is_missing():
    [none] = cites(
        "voir framing",
    )
    assert (none.version, none.state) == (0, "absent")
    [late] = cites("voir framing", [deposit(41, "2026-11-08T11:50:00Z")])
    assert (late.version, late.state) == (1, "current")
    [gone] = cites("/cards/12/artifacts/framing/7", V1, V2)
    assert (gone.version, gone.latest, gone.state) == (7, 2, "missing")


def test_a_version_is_the_last_deposited_before_the_bubble():
    [m] = cites("framing", V1, V2, bubbles=[said(2, "framing", 5, "2026-11-08T10:40:00Z")])
    assert (m.where, m.message, m.run, m.version, m.state) == ("message", 5, 2, 1, "replaced")


def test_the_longest_label_wins_and_a_passage_cites_one_type():
    both = shelves(
        Bare(
            types=[
                Bare(type="review", label="Revue", form="file", cite=True, versions=[Bare(n=1, deposits=V1)]),
                Bare(type="walkthrough", label="Revue guidée", form="file", cite=True, versions=[Bare(n=1, deposits=V1)]),
            ]
        )
    )
    got = mk.marks(both, TWO_RUNS, NOW, 12, [said(2, "la revue guidée")])
    assert [m.type for m in got if m.kind == "cite"] == ["walkthrough"]


def test_a_citation_of_a_type_the_same_run_deposited_is_dropped_and_a_queued_message_gives_nothing():
    assert cites("framing", DURING, bubbles=[said(2, "framing"), said(2, "framing", 6)]) == []
    assert cites("framing", V1, bubbles=[said(0, "framing", 7)]) == []


def test_a_word_inside_a_name_of_a_session_a_file_or_a_path_is_not_a_citation():  # noise of the measure, card 555
    text = "voir cadrage-546, `cadrage.md`, /tmp/card-12/framing/x.png et framing-12"
    assert cites(text, V1) == []
    assert [m.type for m in cites("le cadrage, puis (framing).", V1)] == ["framing"]


def test_a_type_that_asks_not_to_be_named_is_cited_by_its_address_only():  # measure of the labels, card 555
    quiet = shelves(Bare(types=[Bare(type="framing", label="Cadrage", form="file", cite=False, versions=[Bare(n=1, deposits=V1)])]))
    assert mk.marks(quiet, TWO_RUNS, NOW, 12, [said(2, "le cadrage, framing")]) == mk.marks(quiet, TWO_RUNS, NOW, 12, [])
    [m] = [x for x in mk.marks(quiet, TWO_RUNS, NOW, 12, [said(2, "/cards/12/artifacts/framing/1")]) if x.kind == "cite"]
    assert (m.type, m.version) == ("framing", 1)


DEPOSITS = """
[board]
name = "Deposits"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types.artifacts]]
id = "spec"
label = "Spec"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"
"""


@pytest.mark.proves("555:C1")
def test_a_card_whose_handler_ran_and_deposited_carries_the_mark(world, tmp_path):
    world.define("deposits", DEPOSITS)
    world.at = "2026-11-08T10:00:00Z"
    card = world.cards.create(NewCard(title="Une carte", board="deposits")).id
    me = world.sessions.get(f"card-{card}").session.id
    world.at = "2026-11-08T10:01:00Z"
    f = tmp_path / "a.md"
    f.write_text("x")
    [dep] = world.cards.deposits.deposit(str(card), "spec", [f], Caller("session", me))
    [m] = world.cards.get(str(card)).marks
    assert (m.kind, m.type, m.version, m.run, m.where) == ("deposit", "spec", 1, 1, "during")
    assert [(x.id, x.name) for x in m.files] == [(dep.id, "a.md")]


@pytest.mark.proves("555:C4")
def test_a_message_and_a_reply_that_name_a_type_reach_the_detail_as_citations(world):
    world.define("deposits", DEPOSITS)
    world.at = "2026-11-08T10:00:00Z"
    card = world.cards.create(NewCard(title="Une carte", board="deposits")).id
    name = f"card-{card}"
    world.agent.finish(world.sessions.get(name).runs[0].id, result="rien")
    world.sessions.sweep()
    world.at = "2026-11-08T10:05:00Z"
    told = world.sessions.tell(Tell(name=name, text="Relis la Spec"), DIRECTOR)
    world.agent.finish(told.run, result="J'ai relu spec.")
    world.sessions.sweep()
    detail = world.sessions.get(name)
    message = next(m for m in detail.messages if m.text == "Relis la Spec")
    got = [(m.kind, m.where, m.run, m.message, m.type, m.state) for m in world.cards.get(str(card)).marks]
    assert got == [("cite", "message", 2, message.id, "spec", "absent"), ("cite", "reply", 2, 0, "spec", "absent")]
