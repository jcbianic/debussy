"""What a card's marks say (`card.marks`): where each deposit of the card falls in its handler's thread. A pure rule, on bare values: the
card's artifact groups, and the runs of its handler."""

from types import SimpleNamespace as Bare

from debussy.card import NewCard
from debussy.card import marks as mk
from debussy.card import relations as rel
from debussy.kernel.caller import Caller

NOW = "2026-11-08T12:00:00Z"


def run(n, started, ended="", status="done"):
    return rel.Run(id=f"r{n}", session="s", n=n, status=status, started_at=started, ended_at=ended or None)


def deposit(id, at, name="cadrage.md", actor="s", actor_name="Vivaldi", pruned=False):
    return Bare(id=id, type="framing", label="Cadrage", name=name, at=at, actor=actor, actor_name=actor_name, pruned=pruned)


def groups(*versions):
    """One group, one type `framing`, a version per list of deposits."""
    kept = [Bare(n=i + 1, deposits=list(v)) for i, v in enumerate(versions)]
    return [Bare(types=[Bare(type="framing", label="Cadrage", form="file", versions=kept)])]


TWO_RUNS = [run(1, "2026-11-08T10:00:00Z", "2026-11-08T10:30:00Z"), run(2, "2026-11-08T11:00:00Z", "2026-11-08T11:30:00Z")]


def test_a_deposit_made_during_the_second_run_is_a_mark_of_that_run_before_its_reply():  # 555:C1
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


def test_a_deposit_between_two_runs_goes_under_the_reply_of_the_last_run_that_ended_whoever_made_it():  # 555:C2
    delegate = deposit(42, "2026-11-08T10:45:00Z", actor="d1", actor_name="Chopin")
    director = deposit(43, "2026-11-08T10:50:00Z", actor="director", actor_name="Directeur")
    got = mk.marks(groups([delegate], [director]), TWO_RUNS, NOW)
    assert [(m.where, m.run, m.actor_name, m.version) for m in got] == [("reply", 1, "Chopin", 1), ("reply", 1, "Directeur", 2)]


def test_a_deposit_made_during_a_run_that_has_not_ended_is_during_it():  # 555:C3
    going = [run(1, "2026-11-08T10:00:00Z", status="running")]
    [m] = mk.marks(groups([deposit(41, "2026-11-08T11:59:00Z")]), going, NOW)
    assert (m.where, m.run) == ("during", 1)


def test_a_lost_run_lasts_until_the_next_one_begins():
    lost = [run(1, "2026-11-08T10:00:00Z", status="lost"), run(2, "2026-11-08T11:00:00Z", "2026-11-08T11:30:00Z")]
    [m] = mk.marks(groups([deposit(41, "2026-11-08T10:50:00Z")]), lost, NOW)
    assert (m.where, m.run) == ("during", 1)


def test_a_deposit_before_the_first_run_or_with_no_handler_is_a_lead_mark():  # 555:C6
    [early] = mk.marks(groups([deposit(41, "2026-11-08T09:00:00Z")]), TWO_RUNS, NOW)
    [bare] = mk.marks(groups([deposit(41, "2026-11-08T11:10:00Z")]), [], NOW)
    assert [(early.where, early.run), (bare.where, bare.run)] == [("lead", 0), ("lead", 0)]


def test_two_files_of_one_version_by_one_author_are_one_mark_with_two_files():  # 555:C6
    got = mk.marks(groups([deposit(41, "2026-11-08T11:10:00Z", "a.md"), deposit(42, "2026-11-08T11:11:00Z", "b.md")]), TWO_RUNS, NOW)
    assert [[(f.id, f.name) for f in m.files] for m in got] == [[(41, "a.md"), (42, "b.md")]]


def test_two_versions_are_two_marks_and_the_first_is_replaced_by_the_latest():  # 555:C6
    got = mk.marks(groups([deposit(41, "2026-11-08T10:10:00Z")], [deposit(50, "2026-11-08T11:10:00Z")]), TWO_RUNS, NOW)
    assert [(m.version, m.latest, m.state, m.run) for m in got] == [(1, 2, "replaced", 1), (2, 2, "current", 2)]


def test_a_pruned_file_keeps_its_mark_and_says_it_is_pruned():  # 555:C6
    [m] = mk.marks(groups([deposit(41, "2026-11-08T11:10:00Z", pruned=True)]), TWO_RUNS, NOW)
    assert [(f.id, f.pruned) for f in m.files] == [(41, True)]


def test_the_marks_follow_the_order_of_the_journal():
    got = mk.marks(groups([deposit(60, "2026-11-08T11:10:00Z")], [deposit(50, "2026-11-08T11:20:00Z")]), TWO_RUNS, NOW)
    assert [m.files[0].id for m in got] == [50, 60]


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


def test_a_card_whose_handler_ran_and_deposited_carries_the_mark(world, tmp_path):  # 555:C1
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
