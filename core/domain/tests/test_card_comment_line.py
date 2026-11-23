"""A comment on a line of a file deposited on a card (`Comment.line`): written with its anchor, checked on the text as `Cards.source`
numbers it, all or none, told once. Through `Cards`, on an in-memory ledger."""

import pytest

from debussy.card import Comment, NewCard
from debussy.card import journal as j
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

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

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "done"
end = "success"

"""

TEXT = "premier\nsecond\n\ntroisième\n"
HANDLER = Caller("session", "id-0001")


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def card(world, tmp_path):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))  # its handler, id-0001
    f = tmp_path / "notes.md"
    f.write_text(TEXT)
    world.notes = world.cards.deposit("1", "notes", f, HANDLER).id
    return world


def test_a_line_comment_is_written_with_its_anchor(card):
    out = card.cards.comment("1", Comment(artifact=card.notes, line=4, text=" À reprendre. "), DIRECTOR)
    assert out.count == 1 and "ligne 4" in out.text and "« troisième »" in out.text
    [c] = card.cards.get("1").artifacts[0].comments
    assert (c.line, c.anchor, c.text, c.validated, c.actor_name) == (4, "troisième", "À reprendre.", False, "director")
    assert card.cards.get("1").journal[-1].kind == "comment"


def test_a_comment_without_a_line_still_means_the_artifact_as_a_whole(card):
    assert kind_of(lambda: card.cards.comment("1", Comment(artifact=card.notes, text="ok"), DIRECTOR)) == (Kind.NOT_FOUND, "CAPTURE")


def test_a_line_past_the_file_is_refused(card):
    assert kind_of(lambda: card.cards.comment("1", Comment(artifact=card.notes, line=5, text="x"), DIRECTOR)) == (
        Kind.INVALID,
        "COMMENT_LINE",
    )
    assert card.cards.comment("1", Comment(artifact=card.notes, line=4, text="x"), DIRECTOR).count == 1  # the last line is there


def test_a_line_takes_a_text_not_a_verdict(card):
    assert kind_of(lambda: card.cards.comment("1", Comment(artifact=card.notes, line=1, validated=True), DIRECTOR)) == (
        Kind.INVALID,
        "COMMENT",
    )
    assert kind_of(lambda: card.cards.comment("1", Comment(artifact=card.notes, line=1), DIRECTOR)) == (Kind.INVALID, "COMMENT")


def test_a_line_on_a_capture_is_refused(world, tmp_path):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    plan, png = tmp_path / "plan.toml", tmp_path / "a.png"
    plan.write_text("[[shots]]\nfile = 'a.png'\nkey = 'home'\ndescription = 'Accueil'\nside = 'after'\nconfig = 'device=mobile'\n")
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 8)
    [shot] = world.cards.deposit_set("1", "screens", [plan, png], HANDLER)
    assert kind_of(lambda: world.cards.comment("1", Comment(artifact=shot.id, line=1, text="x"), DIRECTOR)) == (
        Kind.INVALID,
        "COMMENT_FORM",
    )
    assert world.cards.comment("1", Comment(artifact=shot.id, text="x"), DIRECTOR).count == 1  # line 0: the capture as a whole


def test_a_prototype_a_questionnaire_and_a_link_take_no_line_comment(card, tmp_path):
    page = tmp_path / "a.html"
    page.write_text("<!doctype html><title>x</title>")
    proto = card.cards.deposit("1", "maquette", page, HANDLER).id
    link = card.cards.deposit("1", "pr", None, HANDLER, url="https://github.com/acme/p/pull/1").id
    questions = tmp_path / "q.toml"
    questions.write_text(
        '[[questions]]\nid = "a"\ntext = "Quoi ?"\ncontext = "Ce qui est demandé, et ce qui change selon l option."\noptions = [{ id = "x", label = "X" }, { id = "y", label = "Y" }]\n'
    )
    quiz = card.cards.deposit("1", "questions", questions, HANDLER).id
    for n in (proto, link, quiz):
        assert kind_of(lambda n=n: card.cards.comment("1", Comment(artifact=n, line=1, text="x"), DIRECTOR)) == (
            Kind.INVALID,
            "COMMENT_FORM",
        )
        assert kind_of(lambda n=n: card.cards.source("1", str(n))) == (Kind.INVALID, "COMMENT_FORM")


def test_a_binary_file_has_no_lines(card, tmp_path):
    f = tmp_path / "b.bin"
    f.write_bytes(b"\xff\xfe\x00\x80")
    n = card.cards.deposit("1", "notes", f, HANDLER).id
    assert kind_of(lambda: card.cards.comment("1", Comment(artifact=n, line=1, text="x"), DIRECTOR)) == (Kind.INVALID, "COMMENT_FORM")


def test_a_batch_is_all_or_nothing_and_the_handler_is_told_once(card):
    card.sessions.get("card-1")
    sent = len(card.sessions.get("card-1").messages)
    out = card.cards.comment(
        "1", [Comment(artifact=card.notes, line=1, text="a"), Comment(artifact=card.notes, line=2, text="b")], DIRECTOR
    )
    assert (out.count, out.told) == (2, "queued")
    messages = card.sessions.get("card-1").messages
    assert len(messages) == sent + 1 and "ligne 1" in messages[-1].body and "ligne 2" in messages[-1].body
    before = card.journal.page("card:1").model_dump()
    bad = [Comment(artifact=card.notes, line=1, text="c"), Comment(artifact=card.notes, line=9, text="d")]
    assert kind_of(lambda: card.cards.comment("1", bad, DIRECTOR)) == (Kind.INVALID, "COMMENT_LINE")
    assert card.journal.page("card:1").model_dump() == before


def test_a_mixed_batch_of_a_line_a_capture_and_a_box_tells_the_handler_once(card, tmp_path):
    plan, png, dag = tmp_path / "plan.toml", tmp_path / "a.png", tmp_path / "dag.toml"
    plan.write_text("[[shots]]\nfile = 'a.png'\nkey = 'home'\ndescription = 'Accueil'\nside = 'after'\nconfig = 'device=mobile'\n")
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 8)
    dag.write_text("[[nodes]]\nid = 'b'\nlabel = 'B'\nneeds = []\n")
    [shot] = card.cards.deposit_set("1", "screens", [plan, png], HANDLER)
    place = card.cards.deposit("1", "plan", dag, HANDLER).id
    sent = len(card.sessions.get("card-1").messages)
    batch = [
        Comment(artifact=card.notes, line=2, text="Pourquoi ?"),
        Comment(artifact=shot.id, validated=True, text="Bien."),
        Comment(artifact=place, box="b", text="Pense au cache."),
    ]
    out = card.cards.comment("1", batch, DIRECTOR)
    assert (out.count, out.told) == (3, "queued")
    assert len(card.sessions.get("card-1").messages) == sent + 1
    assert [e.kind for e in card.cards.get("1").journal if e.kind == "comment"] == ["comment"] * 3


def test_the_handler_is_not_told_of_its_own_line_comment(card):
    assert card.cards.comment("1", Comment(artifact=card.notes, line=1, text="a"), HANDLER).told == ""


def test_a_pruned_artifact_refuses(card, tmp_path):
    f = tmp_path / "v2.md"
    f.write_text("deux\n")
    card.cards.deposit("1", "notes", f, HANDLER)
    card.cards.set_state("1", "done")
    card.cards.recap("1", "Le récap.")
    card.cards.prune("1", DIRECTOR)
    assert kind_of(lambda: card.cards.source("1", str(card.notes))) == (Kind.NOT_FOUND, "ARTIFACT")
    assert kind_of(lambda: card.cards.comment("1", Comment(artifact=card.notes, line=1, text="a"), DIRECTOR)) == (
        Kind.NOT_FOUND,
        "ARTIFACT",
    )


def test_source_numbers_the_lines_as_a_comment_checks_them(card):
    assert card.cards.source("1", str(card.notes)).lines == j.source_lines(TEXT) == ["premier", "second", "", "troisième"]
    assert kind_of(lambda: card.cards.source("1", "999")) == (Kind.NOT_FOUND, "ARTIFACT")
    assert kind_of(lambda: card.cards.source("1", "x")) == (Kind.NOT_FOUND, "ARTIFACT")
