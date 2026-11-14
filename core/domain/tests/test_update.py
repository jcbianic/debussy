"""Is a newer Debussy there? (ADR 0015 D4, D7): the published tags `vX.Y.Z` of Debussy's repository against the running version, or,
for a dev instance, the commits of the branch its checkout follows that it does not hold yet."""

import subprocess
from pathlib import Path

import pytest

from debussy import instance
from debussy.instance import update
from debussy.instance.update import Updates, commits, releases
from debussy.kernel.errors import DomainError, Kind, not_found
from debussy.kernel.instance import FILE, debussy_version, read
from debussy.kernel.settings import Settings

LS_REMOTE = "aaa\trefs/tags/v0.0.0\nbbb\trefs/tags/v0.2.0\nccc\trefs/tags/v0.10.0\nddd\trefs/tags/v0.1.0\neee\trefs/tags/nightly\nfff\trefs/tags/v1.0.0-rc1\n"


def updates(tags, running="0.1.0"):
    return Updates(
        releases("https://example.org/debussy.git", running=running, tags=lambda url: tags), clock=lambda: "2026-11-08T10:00:00Z"
    )


def test_versions_above_the_running_one_oldest_first_compared_as_numbers():
    c = updates(update.parse_tags(LS_REMOTE)).check()
    assert (c.by, c.running, c.latest, c.behind) == ("tag", "0.1.0", "0.10.0", ["0.2.0", "0.10.0"])
    assert (c.source, c.checked_at, c.up_to_date) == ("https://example.org/debussy.git", "2026-11-08T10:00:00Z", False)


def test_up_to_date_when_nothing_newer_is_published():
    c = updates(["0.0.0", "0.1.0"]).check()
    assert (c.latest, c.behind, c.up_to_date) == ("0.1.0", [], True)


def test_nothing_published_yet():
    c = updates([]).check()
    assert (c.latest, c.behind, c.up_to_date) == (None, [], True)


def test_parse_tags_keeps_only_releases():
    assert update.parse_tags(LS_REMOTE) == ["0.0.0", "0.2.0", "0.10.0", "0.1.0"]


NIGHTLIES = ["0.1.0", "0.2.0-nightly.1", "0.2.0-nightly.10", "0.2.0-nightly.2", "0.2.0", "0.3.0-nightly.1"]


def test_parse_tags_keeps_the_nightlies_too():
    assert update.parse_tags("a\trefs/tags/v0.2.0-nightly.3\nb\trefs/tags/v0.2.0-beta.1\n") == ["0.2.0-nightly.3"]


def test_a_nightly_sits_below_its_version_above_the_one_before():
    assert sorted(NIGHTLIES, key=update.key) == [
        "0.1.0", "0.2.0-nightly.1", "0.2.0-nightly.2", "0.2.0-nightly.10", "0.2.0", "0.3.0-nightly.1"
    ]  # fmt: skip
    with pytest.raises(ValueError, match="not a version"):
        update.key("nightly")


def test_a_stable_instance_never_sees_a_nightly():
    c = updates(NIGHTLIES, running="0.1.0").check()
    assert (c.channel, c.latest, c.behind) == ("stable", "0.2.0", ["0.2.0"])


def test_a_nightly_instance_counts_the_nightlies_and_the_versions_running_as_its_package_says():
    look = releases("u", running="0.2.0.dev1", channel="nightly", tags=lambda url: NIGHTLIES)
    c = Updates(look).check()
    assert (c.channel, c.running, c.latest) == ("nightly", "0.2.0-nightly.1", "0.3.0-nightly.1")
    assert c.behind == ["0.2.0-nightly.2", "0.2.0-nightly.10", "0.2.0", "0.3.0-nightly.1"]


def test_a_package_version_as_its_tag_says_it():
    assert (update.tagged("0.2.0.dev3"), update.tagged("0.2.0")) == ("0.2.0-nightly.3", "0.2.0")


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
        Updates(releases("u", running="0.0.0")).check()
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "UPSTREAM") and str(e.value).startswith("UPSTREAM: u: ")


def test_the_source_is_read_from_the_environment_and_the_running_version_from_the_package(world):
    s = Settings.from_env({"DEBUSSY_HOME": "/h", "DEBUSSY_UPSTREAM": "https://x/d.git"})
    assert instance.upstream(s) == "https://x/d.git" and instance.upstream(Settings.from_env({"DEBUSSY_HOME": "/h"})) == instance.UPSTREAM
    c = instance.wire(
        world.ledger, s, world.sessions, world.assignments, tags=lambda url: ["99.0.0" if url == "https://x/d.git" else "999.0.0"]
    ).check()
    assert (c.source, c.running, c.behind, c.channel) == ("https://x/d.git", update.tagged(debussy_version()), ["99.0.0"], "stable")


def test_the_instance_s_channel_chooses_the_tags_it_counts(world, tmp_path):
    (tmp_path / FILE).write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\nchannel = "nightly"\n')
    s = Settings(home=None, runtime=tmp_path / "st", instance=read(tmp_path))
    c = instance.wire(world.ledger, s, world.sessions, world.assignments, tags=lambda url: NIGHTLIES, running="0.1.0").check()
    assert (c.channel, c.latest) == ("nightly", "0.3.0-nightly.1")


