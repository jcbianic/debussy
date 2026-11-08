"""Is a newer Debussy published? (ADR 0015 D4, D7): the published tags `vX.Y.Z` of Debussy's repository against the running version."""

import subprocess

import pytest

from debussy import instance
from debussy.instance import update
from debussy.instance.update import Updates
from debussy.kernel.errors import DomainError, Kind, not_found
from debussy.kernel.instance import debussy_version
from debussy.kernel.settings import Settings

LS_REMOTE = "aaa\trefs/tags/v0.0.0\nbbb\trefs/tags/v0.2.0\nccc\trefs/tags/v0.10.0\nddd\trefs/tags/v0.1.0\neee\trefs/tags/nightly\nfff\trefs/tags/v1.0.0-rc1\n"


def updates(tags, running="0.1.0"):
    return Updates("https://example.org/debussy.git", running=running, tags=lambda url: tags, clock=lambda: "2026-11-08T10:00:00Z")


def test_versions_above_the_running_one_oldest_first_compared_as_numbers():
    c = updates(update.parse_tags(LS_REMOTE)).check()
    assert (c.running, c.latest, c.behind) == ("0.1.0", "0.10.0", ["0.2.0", "0.10.0"])
    assert (c.source, c.checked_at, c.up_to_date) == ("https://example.org/debussy.git", "2026-11-08T10:00:00Z", False)


def test_up_to_date_when_nothing_newer_is_published():
    c = updates(["0.0.0", "0.1.0"]).check()
    assert (c.latest, c.behind, c.up_to_date) == ("0.1.0", [], True)


def test_nothing_published_yet():
    c = updates([]).check()
    assert (c.latest, c.behind, c.up_to_date) == (None, [], True)


def test_parse_tags_keeps_only_releases():
    assert update.parse_tags(LS_REMOTE) == ["0.0.0", "0.2.0", "0.10.0", "0.1.0"]


def test_remote_tags_asks_git_for_the_tags_only(monkeypatch):
    seen = []

    def run(argv, **kw):
        seen.append((argv, kw["timeout"]))
        return subprocess.CompletedProcess(argv, 0, stdout=LS_REMOTE, stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    assert update.remote_tags("u") == ["0.0.0", "0.2.0", "0.10.0", "0.1.0"]
    assert seen == [(["git", "ls-remote", "--tags", "--refs", "u"], update.TIMEOUT)]


@pytest.mark.parametrize(
    "outcome",
    [
        subprocess.CompletedProcess([], 128, stdout="", stderr="fatal: could not read from remote\n"),
        subprocess.TimeoutExpired("git", 20),
        FileNotFoundError("git"),
    ],
)
def test_an_unreachable_repository_is_not_found_and_says_why(monkeypatch, outcome):
    def run(argv, **kw):
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(DomainError) as e:
        Updates("u", running="0.0.0").check()
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "UPSTREAM") and str(e.value).startswith("UPSTREAM: u: ")


def test_the_source_is_read_from_the_environment_and_the_running_version_from_the_package(world):
    s = Settings.from_env({"DEBUSSY_HOME": "/h", "DEBUSSY_UPSTREAM": "https://x/d.git"})
    assert instance.upstream(s) == "https://x/d.git" and instance.upstream(Settings.from_env({"DEBUSSY_HOME": "/h"})) == instance.UPSTREAM
    c = instance.wire(s, world.sessions, tags=lambda url: ["99.0.0" if url == "https://x/d.git" else "999.0.0"]).check()
    assert (c.source, c.running, c.behind) == ("https://x/d.git", debussy_version(), ["99.0.0"])


def test_the_last_check_is_kept_and_known_checks_only_when_nothing_is():
    calls: list[str] = []

    def tags(url):
        calls.append(url)
        return ["0.1.0"]

    u = Updates("u", running="0.0.0", tags=tags, clock=lambda: "t")
    assert u.last is None
    first = u.known()  # nothing known yet: it checks now
    assert u.known() is first and calls == ["u"]
    again = u.check()
    assert again is u.last and calls == ["u", "u"] and again.behind == ["0.1.0"]


def test_a_check_that_fails_keeps_the_last_one_known():
    answers: list[list[str] | None] = [["0.1.0"], None]

    def tags(url):
        a = answers.pop(0)
        if a is None:
            raise not_found("UPSTREAM", "down")
        return a

    u = Updates("u", running="0.0.0", tags=tags)
    kept = u.check()
    with pytest.raises(DomainError):
        u.check()
    assert u.last is kept
