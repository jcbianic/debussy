"""A comment on a line of a file deposited on a card (`Comment.line`): written with its anchor, checked on the text as `Cards.deposits.source`
numbers it, all or none, told once. Through `Cards`, on an in-memory ledger."""

from dataclasses import replace

import pytest

from debussy.card import Change, Comment, Comments, NewCard
from debussy.card import journal as j
from debussy.journal import Entry
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

ARTIFACTS = """
[[types.artifacts]]
id = "notes"
label = "Les notes"

[[types.artifacts]]
id = "maquette"
label = "La maquette"
form = "prototype"

[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"

[[types.artifacts]]
id = "questions"
label = "Questions"
form = "questionnaire"

[[types.artifacts]]
id = "plan"
label = "Le DAG"
form = "dag"

[[types.artifacts]]
id = "screens"
label = "Les écrans"
form = "captures"
axes = { device = ["mobile"] }
"""

TEXT = "premier\nsecond\n\ntroisième\n"
HANDLER = Caller("session", "id-0001")


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def card(world, tmp_path):
    world.board("work", "self", extra=ARTIFACTS)
    world.cards.create(NewCard(title="Le tri", board="self"))  # its handler, id-0001
    f = tmp_path / "notes.md"
    f.write_text(TEXT)
    world.notes = world.cards.deposits.deposit("1", "notes", [f], HANDLER)[0].id
    return world


def test_a_line_comment_is_written_with_its_anchor(card):
    out = card.cards.write("1", Comment(artifact=card.notes, line=4, text=" À reprendre. "), DIRECTOR)
    assert out.count == 1 and "ligne 4" in out.text and "« troisième »" in out.text
    [c] = card.cards.get("1").artifacts[0].comments
    assert (c.line, c.anchor, c.text, c.mark, c.actor_name) == (4, "troisième", "À reprendre.", None, "director")
    assert card.cards.get("1").journal[-1].kind == "comment"


def test_a_comment_without_a_line_means_the_artifact_as_a_whole(card):
    sent = len(card.sessions.get("card-1").messages)
    out = card.cards.write("1", Comment(artifact=card.notes, text="Dans l'ensemble, oui."), DIRECTOR)
    assert (out.count, out.told) == (1, "queued")
    e = card.cards.get("1").journal[-1]
    assert e.kind == "comment" and e.text.endswith(" : Dans l'ensemble, oui.") and e.text != "Dans l'ensemble, oui."
    [c] = card.cards.get("1").artifacts[0].comments
    assert (c.line, c.text) == (0, "Dans l'ensemble, oui.")
    body = card.sessions.get("card-1").messages[-1].body
    assert len(card.sessions.get("card-1").messages) == sent + 1 and "Dans l'ensemble, oui." in body


def test_an_image_a_prototype_a_link_and_a_dag_take_a_whole_comment_and_a_questionnaire_does_not(card, tmp_path):
    page, dag, questions = tmp_path / "a.html", tmp_path / "dag.toml", tmp_path / "q.toml"
    page.write_text("<!doctype html><title>x</title>")
    dag.write_text("[[nodes]]\nid = 'b'\nlabel = 'B'\nneeds = []\n")
    questions.write_text(
        '[[questions]]\nid = "a"\ntext = "Quoi ?"\ncontext = "Ce qui est demandé, et ce qui change selon l option."\noptions = [{ id = "x", label = "X" }, { id = "y", label = "Y" }]\n'
    )
    proto = card.cards.deposits.deposit("1", "maquette", [page], HANDLER)[0].id
    link = card.cards.deposits.deposit("1", "pr", [], HANDLER, url="https://github.com/acme/p/pull/1")[0].id
    plan = card.cards.deposits.deposit("1", "plan", [dag], HANDLER)[0].id
    quiz = card.cards.deposits.deposit("1", "questions", [questions], HANDLER)[0].id
    for n in (proto, plan, link):
        assert card.cards.write("1", Comment(artifact=n, text="Ensemble."), DIRECTOR).count == 1
    assert "https://github.com/acme/p/pull/1" in card.sessions.get("card-1").messages[-1].body
    assert kind_of(lambda: card.cards.write("1", Comment(artifact=quiz, text="x"), DIRECTOR)) == (Kind.INVALID, "COMMENT_FORM")
    assert kind_of(lambda: card.cards.write("1", Comment(artifact=999, text="x"), DIRECTOR)) == (Kind.NOT_FOUND, "CAPTURE")