def test_the_last_check_is_kept_and_known_checks_only_when_nothing_is():
    calls: list[str] = []

    def tags(url):
        calls.append(url)
        return ["0.1.0"]

    u = Updates(releases("u", running="0.0.0", tags=tags), clock=lambda: "t")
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

    u = Updates(releases("u", running="0.0.0", tags=tags))
    kept = u.check()
    with pytest.raises(DomainError):
        u.check()
    assert u.last is kept


# ---- a dev instance: the commits of the branch Debussy's checkout follows


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True).stdout.strip()


def commit(repo: Path, subject: str) -> str:
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", subject)
    return git(repo, "rev-parse", "--short", "HEAD")


@pytest.fixture
def checkout(tmp_path):
    """Debussy's checkout, a clone of `tmp_path/upstream` on its branch `v5`; `upstream` is a work tree commits are made in."""
    upstream = tmp_path / "upstream"
    upstream.mkdir()
    git(upstream, "init", "-q", "-b", "v5")
    commit(upstream, "first")
    git(tmp_path, "clone", "-q", str(upstream), "checkout")
    return tmp_path / "checkout"


def test_a_dev_instance_is_behind_by_the_commits_its_checkout_does_not_hold_yet_oldest_first(checkout):
    upstream = checkout.parent / "upstream"
    here = git(checkout, "rev-parse", "--short", "HEAD")
    u = Updates(commits(checkout), clock=lambda: "t")
    c = u.check()
    assert (c.by, c.running, c.latest, c.behind, c.up_to_date, c.source) == ("commit", here, here, [], True, "origin/v5")
    a, b = commit(upstream, "a"), commit(upstream, "b")
    c = u.check()  # fetched: the checkout's remote branch moves, its work tree does not
    assert (c.running, c.latest, c.behind, c.up_to_date) == (here, b, [a, b], False)
    assert git(checkout, "rev-parse", "--short", "HEAD") == here
    commit(checkout, "mine")  # a commit of the checkout's own is no update to take
    assert u.check().behind == [a, b]


def test_a_dev_instance_without_a_branch_to_follow_or_a_checkout_says_why(checkout):
    git(checkout, "checkout", "-q", "--detach")
    with pytest.raises(DomainError) as e:
        Updates(commits(checkout)).check()
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "UPSTREAM") and str(checkout) in str(e.value)
    with pytest.raises(DomainError) as e:
        Updates(commits(None)).check()
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "NO_CHECKOUT")


def test_git_that_does_not_run_is_not_found(monkeypatch, tmp_path):
    def run(argv, **kw):
        raise subprocess.TimeoutExpired("git", 20)

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(DomainError) as e:
        update.run_git(tmp_path, "fetch")
    assert e.value.code == "UPSTREAM"


def test_about_says_which_commit_runs_when_debussy_runs_from_a_checkout(world, checkout, tmp_path):
    def commit(home):
        return world.keeper(Settings(home=home, runtime=tmp_path / "st")).about().commit

    assert commit(checkout) == git(checkout, "rev-parse", "--short", "HEAD")
    assert commit(None) is None  # installed
    assert commit(tmp_path / "nowhere") is None  # git does not answer there: nothing to say, nothing broken


def test_the_keeper_reads_the_commit_that_runs_once(world, tmp_path):
    asked: list[tuple[str, ...]] = []

    def fake_git(checkout, *args):
        asked.append(args)
        return "abc1234"

    k = instance.wire(
        world.ledger, Settings(home=Path("/src/debussy"), runtime=tmp_path / "st"), world.sessions, world.assignments, git=fake_git
    )
    assert k.about().commit == "abc1234"
    k.state()
    k.about()
    assert asked == [("rev-parse", "--short", "HEAD")]  # the code that runs does not change under a process, nor its commit


def test_a_dev_instance_is_checked_by_its_commits_any_other_by_the_tags_as_its_mode_says_now(world, tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n')
    asked: list[tuple[str, ...]] = []

    def fake_git(checkout, *args):
        asked.append(args)
        said = {"--abbrev-ref": "origin/v5", "log": "a1\nb2", "HEAD": "h0", "@{upstream}": "b2"}
        return said.get(args[1] if args[1] == "--abbrev-ref" else args[0] if args[0] == "log" else args[-1], "")

    src = tmp_path / "src"  # Debussy's checkout: its workspace (git is played)
    (src / "core").mkdir(parents=True)
    (src / "core" / "pyproject.toml").write_text("")
    settings = Settings(home=src, runtime=tmp_path / "st", instance=read(folder))
    k = instance.wire(world.ledger, settings, world.sessions, world.assignments, git=fake_git, tags=lambda url: ["9.0.0"], running="0.0.0")
    first = k.check()
    assert (first.by, first.behind) == ("tag", ["9.0.0"])
    k.set_dev(True)  # no restart: the next check counts the commits of Debussy's checkout
    assert k.known().by == "commit"  # the last check counted tags: not what this instance counts now
    c = k.check()
    assert (c.by, c.running, c.latest, c.behind, c.source) == ("commit", "h0", "b2", ["a1", "b2"], "origin/v5")
    assert ("fetch", "--quiet") in asked
    [behind] = [a for a in k.state().attention if a.kind == "behind"]
    assert behind.text == "2 commits de Debussy à tirer sur origin/v5"
    k.set_dev(False)
    assert k.known() is first  # back in production: its last check of the tags is still known
