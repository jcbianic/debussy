"""The files the Director sends with a verdict, a line, an answer or a comment (ADR 0080): kept by the card among its media, named by the
line they accompany, told to its handler at their paths in the message that carries the text, served by the card. Through the interface,
on an in-memory ledger shared with `Sessions`, `Assignments` and `Boards`."""

import pytest

from conftest import seen_of
from debussy.card import Answer, Answers, Change, Comment, Decide, NewCard, Write
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError
from debussy.session import Attachment

BOARD = """
[board]
name = "Pièces"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "plan"
label = "Le DAG"
form = "dag"
interactive = "always"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

[[types.journal]]
id = "note"
label = "Une note"

[[states]]
id = "framing"

[[states]]
id = "build"
when = { decision = "framing" }
"""

DAG = (
    "[[nodes]]\nid = 'a'\nlabel = 'Périmètre'\nneeds = []\n"
    "[[nodes.questions]]\nid = 'q1'\ntext = 'Quelle cible ?'\ncontext = 'Ce qui est demandé.'\n"
    "options = [{id='x',label='X'},{id='y',label='Y'}]\n"
)
HANDLER = Caller("session", "id-0001")
PNG = b"\x89PNG\r\n\x1a\nfake"
FILES_MAX = 5


@pytest.fixture
def card(world, tmp_path):
    world.define("p", BOARD)
    c = world.cards.create(NewCard(title="Une carte", board="p"))
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    world.cards.deposits.deposit(str(c.id), "framing", [f])
    world.deposits = set((world.media / str(c.id)).iterdir())  # the artifact's file is the card's too: not an attachment
    return world


def files(*names):
    return [Attachment(name=n, data=PNG + n.encode()) for n in names]


def kept(w, card=1):
    return sorted(set((w.media / str(card)).iterdir()) - w.deposits)


def mail(w):
    return [m.body for m in w.sessions.get("card-1").messages]


def line(w, kind):
    return [x for x in w.journal.page("card:1").lines if x.kind == kind][-1]


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.code


def test_a_decision_with_a_picture_tells_the_handler_its_path_and_the_journal_names_it(card):
    before = len(mail(card))
    card.cards.write(
        "1", Decide(seen=seen_of(card.cards, "1"), decision="framing", option="revise", note="Voir la capture", files=files("a.png"))
    )
    (path,) = kept(card)
    body = mail(card)[before:]
    assert len(body) == 1 and f"- {path} (" in body[0] and body[0].index("Voir la capture") < body[0].index("Fichiers joints")
    taken = line(card, "decision")
    assert [(f.name, f.image) for f in taken.files] == [(path.name, True)]
    assert card.cards.attachment("1", path.name).read_bytes() == PNG + b"a.png"


def test_a_line_written_with_files_names_them_whatever_its_kind(card):
    card.cards.write("1", Write(kind="note", text="regarde", files=files("a.png", "b.txt")))
    assert [f.name.rsplit("-", 1)[-1] for f in line(card, "note").files] == ["a.png", "b.txt"]
    assert len(kept(card)) == 2 and "Fichiers joints" in mail(card)[-1]


def test_a_line_without_files_names_none(card):
    card.cards.write("1", Write(kind="note", text="regarde"))
    assert line(card, "note").files == [] and kept(card) == []


def put_plan(w, tmp_path):
    f = tmp_path / "dag.toml"
    f.write_text(DAG)
    place = w.cards.deposits.deposit("1", "plan", [f], HANDLER)[0].id
    w.deposits = set((w.media / "1").iterdir())
    return place


def test_the_files_of_a_box_sent_ride_the_closing_line_and_its_message(card, tmp_path):
    place = put_plan(card, tmp_path)
    before = len(mail(card))
    card.cards.write("1", Answers(answers=[Answer(artifact=place, question="q1", option="x")], closing="", files=files("a.png")))
    (path,) = kept(card)
    closing = line(card, "closing")  # a send with files writes the line even with no word
    assert [f.name for f in closing.files] == [path.name]
    sent = mail(card)[before:]
    assert len(sent) == 1 and f"- {path} (" in sent[0]


def test_answers_carry_files_by_the_gateway_model(card, tmp_path):
    place = put_plan(card, tmp_path)
    req = Answers(answers=[Answer(artifact=place, question="q1", option="y")], closing="Allons-y.", files=files("a.png"))
    assert req.files[0].name == "a.png"


def test_the_files_of_a_box_comment_go_in_its_message_and_its_line(card, tmp_path):
    place = put_plan(card, tmp_path)
    before = len(mail(card))
    card.cards.write("1", Comment(artifact=place, box="a", text="Pense au cache.", files=files("a.png")))
    (path,) = kept(card)
    assert [f.name for f in line(card, "comment").files] == [path.name]
    sent = mail(card)[before:]
    assert len(sent) == 1 and f"- {path} (" in sent[0]


def test_a_decision_on_a_card_put_aside_keeps_the_paths_in_the_held_message(card):
    card.cards.set("1", Change.aside())
    told = len(mail(card))
    card.cards.write("1", Decide(seen=seen_of(card.cards, "1"), decision="framing", option="go", files=files("a.png")))
    (path,) = kept(card)
    assert len(mail(card)) == told
    card.cards.set("1", Change.aside(on=False))
    assert f"- {path} (" in mail(card)[-1]


def test_a_refused_send_writes_no_line_and_keeps_no_file(card, tmp_path):
    n = len(card.journal.page("card:1").lines)
    assert (
        refusal(
            lambda: card.cards.write(
                "1", Decide(seen=seen_of(card.cards, "1"), decision="framing", option="inconnue", files=files("a.png"))
            )
        )
        == "OPTION"
    )
    place = put_plan(card, tmp_path)
    n = len(card.journal.page("card:1").lines)
    assert (
        refusal(lambda: card.cards.write("1", Answers(answers=[Answer(artifact=place, question="zz", option="x")], files=files("a.png"))))
        == "QUESTION"
    )
    assert refusal(lambda: card.cards.write("1", Comment(artifact=place, box="zz", text="x", files=files("a.png")))) == "COMMENT_BOX"
    assert len(card.journal.page("card:1").lines) == n and kept(card) == []


@pytest.mark.parametrize(
    "sent",
    [
        [Attachment(name=f"{i}.txt", data=b"x") for i in range(FILES_MAX + 1)],
        [Attachment(name="vide.txt", data=b"")],
    ],
    ids=["too many", "empty"],
)
def test_files_over_the_bounds_are_refused_before_anything_is_written(card, sent):
    n = len(card.journal.page("card:1").lines)
    assert (
        refusal(lambda: card.cards.write("1", Decide(seen=seen_of(card.cards, "1"), decision="framing", option="go", files=sent)))
        == "FILES"
    )
    assert refusal(lambda: card.cards.write("1", Write(kind="note", text="x", files=sent))) == "FILES"
    assert len(card.journal.page("card:1").lines) == n and kept(card) == []


def test_a_name_a_line_carries_is_served_and_any_other_is_not(card):
    card.cards.write("1", Write(kind="note", text="regarde", files=files("a.png")))
    (path,) = kept(card)
    assert card.cards.attachment("1", path.name).is_file()
    assert refusal(lambda: card.cards.attachment("1", "inconnu.png")) == "FILE"
