"""`Cards.write` of a `Branch`: a card declares, per repository, the head and the base its diff is read on (ADR 0105, card 189 T2). Through the
interface, on real clones."""

import os
import subprocess
import time
from pathlib import Path

import pytest

from debussy.card import Branch, Change, NewCard, Review, ReviewComment, Split, SubCard
from debussy.git import FilePatch, Pull
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

ACT = """
[board]
name = "Act"

[[types]]
id = "idea"
handler = "card-handler"
label = "Idée"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }
"""
APP_API = (
    ACT + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n[[repositories]]\nid = "api"\nrepository = "acme/api"\n'
)


def new(w):
    return str(w.cards.create(NewCard(title="Un tableau", board="act")).id)


@pytest.fixture
def act(world):
    world.define("act", ACT)
    return world


def git(where, *args):
    subprocess.run(["git", "-C", str(where), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)


def based(repo):
    """`repo` as a clone: a `main` that is its `origin/HEAD`."""
    git(repo, "init", "-q", "-b", "main")
    (repo / "keep.txt").write_text("a\n")
    git(repo, "add", "."), git(repo, "commit", "-qm", "base")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")


def commit(repo, branch, files, start=""):
    """A commit with `files` on `branch`, created from `start` (a ref) when given; the repository ends on `branch`."""
    if start:
        git(repo, "checkout", "-q", "-b", branch, start)
    else:
        git(repo, "checkout", "-q", branch)
    for path, text in files.items():
        (Path(repo) / path).parent.mkdir(parents=True, exist_ok=True)
        (Path(repo) / path).write_text(text)
    git(repo, "add", "-A"), git(repo, "commit", "-qm", "work")


def stacked(repo):
    """`epic` from main with a commit A; `fix/x` from `epic` with a commit B."""
    based(repo)
    commit(repo, "epic", {"a.py": "A\n"}, "main")
    commit(repo, "fix/x", {"b.py": "B\n"}, "epic")


def paths(w, c):
    return sorted(f.path for f in w.cards.diff(c).files)


def test_a_declared_pair_is_the_diff_of_the_head_against_its_base_alone(act):
    c = new(act)
    stacked(act.folder.parent)
    act.cards.write(c, Branch(head="fix/x"))
    assert paths(act, c) == ["a.py", "b.py"]  # against origin/HEAD: A and B
    act.cards.write(c, Branch(head="fix/x", base="epic"))
    assert paths(act, c) == ["b.py"]


def test_two_repositories_each_compare_their_own_pair_their_files_prefixed(world):
    for r in ("acme/app", "acme/api"):
        world.remote(r)
    world.define("act", APP_API)
    app, api = world.clone("act").path, world.clone("act", repository="api").path
    c = new(world)
    commit(Path(app), "fix/a", {"a.py": "1\n"}, "origin/HEAD")
    git(api, "checkout", "-q", "-b", "release/1")
    commit(Path(api), "release/1", {"r.py": "R\n"})
    git(api, "update-ref", "refs/remotes/origin/release/1", "release/1")
    commit(Path(api), "feat/b", {"src/b.py": "B\n"}, "release/1")
    world.cards.write(c, Branch(head="fix/a", repository="app"))
    world.cards.write(c, Branch(head="feat/b", base="release/1", repository="api"))
    d = world.cards.diff(c)
    assert [(f.path, f.repository) for f in d.files] == [("a.py", "app"), ("api/src/b.py", "api")]
    assert [(s.repository, s.repository_name, s.head, s.base, s.source) for s in d.sources] == [
        ("app", "acme/app", "fix/a", "origin/HEAD", "declared"),
        ("api", "acme/api", "feat/b", "origin/release/1", "declared"),
    ]


def test_the_last_declaration_of_a_repository_wins_whole(act):
    c = new(act)
    stacked(act.folder.parent)
    act.cards.write(c, Branch(head="fix/x", base="epic"))
    act.cards.write(c, Branch(head="fix/x"))  # no base: not declared, not kept
    [s] = act.cards.diff(c).sources
    assert (s.base, s.source) == ("origin/HEAD", "declared") and paths(act, c) == ["a.py", "b.py"]


def test_a_declared_head_alone_is_compared_with_the_default_base(act):
    c = new(act)
    stacked(act.folder.parent)
    b = act.cards.write(c, Branch(head="fix/x"))
    assert (b.source.source, b.source.base, b.source.head) == ("declared", "origin/HEAD", "fix/x")


def test_a_declared_name_is_found_exactly_never_by_prefix(act):
    c = new(act)
    repo = act.folder.parent
    based(repo)
    commit(repo, "fix/1-x", {"b.py": "B\n"}, "main")
    s = act.cards.write(c, Branch(head="fix/1")).source
    assert (s.missing, s.missing_from) == ("head", "declared")
    assert s.looked == ["refs/heads/fix/1", "refs/remotes/origin/fix/1"]
    git(repo, "update-ref", "refs/remotes/origin/fix/1", "fix/1-x")  # only on the remote: found there
    s = act.cards.write(c, Branch(head="fix/1")).source
    assert (s.missing, s.head, s.files) == ("", "origin/fix/1", 1)


def test_a_declared_head_not_pushed_yet_is_missing_neutral_and_its_base_still_looked_for(act):
    c = new(act)
    based(act.folder.parent)
    s = act.cards.write(c, Branch(head="fix/later", base="nope")).source
    assert (s.missing, s.missing_from) == ("base", "declared")  # the wrong base shows before the push
    s = act.cards.write(c, Branch(head="fix/later")).source  # no refusal for a head not there yet
    assert (s.missing, s.missing_from, s.source) == ("head", "declared", "declared")


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


def test_a_declaration_names_a_repository_of_its_board_and_a_ref_name(world):
    for r in ("acme/app", "acme/api"):
        world.remote(r)
    world.define("act", APP_API)
    c = new(world)
    e = refusal(lambda: world.cards.write(c, Branch(head="x", repository="nope")))
    assert (e.kind, e.code) == (Kind.INVALID, "REPOSITORY") and "app" in e.why and "api" in e.why
    for bad in ("", "a b", "-x", "a..b", "x/", "a\nb", "x" * 201):
        e = refusal(lambda bad=bad: world.cards.write(c, Branch(head=bad)))
        assert (e.kind, e.code) == (Kind.INVALID, "BRANCH")
    assert refusal(lambda: world.cards.write(c, Branch(head="a", base="a"))).code == "BRANCH"
    world.cards.set(c, Change.archived())
    assert refusal(lambda: world.cards.write(c, Branch(head="a"))).kind is Kind.REFUSED


def test_a_card_without_a_board_cannot_declare(world):
    c = str(world.cards.create(NewCard(title="Libre")).id)
    assert refusal(lambda: world.cards.write(c, Branch(head="a"))).code == "NO_BOARD"


def test_a_declaration_answers_how_its_repository_reads_now(act):
    c = new(act)
    stacked(act.folder.parent)
    b = act.cards.write(c, Branch(head="fix/x", base="epic"))
    assert (b.line.kind, b.source.files, b.source.source) == ("branch", 1, "declared")
    assert (b.source.repository, b.source.repository_name) == ("product", "acme/produit")
    assert "epic" in b.line.text and "fix/x" in b.line.text


def test_a_board_with_no_repositories_reads_the_product_by_its_id_and_its_name(act):
    c = new(act)
    stacked(act.folder.parent)
    [s] = act.cards.diff(c).sources
    assert (s.repository, s.repository_name) == ("product", "acme/produit")


def test_an_instance_with_no_product_names_no_repository(act):
    act.boards._product = ""  # the world's Product taken away: the board then has no repository at all
    c = new(act)
    [s] = act.cards.diff(c).sources
    assert (s.repository, s.repository_name) == ("", "")


def test_a_review_comment_is_checked_against_the_declared_diff(act):
    c = new(act)
    stacked(act.folder.parent)
    act.cards.write(c, Branch(head="fix/x", base="epic"))
    assert act.cards.write(c, ReviewComment(path="b.py", line=1, text="Vu")).count == 1
    e = refusal(lambda: act.cards.write(c, ReviewComment(path="a.py", line=1, text="Vu")))
    assert (e.kind, e.code) == (Kind.INVALID, "DIFF_FILE")


def test_the_handler_is_told_where_its_diff_is_read_as_data_with_no_command(world):
    from debussy.card.model import diff_brief

    for r in ("acme/app", "acme/api"):
        world.remote(r)
    world.define("act", APP_API)
    c = new(world)
    [first] = world.sessions.get(f"card-{c}").messages
    told = diff_brief(int(c))
    assert told in first.body and "debussy " not in told and "git" not in told


# T3: the pull request deposited gives head and base (ADR 0105), GitHub faked by `world.on_pulls`.

HANDLER = Caller("session", "id-0001")
BOARD = (
    ACT.replace('label = "Idée"', 'label = "Idée"\n\n[[types.artifacts]]\nid = "pr"\nlabel = "La PR"\nform = "link"')
    + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n'
)
PR = "https://github.com/acme/app/pull/5"
OTHER = "https://github.com/acme/other/pull/9"


def card(w):
    w.define("act", BOARD)
    c = str(w.cards.create(NewCard(title="T", board="act")).id)
    return c


def deposit(w, c, url):
    w.cards.deposit(c, "pr", caller=Caller("session", f"id-{int(c):04d}"), url=url)


def test_a_pull_request_deposited_gives_head_and_base_without_a_declaration(world):
    c = card(world)
    stacked(world.folder.parent)
    deposit(world, c, PR)
    world.on_pulls[PR] = Pull("open", "t", "fix/x", "epic")
    assert paths(world, c) == ["b.py"]
    [s] = world.cards.diff(c).sources
    assert (s.source, s.head, s.base, s.pull, s.pull_url, s.pull_state) == ("pull", "fix/x", "epic", 5, PR, "open")


def test_a_declaration_wins_over_the_pull_request_field_by_field(world):
    c = card(world)
    stacked(world.folder.parent)
    deposit(world, c, PR)
    world.on_pulls[PR] = Pull("open", "t", "nope", "epic")
    world.cards.write(c, Branch(head="fix/x"))  # the head declared, the base left to the pull request
    [s] = world.cards.diff(c).sources
    assert (s.head, s.base, s.source) == ("fix/x", "epic", "declared") and paths(world, c) == ["b.py"]


def test_github_is_not_asked_when_the_declaration_gives_both(world):
    c = card(world)
    stacked(world.folder.parent)
    deposit(world, c, PR)
    world.on_pulls[PR] = Pull("open", "t", "x", "y")
    world.cards.write(c, Branch(head="fix/x", base="epic"))
    world.pulls_read.clear()
    assert paths(world, c) == ["b.py"] and world.pulls_read == []


def test_a_pull_request_of_another_repository_gives_nothing_here(world):
    c = card(world)
    stacked(world.folder.parent)
    deposit(world, c, OTHER)
    world.on_pulls[OTHER] = Pull("open", "t", "fix/x", "epic")
    [s] = world.cards.diff(c).sources
    assert (s.source, s.pull, s.pull_url) == ("default", 0, "") and world.pulls_read == []


def test_the_last_pull_request_deposited_for_a_repository_wins(world):
    c = card(world)
    stacked(world.folder.parent)
    old = "https://github.com/acme/app/pull/4"
    deposit(world, c, old)
    deposit(world, c, PR)
    world.on_pulls[old] = Pull("closed", "", "epic", "main")
    world.on_pulls[PR] = Pull("open", "", "fix/x", "epic")
    assert paths(world, c) == ["b.py"] and world.cards.diff(c).sources[0].pull == 5


def test_a_pull_request_github_cannot_read_falls_to_the_default_and_says_so(world):
    c = card(world)
    based(world.folder.parent)
    deposit(world, c, PR)  # GitHub knows nothing of it
    [s] = world.cards.diff(c).sources
    assert (s.pull, s.pull_url, s.pull_state, s.source) == (5, PR, "", "default")


def test_a_declared_base_read_on_origin_after_a_failed_fetch_is_stale_and_the_default_never_is(world):
    c = card(world)
    repo = world.folder.parent
    stacked(repo)
    git(repo, "update-ref", "refs/remotes/origin/up", "epic")
    git(repo, "branch", "-D", "epic")
    world.cards.write(c, Branch(head="fix/x", base="up"))
    [s] = world.cards.diff(c).sources
    assert (s.stale, s.base) == (True, "origin/up")
    world.cards.write(c, Branch(head="fix/x"))
    assert world.cards.diff(c).sources[0].stale is False  # origin/HEAD is on the remote too: no alarm


def test_a_base_is_read_on_origin_first_so_a_local_branch_left_behind_adds_no_file(world):
    c = card(world)
    repo = world.folder.parent
    based(repo)
    commit(repo, "ahead", {"m.py": "M\n"}, "main")  # what others merged: `origin/main` has it, the local `main` does not
    git(repo, "update-ref", "refs/remotes/origin/main", "ahead")
    commit(repo, "fix/x", {"b.py": "B\n"}, "ahead")
    deposit(world, c, PR)
    world.on_pulls[PR] = Pull("open", "t", "fix/x", "main")
    assert paths(world, c) == ["b.py"] and world.cards.diff(c).sources[0].base == "origin/main"


def test_a_base_that_exists_only_locally_is_found_there(world):
    c = card(world)
    stacked(world.folder.parent)  # `epic` was never pushed
    world.cards.write(c, Branch(head="fix/x", base="epic"))
    [s] = world.cards.diff(c).sources
    assert (s.base, s.stale, paths(world, c)) == ("epic", False, ["b.py"])


def test_a_head_that_exists_locally_and_on_origin_is_read_locally(world):
    c = card(world)
    repo = world.folder.parent
    based(repo)
    commit(repo, "fix/x", {"b.py": "B\n"}, "main")
    git(repo, "update-ref", "refs/remotes/origin/fix/x", "HEAD")  # pushed...
    commit(repo, "fix/x", {"c.py": "C\n"})  # ...then one more local commit
    world.cards.write(c, Branch(head="fix/x"))
    [s] = world.cards.diff(c).sources
    assert s.head == "fix/x" and paths(world, c) == ["b.py", "c.py"]


# The clone read is fetched by the core, at most once a minute (card 250, T2).


def with_a_remote(world, tmp_path):
    """The card's clone with a real `origin` (a bare repository next to `tmp_path`) and the card's PR `fix/x → main` deposited: `(card,
    other, clone)`, `other` being another clone of the remote, where others merge. The head `fix/x` is the clone's alone."""
    c, repo = card(world), world.folder.parent
    remote, other = (tmp_path.with_name(f"{tmp_path.name}-{n}") for n in ("remote", "other"))
    based(repo)
    subprocess.run(["git", "clone", "-q", "--bare", str(repo), str(remote)], check=True)
    subprocess.run(["git", "clone", "-q", str(remote), str(other)], check=True)
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "fetch", "-q", "origin")
    commit(repo, "fix/x", {"b.py": "B\n"}, "origin/main")
    deposit(world, c, PR)
    world.on_pulls[PR] = Pull("open", "t", "fix/x", "main")
    return c, other, repo