def test_a_mark_belongs_to_a_capture_alone(card):
    assert kind_of(lambda: card.cards.write("1", Comment(artifact=card.notes, mark="conform", text="ok"), DIRECTOR)) == (
        Kind.INVALID,
        "COMMENT",
    )


def test_a_line_past_the_file_is_refused(card):
    assert kind_of(lambda: card.cards.write("1", Comment(artifact=card.notes, line=5, text="x"), DIRECTOR)) == (
        Kind.INVALID,
        "COMMENT_LINE",
    )
    assert card.cards.write("1", Comment(artifact=card.notes, line=4, text="x"), DIRECTOR).count == 1  # the last line is there


def test_a_line_takes_a_mark_with_or_without_a_text(card):
    out = card.cards.write("1", Comment(artifact=card.notes, line=4, mark="adjust", text="Pas clair."), DIRECTOR)
    assert out.count == 1 and "ligne 4" in out.text and "« troisième »" in out.text and "invalidée" in out.text and "Pas clair." in out.text
    assert card.cards.write("1", Comment(artifact=card.notes, line=1, mark="conform"), DIRECTOR).count == 1
    [a, b] = card.cards.get("1").artifacts[0].comments
    assert (a.line, a.mark, a.text) == (4, "adjust", "Pas clair.") and (b.line, b.mark, b.text) == (1, "conform", "")
    entry = [e for e in card.journal.page("card:1").lines if e.kind == "comment"][-1]
    assert entry.text == "notes.md:1 : validée"
    assert kind_of(lambda: card.cards.write("1", Comment(artifact=card.notes, line=1), DIRECTOR)) == (Kind.INVALID, "COMMENT")


def test_two_marks_on_two_lines_of_one_artifact_are_both_kept_and_two_on_one_line_are_refused(card):
    batch = [Comment(artifact=card.notes, line=1, mark="conform"), Comment(artifact=card.notes, line=4, mark="adjust")]
    assert card.cards.write("1", Comments(comments=batch), DIRECTOR).count == 2
    assert [(c.line, c.mark) for c in card.cards.get("1").artifacts[0].comments] == [(1, "conform"), (4, "adjust")]
    twice = [Comment(artifact=card.notes, line=2, mark="conform"), Comment(artifact=card.notes, line=2, mark="adjust")]
    assert kind_of(lambda: card.cards.write("1", Comments(comments=twice), DIRECTOR)) == (Kind.INVALID, "COMMENT")


def test_a_range_takes_a_mark(card):
    assert card.cards.write("1", Comment(artifact=card.notes, line=1, end_line=2, mark="conform"), DIRECTOR).count == 1
    [c] = card.cards.get("1").artifacts[0].comments
    assert (c.line, c.end_line, c.mark) == (1, 2, "conform")


def test_a_session_may_not_mark_a_line(card):
    assert kind_of(lambda: card.cards.write("1", Comment(artifact=card.notes, line=1, mark="conform"), HANDLER)) == (
        Kind.REFUSED,
        "NOT_YOURS",
    )


def test_the_handler_is_told_the_line_its_quote_and_the_word_of_a_mark(card):
    sent = len(card.sessions.get("card-1").messages)
    card.cards.write("1", Comment(artifact=card.notes, line=4, mark="adjust", text="Trop vague."), DIRECTOR)
    messages = card.sessions.get("card-1").messages
    assert len(messages) == sent + 1
    body = messages[-1].body
    assert "ligne 4" in body and "« troisième »" in body and "invalidée" in body and "Trop vague." in body
    card.cards.write("1", Comment(artifact=card.notes, line=1, mark="conform"), DIRECTOR)
    assert "validée" in card.sessions.get("card-1").messages[-1].body


