"""A walkthrough deposited on a card (card 457): tied to the commit its depositor read, each anchor checked against the diff of the card's
branch as it was just read, marked outdated when the branch moves. Through `Cards`, on a real repository."""

import dataclasses

import pytest

from conftest import card_branch, git
from debussy.card import Change, NewCard, Walk
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

HANDLER = Caller("session", "id-0001")

BOARD = """
[board]
name = "Visite"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "walkthrough"
label = "La visite"
walkthrough = true

[[types]]
id = "quick"
handler = "card-handler"
states = ["implement", "review", "validation"]
from = { validation = ["implement", "review"] }

[[states]]
id = "implement"

[[states]]
id = "review"
from = ["implement"]
when = [{ artifact = "walkthrough" }]

[[states]]
id = "validation"
from = ["implement", "review"]
"""

FENCE = "```"


def tour(*anchors, why="Parce que."):
    """A walkthrough of one step per anchor, each `path:lines` or `path:lines old`."""
    steps = [f"## Étape {n}\n\n{why}\n\n{FENCE}diff {a}\n{FENCE}\n" for n, a in enumerate(anchors, 1)]
    return "# La visite\n\n" + "\n".join(steps)


@pytest.fixture
def walked(world, tmp_path):
    """Card 1 (type `work`) on a branch that changed `a.py` (line 2) and added `b.py` (lines 1-2); the repository, the card, a deposit."""
    world.define("visite", BOARD)
    c = str(world.cards.create(NewCard(title="Une visite", board="visite", type="work")).id)
    repo = card_branch(world, c)
    world.repo = repo

    def put(text, commit=None, key=c, type="walkthrough"):
        f = tmp_path / "visite.md"
        f.write_text(text)
        head = git(repo, "rev-parse", "HEAD").strip()
        return world.cards.deposits.deposit(key, type, [f], HANDLER, commit=head if commit is None else commit)

    world.put = put
    world.head = lambda: git(repo, "rev-parse", "HEAD").strip()
    return world, c


