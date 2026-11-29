"""The recap of a finished card (`Cards.recap`, `recap_of`; the rule in `card.recap`): the archivist's words, then the figures Debussy
computes, kept in the runtime and never in a repository; a line `recap` of the journal says so. Through the interface, on an
in-memory ledger shared with `Sessions` and `Boards`."""

import pytest

from conftest import card_branch
from debussy import git as debussy_git
from debussy.card import Change, NewCard
from debussy.card.recap import Figures, render
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Récaps"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"

[[types.artifacts]]
id = "demo"
label = "La démo"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""


def figures(**over):
    return Figures(
        **{
            "cost_usd": 1.5,
            "total_s": 5400,
            "work_s": 3600,
            "job_run_s": 300,
            "job_queued_s": 120,
            "wait_s": 1200,
            "system_s": 180,
            "runs": 3,
            **over,
        }
    )


# ---- the rule: the words, then the figures


def test_the_recap_is_the_archivists_words_then_a_block_of_figures_debussy_computed():
    text = render("Ce qui a été fait.\n", figures(artifacts=(("demo", 1), ("framing", 2))))
    words, block = text.split("\n## Chiffres\n")
    assert words == "Ce qui a été fait.\n"
    assert block.splitlines() == [
        "",
        "- coût : 1,50 $",
        "- durée : 1h30",
        "- en travail : 1h00 ; exécution des jobs : 5m ; file des jobs : 2m ; en attente du Directeur : 20m ; système : 3m",
        "- runs : 3",
        "- artefacts déposés : demo (1), framing (2)",
        "- aucune mesure",
    ]


def test_a_new_recap_gives_five_parts(world, done):
    t = world.cards.timeline(done)
    text = world.cards.recap(done, "Le récap.").text
    assert t.split.work_s + t.split.job_run_s + t.split.job_queued_s + t.split.wait_s + t.split.system_s == t.total_s
    line = next(x for x in text.splitlines() if x.startswith("- en travail"))
    assert [p.split(" : ")[0] for p in line[2:].split(" ; ")] == [
        "en travail", "exécution des jobs", "file des jobs", "en attente du Directeur", "système"
    ]  # fmt: skip


def test_an_old_recap_is_read_as_it_was_written(world, done):
    world.cards.recap(done, "Le récap.")
    (kept,) = (world.media / done).glob("*-recap.md")
    old = "Le récap.\n\n## Chiffres\n\n- coût : 1,50 $\n- durée : 1h30\n- en travail : 1h00 ; en attente du Directeur : 20m ; système : 10m\n- runs : 3\n"
    kept.write_bytes(old.encode("utf-8"))  # a file of the three-part days: nothing renders it again
    assert world.cards.recap_of(done).text.encode("utf-8") == old.encode("utf-8")


def test_a_card_that_deposited_nothing_says_none():
    assert "- artefacts déposés : aucun\n" in render("x", figures())


def test_a_measured_card_says_its_measure_in_one_line():
    text = render("x", figures(measure="mesure 3f2a1c : source +120 \N{MINUS SIGN}30, test +80 \N{MINUS SIGN}0 (commité)"))
    assert (
        text.endswith("- mesure 3f2a1c : source +120 \N{MINUS SIGN}30, test +80 \N{MINUS SIGN}0 (commité)\n")
        and "aucune mesure" not in text
    )


def test_the_figures_the_archivist_wrote_in_its_words_are_not_the_ones_kept():
    text = render("## Chiffres\n- coût : 99 $", figures())
    assert text.count("## Chiffres") == 2 and "99" in text and "1,50 $" in text  # its words stay as it wrote them; Debussy's come last


# ---- the verbs


@pytest.fixture
def done(world):
    """Card 1, finished: a framing and a demo deposited (the framing twice), then `done`."""
    world.define("recaps", BOARD)
    world.at = "2026-11-08T10:00:00Z"
    n = world.cards.create(NewCard(title="Une carte", board="recaps")).id
    for type, name in (("framing", "a.md"), ("framing", "b.md"), ("demo", "c.gif")):
        f = world.folder.parent / name
        f.write_bytes(b"x")
        world.cards.deposit(str(n), type, [f], DIRECTOR)
    world.cards.set(str(n), Change.to_state("done"), DIRECTOR)
    return str(n)


def test_a_recap_is_kept_in_the_runtime_among_the_card_s_files_never_in_a_repository(world, done):
    got = world.cards.recap(done, "Le récap.\nLa suite.")
    (kept,) = (world.media / done).glob("*-recap.md")
    assert kept.read_text(encoding="utf-8") == world.cards.recap_of(done).text and kept.is_relative_to(world.media)
    assert not kept.is_relative_to(world.folder) and (got.by, got.card) == ("director", 1)


def test_its_figures_are_the_timeline_s_not_computed_again(world, done):
    t = world.cards.timeline(done)
    text = world.cards.recap(done, "Le récap.").text
    assert f"{t.cost_usd:.2f}".replace(".", ",") in text
    assert f"- runs : {sum(1 for p in t.phases for r in p.rows if r.kind == 'run')}\n" in text
    assert "- artefacts déposés : demo (1), framing (2)" in text  # a version of a type, not a file, if they were deposited together