def merge(other, name):
    """What others merge on the remote's `main`: a commit pushed from `other`."""
    commit(other, "main", {name: "X\n"})
    git(other, "push", "-q", "origin", "main")


def rev(where, ref):
    return subprocess.run(["git", "-C", str(where), "rev-parse", ref], check=True, capture_output=True, text=True).stdout.strip()


def marks(tmp_path, suffix):
    [mark] = (tmp_path / "runtime" / "copies" / ".clones").glob(f"*.{suffix}")
    return mark


def aged(mark, seconds=120):
    os.utime(mark, (time.time() - seconds,) * 2)


def test_the_clone_read_is_fetched_once_a_minute_at_most(world, tmp_path):
    c, other, repo = with_a_remote(world, tmp_path)
    merge(other, "m.py")  # the remote moves on: others merged
    assert paths(world, c) == ["b.py"]  # the head was cut from the old main: only its own file
    assert rev(repo, "origin/main") == rev(other, "main")  # read after a fetch
    merge(other, "n.py")
    paths(world, c)
    assert rev(repo, "origin/main") != rev(other, "main")  # a second read within the minute fetches nothing
    aged(marks(tmp_path, "fetched"))
    paths(world, c)
    assert rev(repo, "origin/main") == rev(other, "main")


def test_a_remote_that_does_not_answer_is_no_error_and_the_diff_is_read_on_what_there_is(world, tmp_path):
    c, _, repo = with_a_remote(world, tmp_path)
    assert world.cards.diff(c).sources[0].stale is False  # the fetch worked: fresh
    fetched_at = world.cards.diff(c).sources[0].fetched_at
    assert fetched_at
    aged(marks(tmp_path, "fetched"))
    git(repo, "remote", "set-url", "origin", str(tmp_path / "gone"))
    d = world.cards.diff(c)
    assert [f.path for f in d.files] == ["b.py"] and (d.sources[0].stale, d.sources[0].fetched_at) == (True, fetched_at)
    failed = marks(tmp_path, "failed")
    before = failed.stat().st_mtime_ns
    world.cards.diff(c)
    assert marks(tmp_path, "failed").stat().st_mtime_ns == before  # no new try within the minute


