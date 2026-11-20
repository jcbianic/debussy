"""A dag on a card, through `Cards`: deposited and checked whole, read as boxes each in its state (ADR 0025, D2 quater), not yet answered
(`answer` refuses it)."""

import pytest

from debussy.artifact import Artifact
from debussy.artifact.model import Deposit, dag
from debussy.card import Answer, NewCard
from debussy.card import journal as j
from debussy.card.model import Reply
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Cadrage"

[[types]]
id = "work"
orchestrator = "card-orchestrator"

[[types.artifacts]]
id = "plan"
label = "Le DAG"
form = "dag"
interactive = "always"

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

[[states]]
id = "framing"
"""

Q = "[[nodes.questions]]\nid = '{}'\ntext = '{}'\ncontext = 'Ce qui est demandé.'\noptions = [{{id='x',label='X'}},{{id='y',label='Y'}}]\n"
V1 = (
    "[[nodes]]\nid = 'a'\nlabel = 'Périmètre'\nneeds = []\n"
    + Q.format("q1", "Quelle cible ?")
    + Q.format("q2", "Quel délai ?")
    + "[[nodes]]\nid = 'b'\nlabel = 'Données'\nneeds = ['a']\n"
    + Q.format("q3", "Quel stockage ?")
    + "[[nodes]]\nid = 'c'\nlabel = 'API'\nneeds = ['a', 'b']\ncontext = 'À préciser.'\n"
)
ORCHESTRATOR = Caller("session", "id-0001")


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def auto(world):
    world.define("cadrage", BOARD)
    world.cards.create(NewCard(title="Le DAG", board="cadrage"))
    return world


def put(w, type, tmp_path, name, body="x", mode="text"):
    f = tmp_path / name
    f.write_bytes(body if mode == "bytes" else body.encode())
    return w.cards.deposit("1", type, f, ORCHESTRATOR)


def test_a_dag_is_deposited_and_read_as_boxes_each_in_its_state(auto, tmp_path):
    a = put(auto, "plan", tmp_path, "dag.toml", V1)
    assert a.questions == [] and [(n.id, n.label, n.level, n.state) for n in a.nodes] == [
        ("a", "Périmètre", 0, "ready"),
        ("b", "Données", 1, "blocked"),
        ("c", "API", 2, "dashed"),
    ]
    assert a.tally == {"dashed": 1, "blocked": 1, "ready": 1, "done": 0, "reopened": 0}
    first, second, third = a.nodes
    assert (first.needs, first.unblocks, second.unblocks, third.needs, third.context) == ([], ["b", "c"], ["c"], ["a", "b"], "À préciser.")
    assert [(q.id, q.text, [o.id for o in q.options], q.answer, q.asked) for q in first.questions] == [
        ("q1", "Quelle cible ?", ["x", "y"], None, True),
        ("q2", "Quel délai ?", ["x", "y"], None, True),
    ]
    assert [p for p, _ in sorted(first.prints.items())] == ["q1", "q2"] and third.questions == [] and third.prints == {}


def test_the_boxes_come_by_level_then_in_the_order_of_the_file(auto, tmp_path):
    flat = (
        "[[nodes]]\nid = 'z'\nlabel = 'Z'\nneeds = ['y']\n"
        + Q.format("qz", "Z ?")
        + "[[nodes]]\nid = 'y'\nlabel = 'Y'\nneeds = []\n"
        + Q.format("qy", "Y ?")
        + "[[nodes]]\nid = 'x'\nlabel = 'X'\nneeds = []\n"
        + Q.format("qx", "X ?")
    )
    assert [(n.id, n.level) for n in put(auto, "plan", tmp_path, "dag.toml", flat).nodes] == [("y", 0), ("x", 0), ("z", 1)]


def test_the_other_forms_have_no_box_and_an_empty_tally(auto, tmp_path):
    a = put(auto, "notes", tmp_path, "n.md")
    assert (a.nodes, a.tally) == ([], {})


def test_a_dag_that_is_wrong_is_refused_with_its_place_and_deposits_nothing(auto, tmp_path):
    kind, code = kind_of(lambda: put(auto, "plan", tmp_path, "dag.toml", V1.replace("['a', 'b']", "['zz']")))
    assert (kind, code) == (Kind.INVALID, "DAG")
    assert [t.count for g in auto.cards.get("1").groups for t in g.types if t.type == "plan"] == [0]
    assert kind_of(lambda: put(auto, "plan", tmp_path, "dag.toml", V1 + V1)) == (Kind.INVALID, "DAG")  # a box id twice


def test_a_dag_is_one_file(auto, tmp_path):
    files = [tmp_path / "a.toml", tmp_path / "b.toml"]
    for f in files:
        f.write_text(V1)
    assert kind_of(lambda: auto.cards.deposit_set("1", "plan", files, ORCHESTRATOR)) == (Kind.INVALID, "DAG")


def test_only_the_last_dag_of_a_type_has_its_boxes_in_the_view(auto, tmp_path):
    put(auto, "plan", tmp_path, "dag.toml", V1)
    put(auto, "plan", tmp_path, "dag.toml", V1.replace("Périmètre", "Cadre"))
    old, last = [a for a in auto.cards.get("1").artifacts if a.type == "plan"]
    assert (old.nodes, old.tally) == ([], {}) and [n.label for n in last.nodes] == ["Cadre", "Données", "API"]


def test_a_dag_cannot_be_answered_yet(auto, tmp_path):
    a = put(auto, "plan", tmp_path, "dag.toml", V1)
    assert kind_of(lambda: auto.cards.answer("1", Answer(artifact=a.id, question="q1", option="x"), DIRECTOR)) == (
        Kind.NOT_FOUND,
        "QUESTIONNAIRE",
    )


# ---- the answers carried from a version to the next, by the pure read of the journal


def held(*versions):
    """The deposits of a dag, by place: each version's text."""
    return {
        place: Artifact(place, "2026-11-19T10:00:00Z", ORCHESTRATOR, "dag.toml", Deposit("plan", "dag.toml", nodes=dag(text)[0]))
        for place, text in versions
    }


