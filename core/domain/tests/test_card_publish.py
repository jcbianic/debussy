"""The Director's review published on the pull request (card 545, ADR 0099 and ADR 0053 amended): the comments he sent on lines of the diff and no
publication carried yet go in one review `COMMENT`, those that sit in the diff of the pull request on their lines, the others in its body. Through
`Cards`, on a real repository; the recipe is a real command that copies the review's file into the bench, where the test reads it."""

import json

import pytest

from conftest import MERGE_BOARD, MERGE_URL, card_branch, git, merge_deposit, merge_pull
from debussy.card import NewCard, Review, ReviewComment
from debussy.card import model as d
from debussy.journal import Entry
from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.errors import DomainError
from debussy.session import Attachment

HANDLER = Caller("session", "id-0001")

BOARD = (
    MERGE_BOARD.replace("{command}", "exit 0")
    .replace(
        '[[types]]\nid = "work"',
        '[[recipes]]\nid = "revue"\nlabel = "Revue"\nrun = "cp {review} out.json"\n\n[[types]]\nid = "work"',
        1,
    )
    .replace('recipe = "fusion"\n', 'recipe = "fusion"\npublish = "revue"\n', 1)
)


def rc(path="a.py", line=2, text="Pourquoi ?", side="new", end=None):
    return ReviewComment(path=path, line=line, text=text, side=side, end_line=end)