def test_card_21_reads_only_the_fix_against_the_epic(world):
    c = card(world)
    repo = world.folder.parent
    based(repo)
    commit(repo, "feature/4569-x", {"f1.py": "1\n"}, "main")
    commit(repo, "feature/4569-x", {"f2.py": "2\n"})
    commit(repo, "fix/4575-y", {"fix.py": "F\n"}, "feature/4569-x")
    deposit(world, c, PR)
    world.on_pulls[PR] = Pull("open", "t", "fix/4575-y", "feature/4569-x")
    assert paths(world, c) == ["fix.py"]


# A card at an atelier is read on the seat's copy of its repository (card 226, T6a): its diff is there when its laptop is closed.


def at_an_atelier(w, tmp_path):
    """A card whose handler works at the atelier `A` (no clone of it on this disk), its repository `acme/app` a remote of `tmp_path`."""
    c = card(w)
    w.atelier[c] = "A"
    remote = tmp_path / "remote"
    remote.mkdir()
    based(remote)
    w.copy_of["acme/app"] = remote
    return c, remote


COPY_MADE = 120  # seconds: the clone of a copy has `CLONE_TIMEOUT` (module Git) to be made, so a busy runner may take more than a few


def settled(w, c):
    """The card's diff once its copy is made (it is cloned in the background): the first answer that is not a missing clone. It waits for the
    copy's mark, made or failed, and not for a fixed time: a clone slower than that time read as a failure (CI, 2026-12-14). A clone that
    failed fails here, saying so: no read would answer for a minute (`EVERY`)."""
    copies = w.folder.parent / "runtime" / "copies"
    end = time.monotonic() + COPY_MADE
    while (d := w.cards.diff(c)).sources[0].missing == "clone" and time.monotonic() < end:
        assert not (copies / ".acme.app.failed").exists(), "the copy of acme/app could not be cloned"
        time.sleep(0.05)
    return d


