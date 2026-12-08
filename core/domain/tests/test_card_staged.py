"""The line `staged` (card 186, T1): a notice of a stage steward delivered leaves in the card's journal a line, signed `engine`, that
says which relief received it (`assignment`, the key), how it was told (`outcome`), the entry it announces (`entered`) and, when the
notice is held for the relief of a session at its threshold, `relief`. It is written with the notice's proof, both or neither; a task
steward's `watch` line names its assignment too. Through the interface, on an in-memory ledger."""

import pytest

from conftest import World
from debussy.agent import AssignmentView
from debussy.board.notices import staged_text
from debussy.board.reliefs import relief_rank
from debussy.card import Change, NewCard
from debussy.kernel.instance import Archive

TEMPO = """
[board]
name = "Tempo"

[[types]]
id = "work"
label = "Travail"

[[states]]
id = "build"

[[states]]
id = "staging"
steward = "promoter"

[[states]]
id = "other"
steward = "checker"

[[states]]
id = "prod"
end = "success"
"""


@pytest.fixture
def tempo(world):
    world.define("tempo", TEMPO)
    return world


def new(w):
    return str(w.cards.create(NewCard(title="Une carte", board="tempo")).id)


def promoters(w):
    return [a for a in w.assignments.list(owner="board:tempo", archived=None).assignments if a.role == "promoter"]


def staged(w, c):
    return [x for x in w.journal.lines(owners=[f"card:{c}"], limit=50)[0] if x.kind == "staged"]


def fill_and_relieve_ready(w):
    """The first steward ends its run at 75 % of its context: past the threshold."""
    (first,) = promoters(w)
    run = w.sessions.get(first.current.id).runs[-1].id
    w.agent.usage(run, used=150_000, window=200_000)
    w.agent.finish(run, result="Fait.")
    w.sessions.sweep()
    return first


def test_a_card_told_to_its_stage_steward_has_a_staged_line_naming_the_relief(tempo):
    c = new(tempo)
    tempo.cards.set(c, Change.to_state("staging"))
    (a,) = promoters(tempo)
    (line,) = staged(tempo, c)
    assert (line.actor.kind, line.state) == ("engine", "staging")
    assert line.data["assignment"] == a.key
    assert line.data["entered"] == tempo.cards.get(c).card.state_at
    assert line.data["outcome"] in ("started", "resumed", "queued")
    assert "relief" not in line.data
    assert line.text == f"annoncée à {a.role_name}, relève 1"


def test_after_a_relief_the_next_notice_names_the_relief_and_its_rank(tempo):
    a, b = new(tempo), new(tempo)
    tempo.cards.set(a, Change.to_state("staging"))
    first = fill_and_relieve_ready(tempo)
    tempo.boards.relieve_steward("tempo", "stage:staging", "x")
    tempo.cards.set(b, Change.to_state("staging"))
    second = next(x for x in promoters(tempo) if not x.archived)
    assert second.key != first.key
    (line,) = staged(tempo, b)
    assert line.data["assignment"] == second.key
    assert line.text == f"annoncée à {second.role_name}, relève 2"


def test_a_notice_held_for_the_relief_says_so(tempo):
    a, b = new(tempo), new(tempo)
    tempo.cards.set(a, Change.to_state("staging"))
    first = fill_and_relieve_ready(tempo)
    tempo.cards.set(b, Change.to_state("staging"))  # told while it is full: held for its relief
    (line,) = staged(tempo, b)
    assert (line.data["outcome"], line.data["relief"], line.data["assignment"]) == ("held", "1", first.key)
    assert line.text == f"annoncée à {first.role_name}, gardée pour sa relève"


def test_a_notice_held_by_the_capacity_is_not_held_for_a_relief(tmp_path):
    w = World(cap=1, folder=tmp_path / "boards")
    w.define("tempo", TEMPO)
    a, b = new(w), new(w)
    w.cards.set(a, Change.to_state("staging"))  # the only place is taken by the first steward
    w.cards.set(b, Change.to_state("other"))  # a steward born with no place left
    (line,) = staged(w, b)
    assert line.data["outcome"] == "held"
    assert "relief" not in line.data


def test_a_notice_the_pause_refused_writes_no_line_and_the_next_pass_writes_one(tempo):
    c = new(tempo)
    tempo.paused = True
    tempo.cards.set(c, Change.to_state("staging"))
    tempo.sweep()
    assert staged(tempo, c) == []
    tempo.paused = False
    tempo.sweep()
    assert len(staged(tempo, c)) == 1
    tempo.sweep()
    assert len(staged(tempo, c)) == 1  # once


def test_the_archivist_s_notice_has_its_staged_line_too(tempo):
    agents = tempo.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    (agents / "nadia.toml").write_text('instructions = "Tu archives."\n')
    tempo.archive = Archive(agent="nadia")
    c = new(tempo)
    tempo.cards.set(c, Change.to_state("prod"))
    tempo.at = "2026-12-30T10:00:00Z"
    tempo.sweep()
    (line,) = staged(tempo, c)
    (a,) = [a for a in tempo.assignments.list(owner="board:tempo", archived=None).assignments if a.role == "nadia"]
    assert (line.state, line.data["assignment"]) == ("prod", a.key)


def test_the_staged_line_reads_with_the_role_hands(tempo):
    c = new(tempo)
    tempo.cards.set(c, Change.to_state("staging"))
    (line,) = [x for x in tempo.journal.page(f"card:{c}").lines if x.kind == "staged"]
    assert line.role == "hands"


def view(id: int, thread: str, key: str = "") -> AssignmentView:
    return AssignmentView.model_construct(id=id, key=key or f"assignment:{id}", thread=thread)


def test_the_rank_of_a_relief_counts_births_archived_ones_included_and_ignores_another_post():
    agents = [view(9, "stage:a"), view(7, "stage:b"), view(5, "stage:a"), view(2, "stage:a"), view(1, "task:3")]
    assert relief_rank(agents, "assignment:2") == 1
    assert relief_rank(agents, "assignment:5") == 2
    assert relief_rank(agents, "assignment:9") == 3
    assert relief_rank(agents, "assignment:7") == 1
    assert relief_rank(agents, "assignment:404") == 0


def test_the_text_of_the_line_names_the_rank_or_the_relief_it_waits_for():
    assert staged_text("Lander", 3, False) == "annoncée à Lander, relève 3"
    assert staged_text("Lander", 3, True) == "annoncée à Lander, gardée pour sa relève"
    assert staged_text("Lander", 0, False) == "annoncée à Lander"
