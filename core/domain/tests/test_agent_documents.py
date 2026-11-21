"""The documents an agent keeps (ADR 0068): listed, read, edited by the Director, told to the keeper, and asked about."""

import pytest

from debussy import agent as agent_brick
from debussy.agent import AssignmentTell, Birth
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

ARCH = 'owns = ["repo:docs/architecture/", { path = "instance:notes/", mode = "strict" }]\n'


def declare(world, id, text):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / f"{id}.toml").write_text(text)


@pytest.fixture
def kept(world, tmp_path):
    """An architect keeping `docs/architecture/` of a clone and `notes/` of the instance, with a few files."""
    clone = tmp_path / "clone"
    (clone / "docs" / "architecture" / "adr").mkdir(parents=True)
    (clone / "docs" / "architecture" / "overview.md").write_text("# Vue d'ensemble\n")
    (clone / "docs" / "architecture" / "adr" / "0001.md").write_text("# ADR 1\n")
    (clone / "docs" / "architecture" / "diagram.png").write_bytes(b"\x89PNG")
    (clone / "docs" / "secret.md").write_text("pas à lui")
    notes = world.folder.parent / "notes"
    notes.mkdir()
    (notes / "arbitrage.md").write_text("Arbitrage\n")
    declare(world, "architect", ARCH)
    declare(world, "developer", "")
    world.assignments = agent_brick.Assignments(
        world.ledger,
        world.sessions,
        ids=world.registry,
        agents=world.folder.parent / "agents",
        repo=lambda: clone,
        clock=world.assignments._clock,
    )
    return world.assignments, clone


def refused(call, kind=Kind.NOT_FOUND):
    with pytest.raises(DomainError) as e:
        call()
    assert e.value.kind == kind
    return e.value.why


def test_the_page_lists_the_paths_an_agent_keeps_and_the_markdown_documents_under_them(kept):
    assignments, _ = kept
    listing = assignments.documents.listing("architect")
    assert [(o.path, o.mode, o.present) for o in listing.owns] == [
        ("repo:docs/architecture", "shared", True),
        ("instance:notes", "strict", True),
    ]
    assert [(e.path, e.mode) for e in listing.documents] == [
        ("instance:notes/arbitrage.md", "strict"),
        ("repo:docs/architecture/adr/0001.md", "shared"),
        ("repo:docs/architecture/overview.md", "shared"),
    ]
    assert assignments.documents.listing("developer").documents == []


def test_a_path_with_no_clone_says_why_it_cannot_be_read(world):
    declare(world, "architect", ARCH)
    owns = world.assignments.documents.listing("architect").owns
    assert [o.present for o in owns] == [False, False]  # no clone; the instance's `notes/` is not there either
    assert "n'a pas de clone" in owns[0].where


def test_a_document_is_read_only_when_the_agent_keeps_its_path_and_it_is_markdown(kept):
    assignments, _ = kept
    r = assignments.documents.read("architect", "repo:docs/architecture/overview.md")
    assert (r.name, r.mode, r.text, r.edits) == ("overview.md", "shared", "# Vue d'ensemble\n", [])
    assert "ne garde pas ce chemin" in refused(lambda: assignments.documents.read("architect", "repo:docs/secret.md"))
    assert "ne garde pas ce chemin" in refused(lambda: assignments.documents.read("developer", "repo:docs/architecture/overview.md"))
    refused(lambda: assignments.documents.read("architect", "repo:docs/architecture/../secret.md"), Kind.INVALID)
    refused(lambda: assignments.documents.read("architect", "repo:docs/architecture/diagram.png"), Kind.INVALID)
    refused(lambda: assignments.documents.read("architect", "docs/architecture/overview.md"), Kind.INVALID)
    refused(lambda: assignments.documents.read("architect", "repo:docs/architecture/absent.md"))


def test_the_director_edits_a_document_straight_in_its_file_and_the_edit_is_traced(kept):
    assignments, clone = kept
    r = assignments.documents.write("architect", "repo:docs/architecture/overview.md", "# Nouveau\n", DIRECTOR)
    assert (clone / "docs" / "architecture" / "overview.md").read_text() == "# Nouveau\n"
    assert r.text == "# Nouveau\n" and [(e.by, e.size) for e in r.edits] == [("director", 10)]
    assignments.documents.write("architect", "repo:docs/architecture/new.md", "neuf", DIRECTOR)  # a new file under a kept path
    assert (clone / "docs" / "architecture" / "new.md").read_text() == "neuf"
    assert len(assignments.documents.read("architect", "repo:docs/architecture/overview.md").edits) == 1  # by document


def test_an_agent_other_than_the_director_does_not_edit_through_the_page(kept):
    assignments, clone = kept
    refused(
        lambda: assignments.documents.write("architect", "repo:docs/architecture/overview.md", "x", Caller("session", "s-1")),
        Kind.REFUSED,
    )
    assert (clone / "docs" / "architecture" / "overview.md").read_text() == "# Vue d'ensemble\n"


def test_a_document_too_big_is_refused(kept):
    assignments, _ = kept
    refused(lambda: assignments.documents.write("architect", "repo:docs/architecture/big.md", "x" * (600 * 1024), DIRECTOR), Kind.INVALID)


def test_the_keeper_is_told_at_its_next_assignment_what_the_director_edited(kept):
    assignments, _ = kept
    first = assignments.tell(AssignmentTell(name="arch-1", text="go", birth=Birth(role="architect", owner="ticket:1")), DIRECTOR)
    assignments.documents.write("architect", "repo:docs/architecture/overview.md", "# Nouveau\n", DIRECTOR)
    second = assignments.tell(AssignmentTell(name="arch-2", text="go", birth=Birth(role="architect", owner="ticket:2")), DIRECTOR)
    told = lambda t: next(a for a in assignments._sessions.get(t.session).messages)  # noqa: E731
    assert "Le Directeur a modifié" not in told(first).body
    assert "- repo:docs/architecture/overview.md" in told(second).body and "Le Directeur a modifié" in told(second).body
    third = assignments.tell(AssignmentTell(name="arch-3", text="go", birth=Birth(role="architect", owner="ticket:3")), DIRECTOR)
    assert "Le Directeur a modifié" not in told(third).body  # told once: it counts from the latest assignment
    other = assignments.tell(AssignmentTell(name="dev-1", text="go", birth=Birth(role="developer", owner="ticket:4")), DIRECTOR)
    assert "Le Directeur a modifié" not in told(other).body  # only the keeper


def test_a_question_about_a_document_carries_its_text_and_a_general_one_does_not(kept):
    assignments, _ = kept
    told = assignments.converse("architect", "Pourquoi ce découpage ?", DIRECTOR, about="repo:docs/architecture/overview.md")
    body = assignments._sessions.get(told.session).messages[0].body
    assert (
        "Question sur le document `repo:docs/architecture/overview.md`" in body
        and "# Vue d'ensemble" in body
        and "Pourquoi ce découpage ?" in body
    )
    general = assignments.converse("architect", "Où en est-on ?", DIRECTOR, new=True)
    assert "Question sur le document" not in assignments._sessions.get(general.session).messages[0].body
    refused(lambda: assignments.converse("architect", "?", DIRECTOR, about="repo:docs/secret.md"))