def test_a_mark_on_a_line_adds_no_note_on_adjust_and_a_capture_adds_it_once(card, tmp_path):
    card.cards.write("1", Comment(artifact=card.notes, line=4, mark="adjust"), DIRECTOR)
    assert j.ADJUST_NOTE not in card.sessions.get("card-1").messages[-1].body
    plan, png = tmp_path / "plan.toml", tmp_path / "a.png"
    plan.write_text("[[shots]]\nfile = 'a.png'\nkey = 'home'\ndescription = 'Accueil'\nside = 'after'\nconfig = 'device=mobile'\n")
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 8)
    [shot] = card.cards.deposits.deposit("1", "screens", [plan, png], HANDLER)
    batch = [
        Comment(artifact=card.notes, line=1, mark="adjust"),
        Comment(artifact=shot.id, mark="adjust"),
        Comment(artifact=card.notes, line=2, mark="adjust"),
    ]
    card.cards.write("1", Comments(comments=batch), DIRECTOR)
    assert card.sessions.get("card-1").messages[-1].body.count(j.ADJUST_NOTE) == 1


def test_a_line_on_a_capture_is_refused(world, tmp_path):
    world.board("work", "self", extra=ARTIFACTS)
    world.cards.create(NewCard(title="Le tri", board="self"))
    plan, png = tmp_path / "plan.toml", tmp_path / "a.png"
    plan.write_text("[[shots]]\nfile = 'a.png'\nkey = 'home'\ndescription = 'Accueil'\nside = 'after'\nconfig = 'device=mobile'\n")
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 8)
    [shot] = world.cards.deposits.deposit("1", "screens", [plan, png], HANDLER)
    assert kind_of(lambda: world.cards.write("1", Comment(artifact=shot.id, line=1, text="x"), DIRECTOR)) == (
        Kind.INVALID,
        "COMMENT_FORM",
    )
    assert world.cards.write("1", Comment(artifact=shot.id, text="x"), DIRECTOR).count == 1  # line 0: the capture as a whole


def test_a_prototype_a_questionnaire_and_a_link_take_no_line_comment(card, tmp_path):
    page = tmp_path / "a.html"
    page.write_text("<!doctype html><title>x</title>")
    proto = card.cards.deposits.deposit("1", "maquette", [page], HANDLER)[0].id
    link = card.cards.deposits.deposit("1", "pr", [], HANDLER, url="https://github.com/acme/p/pull/1")[0].id
    questions = tmp_path / "q.toml"
    questions.write_text(
        '[[questions]]\nid = "a"\ntext = "Quoi ?"\ncontext = "Ce qui est demandé, et ce qui change selon l option."\noptions = [{ id = "x", label = "X" }, { id = "y", label = "Y" }]\n'
    )
    quiz = card.cards.deposits.deposit("1", "questions", [questions], HANDLER)[0].id
    for n in (proto, link, quiz):
        assert kind_of(lambda n=n: card.cards.write("1", Comment(artifact=n, line=1, text="x"), DIRECTOR)) == (
            Kind.INVALID,
            "COMMENT_FORM",
        )
        assert kind_of(lambda n=n: card.cards.deposits.source("1", str(n))) == (Kind.INVALID, "COMMENT_FORM")


def test_a_binary_file_has_no_lines(card, tmp_path):
    f = tmp_path / "b.bin"
    f.write_bytes(b"\xff\xfe\x00\x80")
    n = card.cards.deposits.deposit("1", "notes", [f], HANDLER)[0].id
    assert kind_of(lambda: card.cards.write("1", Comment(artifact=n, line=1, text="x"), DIRECTOR)) == (Kind.INVALID, "COMMENT_FORM")


