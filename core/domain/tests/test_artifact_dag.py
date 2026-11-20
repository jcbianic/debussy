"""The module Artefact's DAG form, through its interface: a file of boxes read and checked whole (the graph apart from the questions), the
fingerprint of a question and of a box, and the state of each box given what was answered (ADR 0025, D2 quater)."""

import pytest

from debussy.artifact import NodeState, dag_states
from debussy.artifact.model import (
    NODE_QUESTIONS_MAX,
    NODES_MAX,
    Deposit,
    Given,
    content,
    dag,
    fingerprint,
    graph,
    held,
    question_print,
)
from debussy.kernel.errors import DomainError

Q = "[[nodes.questions]]\nid = '{id}'\ntext = '{text}'\ncontext = 'Ce qui est demandé.'\noptions = [{{id='x',label='X'}},{{id='y',label='Y'}}]\n{extra}"


def question(id, text="Quoi ?", extra=""):
    return Q.format(id=id, text=text, extra=extra)


def box(id, needs=(), *questions, extra=""):
    listed = ", ".join(f"'{n}'" for n in needs)
    return f"[[nodes]]\nid = '{id}'\nlabel = 'Boîte {id}'\nneeds = [{listed}]\n{extra}" + "".join(questions)


def refused(text):
    with pytest.raises(DomainError) as e:
        dag(text)
    assert e.value.code == "DAG"
    return e.value.why


def test_a_dag_is_a_file_of_boxes_each_with_its_questions():
    nodes, dropped = dag(
        "dropped = ['vieille']\n"
        + box(
            "a",
            (),
            question("q1"),
            question("q2", extra="after = { question = 'q1', option = 'x' }\n"),
            extra="context = 'Ce que a décide.'\n",
        )
        + box("b", ("a",))
        + box("c", ("a", "b"), question("q3"), extra="reopen = true\n")
    )
    assert dropped == ("vieille",)
    assert [(n.id, n.label, n.needs, n.reopen) for n in nodes] == [
        ("a", "Boîte a", (), False),
        ("b", "Boîte b", ("a",), False),
        ("c", "Boîte c", ("a", "b"), True),
    ]
    assert nodes[0].context == "Ce que a décide." and [q.id for q in nodes[0].questions] == ["q1", "q2"]
    assert nodes[0].questions[1].after == ("q1", "x") and nodes[1].questions == ()  # a box with no question is dashed, and accepted


@pytest.mark.parametrize(
    ("text", "where"),
    [
        ("nodes = 3", "un DAG pose au moins une boîte"),
        ("[[nodes]]\nid = 'a'\nlabel = 'A'\nneeds = []\n[x", "TOML"),
        ("titre = 'x'\n" + box("a"), "clé inconnue 'titre'"),
        (box("a", extra="voir = 1\n"), "nodes[0].voir"),
        ("[[nodes]]\nid = 'A'\nlabel = 'A'\nneeds = []", "nodes[0].id"),
        ("[[nodes]]\nid = 'a'\nlabel = ''\nneeds = []", "nodes[0].label"),
        ("[[nodes]]\nid = 'a'\nlabel = 'A'\nneeds = 'b'", "nodes[0].needs"),
        (box("a", extra="context = 3\n"), "nodes[0].context"),
        (box("a", extra="reopen = 'oui'\n"), "nodes[0].reopen"),
        ("dropped = 'a'\n" + box("a"), "dropped"),
        ("dropped = ['A']\n" + box("a"), "dropped[0]"),
        (box("a", ("zz",)), "nodes[0].needs : zz n'existe pas"),
        (box("a") + box("b", ("zz",)), "nodes[1].needs : zz n'existe pas"),
        (box("a", ("a",)), "nodes[0].needs : a ne peut pas dépendre de lui-même"),
        (box("a") + box("a"), "nodes[1].id : a est déjà une boîte"),
        (box("a", ("b",)) + box("b", ("c",)) + box("c", ("a",)), "cycle : a → b → c → a"),
        (box("x") + box("a", ("b",)) + box("b", ("a",)), "cycle : a → b → a"),
        ("".join(box(f"b{i}") for i in range(NODES_MAX + 1)), f"{NODES_MAX} boîtes au plus, pas {NODES_MAX + 1}"),
        (box("a", (), *(question(f"q{i}") for i in range(NODE_QUESTIONS_MAX + 1))), f"nodes[0] : {NODE_QUESTIONS_MAX} questions au plus"),
        (box("a", (), question("q")) + box("b", (), question("q")), "nodes[1].questions[0].id : q est déjà posée dans la boîte a"),
        (box("a", (), question("q", extra="why = 3\n")), "nodes[0].questions[0].why"),
        (
            box("a", (), question("q"), question("r", extra="after = { question = 'zz', option = 'x' }\n")),
            "nodes[0].questions[1].after.question",
        ),
        (
            box("a", (), question("q")) + box("b", (), question("r", extra="after = { question = 'q', option = 'x' }\n")),
            "nodes[1].questions[0].after.question : q est dans une autre boîte, une condition reste dans sa boîte",
        ),
    ],
)
def test_a_dag_mistake_is_refused_with_the_culprit_and_its_place(text, where):
    assert where in refused(text)


