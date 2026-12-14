"""The pruning of a finished card (`Cards.deposits.prune`, ADR 0055; the rule in `card.prune`): each type of artifact keeps its last version,
the files of the earlier ones go, except a link (it has no file) and a deposit the Director commented. It needs a recap, and a card
finished or archived. Through the interface, on an in-memory ledger."""

import pytest

from debussy.card import Change, NewCard
from debussy.card.prune import droppable
from debussy.journal import Entry, Journal
from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Élagage"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "demo"
label = "La démo"

[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""


def kind_of(act):
    with pytest.raises(DomainError) as e:
        act()
    return e.value.kind, e.value.code


def put(w, n, type, name):
    f = w.folder.parent / name
    f.write_bytes(b"x")
    return w.cards.deposits.deposit(n, type, [f], DIRECTOR)[0].id


@pytest.fixture
def done(world):
    """Card 1, finished, with a recap. framing: v1 (a), v2 (b), v3 (c); demo: v1 (d); a pull request linked twice."""
    world.define("prunes", BOARD)
    world.at = "2026-11-08T10:00:00Z"
    n = str(world.cards.create(NewCard(title="Une carte", board="prunes")).id)
    world.ids = {
        name: put(world, n, type, name) for type, name in (("framing", "a.md"), ("framing", "b.md"), ("framing", "c.md"), ("demo", "d.md"))
    }
    for i in (1, 2):
        world.cards.deposits.deposit(n, "pr", url=f"https://github.com/acme/p/pull/{i}")
    world.cards.set(n, Change.to_state("done"))
    world.cards.recap(n, "Le récap.")
    return n


def files(w, n):
    return sorted(p.name.split("-", 1)[1] for p in (w.media / n).rglob("*") if p.is_file() and "recap" not in p.name)


# ---- the rule, pure


def test_the_files_of_every_version_but_the_last_of_a_type_are_droppable_but_a_link_a_commented_one_and_one_already_gone(done, world):
    shelves = world.cards.get(done).groups
    some = [t for g in shelves for t in g.types]
    plan = droppable(some)
    assert sorted(plan.dropped) == sorted([world.ids["a.md"], world.ids["b.md"]]) and plan.kept == []


# ---- the verb


def test_it_keeps_the_last_version_of_each_type_and_drops_the_files_of_the_others(world, done):
    got = world.cards.deposits.prune(done)
    assert sorted(got.dropped) == sorted([world.ids["a.md"], world.ids["b.md"]])
    assert files(world, done) == ["c.md", "d.md"]


def test_a_deposit_the_director_commented_is_kept_and_said_so(world, done):
    with world.ledger.lock, world.ledger.transaction():
        Journal(world.ledger).write(
            Entry("card:1", "2026-11-08T11:00:00Z", DIRECTOR, "comment", "Le bandeau déborde.", data={"artifact": str(world.ids["a.md"])})
        )
    got = world.cards.deposits.prune(done)
    assert got.dropped == [world.ids["b.md"]] and got.kept == [world.ids["a.md"]]
    assert files(world, done) == ["a.md", "c.md", "d.md"]


def test_the_journal_says_what_left_and_who_did_it_and_the_views_say_pruned_not_a_dead_link(world, done):
    world.cards.deposits.prune(done)
    line = next(e for e in world.cards.get(done).journal if e.kind == "pruned")
    assert line.actor == "director" and "2" in line.text
    shelf = next(t for g in world.cards.get(done).groups for t in g.types if t.type == "framing")
    assert [[d.pruned for d in v.deposits] for v in shelf.versions] == [[True], [True], [False]]
    assert kind_of(lambda: world.cards.deposits.artifact(done, str(world.ids["a.md"]))) == (Kind.NOT_FOUND, "ARTIFACT")
    assert world.cards.deposits.artifact(done, str(world.ids["c.md"])).name == "c.md"


def test_a_link_is_never_touched(world, done):
    world.cards.deposits.prune(done)
    pr = next(t for g in world.cards.get(done).groups for t in g.types if t.type == "pr")
    assert [d.pruned for v in pr.versions for d in v.deposits] == [False, False]


def test_pruning_again_drops_nothing_and_writes_nothing(world, done):
    world.cards.deposits.prune(done)
    n = len(world.cards.get(done).journal)
    again = world.cards.deposits.prune(done)
    assert again.dropped == [] and len(world.cards.get(done).journal) == n


def test_a_card_with_nothing_to_drop_writes_no_line(world):
    world.define("prunes", BOARD)
    n = str(world.cards.create(NewCard(title="Une seule")).id)
    world.cards.set(n, Change.archived())
    world.cards.recap(n, "Le récap.")
    assert world.cards.deposits.prune(n).dropped == [] and not [e for e in world.cards.get(n).journal if e.kind == "pruned"]


def test_it_is_refused_without_a_recap_on_a_card_at_work_and_for_an_unknown_card(world, done):
    n = str(world.cards.create(NewCard(title="Autre", board="prunes")).id)
    assert kind_of(lambda: world.cards.deposits.prune(n)) == (Kind.REFUSED, "NOT_FINISHED")
    world.cards.set(n, Change.to_state("done"))
    assert kind_of(lambda: world.cards.deposits.prune(n)) == (Kind.REFUSED, "NO_RECAP")
    assert kind_of(lambda: world.cards.deposits.prune("99")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert files(world, done) == ["a.md", "b.md", "c.md", "d.md"]  # nothing dropped by the refusals


def test_an_archived_card_with_a_recap_may_be_pruned_and_unarchiving_does_not_bring_the_files_back(world, done):
    world.cards.set(done, Change.archived())
    world.cards.deposits.prune(done)
    world.cards.set(done, Change.archived(on=False))
    assert files(world, done) == ["c.md", "d.md"]
    assert world.cards.get(done).groups  # the card still reads


def test_a_session_prunes_its_own_card_alone(world, done):
    world.cards.create(NewCard(title="Une autre", board="prunes"))
    mine, other = (Caller("session", world.sessions.get(f"card-{n}").session.id) for n in (1, 2))
    assert kind_of(lambda: world.cards.deposits.prune(done, other)) == (Kind.REFUSED, "NOT_YOURS")
    assert world.cards.deposits.prune(done, mine).dropped


def test_a_deposit_with_no_file_is_never_dropped_whatever_the_form_its_type_has_now(world, done):
    # the board no longer declares the type `pr`: its form falls back to a file, and a link deposited then has no file to drop
    world.define("prunes", BOARD.replace('[[types.artifacts]]\nid = "pr"\nlabel = "La PR"\nform = "link"\n', ""))
    got = world.cards.deposits.prune(done)
    assert sorted(got.dropped) == sorted([world.ids["a.md"], world.ids["b.md"]])  # the two links are not among them
    assert files(world, done) == ["c.md", "d.md"]  # and nothing failed after the line was written


def test_a_deposit_a_named_director_commented_is_kept_too(world, done):
    with world.ledger.lock, world.ledger.transaction():
        Journal(world.ledger).write(
            Entry("card:1", "2026-11-08T11:00:00Z", director("alice"), "comment", "À revoir.", data={"artifact": str(world.ids["a.md"])})
        )
    got = world.cards.deposits.prune(done)
    assert got.kept == [world.ids["a.md"]] and world.ids["a.md"] not in got.dropped