def test_the_recap_counts_the_pull_requests_by_address_not_by_deposit(world, done):
    for url in (
        "https://github.com/a/b/pull/1",
        "https://github.com/a/b/pull/2",
        "https://github.com/a/b/pull/3/",
        "https://github.com/a/b/pull/3",
    ):
        world.cards.deposit(done, "pr", caller=DIRECTOR, url=url)
    assert "pr (3)" in world.cards.recap(done, "Le récap.").text


def test_the_journal_says_who_wrote_it_when_and_its_first_line(world, done):
    world.cards.recap(done, "Le récap.\nLa suite.")
    line = next(e for e in world.cards.get(done).journal if e.kind == "recap")
    assert (line.text, line.actor) == ("Le récap.", "director")
    assert world.cards.get(done).recapped_at == line.at


def test_the_last_recap_is_the_one_that_stands_each_one_a_line_of_the_journal(world, done):
    world.cards.recap(done, "Le premier.")
    world.cards.recap(done, "Le second.")
    assert world.cards.recap_of(done).text.startswith("Le second.")
    assert [e.text for e in world.cards.get(done).journal if e.kind == "recap"] == ["Le premier.", "Le second."]


def test_an_archived_card_keeps_its_recap_and_may_be_given_one(world, done):
    world.cards.set(done, Change.archived(reason="fini"), DIRECTOR)
    world.cards.recap(done, "Après coup.")
    assert world.cards.recap_of(done).text.startswith("Après coup.")


def test_a_card_that_has_no_recap_says_none_and_touches_no_file(world, done):
    assert world.cards.recap_of(done) is None and world.cards.get(done).recapped_at == ""
    assert not world.media.exists() or not list(world.media.glob("*/*-recap.md"))


def kind_of(act):
    with pytest.raises(DomainError) as e:
        act()
    return e.value.kind, e.value.code


def test_a_blank_recap_a_card_still_at_work_and_an_unknown_card_are_refused(world, done):
    assert kind_of(lambda: world.cards.recap(done, "  \n")) == (Kind.INVALID, "TEXT")
    world.cards.create(NewCard(title="En cours", board="recaps"))
    assert kind_of(lambda: world.cards.recap("2", "Trop tôt.")) == (Kind.REFUSED, "NOT_FINISHED")
    assert kind_of(lambda: world.cards.recap("9", "x")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: world.cards.recap_of("9")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: world.cards.recap(done, "x" * 60_000)) == (Kind.INVALID, "RECAP")
    assert [e.kind for e in world.cards.get("2").journal] == ["created", "state"]  # nothing written on the card refused


def test_a_card_on_no_board_has_no_end_so_no_recap_until_it_is_archived(world):
    world.cards.create(NewCard(title="Libre"))
    assert kind_of(lambda: world.cards.recap("1", "x")) == (Kind.REFUSED, "NOT_FINISHED")
    world.cards.set("1", Change.archived(), DIRECTOR)
    assert world.cards.recap("1", "x").card == 1


def test_a_recap_whose_file_is_gone_is_not_found_as_an_artifact_s_is(world, done):
    world.cards.recap(done, "Le récap.")
    for f in (world.media / done).glob("*-recap.md"):
        f.unlink()
    assert kind_of(lambda: world.cards.recap_of(done)) == (Kind.NOT_FOUND, "RECAP")


def test_a_session_signs_its_own_recap_and_writes_on_its_own_card_alone(world, done):
    world.cards.create(NewCard(title="Une autre", board="recaps"))
    mine, other = (Caller("session", world.sessions.get(f"card-{n}").session.id) for n in (1, 2))
    assert world.cards.recap(done, "Par le handler.", mine).by == mine.ref
    assert kind_of(lambda: world.cards.recap(done, "Pas la mienne.", other)) == (Kind.REFUSED, "NOT_YOURS")
    assert [e.actor for e in world.journal.page(f"card:{done}").lines if e.kind == "recap"] == [mine.ref]


def test_a_recap_line_without_a_file_is_no_recap_it_neither_breaks_the_read_nor_counts(world, done):
    from debussy.journal import Entry, Journal

    with world.ledger.lock, world.ledger.transaction():  # a line of before, or by hand
        Journal(world.ledger).write(Entry("card:1", "2026-11-08T11:00:00Z", DIRECTOR, "recap", "écrit à la main"))
    assert world.cards.recap_of(done) is None and world.cards.get(done).recapped_at == ""
    world.cards.recap(done, "Le vrai.")
    assert world.cards.recap_of(done).text.startswith("Le vrai.") and world.cards.get(done).recapped_at != "2026-11-08T11:00:00Z"


def test_a_recap_keeps_the_measure_of_the_card_or_says_there_is_none(world, done):
    assert "- aucune mesure\n" in world.cards.recap(done, "Le récap.").text
    world.cards.measure(done, debussy_git.tree(card_branch(world, done)))
    text = world.cards.recap(done, "Le récap.").text
    assert "- mesure " in text and "source +3 \N{MINUS SIGN}1, test +0 \N{MINUS SIGN}0" in text and "aucune mesure" not in text