def test_the_graph_is_checked_whole_without_reading_the_questions():
    levels = graph([("a", ()), ("b", ("a",)), ("c", ("a",)), ("d", ("b", "c")), ("e", ())])
    assert levels == {"a": 0, "b": 1, "c": 1, "d": 2, "e": 0}
    assert list(levels) == ["a", "b", "c", "d", "e"]  # the order of the file
    with pytest.raises(DomainError, match="cycle : a → b → a"):
        graph([("a", ("b",)), ("b", ("a",))])


def test_what_a_dag_holds_is_kept_as_it_was_deposited():
    nodes, dropped = dag(
        "dropped = ['v']\n"
        + box("a", (), question("q", extra="why = 'Parce que.'\nrecommend = 'x'\n"))
        + box("b", ("a",), extra="reopen = true\n")
    )
    d = Deposit("plan", "plan.toml", nodes=nodes, dropped=dropped)
    back = held("plan", "plan.toml", "", "", True, content(d), "", "")
    assert (back.nodes, back.dropped) == (nodes, dropped)
    assert content(Deposit("plan", "p")) == "{}"  # the other forms keep nothing more


# ---- the fingerprints


def one(text):
    return dag(text)[0][0]


BASE = box("a", (), question("q1"), question("q2"), extra="context = 'ctx'\n")


@pytest.mark.parametrize(
    "same",
    [
        box("a", (), question("q2"), question("q1"), extra="context = 'ctx'\n"),  # the order
        BASE.replace("Boîte a", "Autre titre"),  # the label
        BASE.replace("needs = []", "needs = []").replace("ctx", "un autre texte"),  # the box's context
        BASE.replace("[[nodes.questions]]\nid = 'q1'", "[[nodes.questions]]\nwhy = 'parce que'\nrecommend = 'y'\nid = 'q1'"),
        BASE.replace("Ce qui est demandé.", "aide"),  # a question's context
    ],
)
def test_the_order_the_label_the_needs_and_the_helps_keep_the_fingerprint(same):
    assert fingerprint(one(same)) == fingerprint(one(BASE))


def test_the_needs_keep_the_fingerprint_of_a_box():
    with_need = box("z") + box("a", ("z",), question("q1"), question("q2"), extra="context = 'ctx'\n")
    assert fingerprint(dag(with_need)[0][1]) == fingerprint(one(BASE))


@pytest.mark.parametrize(
    "changed",
    [
        box("a", (), question("q1")),  # one question less
        box("a", (), question("q1"), question("q2"), question("q3")),  # one more
        box("a", (), question("q1", "Autre ?"), question("q2")),  # a text
        BASE.replace("label='X'", "label='Z'"),  # an option's label
        BASE.replace("id='x'", "id='w'"),  # an option's id
        box("a", (), question("q1"), question("q2", extra="after = { question = 'q1', option = 'x' }\n")),  # a condition
    ],
)
def test_a_question_added_removed_or_rewritten_changes_the_fingerprint(changed):
    assert fingerprint(one(changed)) != fingerprint(one(BASE))


def test_a_question_prints_its_id_text_options_and_condition_only():
    a, b = one(BASE).questions
    assert question_print(a) != question_print(b)
    helped = one(BASE.replace("id = 'q1'", "id = 'q1'\nwhy = 'w'\nrecommend = 'x'")).questions[0]
    assert question_print(helped) == question_print(a)


# ---- the state of each box


def v(*boxes):
    return dag("".join(boxes))[0]


def A(*ids):
    return {i: Given(10, "x", f"réponse {i}") for i in ids}


def states(history, replies=None):
    return {i: s.state for i, s in dag_states(history, replies or {}).items()}


def test_a_box_with_no_question_is_dashed_whatever_its_needs():
    nodes = v(box("a", (), question("q")), box("b", ("a",)), box("c"))
    assert states([(10, nodes)]) == {"a": "ready", "b": "dashed", "c": "dashed"}


def test_a_box_is_ready_until_each_of_its_questions_is_answered_then_done():
    nodes = v(box("a", (), question("q1"), question("q2")))
    assert states([(10, nodes)]) == {"a": "ready"}
    assert states([(10, nodes)], A("q1")) == {"a": "reopened"}  # answered in part: sent once, no longer done
    assert states([(10, nodes)], A("q1", "q2")) == {"a": "done"}


def test_a_box_is_blocked_while_a_need_is_not_done_and_ready_when_all_are():
    nodes = v(box("a", (), question("q1")), box("b", ("a",), question("q2")), box("c", ("a", "b"), question("q3")))
    assert states([(10, nodes)]) == {"a": "ready", "b": "blocked", "c": "blocked"}
    assert states([(10, nodes)], A("q1")) == {"a": "done", "b": "ready", "c": "blocked"}
    assert states([(10, nodes)], A("q1", "q2")) == {"a": "done", "b": "done", "c": "ready"}