def test_before_the_push_a_card_at_an_atelier_reads_card_without_branch(world, tmp_path):
    c, _ = at_an_atelier(world, tmp_path)
    s = settled(world, c).sources[0]
    assert (s.missing, s.copied, s.clone, s.stale) == ("head", True, "acme/app", False) and s.fetched_at


def test_the_diff_of_a_card_at_a_runner_is_read_on_the_hub_s_copy_and_says_where(world, tmp_path):
    c, _ = at_an_atelier(world, tmp_path)
    assert settled(world, c).sources[0].runner_name == "A"  # read on the copy, as before; and where the card works
    here = card(world)  # a card at the Hub says no runner
    assert world.cards.diff(here).sources[0].runner_name == ""


def test_after_the_push_its_diff_is_read_on_a_copy_fetched_under_a_minute_ago_and_not_stale(world, tmp_path):
    c, remote = at_an_atelier(world, tmp_path)
    assert settled(world, c).sources[0].missing == "head"
    commit(remote, f"card-{c}", {"b.py": "B\n"}, "main")
    fetch_head = tmp_path / "runtime" / "copies" / ".acme.app.fetched"
    os.utime(fetch_head, (time.time() - 120,) * 2)  # the minute is over: the push is fetched
    d = world.cards.diff(c)
    assert [f.path for f in d.files] == ["b.py"]
    s = d.sources[0]
    assert (s.missing, s.copied, s.stale, s.head) == ("", True, False, f"origin/card-{c}")
    assert time.time() - fetch_head.stat().st_mtime < 60
    world.cards.write(c, Branch(head=f"card-{c}", base="main"))
    commit(remote, "main", {"m.py": "M\n"})  # the base moves on the remote after the copy was made: the card's diff holds none of it
    os.utime(fetch_head, (time.time() - 120,) * 2)
    d = world.cards.diff(c)
    assert [f.path for f in d.files] == ["b.py"] and d.sources[0].base == "origin/main"
    assert d.sources[0].stale is False  # a declared base found on origin only: the copy is not the one that is late