def test_a_batch_is_all_or_nothing_and_the_handler_is_told_once(card):
    card.sessions.get("card-1")
    sent = len(card.sessions.get("card-1").messages)
    out = card.cards.write(
        "1", Comments(comments=[Comment(artifact=card.notes, line=1, text="a"), Comment(artifact=card.notes, line=2, text="b")]), DIRECTOR
    )
    assert (out.count, out.told) == (2, "queued")
    messages = card.sessions.get("card-1").messages
    assert len(messages) == sent + 1 and "ligne 1" in messages[-1].body and "ligne 2" in messages[-1].body
    before = card.journal.page("card:1").model_dump()
    bad = [Comment(artifact=card.notes, line=1, text="c"), Comment(artifact=card.notes, line=9, text="d")]
    assert kind_of(lambda: card.cards.write("1", Comments(comments=bad), DIRECTOR)) == (Kind.INVALID, "COMMENT_LINE")
    assert card.journal.page("card:1").model_dump() == before


def test_a_mixed_batch_of_a_line_a_capture_and_a_box_tells_the_handler_once(card, tmp_path):
    plan, png, dag = tmp_path / "plan.toml", tmp_path / "a.png", tmp_path / "dag.toml"
    plan.write_text("[[shots]]\nfile = 'a.png'\nkey = 'home'\ndescription = 'Accueil'\nside = 'after'\nconfig = 'device=mobile'\n")
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 8)
    dag.write_text("[[nodes]]\nid = 'b'\nlabel = 'B'\nneeds = []\n")
    [shot] = card.cards.deposits.deposit("1", "screens", [plan, png], HANDLER)
    place = card.cards.deposits.deposit("1", "plan", [dag], HANDLER)[0].id
    sent = len(card.sessions.get("card-1").messages)
    batch = [
        Comment(artifact=card.notes, line=2, text="Pourquoi ?"),
        Comment(artifact=shot.id, mark="conform", text="Bien."),
        Comment(artifact=place, box="b", text="Pense au cache."),
    ]
    out = card.cards.write("1", Comments(comments=batch), DIRECTOR)
    assert (out.count, out.told) == (3, "queued")
    assert len(card.sessions.get("card-1").messages) == sent + 1
    assert [e.kind for e in card.cards.get("1").journal if e.kind == "comment"] == ["comment"] * 3


def test_a_range_is_written_with_its_end_its_anchor_and_the_diffs_form(card):
    card.sessions.get("card-1")
    sent = len(card.sessions.get("card-1").messages)
    out = card.cards.write(
        "1",
        Comments(
            comments=[
                Comment(artifact=card.notes, line=1, end_line=2, text="Ensemble ?"),
                Comment(artifact=card.notes, line=4, text="Seule"),
            ]
        ),
        DIRECTOR,
    )
    assert out.count == 2 and "lignes 1-2" in out.text and "ligne 4 " in out.text
    messages = card.sessions.get("card-1").messages
    assert len(messages) == sent + 1 and "lignes 1-2" in messages[-1].body
    lines = [e for e in card.cards.get("1").journal if e.kind == "comment"]
    assert lines[0].text.endswith(":1-2 : Ensemble ?") and lines[1].text.endswith(":4 : Seule")
    first, second = card.cards.get("1").artifacts[0].comments
    assert (first.line, first.end_line, first.anchor, first.text) == (1, 2, "premier", "Ensemble ?")
    assert (second.line, second.end_line, second.text) == (4, 4, "Seule")


def test_a_range_ending_on_the_last_line_is_allowed_and_past_it_refused(card):
    assert card.cards.write("1", Comment(artifact=card.notes, line=3, end_line=4, text="x"), DIRECTOR).count == 1
    assert kind_of(lambda: card.cards.write("1", Comment(artifact=card.notes, line=3, end_line=5, text="x"), DIRECTOR)) == (
        Kind.INVALID,
        "COMMENT_LINE",
    )


def test_a_range_needs_a_line_and_an_end_that_does_not_precede_it(card, tmp_path):
    dag = tmp_path / "dag.toml"
    dag.write_text("[[nodes]]\nid = 'b'\nlabel = 'B'\nneeds = []\n")
    place = card.cards.deposits.deposit("1", "plan", [dag], HANDLER)[0].id
    for bad in (
        Comment(artifact=card.notes, line=3, end_line=2, text="x"),
        Comment(artifact=card.notes, line=0, end_line=2, text="x"),
        Comment(artifact=card.notes, end_line=2, mark="conform", text="x"),
        Comment(artifact=place, box="b", end_line=1, text="x"),
    ):
        assert kind_of(lambda bad=bad: card.cards.write("1", bad, DIRECTOR))[0] == Kind.INVALID


