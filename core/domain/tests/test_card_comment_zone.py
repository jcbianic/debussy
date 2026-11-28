"""A comment on a zone of a capture (`Comment.zone`, card 184, ADR 0033 D5 amended): a place in proportions of the image, a text and
never a mark; its side and commit are read from the capture, never declared; all or none, told once. Through `Cards`, in memory."""

import pytest
from pydantic import ValidationError

from debussy.artifact import Zone
from debussy.card import Comment, Comments, NewCard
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
id = "pr"
label = "La PR"
form = "link"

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

HANDLER = Caller("session", "id-0001")
PLAN = "commit = 'c7e03b1aaaa'\n[[shots]]\nfile = '{f}.png'\nkey = 'connexion'\ndescription = 'Accueil'\nside = '{side}'\nconfig = 'device=mobile'\n"


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def card(world, tmp_path):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    shots = {}
    for side in ("before", "after"):
        plan, png = tmp_path / f"{side}.toml", tmp_path / f"{side}.png"
        plan.write_text(PLAN.format(f=side, side=side))
        png.write_bytes(b"\x89PNG\r\n\x1a\n" + side.encode() * 4)
        [shots[side]] = world.cards.deposit("1", "screens", [plan, png], HANDLER)
    world.shots = shots
    return world


def comments(world):
    return [e for e in world.journal.of("card:1") if e.kind == "comment"]


def test_a_zone_on_a_capture_is_written_with_its_place_and_read_back_on_its_side(card):
    after, before = card.shots["after"].id, card.shots["before"].id
    out = card.cards.write("1", Comment(artifact=after, zone=Zone(x=0.34, y=0.12, w=0.24, h=0.08), text=" Le bouton déborde. "), DIRECTOR)
    assert out.count == 1
    [e] = comments(card)
    assert e.data["zone"] == "0.3400,0.1200,0.2400,0.0800" and e.data["comment"] == "Le bouton déborde."
    assert e.text == "connexion · device=mobile (c7e03b1), après, zone 34–58 % × 12–20 % : Le bouton déborde."  # noqa: RUF001
    shown = {a.id: a for a in card.cards.get("1").artifacts}
    [c] = shown[after].comments
    assert c.zone == Zone(x=0.34, y=0.12, w=0.24, h=0.08) and c.text == "Le bouton déborde." and c.mark is None
    assert shown[before].comments == []


def test_a_point_is_a_zone_of_no_size_and_reads_as_a_point(card):
    card.cards.write("1", Comment.model_validate({"artifact": card.shots["after"].id, "zone": "0.34,0.12,0,0", "text": "Ici."}), DIRECTOR)
    [e] = comments(card)
    assert e.data["zone"] == "0.3400,0.1200,0.0000,0.0000"
    assert e.text.endswith("(c7e03b1), après, point 34 % × 12 % : Ici.")  # noqa: RUF001


def test_the_handler_is_told_the_key_config_commit_side_and_place_of_a_zone_and_the_capture_s_path(card):
    sent = len(card.sessions.get("card-1").messages)
    card.cards.write("1", Comment(artifact=card.shots["before"].id, zone=Zone(x=0.1, y=0.2, w=0.3, h=0.1), text="Trop serré."), DIRECTOR)
    messages = card.sessions.get("card-1").messages
    assert len(messages) == sent + 1
    body = messages[-1].body
    assert body.startswith("Retour :\n- connexion · device=mobile (c7e03b1), avant, zone 10–40 % × 20–30 % : « Trop serré. »")  # noqa: RUF001
    assert "\n  capture : /" in body and ".png" in body.split("capture : ")[1].split("\n")[0]
    assert "À ajuster" not in body


def test_a_zone_leaves_the_capture_s_mark_as_it_was(card):
    after = card.shots["after"].id
    batch = [
        Comment(artifact=after, mark="conform", text="Bien."),
        Comment(artifact=after, zone=Zone(x=0.1, y=0.1, w=0.1, h=0.1), text="Ici."),
        Comment(artifact=after, zone=Zone(x=0.5, y=0.5, w=0.1, h=0.1), text="Là."),
    ]
    assert card.cards.write("1", Comments(comments=batch), DIRECTOR).count == 3
    proofs = [p for a in card.cards.get("1").artifacts if a.id == after for p in a.comments]
    assert [c.mark for c in proofs] == ["conform", None, None]


def test_a_zone_is_refused_without_a_text_with_a_mark_a_line_or_a_box_and_off_a_capture(card, tmp_path):
    after = card.shots["after"].id
    z = Zone(x=0.1, y=0.1, w=0.1, h=0.1)
    notes = tmp_path / "n.md"
    notes.write_text("a\nb\n")
    dag = tmp_path / "dag.toml"
    dag.write_text("[[nodes]]\nid = 'b'\nlabel = 'B'\nneeds = []\n")
    text_artifact = card.cards.deposit("1", "notes", [notes], HANDLER)[0].id
    link = card.cards.deposit("1", "pr", [], HANDLER, url="https://github.com/acme/p/pull/1")[0].id
    plan = card.cards.deposit("1", "plan", [dag], HANDLER)[0].id
    before = len(card.cards.get("1").journal)
    cases = [
        (Comment(artifact=after, zone=z), (Kind.INVALID, "COMMENT")),
        (Comment(artifact=after, zone=z, text="x", mark="adjust"), (Kind.INVALID, "COMMENT")),
        (Comment(artifact=after, zone=z, text="x", line=1), (Kind.INVALID, "COMMENT")),
        (Comment(artifact=plan, zone=z, text="x", box="b"), (Kind.INVALID, "COMMENT")),
        (Comment(artifact=text_artifact, zone=z, text="x"), (Kind.INVALID, "COMMENT_FORM")),
        (Comment(artifact=link, zone=z, text="x"), (Kind.INVALID, "COMMENT_FORM")),
    ]
    for req, expected in cases:
        assert (
            kind_of(
                lambda req=req: card.cards.write("1", Comments(comments=[Comment(artifact=after, zone=z, text="valide"), req]), DIRECTOR)
            )
            == expected
        )
    assert len(card.cards.get("1").journal) == before  # all or none


@pytest.mark.parametrize("value", ["0.5,0.5,0.6,0.1", "0.5,0.5,0.1,0.6", "-0.1,0,0.1,0.1", "0,0,1.1,0.1", "a,b,c,d", "1,2,3", "nan,0,0,0"])
def test_a_zone_out_of_the_image_is_refused(value):
    with pytest.raises(ValidationError):
        Zone.model_validate(value)
    with pytest.raises(ValidationError):
        Comment.model_validate({"artifact": 1, "text": "x", "zone": value})


def test_a_zone_reads_from_its_text_form_and_rounds_to_four_decimals():
    assert Zone.model_validate("0.123456, 0.2,0.3,0.1") == Zone(x=0.1235, y=0.2, w=0.3, h=0.1)
    assert Zone(x=0.5, y=0.5, w=0.5, h=0.5).text == "0.5000,0.5000,0.5000,0.5000"


def test_a_malformed_zone_in_the_journal_reads_as_none(card):
    after = card.shots["after"].id
    for bad in ("nope", "2,2,2,2", ""):
        line = j.commented(1, "2026-11-26T10:00:00Z", DIRECTOR, "x", after, None, "framing")
        line.data["zone"] = bad
        line.data["comment"] = "x"
        with card.ledger.lock, card.ledger.transaction():
            card.journal.write(line)  # a line written by hand, as an older or odd one
    shown = {a.id: a for a in card.cards.get("1").artifacts}
    assert [c.zone for c in shown[after].comments] == [None, None, None]