def refused_with(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind.name, e.value.code


@pytest.fixture
def forged(world, tmp_path):
    """Card 1 on a branch that changed `a.py` (line 2) and added `b.py`, a pull request open on it whose head is the branch's, its link deposited."""
    world.with_benches(tmp_path / "sites", tmp_path / "benches")
    world.define("fusion", BOARD)
    c = str(world.cards.create(NewCard(title="Une carte", board="fusion")).id)
    world.agent.finish(world.sessions.get("card-1").runs[-1].id)
    world.sessions.sweep()
    repo = card_branch(world, c)
    sha = git(repo, "rev-parse", "HEAD").strip()
    world.on_pulls[MERGE_URL] = merge_pull(head="card-1-sujet", sha=sha)
    world.repo, world.sha = repo, sha
    a = merge_deposit(world, c, "pr", MERGE_URL)
    world.review = lambda *comments, who=DIRECTOR: world.cards.write(c, Review(comments=list(comments)), who)
    world.out = lambda: json.loads((tmp_path / "benches" / "1" / "out.json").read_text())
    return world, c, a


def lines(w, c):
    return [x for x in w.cards._journals.of(d.owner(int(c))) if x.kind == "publish"]


@pytest.mark.proves("545:C4")
def test_a_range_and_a_line_go_on_their_lines_at_the_head_of_the_pull_request(forged):
    w, c, a = forged
    w.review(rc("a.py", 2, "Une ligne"), rc("b.py", 1, "Une plage", end=2), rc("a.py", 2, "Ancienne", side="old"))
    run = w.cards.merges.publish(c, a, DIRECTOR)
    got = w.out()
    assert (run.outcome, run.lines, run.body) == ("published", 3, 0)
    assert (got["commit_id"], got["event"]) == (w.sha, "COMMENT")
    by = {x["body"]: x for x in got["comments"]}
    assert by["Une ligne"] == {"path": "a.py", "body": "Une ligne", "line": 2, "side": "RIGHT"}
    assert by["Une plage"]["start_line"] == 1 and by["Une plage"]["line"] == 2 and by["Une plage"]["start_side"] == "RIGHT"
    assert by["Ancienne"]["side"] == "LEFT" and "start_line" not in by["Ancienne"]


@pytest.mark.proves("545:C5")
def test_a_comment_on_the_file_goes_in_the_body_and_lines_plus_body_are_every_comment(forged):
    w, c, a = forged
    w.review(rc("a.py", 2, "Sur la ligne"), rc("b.py", 0, "Sur le fichier"))
    run = w.cards.merges.publish(c, a, DIRECTOR)
    got = w.out()
    assert (run.lines, run.body) == (1, 1) and len(got["comments"]) == 1
    assert got["body"].splitlines()[0] == "Revue publiée depuis Debussy (carte 1) : 1 sur leurs lignes, 1 ci-dessous."
    assert "- b.py : Sur le fichier" in got["body"]


@pytest.mark.proves("545:C5")
def test_a_comment_the_branch_moved_from_goes_in_the_body_with_its_first_line(forged):
    w, c, a = forged
    w.review(rc("a.py", 2, "Avant le déplacement"))
    (w.repo / "a.py").write_text("one\nTROIS\nthree\n")
    git(w.repo, "commit", "-qam", "again")
    w.on_pulls[MERGE_URL] = merge_pull(head="card-1-sujet", sha=git(w.repo, "rev-parse", "HEAD").strip())
    run = w.cards.merges.publish(c, a, DIRECTOR)
    assert (run.lines, run.body) == (0, 1)
    assert "- a.py:2 (« deux ») : Avant le déplacement" in w.out()["body"]


@pytest.mark.proves("545:C6")
def test_the_review_of_a_session_is_not_published(forged):
    w, c, a = forged
    w.review(rc("a.py", 2, "Par la session"), who=HANDLER)
    assert refused_with(lambda: w.cards.merges.publish(c, a, DIRECTOR)) == ("REFUSED", "NOTHING")


@pytest.mark.proves("545:C7")
def test_a_second_publication_has_nothing_and_a_new_comment_alone_goes_after(forged):
    w, c, a = forged
    w.review(rc("a.py", 2, "Premier"))
    w.cards.merges.publish(c, a, DIRECTOR)
    assert refused_with(lambda: w.cards.merges.publish(c, a, DIRECTOR)) == ("REFUSED", "NOTHING")
    w.review(rc("b.py", 2, "Second"))
    w.cards.merges.publish(c, a, DIRECTOR)
    assert [x["body"] for x in w.out()["comments"]] == ["Second"]


def lost_beginning(w, c, a):
    """A publication whose process died: its beginning is in the journal, its end never came."""
    [comment] = [x for x in w.cards._journals.of(d.owner(int(c))) if x.kind == "comment"]
    with w.cards._store.transaction():
        w.cards._journals.write(
            Entry(
                d.owner(int(c)),
                "2026-11-08T10:00:00Z",
                DIRECTOR,
                "publish",
                "début",
                data={"phase": "begin", "artifact": str(a), "comments": str(comment.id), "lines": "1", "body": "0"},
            )
        )


@pytest.mark.proves("545:C7")
def test_a_beginning_with_no_end_blocks_and_settle_unpublished_leaves_the_comments_to_publish(forged):
    w, c, a = forged
    w.review(rc("a.py", 2, "Un"))
    lost_beginning(w, c, a)
    assert refused_with(lambda: w.cards.merges.publish(c, a, DIRECTOR)) == ("REFUSED", "PUBLISHING")
    assert w.cards.merges.publish(c, a, DIRECTOR, settle="unpublished").outcome == "unpublished"
    assert refused_with(lambda: w.cards.merges.publish(c, a, DIRECTOR, settle="unpublished")) == ("REFUSED", "SETTLE")
    assert w.cards.merges.publish(c, a, DIRECTOR).outcome == "published"


@pytest.mark.proves("545:C7")
def test_settle_published_counts_the_comments_of_the_beginning_as_published(forged):
    w, c, a = forged
    w.review(rc("a.py", 2, "Un"))
    lost_beginning(w, c, a)
    run = w.cards.merges.publish(c, a, DIRECTOR, settle="published")
    assert (run.outcome, run.lines, run.body) == ("published", 1, 0)
    assert refused_with(lambda: w.cards.merges.publish(c, a, DIRECTOR)) == ("REFUSED", "NOTHING")
    assert refused_with(lambda: w.cards.merges.publish(c, a, DIRECTOR, settle="done")) == ("INVALID", "SETTLE")


def test_a_beginning_lost_is_settled_even_when_the_type_no_longer_cites_a_recipe(forged):
    w, c, _ = forged
    plain = merge_deposit(w, c, "plain", "https://github.com/acme/app/pull/19")
    with w.cards._store.transaction():
        w.cards._journals.write(
            Entry(
                d.owner(int(c)),
                "2026-11-08T10:00:00Z",
                DIRECTOR,
                "publish",
                "début",
                data={"phase": "begin", "artifact": str(plain), "comments": ""},
            )
        )
    assert refused_with(lambda: w.cards.merges.publish(c, plain, DIRECTOR)) == ("REFUSED", "RECIPE")
    assert w.cards.merges.publish(c, plain, DIRECTOR, settle="unpublished").outcome == "unpublished"


@pytest.mark.proves("545:C6")
def test_a_comment_with_a_file_says_so_on_its_line_and_in_the_body(forged):
    w, c, a = forged
    png = [Attachment(name="a.png", data=b"\x89PNG")]
    w.review(
        ReviewComment(path="a.py", line=2, text="Sur la ligne", files=png), ReviewComment(path="b.py", line=0, text="Au corps", files=png)
    )
    w.cards.merges.publish(c, a, DIRECTOR)
    got = w.out()
    assert got["comments"][0]["body"] == "Sur la ligne\n\n(pièce jointe restée dans Debussy)"
    assert "- b.py : Au corps (pièce jointe restée dans Debussy)" in got["body"]


@pytest.mark.proves("545:C8")
def test_a_session_a_foreign_pull_request_and_a_type_with_no_recipe_are_refused(forged):
    w, c, a = forged
    w.review(rc("a.py", 2, "Un"))
    assert refused_with(lambda: w.cards.merges.publish(c, a, HANDLER)) == ("REFUSED", "DIRECTOR_ONLY")
    assert refused_with(lambda: w.cards.merges.publish(c, 999, DIRECTOR))[1] == "PR"
    plain = merge_deposit(w, c, "plain", "https://github.com/acme/app/pull/19")
    assert refused_with(lambda: w.cards.merges.publish(c, plain, DIRECTOR)) == ("REFUSED", "RECIPE")


def test_a_pull_request_that_moved_since_the_diff_was_read_is_refused_and_writes_nothing(forged):
    w, c, a = forged
    w.review(rc("a.py", 2, "Un"))
    w.on_pulls[MERGE_URL] = merge_pull(head="card-1-sujet", sha="f" * 40)
    assert refused_with(lambda: w.cards.merges.publish(c, a, director("jc"))) == ("REFUSED", "MOVED")
    assert lines(w, c) == []


def test_a_failed_command_leaves_the_comments_to_publish(forged, tmp_path):
    w, c, a = forged
    w.review(rc("a.py", 2, "Un"))
    block = tmp_path / "benches" / "1" / "out.json" / f"review-{a}.json"
    block.mkdir(parents=True)  # `cp` cannot overwrite a folder: the command fails
    run = w.cards.merges.publish(c, a, DIRECTOR)
    assert run.outcome == "failed" and run.code != 0 and lines(w, c)[-1].data["outcome"] == "failed"
    block.rmdir()
    assert w.cards.merges.publish(c, a, DIRECTOR).outcome == "published"


# ---- the view of the diff (the button)


def view(w, c):
    [source] = w.cards.diff(c).sources
    return source.publish


@pytest.mark.proves("545:C11")
def test_the_view_counts_what_was_sent_and_not_published_and_goes_back_to_zero_after_the_publication(forged):
    w, c, a = forged
    assert view(w, c).count == 0
    w.review(rc("a.py", 2, "Un"), rc("b.py", 1, "Deux", end=2))
    v = view(w, c)
    assert (v.artifact, v.number, v.count, v.blocked) == (a, 18, 2, "")
    assert v.command[-1] == "{review}" or "{review}" in " ".join(v.command)
    w.cards.merges.publish(c, a, DIRECTOR)
    v = view(w, c)
    assert (v.count, v.lines, v.body, v.blocked) == (0, 2, 0, "")
    assert v.at


@pytest.mark.proves("545:C11")
def test_the_view_says_the_last_publication_and_a_session_s_comments_do_not_count(forged):
    w, c, a = forged
    w.review(rc("a.py", 2, "Un"), rc("b.py", 0, "Fichier"))
    w.cards.merges.publish(c, a, DIRECTOR)
    w.cards.write(c, Review(comments=[rc("a.py", 2, "Agent")]), HANDLER)
    v = view(w, c)
    assert (v.count, v.lines, v.body) == (0, 1, 1)


@pytest.mark.proves("545:C11")
def test_the_view_is_blocked_while_a_publication_is_open(forged):
    w, c, a = forged
    w.review(rc("a.py", 2, "Un"))
    lost_beginning(w, c, a)
    assert view(w, c).blocked == "PUBLISHING"


@pytest.mark.proves("545:C11")
def test_the_view_is_blocked_without_a_recipe_and_absent_without_an_open_pull_request(forged):
    w, c, a = forged
    w.review(rc("a.py", 2, "Un"))
    w.on_pulls[MERGE_URL] = merge_pull(head="card-1-sujet", sha=w.sha, state="closed")
    assert view(w, c) is None
    w.on_pulls[MERGE_URL] = merge_pull(head="card-1-sujet", sha=w.sha)
    plain = merge_deposit(w, c, "plain", "https://github.com/acme/app/pull/19")
    w.on_pulls["https://github.com/acme/app/pull/19"] = merge_pull(head="card-1-sujet", sha=w.sha)
    v = view(w, c)
    assert (v.artifact, v.blocked) == (plain, "RECIPE")


# ---- the pure rule


def comment(id, path, actor=DIRECTOR, **data):
    return Entry("card:1", "2026-11-08T10:00:00Z", actor, "comment", "x", id=id, data={"path": path, "comment": "t", **data})


@pytest.mark.proves("545:C4")
def test_the_unpublished_are_the_directors_comments_of_the_repository_on_this_pull_request_and_not_yet_carried():
    done = Entry("card:1", "2026-11-08T10:00:00Z", DIRECTOR, "publish", "fin", id=9, data={"outcome": "published", "comments": "1"})
    entries = [
        comment(1, "a.py"),  # carried
        comment(2, "a.py"),
        comment(3, "api/x.py"),  # another repository's
        comment(4, "a.py", actor=HANDLER),  # not the Director's
        comment(5, "a.py", on_pull="7"),  # written on this pull request, named by its last deposit
        comment(6, "a.py", on_pull="8"),  # written on another one
        done,
    ]
    named = {7: 5, 8: 6}.get
    assert [e.id for e in d.unpublished(entries, "", ["api"], 5, lambda n: named(n, n))] == [2, 5]
    assert [e.id for e in d.unpublished(entries, "api", [], 5, lambda n: named(n, n))] == [3]
