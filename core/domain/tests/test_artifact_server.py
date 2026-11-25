"""The form `server` of the module Artefact (ADR 0097): what is deposited is only "ready to look at, at this commit", with an optional
path; the process is not an artifact. The rule `served`, the deposit through `prepare`, the round trip of the path, and the versions."""

import pytest

from debussy.artifact import ArtifactType
from debussy.artifact import model as m
from debussy.artifact.model import Deposit, served
from debussy.kernel.errors import DomainError, Kind
from debussy.artifact import Artifacts
from debussy.kernel.caller import DIRECTOR
from debussy.schema import open_ledger

AT, OWNER, COMMIT = "2026-11-14T10:00:00Z", "ticket:12", "0123456789abcdef"
NOTES = ArtifactType("notes", "Les notes")


class World:
    def __init__(self, tmp_path):
        self.ledger = open_ledger(":memory:")
        self.artifacts = Artifacts(self.ledger, media=tmp_path / "media")
        self.files = tmp_path

    def file(self, name):
        (self.files / name).write_text("x")
        return self.files / name

    def deposit(self, t, files=(), **kw):
        start = max(self.artifacts.of(OWNER), default=0) + 1
        with self.artifacts.prepare(OWNER, t, list(files), **kw) as ready, self.ledger.lock, self.ledger.transaction():
            return [self.artifacts.add(OWNER, n, AT, DIRECTOR, name, d) for n, (name, d) in enumerate(ready, start)]


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def kind_of(f):
    with pytest.raises(DomainError) as e:
        f()
    return e.value.kind, e.value.code

APP = ArtifactType("app", "L'application", form="server", run=("pnpm", "dev", "--port", "{port}"), cwd="web", repository="")


def test_a_server_is_a_form_and_its_type_carries_its_command():
    assert "server" in m.FORMS
    assert APP.run == ("pnpm", "dev", "--port", "{port}") and APP.cwd == "web" and APP.repository == ""


def test_served_asks_a_commit_and_checks_an_optional_path():
    assert served(COMMIT, "") == ("0123456789abcdef", "")
    assert served(COMMIT, "/admin?x=1") == (COMMIT, "/admin?x=1")
    for commit, path in [("", ""), ("a b", ""), (COMMIT, "admin"), (COMMIT, "/a b"), (COMMIT, "/" + "x" * 200)]:
        with pytest.raises(DomainError) as e:
            served(commit, path)
        assert (e.value.kind, e.value.code) == (Kind.INVALID, "SERVER")


def test_a_server_is_deposited_with_a_commit_and_no_file_or_address(w):
    (a,) = w.deposit(APP, commit=COMMIT, path="/panier")
    assert a.deposit.commit == COMMIT and a.deposit.path == "/panier" and a.deposit.file == "" and a.deposit.url == ""
    assert kind_of(lambda: w.deposit(APP, [w.file("x.html")], commit=COMMIT)) == (Kind.INVALID, "ARTIFACT")
    assert kind_of(lambda: w.deposit(APP, url="https://x.test", commit=COMMIT)) == (Kind.INVALID, "ARTIFACT")
    assert kind_of(lambda: w.deposit(APP)) == (Kind.INVALID, "SERVER")


def test_a_commit_or_a_path_is_refused_on_any_other_form(w):
    assert kind_of(lambda: w.deposit(NOTES, [w.file("n.md")], commit=COMMIT)) == (Kind.INVALID, "ARTIFACT")
    assert kind_of(lambda: w.deposit(NOTES, [w.file("n.md")], path="/x")) == (Kind.INVALID, "ARTIFACT")


def test_the_path_goes_through_the_content_and_is_read_back():
    d = Deposit("app", "", path="/panier", commit=COMMIT)
    back = m.held("app", "", "", "tok", False, m.content(d), COMMIT, "")
    assert back.path == "/panier" and back.commit == COMMIT
    assert "path" not in m.content(Deposit("app", "", commit=COMMIT))


def test_two_deposits_at_two_commits_are_two_versions_and_at_one_commit_one(w):
    w.deposit(APP, commit=COMMIT)
    w.deposit(APP, commit=COMMIT)
    w.deposit(APP, commit="fedcba9876543210")
    (v1, v2) = m.versions(w.artifacts.of(OWNER).values(), {})["app"]
    assert (len(v1.artifacts), len(v2.artifacts)) == (2, 1)
    # the row keeps what was deposited
    assert [a.deposit.commit for a in w.artifacts.of(OWNER).values()] == [COMMIT, COMMIT, "fedcba9876543210"]
