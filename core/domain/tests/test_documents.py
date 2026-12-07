"""The documents a keeper keeps (ADR 0068), in the module beside Agent: listed, read, edited by the Director, traced, and asked about. The
owner is opaque to the module (here `keeper-1`, `keeper-2`): it knows no agent."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.documents import Documents, Kept, edits
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

ARCH = 'owns = ["repo:docs/architecture/", { path = "instance:notes/", mode = "strict" }]\n'
KEPT = (Kept("repo:docs/architecture"), Kept("instance:notes", "strict"))


def declare(world, id, text):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / f"{id}.toml").write_text(text)


def clone_of(tmp_path):
    clone = tmp_path / "clone"
    (clone / "docs" / "architecture" / "adr").mkdir(parents=True)
    (clone / "docs" / "architecture" / "overview.md").write_text("# Vue d'ensemble\n")
    (clone / "docs" / "architecture" / "adr" / "0001.md").write_text("# ADR 1\n")
    (clone / "docs" / "architecture" / "diagram.png").write_bytes(b"\x89PNG")
    (clone / "docs" / "secret.md").write_text("pas à lui")
    return clone


@pytest.fixture
def kept(world, tmp_path):
    """A keeper holding `docs/architecture/` of a clone and `notes/` of the instance, with a few files; another that keeps nothing."""
    clone = clone_of(tmp_path)
    notes = world.folder.parent / "notes"
    notes.mkdir()
    (notes / "arbitrage.md").write_text("Arbitrage\n")
    documents = Documents(
        world.folder.parent,
        world.folder.parent / "runtime",
        lambda owner: KEPT if owner == "keeper-1" else (),
        repo=lambda: clone,
    )
    return documents, clone


def refused(call, kind=Kind.NOT_FOUND):
    with pytest.raises(DomainError) as e:
        call()
    assert e.value.kind == kind
    return e.value.why


def test_the_page_lists_the_paths_an_agent_keeps_and_the_markdown_documents_under_them(kept):
    documents, _ = kept
    listing = documents.listing("keeper-1")
    assert [(o.path, o.mode, o.present) for o in listing.owns] == [
        ("repo:docs/architecture", "shared", True),
        ("instance:notes", "strict", True),
    ]
    assert [(e.path, e.mode) for e in listing.documents] == [
        ("instance:notes/arbitrage.md", "strict"),
        ("repo:docs/architecture/adr/0001.md", "shared"),
        ("repo:docs/architecture/overview.md", "shared"),
    ]
    assert documents.listing("keeper-2").documents == []


def test_a_path_with_no_clone_says_why_it_cannot_be_read(world):
    nowhere = Documents(world.folder.parent, world.folder.parent / "runtime", lambda owner: KEPT)
    owns = nowhere.listing("keeper-1").owns
    assert [o.present for o in owns] == [False, False]  # no clone; the instance's `notes/` is not there either
    assert "n'a pas de clone" in owns[0].where


def test_a_document_is_read_only_when_the_agent_keeps_its_path_and_it_is_markdown(kept):
    documents, _ = kept
    r = documents.read("keeper-1", "repo:docs/architecture/overview.md")
    assert (r.name, r.mode, r.text, r.edits) == ("overview.md", "shared", "# Vue d'ensemble\n", [])
    assert "ne garde pas ce chemin" in refused(lambda: documents.read("keeper-1", "repo:docs/secret.md"))
    assert "ne garde pas ce chemin" in refused(lambda: documents.read("keeper-2", "repo:docs/architecture/overview.md"))
    refused(lambda: documents.read("keeper-1", "repo:docs/architecture/../secret.md"), Kind.INVALID)
    refused(lambda: documents.read("keeper-1", "repo:docs/architecture/diagram.png"), Kind.INVALID)
    refused(lambda: documents.read("keeper-1", "docs/architecture/overview.md"), Kind.INVALID)
    refused(lambda: documents.read("keeper-1", "repo:docs/architecture/absent.md"))


def test_the_director_edits_a_document_straight_in_its_file_and_the_edit_is_traced(kept):
    documents, clone = kept
    r = documents.write("keeper-1", "repo:docs/architecture/overview.md", "# Nouveau\n", DIRECTOR)
    assert (clone / "docs" / "architecture" / "overview.md").read_text() == "# Nouveau\n"
    assert r.text == "# Nouveau\n" and [(e.by, e.size) for e in r.edits] == [("director", 10)]
    documents.write("keeper-1", "repo:docs/architecture/new.md", "neuf", DIRECTOR)  # a new file under a kept path
    assert (clone / "docs" / "architecture" / "new.md").read_text() == "neuf"
    assert len(documents.read("keeper-1", "repo:docs/architecture/overview.md").edits) == 1  # by document


def test_an_agent_other_than_the_director_does_not_edit_through_the_page(kept):
    documents, clone = kept
    refused(
        lambda: documents.write("keeper-1", "repo:docs/architecture/overview.md", "x", Caller("session", "s-1")),
        Kind.REFUSED,
    )
    assert (clone / "docs" / "architecture" / "overview.md").read_text() == "# Vue d'ensemble\n"


def test_a_document_too_big_is_refused(kept):
    documents, _ = kept
    refused(lambda: documents.write("keeper-1", "repo:docs/architecture/big.md", "x" * (600 * 1024), DIRECTOR), Kind.INVALID)


def test_the_trace_stays_where_it_was_so_that_no_migration_is_needed(kept):
    documents, _ = kept
    documents.write("keeper-1", "repo:docs/architecture/overview.md", "# Nouveau\n", DIRECTOR)
    assert (documents._runtime / "documents" / "keeper-1.jsonl").is_file()
    [(path, at)] = edits(documents._runtime, "keeper-1", "")
    assert path == "repo:docs/architecture/overview.md" and at
    assert edits(documents._runtime, "keeper-1", at) == []  # only what comes after the stamp
    assert edits(documents._runtime, "keeper-2", "") == []


def test_a_question_about_a_document_carries_its_text(kept):
    documents, _ = kept
    preface = documents.question("keeper-1", "repo:docs/architecture/overview.md")
    assert "Question sur le document `repo:docs/architecture/overview.md`" in preface and "# Vue d'ensemble" in preface
    refused(lambda: documents.question("keeper-1", "repo:docs/secret.md"))


def test_the_keeper_is_told_at_its_next_assignment_what_the_director_edited(world, tmp_path):
    declare(world, "architect", ARCH)
    declare(world, "developer", "")
    clone = clone_of(tmp_path)
    (world.folder.parent / "notes").mkdir()
    world.documents._repo = lambda: clone
    assignments = world.assignments
    first = assignments.tell(AssignmentTell(name="arch-1", text="go", birth=Birth(role="architect", owner="ticket:1")), DIRECTOR)
    world.documents.write("architect", "repo:docs/architecture/overview.md", "# Nouveau\n", DIRECTOR)
    second = assignments.tell(AssignmentTell(name="arch-2", text="go", birth=Birth(role="architect", owner="ticket:2")), DIRECTOR)
    told = lambda t: next(a for a in assignments._sessions.get(t.session).messages)  # noqa: E731
    assert "Le Directeur a modifié" not in told(first).body
    assert "- repo:docs/architecture/overview.md" in told(second).body and "Le Directeur a modifié" in told(second).body
    third = assignments.tell(AssignmentTell(name="arch-3", text="go", birth=Birth(role="architect", owner="ticket:3")), DIRECTOR)
    assert "Le Directeur a modifié" not in told(third).body  # told once: it counts from the latest assignment
    other = assignments.tell(AssignmentTell(name="dev-1", text="go", birth=Birth(role="developer", owner="ticket:4")), DIRECTOR)
    assert "Le Directeur a modifié" not in told(other).body  # only the keeper