def test_a_card_at_the_seat_is_not_read_on_a_copy(world, tmp_path):
    c, _ = at_an_atelier(world, tmp_path)
    world.atelier.clear()
    stacked(world.folder.parent)
    commit(world.folder.parent, f"card-{c}", {"c.py": "C\n"}, "main")
    s = world.cards.diff(c).sources[0]
    assert (s.copied, s.clone, [f.path for f in world.cards.diff(c).files]) == (False, str(world.folder.parent), ["c.py"])
    assert not (tmp_path / "runtime" / "copies" / "acme").exists()  # no copy is made: the clone's marks live under `.clones/`


def test_with_its_atelier_closed_a_peer_reads_and_comments_the_diff(world, tmp_path):
    c, remote = at_an_atelier(world, tmp_path)  # nothing of A is on this disk: its laptop is shut
    commit(remote, f"card-{c}", {"b.py": "B\n"}, "main")
    git(remote, "checkout", "-q", "main")  # the remote's HEAD is its default branch, the base of the diff
    assert settled(world, c).sources[0].missing == ""
    assert world.cards.write(c, ReviewComment(path="b.py", line=1, text="Vu")).count == 1
    e = refusal(lambda: world.cards.write(c, ReviewComment(path="a.py", line=1, text="Vu")))
    assert (e.kind, e.code) == (Kind.INVALID, "DIFF_FILE")


def test_a_repository_the_seat_cannot_read_is_a_warning_on_the_clone_and_not_a_diff(world, tmp_path):
    c = card(world)
    world.atelier[c] = "A"  # no remote for `acme/app`: the seat is not authorized on it
    world.cards.diff(c)  # the clone is tried in the background, and fails
    failed = tmp_path / "runtime" / "copies" / ".acme.app.failed"
    end = time.monotonic() + 10
    while not failed.exists() and time.monotonic() < end:
        time.sleep(0.05)
    s = world.cards.diff(c).sources[0]
    assert (s.missing, s.copied, s.clone) == ("clone", True, "acme/app")


# T3 of card 231: a sub-card's base is the head its parent card declared (ADR 0109), read through the diff's sources.


def cut(w, board=BOARD, repository="", cloned=()):
    """A parent card that declared `card-3` (in `repository`, the default one when empty), cut into two sub-cards: the first one's number."""
    w.define("act", board)
    for r in cloned:
        w.clone("act", repository=r)
    m = str(w.cards.create(NewCard(title="Mère", board="act")).id)
    if repository != "-":
        w.cards.write(m, Branch(head="card-3", base="next", repository=repository))
    [a, _] = w.cards.split(m, Split(cards=[SubCard(title="A"), SubCard(title="B")]))
    return str(a.id)


def bases(w, c):
    return [(s.repository, s.source, s.base) for s in w.cards.diff(c).sources]


def test_a_sub_card_s_base_is_its_parent_card_s_declared_head_when_it_declares_none_and_has_no_pull(world):
    a = cut(world)
    [s] = world.cards.diff(a).sources
    assert (s.source, s.base) == ("parent", "card-3")
    assert s.head == f"card-{a}"  # the sub-card's own head never follows its parent card's


def test_its_own_declaration_and_its_pull_request_win_over_its_parent_card(world):
    a = cut(world)
    world.cards.write(a, Branch(head="fix", base="mine"))
    assert bases(world, a) == [("app", "declared", "mine")]
    world.cards.write(a, Branch(head="fix"))  # the base left to the pull request, which wins over the parent card
    deposit(world, a, PR)
    world.on_pulls[PR] = Pull("open", "t", "fix", "epic")
    [s] = world.cards.diff(a).sources
    assert (s.base, s.pull) == ("epic", 5) and s.source == "declared"


def test_the_parent_card_s_head_is_taken_repository_by_repository(world):
    for r in ("acme/app", "acme/api"):
        world.remote(r)
    a = cut(world, APP_API, "api", cloned=("app", "api"))
    assert bases(world, a) == [("app", "default", "origin/HEAD"), ("api", "parent", "card-3")]


def test_a_parent_card_that_declares_no_head_changes_nothing_for_its_sub_cards(world):
    a = cut(world, repository="-")
    assert bases(world, a) == [("app", "default", "origin/HEAD")]