def fails(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


@pytest.mark.proves("457:C1")
def test_a_walkthrough_whose_anchors_fall_in_the_diff_is_deposited_at_the_commit_read_and_shown_as_it_was(walked):
    w, c = walked
    text = tour("a.py:2", "b.py:1-2", "a.py:2 old")
    [a] = w.put(text, commit=w.head()[:9])
    assert [len(s.anchors) for s in a.steps] == [1, 1, 1]
    [held] = [x for x in w.cards.get(c).artifacts if x.type == "walkthrough"]
    assert w.head().startswith(held.commit) and len(held.commit) >= 7
    assert [f.text for f in w.cards.deposits.deposited(c, "walkthrough").files] == [text]


@pytest.mark.proves("457:C2")
@pytest.mark.parametrize(
    ("anchor", "code", "said"),
    [
        ("zz.py:1", "DIFF_FILE", "zz.py"),
        ("a.py:9", "DIFF_LINE", "a.py"),
        ("b.py:2-3", "DIFF_LINE", "2 à 3"),
        ("b.py:1 old", "DIFF_LINE", "old"),
    ],
)
def test_an_anchor_outside_the_diff_is_refused_and_named(walked, anchor, code, said):
    w, _c = walked
    e = fails(lambda: w.put(tour("a.py:2", anchor)))
    assert (e.kind, e.code) == (Kind.INVALID, code)
    assert "étape 2" in e.why and said in e.why


@pytest.mark.proves("457:C2")
def test_an_anchor_beyond_the_cut_of_a_long_file_is_refused(walked):
    w, _c = walked
    (w.repo / "long.py").write_text("".join(f"l{n}\n" for n in range(1, 600)))
    git(w.repo, "add", "-A"), git(w.repo, "commit", "-qm", "long")
    w.put(tour("long.py:5"))
    e = fails(lambda: w.put(tour("long.py:550")))
    assert e.code == "DIFF_LINE"


def test_a_commit_that_is_not_the_branchs_is_refused_and_a_missing_one_is_invalid(walked):
    w, _c = walked
    e = fails(lambda: w.put(tour("a.py:2"), commit="0" * 40))
    assert (e.kind, e.code) == (Kind.REFUSED, "COMMIT")
    e = fails(lambda: w.put(tour("a.py:2"), commit=""))
    assert (e.kind, e.code) == (Kind.INVALID, "COMMIT")
    e = fails(lambda: w.put(tour("a.py:2"), commit="abc"))
    assert (e.kind, e.code) == (Kind.INVALID, "COMMIT")


def test_a_commit_is_refused_when_git_does_not_say_the_branchs_head(walked, monkeypatch):
    w, _c = walked
    branch = w.cards.diffs._branch
    monkeypatch.setattr(w.cards.diffs, "_branch", lambda *a: (lambda r: (r[0], dataclasses.replace(r[1], commit="")))(branch(*a)))
    e = fails(lambda: w.put(tour("a.py:2"), commit="a" * 40))
    assert (e.kind, e.code) == (Kind.REFUSED, "COMMIT")


def test_a_refused_walkthrough_keeps_no_file_and_no_line(walked):
    w, c = walked
    fails(lambda: w.put(tour("zz.py:1")))
    assert not (w.media / c).exists() or list((w.media / c).rglob("*.md")) == []
    assert [e for e in w.cards.get(c).journal if e.kind == "artifact"] == []


@pytest.mark.proves("457:C5")
def test_a_new_commit_that_moves_the_lines_of_an_anchor_marks_that_step_and_that_anchor_outdated(walked):
    w, c = walked
    w.put(tour("a.py:2", "b.py:1-2"))
    assert w.cards.diffs.diff(c).outdated == []
    (w.repo / "a.py").write_text("one\nTROIS\nthree\n")
    git(w.repo, "commit", "-qam", "again")
    [x] = w.cards.diffs.diff(c).outdated
    assert (x.step, x.anchor) == (1, 1)
    [shown] = [a for a in w.cards.get(c).artifacts if a.type == "walkthrough"]
    assert [s.why for s in shown.steps] == ["Parce que."] * 2


def test_a_file_that_leaves_the_diff_makes_its_anchor_outdated(walked):
    w, c = walked
    w.put(tour("b.py:1-2"))
    git(w.repo, "rm", "-q", "b.py"), git(w.repo, "commit", "-qm", "gone")
    assert [(x.step, x.anchor) for x in w.cards.diffs.diff(c).outdated] == [(1, 1)]


def test_only_a_type_that_declares_a_walkthrough_takes_a_commit_with_its_file(world, tmp_path):
    world.board("bare", "autre", extra='\n[[types.artifacts]]\nid = "notes"\nlabel = "Notes"\n')
    d = str(world.cards.create(NewCard(title="Autre", board="autre")).id)
    f = tmp_path / "n.md"
    f.write_text("x")
    e = fails(lambda: world.cards.deposits.deposit(d, "notes", [f], HANDLER, commit="a" * 40))
    assert "visite" in e.why


@pytest.mark.proves("457:C3")
def test_a_work_card_is_refused_review_without_a_walkthrough_and_a_quick_one_enters_it_without(walked, world):
    w, c = walked
    e = fails(lambda: w.cards.set(c, Change.to_state("review"), HANDLER))
    assert e.kind == Kind.REFUSED
    w.put(tour("a.py:2"))
    assert w.cards.set(c, Change.to_state("review"), HANDLER).state == "review"
    q = str(world.cards.create(NewCard(title="Rapide", board="visite", type="quick")).id)
    world.cards.set(q, Change.to_state("implement"), DIRECTOR) if world.cards.get(q).card.state != "implement" else None
    assert world.cards.set(q, Change.to_state("review"), DIRECTOR).state == "review"


@pytest.mark.proves("458:C9")
def test_the_text_shown_is_the_file_deposited_preamble_included(walked):
    w, c = walked
    text = "Ce que dit la visite.\n\n" + tour("a.py:2")
    w.put(text)
    assert [f.text for f in w.cards.deposits.deposited(c, "walkthrough").files] == [text]


def walked_prints(w, c):
    return w.cards.get(c).walked


@pytest.mark.proves("527:C4")
def test_the_directors_validation_of_a_step_is_written_on_the_card_and_read_back_by_print(walked):
    w, c = walked
    [a] = w.put(tour("a.py:2", "b.py:1-2"))
    prints = [s.print for s in a.steps]
    assert len(set(prints)) == 2 and all(prints)
    line = w.cards.write(c, Walk(artifact=a.id, step=2), DIRECTOR).entry
    assert line.kind == "walk" and "étape 2" in line.text and "validée" in line.text
    assert walked_prints(w, c) == [prints[1]]
    assert w.cards.get(c).journal[-1].kind == "walk"


@pytest.mark.proves("527:C4")
def test_the_last_line_of_a_print_decides_and_an_identical_redeposit_keeps_the_validation(walked):
    w, c = walked
    text = tour("a.py:2", "b.py:1-2")
    [a] = w.put(text)
    w.cards.write(c, Walk(artifact=a.id, step=1), DIRECTOR)
    w.cards.write(c, Walk(artifact=a.id, step=1), DIRECTOR)
    assert walked_prints(w, c) == [a.steps[0].print]
    [b] = w.put(text)
    assert b.id != a.id and walked_prints(w, c) == [b.steps[0].print]
    w.cards.write(c, Walk(artifact=b.id, step=1, on=False), DIRECTOR)
    assert walked_prints(w, c) == []


@pytest.mark.proves("527:C4")
def test_a_step_whose_text_changed_is_no_longer_validated(walked):
    w, c = walked
    [a] = w.put(tour("a.py:2"))
    w.cards.write(c, Walk(artifact=a.id, step=1), DIRECTOR)
    [b] = w.put(tour("a.py:2", why="Autrement."))
    assert b.steps[0].print not in walked_prints(w, c)


def test_a_walk_is_the_directors_alone_and_a_session_is_refused(walked):
    w, c = walked
    [a] = w.put(tour("a.py:2"))
    assert fails(lambda: w.cards.write(c, Walk(artifact=a.id, step=1), HANDLER)).kind == Kind.REFUSED
    assert walked_prints(w, c) == []


@pytest.mark.parametrize(("artifact", "step"), [(0, 1), (-1, 1), (9999, 1)])
def test_a_walk_of_a_deposit_not_on_the_card_is_refused(walked, artifact, step):
    w, c = walked
    w.put(tour("a.py:2"))
    e = fails(lambda: w.cards.write(c, Walk(artifact=artifact, step=step), DIRECTOR))
    assert e.kind == Kind.INVALID and e.code == "WALK"


@pytest.mark.parametrize("step", [0, 2, -1])
def test_a_walk_of_a_step_out_of_range_is_refused(walked, step):
    w, c = walked
    [a] = w.put(tour("a.py:2"))
    e = fails(lambda: w.cards.write(c, Walk(artifact=a.id, step=step), DIRECTOR))
    assert e.kind == Kind.INVALID and e.code == "WALK"


def test_a_walk_is_neither_an_intervention_nor_a_gate_nor_a_word_to_anyone(walked):
    w, c = walked
    [a] = w.put(tour("a.py:2"))
    before, gate = w.cards.trace.timeline(c).interventions, w.cards.get(c).gate
    sessions = [m.body for s in w.sessions.list().sessions for m in w.sessions.get(s.id).messages]
    w.cards.write(c, Walk(artifact=a.id, step=1), DIRECTOR)
    assert w.cards.trace.timeline(c).interventions == before and w.cards.get(c).gate == gate
    assert [m.body for s in w.sessions.list().sessions for m in w.sessions.get(s.id).messages] == sessions


@pytest.mark.proves("527:C6")
def test_a_walkthrough_with_legends_and_one_written_the_old_way_are_both_deposited(walked):
    w, _c = walked
    [a] = w.put(tour("a.py:2 : Ce qui change ici.", "b.py:1-2"))
    assert [x.legend for s in a.steps for x in s.anchors] == ["Ce qui change ici.", ""]
    [b] = w.put(tour("a.py:2", "b.py:1-2"))
    assert [x.legend for s in b.steps for x in s.anchors] == ["", ""]
