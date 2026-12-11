"""What a card's deposit of any form holds, read back as it was deposited (`Cards.deposited`, behind `card artifact --show`): the text of
each file, a link's address, where a capture is kept; the last version of a type; nothing deposited, or a file gone, is not found."""

import threading
from pathlib import Path

import pytest

from debussy.card import NewCard
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

ARTIFACTS = """
[[types.artifacts]]
id = "plan"
label = "Le plan"

[[types.artifacts]]
id = "notes"
label = "Notes"

[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"

[[types.artifacts]]
id = "screens"
label = "Captures"
form = "captures"
"""

HANDLER = Caller("session", "id-0001")


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def auto(world):
    world.board("bare", "relecture", extra=ARTIFACTS)
    world.cards.create(NewCard(title="Le plan", board="relecture"))
    return world


def put(w, type, tmp_path, name, body="x"):
    f = tmp_path / name
    f.write_text(body)
    return w.cards.deposit("1", type, [f], HANDLER)[0]


# ---- what a deposit holds, read back


def test_the_last_version_of_a_type_is_read_back_as_it_was_deposited(auto, tmp_path):
    put(auto, "plan", tmp_path, "plan.md", "un plan\n")
    put(auto, "plan", tmp_path, "plan.md", "un plan, revu\n")
    got = auto.cards.deposited("1", "plan")
    assert (got.card, got.type, got.label, got.form, got.version) == (1, "plan", "Le plan", "file", 2)
    assert [(f.name, f.text, f.path, f.url) for f in got.files] == [("plan.md", "un plan, revu\n", "", "")]


def test_a_version_of_several_files_is_read_file_by_file(auto, tmp_path):
    for n in ("a.md", "b.md"):
        (tmp_path / n).write_text(f"dans {n}")
    auto.cards.deposit("1", "notes", [tmp_path / "a.md", tmp_path / "b.md"], HANDLER)
    assert [(f.name, f.text) for f in auto.cards.deposited("1", "notes").files] == [("a.md", "dans a.md"), ("b.md", "dans b.md")]


def test_a_link_is_its_address_and_a_capture_is_the_path_of_its_file(auto, tmp_path):
    auto.cards.deposit("1", "pr", url="https://github.com/acme/p/pull/3", title="La PR 3")
    [link] = auto.cards.deposited("1", "pr").files
    assert (link.name, link.url, link.text, link.path) == ("La PR 3", "https://github.com/acme/p/pull/3", "", "")
    (tmp_path / "plan.toml").write_text(
        "commit = 'abc1234'\n[[shots]]\nfile = 'a.png'\nkey = 'home'\ndescription = 'Accueil'\nside = 'after'\n"
    )
    (tmp_path / "a.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    auto.cards.deposit("1", "screens", [tmp_path / "plan.toml", tmp_path / "a.png"], HANDLER)
    [shot] = auto.cards.deposited("1", "screens").files
    assert (shot.name, shot.text, Path(shot.path).read_bytes()) == ("a.png", "", b"\x89PNG\r\n\x1a\n")


def test_nothing_deposited_or_a_file_gone_is_not_found(auto, tmp_path):
    assert kind_of(lambda: auto.cards.deposited("1", "notes")) == (Kind.NOT_FOUND, "ARTIFACT")
    assert kind_of(lambda: auto.cards.deposited("1", "nope")) == (Kind.NOT_FOUND, "ARTIFACT")
    a = put(auto, "notes", tmp_path, "n.md")
    Path(auto.cards.artifact("1", str(a.id)).path).unlink()
    assert kind_of(lambda: auto.cards.deposited("1", "notes")) == (Kind.NOT_FOUND, "ARTIFACT")


def test_the_files_are_read_with_the_lock_released(auto, tmp_path, monkeypatch):
    put(auto, "notes", tmp_path, "n.md")
    free = []
    real = Path.read_text

    def other_thread_takes_the_lock():
        if auto.ledger.lock.acquire(timeout=1):
            free.append(True)
            auto.ledger.lock.release()

    def reading(self, *args, **kw):
        t = threading.Thread(target=other_thread_takes_the_lock)
        t.start()
        t.join()
        return real(self, *args, **kw)

    monkeypatch.setattr(Path, "read_text", reading)
    auto.cards.deposited("1", "notes")
    assert free == [True]


# ---- a walkthrough (card 457)


@pytest.mark.proves("457:C1")
def test_a_walkthrough_is_read_back_byte_for_byte_and_its_steps_are_shown(world, tmp_path):
    world.board("bare", "relecture", extra='\n[[types.artifacts]]\nid = "visite"\nlabel = "La visite"\nwalkthrough = true\n')
    world.cards.create(NewCard(title="La visite", board="relecture"))
    text = "# La visite\n\n## Une étape\n\nPourquoi, avec un accent : é.\n\n```diff a.py:1-2\n```\n\n\n"
    put(world, "visite", tmp_path, "visite.md", text)
    assert [f.text for f in world.cards.deposited("1", "visite").files] == [text]
    [shown] = [a for a in world.cards.get("1").artifacts if a.type == "visite"]
    assert [(s.title, s.why, [(x.path, x.line, x.end) for x in s.anchors]) for s in shown.steps] == [
        ("Une étape", "Pourquoi, avec un accent : é.", [("a.py", 1, 2)])
    ]
