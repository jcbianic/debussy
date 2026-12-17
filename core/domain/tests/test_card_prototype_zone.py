"""A comment on a zone of a prototype (`Comment.zone` with `Comment.frame`, card 460, ADR 0033 D5 amended): proportions of the frame as it
was shown, its size in pixels when known; the name and the version are read from the deposit, never declared. Through `Cards`, in memory."""

import pytest
from pydantic import ValidationError

from conftest import seen_of
from debussy.artifact import Zone
from debussy.card import Comment, Comments, Decide, NewCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "notes"
label = "Les notes"

[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"

[[types.artifacts]]
id = "screens"
label = "Les écrans"
form = "captures"
axes = { device = ["mobile"] }

[[types.artifacts]]
id = "maquette"
label = "La maquette"
form = "prototype"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing", "maquette"]
options = [{ id = "go", label = "Go", green = true }]

[[states]]
id = "framing"

[[states]]
id = "build"
when = { decision = "framing" }
"""

HANDLER = Caller("session", "id-0001")
ZONE = Zone(x=0.34, y=0.12, w=0.24, h=0.08)
FRAME = {"w": 960, "h": 480}  # `Frame` is no export: read through `Comment`


@pytest.fixture
def card(world, tmp_path):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    world.dir = tmp_path
    [world.page] = put(world, "maquette", "<html><body>un</body></html>")
    return world


def put(w, type, body):
    f = w.dir / ("maquette.html" if type == "maquette" else f"{type}.md")
    f.write_text(body)
    return w.cards.deposits.deposit("1", type, [f], HANDLER)


def say(**fields):
    """A comment as the wire says it: `frame` is a dict, `Frame` being no export."""
    return Comment.model_validate(fields)


def comments(world):
    return [e for e in world.journal.of("card:1") if e.kind == "comment"]


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.mark.proves("460:C4")
def test_a_zone_with_its_frame_on_a_prototype_is_written_and_read_back_on_that_deposit(card):
    card.cards.write("1", say(artifact=card.page.id, zone=ZONE, frame=FRAME, text=" Le bouton déborde. "), DIRECTOR)
    [e] = comments(card)
    assert e.data["zone"] == "0.3400,0.1200,0.2400,0.0800" and e.data["frame"] == "960x480" and e.data["comment"] == "Le bouton déborde."
    assert e.text == "maquette.html (v1), cadre 960 × 480 px, zone 34–58 % × 12–20 % : Le bouton déborde."  # noqa: RUF001
    [shown] = [a for a in card.cards.get("1").artifacts if a.id == card.page.id]
    [c] = shown.comments
    assert c.zone == ZONE and c.text == "Le bouton déborde."


@pytest.mark.proves("460:C4")
def test_the_handler_is_told_the_line_and_the_path_of_the_prototype(card):
    sent = len(card.sessions.get("card-1").messages)
    card.cards.write("1", say(artifact=card.page.id, zone=ZONE, frame=FRAME, text="Trop serré."), DIRECTOR)
    messages = card.sessions.get("card-1").messages
    assert len(messages) == sent + 1
    body = messages[-1].body
    assert body.startswith("Retour :\n- maquette.html (v1), cadre 960 × 480 px, zone 34–58 % × 12–20 % : « Trop serré. »")  # noqa: RUF001
    assert "\n  prototype : /" in body and ".html" in body.split("prototype : ")[1].split("\n")[0]
    assert "À ajuster" not in body


def test_a_zone_without_a_frame_says_no_frame_and_a_point_reads_as_a_point(card):
    card.cards.write("1", say(artifact=card.page.id, zone=ZONE, text="Ici."), DIRECTOR)
    card.cards.write("1", Comment.model_validate({"artifact": card.page.id, "zone": "0.34,0.12,0,0", "text": "Là."}), DIRECTOR)
    first, second = comments(card)
    assert first.text == "maquette.html (v1), zone 34–58 % × 12–20 % : Ici." and "frame" not in first.data  # noqa: RUF001
    assert second.text == "maquette.html (v1), point 34 % × 12 % : Là."  # noqa: RUF001


@pytest.mark.proves("460:C6")
def test_a_zone_is_on_the_version_it_is_drawn_on_and_a_new_version_says_v2(card):
    first = card.page
    card.cards.write("1", say(artifact=first.id, zone=ZONE, text="Sur la v1."), DIRECTOR)
    put(card, "framing", "cadre")
    [second] = put(
        card, "maquette", "<html><body>deux</body></html>"
    )  # deposited again after the feedback on the first: the verdict is receivable
    card.cards.write("1", Decide(seen=seen_of(card.cards, "1"), decision="framing", option="go"))
    card.cards.write("1", say(artifact=second.id, zone=ZONE, frame=FRAME, text="Sur la v2."), DIRECTOR)
    one, two = comments(card)
    assert one.text == "maquette.html (v1), zone 34–58 % × 12–20 % : Sur la v1."  # noqa: RUF001
    assert two.text == "maquette.html (v2), cadre 960 × 480 px, zone 34–58 % × 12–20 % : Sur la v2."  # noqa: RUF001
    arts = {a.id: a for a in card.cards.get("1").artifacts}
    assert [c.text for c in arts[first.id].comments] == ["Sur la v1."]
    assert [c.text for c in arts[second.id].comments] == ["Sur la v2."]


def test_a_frame_is_one_to_ten_thousand_whole_pixels_and_nothing_else():
    assert Comment.model_validate({"artifact": 1, "zone": "0.1,0.1,0.1,0.1", "text": "x", "frame": {"w": 1, "h": 10000}}).frame is not None
    for bad in ({"w": 0, "h": 5}, {"w": 5, "h": 10001}, {"w": 1.5, "h": 5}, {"w": 5, "h": 5, "x": 1}):
        with pytest.raises(ValidationError):
            Comment.model_validate({"artifact": 1, "zone": "0.1,0.1,0.1,0.1", "text": "x", "frame": bad})


@pytest.mark.proves("460:C5")
def test_a_send_with_a_misplaced_frame_or_a_zone_off_a_prototype_is_refused_whole(card, tmp_path):
    page = card.page.id
    notes = tmp_path / "n.md"
    notes.write_text("a\nb\n")
    text_artifact = card.cards.deposits.deposit("1", "notes", [notes], HANDLER)[0].id
    link = card.cards.deposits.deposit("1", "pr", [], HANDLER, url="https://github.com/acme/p/pull/1")[0].id
    plan, png = tmp_path / "s.toml", tmp_path / "s.png"
    plan.write_text(
        "commit = 'c7e03b1aaaa'\n[[shots]]\nfile = 's.png'\nkey = 'k'\ndescription = 'D'\nside = 'after'\nconfig = 'device=mobile'\n"
    )
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 8)
    shot = card.cards.deposits.deposit("1", "screens", [plan, png], HANDLER)[0].id
    before = len(card.cards.get("1").journal)
    cases = [
        (say(artifact=page, frame=FRAME, text="x"), (Kind.INVALID, "COMMENT")),
        (say(artifact=shot, zone=ZONE, frame=FRAME, text="x"), (Kind.INVALID, "COMMENT_FORM")),
        (say(artifact=page, zone=ZONE, text="x", mark="adjust"), (Kind.INVALID, "COMMENT")),
        (say(artifact=text_artifact, zone=ZONE, text="x"), (Kind.INVALID, "COMMENT_FORM")),
        (say(artifact=link, zone=ZONE, text="x"), (Kind.INVALID, "COMMENT_FORM")),
    ]
    for req, expected in cases:
        batch = Comments(comments=[say(artifact=page, zone=ZONE, frame=FRAME, text="valide"), req])
        assert kind_of(lambda batch=batch: card.cards.write("1", batch, DIRECTOR)) == expected
    assert len(card.cards.get("1").journal) == before  # all or none