def answered(place, question, option):
    return j.answer(1, "2026-11-19T11:00:00Z", DIRECTOR, "t", Reply(place, question, option, ""), "framing")


def test_the_answers_to_the_questions_that_did_not_change_are_carried_to_the_next_version():
    v2 = V1.replace("Quel délai ?", "Quel délai, maintenant ?")
    rows = held((5, V1), (9, v2))
    lines = [answered(5, "q1", "x"), answered(5, "q2", "y"), answered(5, "q3", "x")]
    last = j.artifacts(lines, rows, j.Words())[-1]
    a, b, c = last.nodes
    assert (a.state, b.state, c.state) == ("reopened", "done", "dashed")  # a: q2 was rewritten; b is untouched, so is done
    assert [(q.id, q.answer.option if q.answer else None) for q in a.questions] == [("q1", "x"), ("q2", None)]
    assert [(q.id, q.answer and q.answer.label) for q in b.questions] == [("q3", "X")]
    assert last.tally == {"dashed": 1, "blocked": 0, "ready": 0, "done": 1, "reopened": 1}


def test_a_box_whose_label_alone_changed_stays_done_and_a_question_not_asked_is_not_open():
    cond = V1.replace("id = 'q2'", "id = 'q2'\nafter = { question = 'q1', option = 'x' }")
    rows = held((5, cond), (9, cond.replace("Périmètre", "Cadre")))
    last = j.artifacts([answered(5, "q1", "y")], rows, j.Words())[-1]
    a, b, _ = last.nodes
    assert (a.label, a.state, [q.asked for q in a.questions]) == ("Cadre", "done", [True, False])
    assert b.state == "ready"