def test_a_batch_over_the_limit_is_refused(card):
    batch = [Comment(artifact=card.notes, line=1, text="x")] * 101
    assert kind_of(lambda: card.cards.write("1", Comments(comments=batch), DIRECTOR)) == (Kind.INVALID, "COMMENT")


def test_a_line_written_before_ranges_reads_as_it_did(card):
    old = Entry(
        "card:1",
        "2026-11-08T11:00:00Z",
        DIRECTOR,
        "comment",
        "Vieux",
        data={"artifact": str(card.notes), "line": "2", "anchor": "second"},
        state="framing",
    )
    with card.ledger.lock, card.ledger.transaction():
        card.journal.write(old)
    c = card.cards.get("1").artifacts[0].comments[0]
    assert (c.text, c.line, c.end_line, c.anchor) == ("Vieux", 2, 2, "second")


@pytest.mark.parametrize("text", ["a\u2028b\nc", "a\x0cb\nc", "a\x85b\nc", "a\rb\nc", "a\r\nb\nc"])
def test_source_lines_splits_on_the_exotic_breaks_as_the_console_must(text):
    assert j.source_lines(text) == text.splitlines()
    assert len(j.source_lines(text)) == 3


def test_the_handler_is_not_told_of_its_own_line_comment(card):
    assert card.cards.write("1", Comment(artifact=card.notes, line=1, text="a"), HANDLER).told == ""


def test_a_pruned_artifact_refuses(card, tmp_path):
    f = tmp_path / "v2.md"
    f.write_text("deux\n")
    card.cards.deposits.deposit("1", "notes", [f], HANDLER)
    card.cards.set("1", Change.to_state("done"))
    card.cards.recap("1", "Le récap.")
    card.cards.deposits.prune("1", DIRECTOR)
    assert kind_of(lambda: card.cards.deposits.source("1", str(card.notes))) == (Kind.NOT_FOUND, "ARTIFACT")
    assert kind_of(lambda: card.cards.write("1", Comment(artifact=card.notes, line=1, text="a"), DIRECTOR)) == (
        Kind.NOT_FOUND,
        "ARTIFACT",
    )


def test_source_numbers_the_lines_as_a_comment_checks_them(card):
    assert card.cards.deposits.source("1", str(card.notes)).lines == j.source_lines(TEXT) == ["premier", "second", "", "troisième"]
    assert kind_of(lambda: card.cards.deposits.source("1", "999")) == (Kind.NOT_FOUND, "ARTIFACT")
    assert kind_of(lambda: card.cards.deposits.source("1", "x")) == (Kind.NOT_FOUND, "ARTIFACT")


@pytest.mark.proves("524:C2")
def test_524_a_line_comment_with_an_excerpt_is_written_and_told_with_its_words(card):
    out = card.cards.write("1", Comment(artifact=card.notes, line=4, excerpt="  très   largement ", text="trop long"), DIRECTOR)
    assert card.cards.get("1").journal[-1].text == "notes.md:4 sur « très largement » : trop long"
    entry = [e for e in card.journal.of("card:1") if e.kind == "comment"][-1]
    assert entry.data["excerpt"] == "  très   largement "
    assert "ligne 4 (« troisième ») sur « très largement » : « trop long »" in out.text


@pytest.mark.proves("524:C6")
def test_524_a_deletion_is_told_as_the_words_and_its_text(card):
    out = card.cards.write(
        "1", Comment(artifact=card.notes, line=4, excerpt="très largement", text="Supprimer “très largement”."), DIRECTOR
    )
    assert out.text.endswith("sur « très largement » : « Supprimer “très largement”. »")