def halved(w, head="epic", base=""):
    """A parent card that declared `head` (and `base`), cut into two sub-cards: the numbers of the parent card and of the first one."""
    w.define("act", ACT)
    m = str(w.cards.create(NewCard(title="Mère", board="act")).id)
    if head:
        w.cards.write(m, Branch(head=head, base=base))
    w.cards.split(m, Split(cards=[SubCard(title="A"), SubCard(title="B")]))
    return m, str(int(m) + 1)


def test_a_sub_card_s_diff_reads_against_its_parent_card_s_branch(world):
    stacked(world.folder.parent)
    _, a = halved(world)
    world.cards.write(a, Branch(head="fix/x"))
    [s] = world.cards.diff(a).sources
    assert (s.source, s.base, s.head) == ("declared", "epic", "fix/x")  # the strongest of the head and the base is the head's
    assert paths(world, a) == ["b.py"]


def test_a_missing_parent_branch_says_missing_base_from_parent_and_reads_no_other_base(world):
    based(world.folder.parent)
    _, a = halved(world, head="card-9")
    [s] = world.cards.diff(a).sources
    assert (s.missing, s.missing_from, s.base) == ("base", "parent", "card-9") and all("card-9" in x for x in s.looked)
    assert world.cards.diff(a).files == []


def test_a_parent_card_s_diff_against_its_destination_shows_the_whole_assembled(world):
    stacked(world.folder.parent)
    m, _ = halved(world, head="fix/x", base="main")
    assert paths(world, m) == ["a.py", "b.py"]


def test_the_parent_card_s_head_is_read_from_its_journal_without_asking_github(world):
    stacked(world.folder.parent)
    _, a = halved(world)
    world.cards.write(a, Branch(head="fix/x"))
    world.pulls_read.clear()
    assert paths(world, a) == ["b.py"] and world.pulls_read == []


def test_a_sub_card_of_a_parent_card_that_declared_nothing_reads_as_before(world):
    stacked(world.folder.parent)
    _, a = halved(world, head="")
    world.cards.write(a, Branch(head="fix/x"))
    [s] = world.cards.diff(a).sources
    assert (s.source, s.base, s.missing) == ("declared", "origin/HEAD", "")


def test_a_sub_card_s_first_message_names_its_parent_card_s_declared_heads(world):
    world.remote("acme/app")
    world.define("act", BOARD)
    m = str(world.cards.create(NewCard(title="Mère", board="act")).id)
    world.cards.write(m, Branch(head="card-1", base="next"))
    [a, _] = world.cards.split(m, Split(cards=[SubCard(title="A"), SubCard(title="B")]))
    [first, *_] = world.sessions.get(f"card-{a.id}").messages
    assert "Sa branche : `card-1` (dépôt `app`)." in first.body
    assert "debussy card branch" not in first.body and "git " not in first.body


def test_a_sub_card_s_first_message_names_none_when_its_parent_card_declared_none(world):
    world.remote("acme/app")
    world.define("act", BOARD)
    m = str(world.cards.create(NewCard(title="Mère", board="act")).id)
    [a, _] = world.cards.split(m, Split(cards=[SubCard(title="A"), SubCard(title="B")]))
    [first, *_] = world.sessions.get(f"card-{a.id}").messages
    assert "Ta carte mère" in first.body and "Sa branche" not in first.body


# Card 319, T2: every pull request of a repository can be read, the Director chooses which (ADR 0103, D1 and D3 amended).

APP = "https://github.com/acme/app/pull/"


def stacked_three(world, c, repo=None):
    """`t1→main`, `t2→t1`, `t3→t2`, a file of its own each, a pull request deposited for each (the artifacts, oldest first, are returned)."""
    if repo is None:
        repo = world.folder.parent
        based(repo)
    commit(repo, "t1", {"one.py": "1\n"}, "main")
    commit(repo, "t2", {"two.py": "2\n"}, "t1")
    commit(repo, "t3", {"three.py": "3\n"}, "t2")
    out = []
    for n, (head, base) in enumerate((("t1", "main"), ("t2", "t1"), ("t3", "t2")), start=1):
        [a] = world.cards.deposit(c, "pr", caller=HANDLER, url=f"{APP}{n}")
        world.on_pulls[f"{APP}{n}"] = Pull("open" if n > 1 else "merged", f"Pull {n}", head, base)
        out.append(a.id)
    return out


def test_every_pull_of_a_repository_is_listed_in_deposit_order_with_its_state(world):
    c = card(world)
    arts = stacked_three(world, c)
    [s] = world.cards.diff(c).sources
    assert [(p.artifact, p.number, p.state, p.title, p.read) for p in s.pulls] == [
        (arts[0], 1, "merged", "Pull 1", False),
        (arts[1], 2, "open", "Pull 2", False),
        (arts[2], 3, "open", "Pull 3", True),
    ]
    assert s.pulls[0].url == f"{APP}1"


def test_without_a_choice_the_last_pull_is_read_as_before(world):
    c = card(world)
    stacked_three(world, c)
    d = world.cards.diff(c)
    assert sorted(f.path for f in d.files) == ["three.py"]
    assert (d.sources[0].chosen, d.sources[0].pull, {f.pull for f in d.files}) == (False, 3, {0})