def test_a_dashed_need_blocks_its_box():
    assert states([(10, v(box("a"), box("b", ("a",), question("q"))))]) == {"a": "dashed", "b": "blocked"}


def test_a_box_that_was_sent_and_is_no_longer_done_is_reopened():
    v1 = v(box("a", (), question("q1")))
    v2 = v(box("a", (), question("q1", "Reformulée ?")))
    assert states([(10, v1), (20, v2)], {"q1": Given(10, "x")}) == {"a": "reopened"}


def test_a_done_box_stays_done_when_only_the_order_the_label_the_needs_or_the_helps_change():
    v1 = v(box("z", (), question("qz")), box("a", (), question("q1"), question("q2")))
    v2 = v(
        box("z", (), question("qz")),
        box("a", ("z",), question("q2", extra="why = 'w'\n"), question("q1"), extra="context = 'neuf'\n").replace("Boîte a", "Renommée"),
    )
    assert states([(10, v1), (20, v2)], A("qz", "q1", "q2")) == {"z": "done", "a": "done"}


def test_a_reopened_box_keeps_the_answers_of_the_questions_that_did_not_change():
    v1 = v(box("a", (), question("q1"), question("q2"), question("q3")))
    v2 = v(box("a", (), question("q1"), question("q2", "Autre ?"), question("q4")))
    got = dag_states([(10, v1), (20, v2)], {"q1": Given(10, "x", "r1"), "q2": Given(10, "y", "r2"), "q3": Given(10, "x", "r3")})
    assert got["a"].state == "reopened"
    assert got["a"].answers == {"q1": "r1"}  # q2 was rewritten, q3 is gone, q4 is new


def test_a_done_box_stays_done_when_a_need_is_reopened_no_cascade():
    v1 = v(box("a", (), question("q1")), box("b", ("a",), question("q2")))
    v2 = v(box("a", (), question("q1", "Réécrite ?")), box("b", ("a",), question("q2")))
    assert states([(10, v1), (20, v2)], A("q1", "q2")) == {"a": "reopened", "b": "done"}


def test_a_box_that_is_reopened_blocks_the_boxes_that_need_it_and_are_not_done():
    v1 = v(box("a", (), question("q1")), box("b", ("a",), question("q2")))
    v2 = v(box("a", (), question("q1", "Réécrite ?")), box("b", ("a",), question("q2")))
    assert states([(10, v1), (20, v2)], A("q1")) == {"a": "reopened", "b": "blocked"}


def test_only_the_questions_that_are_posed_count():
    nodes = v(box("a", (), question("q1"), question("q2", extra="after = { question = 'q1', option = 'x' }\n")))
    assert states([(10, nodes)], {"q1": Given(10, "y")}) == {"a": "done"}  # q2 follows x: not posed
    assert states([(10, nodes)], {"q1": Given(10, "x")}) == {"a": "reopened"}  # q2 is posed and open
    assert states([(10, nodes)], {"q1": Given(10, "x"), "q2": Given(10, "y")}) == {"a": "done"}


def test_an_answer_given_on_a_version_that_is_not_the_dags_does_not_count():
    nodes = v(box("a", (), question("q1")))
    assert states([(10, nodes)], {"q1": Given(99, "x")}) == {"a": "ready"}


def test_a_note_alone_is_an_answer():
    assert states([(10, v(box("a", (), question("q1"))))], {"q1": Given(10, "")}) == {"a": "done"}


def test_a_box_unblocks_the_boxes_that_need_it_and_has_its_level_and_the_prints_of_its_questions():
    nodes = v(box("a", (), question("q1")), box("b", ("a",), question("q2")), box("c", ("a", "b")))
    got = dag_states([(10, nodes)], {})
    assert (got["a"].unblocks, got["b"].unblocks, got["c"].unblocks) == (("b", "c"), ("c",), ())
    assert (got["a"].level, got["b"].level, got["c"].level) == (0, 1, 2)
    assert dict(got["a"].prints) == {"q1": question_print(nodes[0].questions[0])}
    assert isinstance(got["a"], NodeState)


def test_no_version_no_state():
    assert dag_states([], {}) == {}


def test_the_context_of_a_box_is_bounded():
    from debussy.artifact.model import CONTEXT_MAX

    box = "[[nodes]]\nid = 'a'\nlabel = 'A'\ncontext = '{}'\n"
    assert dag(box.format("x" * CONTEXT_MAX))[0][0].context == "x" * CONTEXT_MAX
    with pytest.raises(DomainError) as e:
        dag(box.format("x" * (CONTEXT_MAX + 1)))
    assert (e.value.code, str(CONTEXT_MAX)) == ("DAG", str(CONTEXT_MAX)) and "nodes[0].context" in e.value.why