@pytest.mark.proves("524:C7")
def test_524_a_comment_without_an_excerpt_keeps_its_text_and_message(card):
    out = card.cards.write("1", Comment(artifact=card.notes, line=4, excerpt="   ", text="trop long"), DIRECTOR)
    assert card.cards.get("1").journal[-1].text == "notes.md:4 : trop long"
    entry = [e for e in card.journal.of("card:1") if e.kind == "comment"][-1]
    assert "excerpt" not in entry.data
    assert " sur « " not in out.text


@pytest.mark.proves("524:C3")
def test_524_an_excerpt_is_refused_without_a_line_with_a_mark_or_too_long(card):
    for bad in (
        Comment(artifact=card.notes, excerpt="mots", text="x"),
        Comment(artifact=card.notes, line=4, excerpt="mots", mark="adjust"),
        Comment(artifact=card.notes, line=4, excerpt="m" * 2001, text="x"),
    ):
        assert kind_of(lambda bad=bad: card.cards.write("1", bad, DIRECTOR)) == (Kind.INVALID, "COMMENT_EXCERPT")
    card.cards.write("1", Comment(artifact=card.notes, line=4, excerpt="m" * 2000, text="x"), DIRECTOR)


@pytest.mark.proves("524:C9")
def test_524_a_second_occurrence_is_said_in_the_text_and_the_message_and_kept_only_past_one(card):
    out = card.cards.write("1", Comment(artifact=card.notes, line=4, excerpt="très", nth=2, text="trop"), DIRECTOR)
    assert card.cards.get("1").journal[-1].text == "notes.md:4 sur « très » (2e occurrence) : trop"
    assert "ligne 4 (« troisième ») sur « très » (2e occurrence) : « trop »" in out.text
    entry = [e for e in card.journal.of("card:1") if e.kind == "comment"][-1]
    assert entry.data["nth"] == "2"
    card.cards.write("1", Comment(artifact=card.notes, line=4, excerpt="très", nth=1, text="encore"), DIRECTOR)
    entry = [e for e in card.journal.of("card:1") if e.kind == "comment"][-1]
    assert "nth" not in entry.data
    assert card.cards.get("1").journal[-1].text == "notes.md:4 sur « très » : encore"


@pytest.mark.proves("524:C8")
def test_524_a_comment_read_back_carries_its_excerpt_and_rank(card):
    card.cards.write("1", Comment(artifact=card.notes, line=4, excerpt="très", nth=2, text="a"), DIRECTOR)
    card.cards.write("1", Comment(artifact=card.notes, line=1, excerpt="premier", text="b"), DIRECTOR)
    card.cards.write("1", Comment(artifact=card.notes, line=2, text="c"), DIRECTOR)
    first, second, old = card.cards.get("1").artifacts[0].comments
    assert (first.excerpt, first.nth) == ("très", 2)
    assert (second.excerpt, second.nth) == ("premier", 1)
    assert (old.excerpt, old.nth) == ("", 1)


@pytest.mark.proves("524:C8")
def test_524_an_unreadable_rank_in_the_journal_reads_as_the_first(card):
    card.cards.write("1", Comment(artifact=card.notes, line=4, excerpt="très", text="a"), DIRECTOR)
    entry = [e for e in card.journal.of("card:1") if e.kind == "comment"][-1]
    with card.cards._store.transaction():
        card.journal.write(replace(entry, id=None, data={**entry.data, "nth": "deux"}))
        card.journal.write(replace(entry, id=None, data={**entry.data, "nth": "0"}))
    assert [c.nth for c in card.cards.get("1").artifacts[0].comments][1:] == [1, 1]


@pytest.mark.proves("524:C11")
def test_524_a_rank_without_words_is_refused(card):
    for bad in (
        Comment(artifact=card.notes, line=4, nth=2, text="x"),
        Comment(artifact=card.notes, line=4, excerpt="  ", nth=2, text="x"),
    ):
        assert kind_of(lambda bad=bad: card.cards.write("1", bad, DIRECTOR)) == (Kind.INVALID, "COMMENT_EXCERPT")