def test_a_chosen_pull_is_read_on_its_own_head_and_base(world):
    c = card(world)
    arts = stacked_three(world, c)
    d = world.cards.diff(c, pull=arts[0])
    [s] = d.sources
    assert [f.path for f in d.files] == ["one.py"] and {f.pull for f in d.files} == {arts[0]}
    assert (s.chosen, s.pull, s.head, s.base) == (True, 1, "t1", "origin/main")
    assert [p.read for p in s.pulls] == [True, False, False]


def test_a_chosen_pull_wins_over_the_declaration(world):
    c = card(world)
    arts = stacked_three(world, c)
    world.cards.write(c, Branch(head="t3", base="t2"))
    d = world.cards.diff(c, pull=arts[1])
    assert [f.path for f in d.files] == ["two.py"] and d.sources[0].source == "pull"


def test_choosing_the_last_pull_is_choosing_nothing(world):
    c = card(world)
    arts = stacked_three(world, c)
    assert world.cards.diff(c, pull=arts[2]) == world.cards.diff(c)


def test_an_older_deposit_of_the_same_address_names_the_same_pull(world):
    c = card(world)
    arts = stacked_three(world, c)
    [again] = world.cards.deposit(c, "pr", caller=HANDLER, url=f"{APP}1")  # #1 deposited anew: it moves to the end of the list
    assert world.cards.diff(c, pull=arts[0]) == world.cards.diff(c, pull=again.id)
    assert [p.number for p in world.cards.diff(c).sources[0].pulls] == [2, 3, 1]


def test_a_pull_that_is_not_one_of_the_card_s_is_refused_before_git_or_github(world):
    c = card(world)
    stacked_three(world, c)
    other = card(world)
    [foreign] = world.cards.deposit(other, "pr", caller=Caller("session", f"id-{int(other):04d}"), url=f"{APP}1")
    world.pulls_read.clear()
    for n in (foreign.id + 100, foreign.id, 0 - 1):
        e = refusal(lambda n=n: world.cards.diff(c, pull=n))
        assert (e.kind, e.code) == (Kind.NOT_FOUND, "PULL")
    assert world.pulls_read == []


def test_a_repository_with_one_pull_lists_no_option_and_asks_github_as_before(world):
    c = card(world)
    stacked(world.folder.parent)
    deposit(world, c, PR)
    world.on_pulls[PR] = Pull("open", "t", "fix/x", "epic")
    [s] = world.cards.diff(c).sources
    assert s.pulls == [] and s.chosen is False and world.pulls_read == [PR]


def test_the_other_repositories_keep_their_default_read_when_a_pull_is_chosen(world):
    for r in ("acme/app", "acme/api"):
        world.remote(r)
    world.define("act", BOARD + '[[repositories]]\nid = "api"\nrepository = "acme/api"\n')
    app, api = world.clone("act").path, world.clone("act", repository="api").path
    c = str(world.cards.create(NewCard(title="T", board="act")).id)
    for r in (app, api):
        git(r, "branch", "-f", "main", "origin/HEAD")
    arts = stacked_three(world, c, Path(app))
    commit(Path(api), "x1", {"x.py": "x\n"}, "main"), commit(Path(api), "x2", {"y.py": "y\n"}, "x1")
    for n, (head, base) in enumerate((("x1", "main"), ("x2", "x1")), start=7):
        world.cards.deposit(c, "pr", caller=HANDLER, url=f"https://github.com/acme/api/pull/{n}")
        world.on_pulls[f"https://github.com/acme/api/pull/{n}"] = Pull("open", "", head, base)
    d = world.cards.diff(c, pull=arts[0])
    assert sorted(f.path for f in d.files) == ["api/y.py", "one.py"]
    assert [s.chosen for s in d.sources] == [True, False]


# Card 319, T3: a review is read once on each pull request its comments were written on, and shown under that one only.


def on_one(arts, **kw):
    return ReviewComment(path="one.py", line=1, text="Pourquoi ?", pull=arts[0], **kw)


def test_a_comment_on_a_line_only_a_chosen_pull_has_is_accepted_on_it_and_refused_on_the_default_read(world):
    c = card(world)
    arts = stacked_three(world, c)
    e = refusal(lambda: world.cards.write(c, ReviewComment(path="one.py", line=1, text="Pourquoi ?"), DIRECTOR))
    assert (e.kind, e.code) == (Kind.INVALID, "DIFF_FILE")
    assert world.cards.write(c, on_one(arts), DIRECTOR).count == 1


def test_a_review_over_two_pulls_is_one_send_all_or_none(world):
    c = card(world)
    arts = stacked_three(world, c)
    good = [on_one(arts), ReviewComment(path="three.py", line=1, text="Et là ?")]
    bad = ReviewComment(path="three.py", line=9, text="Hors diff")
    e = refusal(lambda: world.cards.write(c, Review(comments=[*good, bad]), DIRECTOR))
    assert (e.kind, e.code) == (Kind.INVALID, "DIFF_LINE") and "commentaire 3" in str(e)
    assert [x for x in world.cards.get(c).journal if x.kind == "comment"] == []
    assert world.cards.write(c, Review(comments=good), DIRECTOR).count == 2


def test_a_comment_is_shown_under_the_pull_it_was_written_on_only(world):
    c = card(world)
    arts = stacked_three(world, c)
    world.cards.write(c, on_one(arts), DIRECTOR)
    assert [x.text for f in world.cards.diff(c, pull=arts[0]).files for x in f.comments] == ["Pourquoi ?"]
    assert [x.text for f in world.cards.diff(c).files for x in f.comments] == []
    assert [x.text for f in world.cards.diff(c, pull=arts[1]).files for x in f.comments] == []


def test_a_comment_written_on_the_default_read_is_not_shown_under_a_chosen_pull(world):
    c = card(world)
    arts = stacked_three(world, c)
    world.cards.write(c, ReviewComment(path="three.py", line=1, text="Défaut"), DIRECTOR)
    assert [x.text for f in world.cards.diff(c).files for x in f.comments] == ["Défaut"]
    assert [x.text for f in world.cards.diff(c, pull=arts[2]).files for x in f.comments] == ["Défaut"]  # the last pull is the default
    assert [x.text for f in world.cards.diff(c, pull=arts[1]).files for x in f.comments] == []


def test_a_comment_written_before_card_319_is_shown_as_before():
    from types import SimpleNamespace as Is
    from typing import cast

    from debussy.card import journal as j

    old = j.diff_commented(
        1, "t", DIRECTOR, "Ancien", j.Spot("a.py", 1, "new", "x", "c0", 1), "framing"
    )  # no `on_pull`: a line of the ledger before 319
    assert "on_pull" not in old.data
    files = cast(
        "list[FilePatch]",
        [Is(path="a.py", rows=[Is(kind="hunk", old=None, new=None, text="@@ -0,0 +1 @@"), Is(kind="add", old=None, new=1, text="x")])],
    )  # what `locate` reads of a file
    for read in (0, 7):
        assert [x.text for x in j.reviews([old], files, {}, {"a.py": read})["a.py"]] == ["Ancien"]
    new = j.diff_commented(1, "t", DIRECTOR, "Neuf", j.Spot("a.py", 1, "new", "x", "c0", 1), "framing", on_pull=7)
    assert new.data["on_pull"] == "7"
    assert [x.text for x in j.reviews([old, new], files, {}, {"a.py": 7})["a.py"]] == ["Ancien", "Neuf"]
    assert [x.text for x in j.reviews([old, new], files, {}, {"a.py": 0})["a.py"]] == ["Ancien"]


def test_choosing_the_last_pull_of_a_card_that_declares_its_branch_reads_that_pull(world):
    c = card(world)
    arts = stacked_three(world, c)
    world.cards.write(c, Branch(head="t1", base="main"))
    assert world.cards.diff(c).sources[0].head == "t1"
    [s] = world.cards.diff(c, pull=arts[2]).sources
    assert (s.chosen, s.head, s.source) == (True, "t3", "pull")


def test_a_chosen_pull_github_cannot_read_leaves_the_default_read_unnamed(world):
    c = card(world)
    arts = stacked_three(world, c)
    del world.on_pulls[f"{APP}1"]
    [s] = world.cards.diff(c, pull=arts[0]).sources
    assert (s.chosen, s.pull) == (False, 3)


def test_a_card_without_a_board_refuses_a_pull_too(world):
    c = str(world.cards.create(NewCard(title="T")).id)
    e = refusal(lambda: world.cards.diff(c, pull=999))
    assert (e.kind, e.code) == (Kind.NOT_FOUND, "PULL")


def test_a_comment_stays_shown_when_the_same_pull_is_deposited_again(world):
    c = card(world)
    stacked(world.folder.parent)
    deposit(world, c, PR)
    world.on_pulls[PR] = Pull("open", "t", "fix/x", "epic")
    world.cards.write(c, ReviewComment(path="b.py", line=1, text="Pourquoi ?"), DIRECTOR)
    deposit(world, c, PR)  # the same address again: a new artifact, the same pull request
    assert [x.text for f in world.cards.diff(c).files for x in f.comments] == ["Pourquoi ?"]


def test_a_review_naming_a_pull_that_is_not_the_card_s_is_refused_before_git(world):
    c = card(world)
    stacked_three(world, c)
    world.pulls_read.clear()
    e = refusal(lambda: world.cards.write(c, ReviewComment(path="one.py", line=1, text="x", pull=9999), DIRECTOR))
    assert (e.kind, e.code) == (Kind.NOT_FOUND, "PULL") and world.pulls_read == []


def test_a_review_on_a_pull_github_cannot_read_is_refused_not_moved_to_the_default_read(world):
    c = card(world)
    arts = stacked_three(world, c)
    del world.on_pulls[f"{APP}1"]
    e = refusal(lambda: world.cards.write(c, ReviewComment(path="one.py", line=1, text="x", pull=arts[0]), DIRECTOR))
    assert (e.kind, e.code) == (Kind.NOT_FOUND, "PULL")
    assert not [x for x in world.cards.diff(c, pull=arts[2]).files if x.comments]


def test_a_review_on_the_last_pull_is_read_on_it(world):
    c = card(world)
    arts = stacked_three(world, c)
    world.cards.write(c, ReviewComment(path="three.py", line=1, text="x", pull=arts[2]), DIRECTOR)
