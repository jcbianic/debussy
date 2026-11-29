"""A dag on a card, through `Cards`: deposited and checked whole, read as boxes each in its state (ADR 0025, D2 quater), sent a box at a
time by the Director (`answer`), rewritten by its handler under the rules of `reopen` and `dropped`, commented box by box."""

from contextlib import contextmanager

import pytest

from debussy.artifact import Artifact
from debussy.artifact.model import Deposit, dag
from debussy.card import Answer, Answers, Comment, NewCard
from debussy.card import journal as j
from debussy.card.model import Reply
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Cadrage"

[[types]]
id = "work"
handler = "card-handler"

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
HANDLER = Caller("session", "id-0001")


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
    return w.cards.deposit("1", type, [f], HANDLER)[0]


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
    assert kind_of(lambda: auto.cards.deposit("1", "plan", files, HANDLER)) == (Kind.INVALID, "DAG")


def test_only_the_last_dag_of_a_type_has_its_boxes_in_the_view(auto, tmp_path):
    put(auto, "plan", tmp_path, "dag.toml", V1)
    put(auto, "plan", tmp_path, "dag.toml", V1.replace("Périmètre", "Cadre"))
    old, last = [a for a in auto.cards.get("1").artifacts if a.type == "plan"]
    assert (old.nodes, old.tally) == ([], {}) and [n.label for n in last.nodes] == ["Cadre", "Données", "API"]


# ---- the answers carried from a version to the next, by the pure read of the journal


def held(*versions):
    """The deposits of a dag, by place: each version's text."""
    return {
        place: Artifact(place, "2026-11-19T10:00:00Z", HANDLER, "dag.toml", Deposit("plan", "dag.toml", nodes=dag(text)[0]))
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


# ---- sending a box (D2 quater: the whole box, one at a time, by the Director)


def rest(w):
    """The handler's runs end: it rests."""
    while w.sessions.get("card-1").runs[-1].status in ("starting", "running"):
        w.agent.finish(w.sessions.get("card-1").runs[-1].id)
        w.sessions.sweep()


def ans(place, question, option="x", note=""):
    return Answer(artifact=place, question=question, option=option, note=note)


def box(w, id, version=-1):
    plan = [a for a in w.cards.get("1").artifacts if a.type == "plan"]
    return next(n for n in plan[-1].nodes if n.id == id)


def mail(w):
    return [m.body for m in w.sessions.get("card-1").messages]


def a_done(auto, tmp_path):
    """V1 deposited, box `a` sent whole: the place of V1."""
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2", "y")]), DIRECTOR)
    return place


def test_a_whole_box_sent_is_done_with_one_message_that_names_it_its_answers_and_what_it_unblocks(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    before = len(mail(auto))
    told = auto.cards.write(
        "1", Answers(answers=[ans(place, "q1", "x", "Surtout ça."), ans(place, "q2", "y")], closing="Allons-y."), DIRECTOR
    )
    assert told.count == 2
    sent = mail(auto)[before:]
    assert len(sent) == 1
    body = sent[0]
    assert body.startswith("Boîte traitée, `a` « Périmètre »\n")
    assert "(renvoyée)" not in body
    assert "- Quelle cible ? : X\n  Note : Surtout ça.\n- Quel délai ? : Y" in body
    assert "Message du Directeur : Allons-y." in body
    assert "\nDébloque : `b` (prête)\n" in body + "\n" and "`c`" not in body.split("Débloque")[1].split("\n")[0]
    assert (box(auto, "a").state, box(auto, "b").state) == ("done", "ready")


def test_the_message_says_what_a_box_unblocks_by_comparing_the_states_before_and_after(auto, tmp_path):
    place = a_done(auto, tmp_path)
    auto.cards.write("1", ans(place, "q3"), DIRECTOR)
    assert "\nDébloque : `c` (en pointillé, à remplir)" in mail(auto)[-1]


def test_a_box_sent_again_says_it_is_resent(auto, tmp_path):
    place = a_done(auto, tmp_path)
    auto.cards.write("1", Answers(answers=[ans(place, "q1", "y"), ans(place, "q2")]), DIRECTOR)
    assert mail(auto)[-1].startswith("Boîte traitée, `a` « Périmètre » (renvoyée)\n")
    assert box(auto, "a").questions[0].answer.option == "y"


def test_the_message_names_no_command(auto, tmp_path):
    a_done(auto, tmp_path)
    assert "debussy" not in mail(auto)[-1]


def test_three_answers_out_of_five_are_refused_with_the_count(auto, tmp_path):
    five = "[[nodes]]\nid = 'a'\nlabel = 'A'\nneeds = []\n" + "".join(Q.format(f"q{i}", f"Question {i} ?") for i in range(1, 6))
    place = put(auto, "plan", tmp_path, "dag.toml", five).id
    kind, code = kind_of(lambda: auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2"), ans(place, "q3")]), DIRECTOR))
    assert (kind, code) == (Kind.INVALID, "BOX")
    with pytest.raises(DomainError) as e:
        auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2"), ans(place, "q3")]), DIRECTOR)
    assert "la boîte `a` attend 5 réponses, l'envoi en porte 3" in e.value.why
    assert [x.kind for x in auto.cards.get("1").journal].count("reply") == 0  # all or none


def test_a_note_alone_is_an_answer(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    auto.cards.write("1", Answers(answers=[ans(place, "q1", "", "Ni l'un ni l'autre."), ans(place, "q2", "x")]), DIRECTOR)
    assert box(auto, "a").state == "done"
    assert "- Quelle cible ? : Ni l'un ni l'autre." in mail(auto)[-1]


def test_two_boxes_in_one_send_are_refused(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    with pytest.raises(DomainError) as e:
        auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2"), ans(place, "q3")]), DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BOX")
    assert "un envoi porte sur une seule boîte : `a` et `b`" in e.value.why


def test_a_session_cannot_send_a_box(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    kind, code = kind_of(lambda: auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2")]), HANDLER))
    assert (kind, code) == (Kind.REFUSED, "DIRECTOR_ONLY")


def test_a_blocked_box_and_a_dashed_box_are_not_sent(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    with pytest.raises(DomainError) as e:
        auto.cards.write("1", ans(place, "q3"), DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "BLOCKED") and "envoyez d'abord `a`" in e.value.why
    assert box(auto, "c").state == "dashed"  # it asks nothing, so nothing of it can be answered
    assert kind_of(lambda: auto.cards.write("1", ans(place, "zz"), DIRECTOR)) == (Kind.INVALID, "QUESTION")


def test_a_box_rewritten_since_is_refused(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    put(auto, "plan", tmp_path, "dag.toml", V1.replace("Quel délai ?", "Quel délai, enfin ?"))
    with pytest.raises(DomainError) as e:
        auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2")]), DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "STALE") and "réécrite depuis, relisez-la" in e.value.why
    assert [x for x in auto.cards.get("1").journal if x.kind == "reply"] == []


def test_a_box_removed_since_is_refused_as_rewritten(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    put(auto, "plan", tmp_path, "dag.toml", V1.split("[[nodes]]\nid = 'b'")[0])  # b and c are gone, neither was done
    with pytest.raises(DomainError) as e:
        auto.cards.write("1", ans(place, "q3"), DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "STALE")


def test_a_box_unchanged_after_a_redeposit_is_sent_on_the_current_version(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2")]), DIRECTOR)
    v2 = put(auto, "plan", tmp_path, "dag.toml", V1.replace("À préciser.", "Les routes.").replace("Données", "Les données")).id
    auto.cards.write("1", ans(place, "q3"), DIRECTOR)  # `b` is the box the Director saw on the first version
    replies = [x for x in auto.cards.get("1").journal if x.kind == "reply"]
    assert len(replies) == 3
    assert box(auto, "b").state == "done" and box(auto, "c").state == "dashed"
    assert v2 > place


def test_the_last_answer_to_a_box_written_on_the_current_version_counts_for_its_state(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2")]), DIRECTOR)
    v2 = put(auto, "plan", tmp_path, "dag.toml", V1.replace("Périmètre", "Cadre")).id
    auto.cards.write("1", Answers(answers=[ans(v2, "q1", "y"), ans(v2, "q2")]), DIRECTOR)  # a resend, on the current version
    assert box(auto, "a").questions[0].answer.option == "y"


# ---- the redeposit: `reopen` and `dropped`, checked under the lock against the current version


def redeposit(w, tmp_path, text):
    return put(w, "plan", tmp_path, "dag.toml", text)


def test_a_done_box_whose_order_label_needs_or_helps_change_stays_done(auto, tmp_path):
    a_done(auto, tmp_path)
    swapped = V1.replace("Périmètre", "Cadre").replace(
        "[[nodes.questions]]\nid = 'q1'\ntext = 'Quelle cible ?'\noptions = [{id='x',label='X'},{id='y',label='Y'}]\n",
        "[[nodes.questions]]\nid = 'q1'\ntext = 'Quelle cible ?'\noptions = [{id='x',label='X'},{id='y',label='Y'}]\nwhy = 'Parce que.'\n",
    )
    redeposit(auto, tmp_path, swapped)
    assert box(auto, "a").state == "done" and box(auto, "a").label == "Cadre"


def test_a_done_box_whose_questions_change_is_refused_without_reopen_and_accepted_with_it(auto, tmp_path):
    a_done(auto, tmp_path)
    changed = V1.replace("Quel délai ?", "Quel délai, enfin ?")
    with pytest.raises(DomainError) as e:
        redeposit(auto, tmp_path, changed)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "REOPEN")
    assert "`a` est traitée par le Directeur : la réécrire la rouvre ; ajoute `reopen = true` si c'est voulu" in e.value.why
    assert [t.count for g in auto.cards.get("1").groups for t in g.types if t.type == "plan"] == [1]
    redeposit(auto, tmp_path, changed.replace("needs = []\n", "needs = []\nreopen = true\n", 1))
    a = box(auto, "a")
    assert a.state == "reopened"
    assert [(q.id, q.answer.option if q.answer else None) for q in a.questions] == [("q1", "x"), ("q2", None)]  # q1 did not change: kept


def test_a_question_added_or_removed_on_a_done_box_reopens_it_too(auto, tmp_path):
    a_done(auto, tmp_path)
    more = V1.replace("[[nodes]]\nid = 'b'", Q.format("q9", "Autre ?") + "[[nodes]]\nid = 'b'")
    assert kind_of(lambda: redeposit(auto, tmp_path, more)) == (Kind.REFUSED, "REOPEN")
    fewer = V1.replace(Q.format("q2", "Quel délai ?"), "")
    assert kind_of(lambda: redeposit(auto, tmp_path, fewer)) == (Kind.REFUSED, "REOPEN")


def test_every_box_at_fault_is_named(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2")]), DIRECTOR)
    auto.cards.write("1", ans(place, "q3"), DIRECTOR)
    both = V1.replace("Quel délai ?", "Quel délai, enfin ?").replace("Quel stockage ?", "Quel stockage, enfin ?")
    with pytest.raises(DomainError) as e:
        redeposit(auto, tmp_path, both)
    assert "`a`" in e.value.why and "`b`" in e.value.why


def test_reopen_on_a_box_not_done_or_unchanged_is_refused_as_pointless(auto, tmp_path):
    put(auto, "plan", tmp_path, "dag.toml", V1)  # nothing done yet
    assert kind_of(lambda: redeposit(auto, tmp_path, V1.replace("needs = []\n", "needs = []\nreopen = true\n", 1))) == (
        Kind.REFUSED,
        "REOPEN",
    )
    with pytest.raises(DomainError) as e:
        redeposit(auto, tmp_path, V1.replace("needs = []\n", "needs = []\nreopen = true\n", 1))
    assert "sans objet" in e.value.why
    a_done(auto, tmp_path)
    assert kind_of(lambda: redeposit(auto, tmp_path, V1.replace("needs = []\n", "needs = []\nreopen = true\n", 1))) == (
        Kind.REFUSED,
        "REOPEN",
    )


def test_a_first_deposit_has_neither_reopen_nor_dropped_to_check(auto, tmp_path):
    assert kind_of(lambda: put(auto, "plan", tmp_path, "dag.toml", V1.replace("needs = []\n", "needs = []\nreopen = true\n", 1))) == (
        Kind.REFUSED,
        "REOPEN",
    )
    assert kind_of(lambda: put(auto, "plan", tmp_path, "dag.toml", 'dropped = ["a"]\n' + V1)) == (Kind.REFUSED, "DROPPED")


def test_a_done_box_that_disappears_needs_dropped_and_dropped_needs_a_done_box_gone(auto, tmp_path):
    a_done(auto, tmp_path)
    without_a = "[[nodes]]\nid = 'b'\nlabel = 'Données'\nneeds = []\n" + Q.format("q3", "Quel stockage ?")
    with pytest.raises(DomainError) as e:
        redeposit(auto, tmp_path, without_a)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DROPPED") and "`a`" in e.value.why
    redeposit(auto, tmp_path, 'dropped = ["a"]\n' + without_a)
    assert [n.id for n in [a for a in auto.cards.get("1").artifacts if a.type == "plan"][-1].nodes] == ["b"]
    # `dropped` that names a box still there, or one that was never done, is pointless
    assert kind_of(lambda: redeposit(auto, tmp_path, 'dropped = ["b"]\n' + without_a)) == (Kind.REFUSED, "DROPPED")
    assert kind_of(lambda: redeposit(auto, tmp_path, 'dropped = ["zz"]\n' + without_a)) == (Kind.REFUSED, "DROPPED")


def test_a_send_landing_just_before_the_deposit_is_seen_by_the_check(auto, tmp_path, monkeypatch):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    real = auto.cards._artifacts.prepare

    @contextmanager
    def prepare(*a, **k):
        with real(*a, **k) as ready:  # the file is checked with the lock released: the Director sends `a` meanwhile
            auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2")]), DIRECTOR)
            yield ready

    monkeypatch.setattr(auto.cards._artifacts, "prepare", prepare)
    assert kind_of(lambda: redeposit(auto, tmp_path, V1.replace("Quel délai ?", "Quel délai, enfin ?"))) == (Kind.REFUSED, "REOPEN")


# ---- the verdict and the wait, box by box


def test_the_verdict_waits_until_every_box_is_done_dashed_ones_included_then_for_the_pieces_after_the_last_send(auto, tmp_path):
    put(auto, "notes", tmp_path, "cadrage.md", "x")
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    assert auto.cards.get("1").groups  # dag deposited
    assert open_types(auto) == ["plan"]
    auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2")]), DIRECTOR)
    auto.cards.write("1", ans(place, "q3"), DIRECTOR)
    assert open_types(auto) == ["plan"]  # c is dashed: not done
    v2 = V1.replace("needs = ['a', 'b']\ncontext = 'À préciser.'\n", "needs = ['a', 'b']\n") + Q.format("q4", "Quelle API ?")
    place2 = put(auto, "plan", tmp_path, "dag.toml", v2).id
    assert open_types(auto) == ["plan"]
    auto.cards.write("1", ans(place2, "q4"), DIRECTOR)
    assert open_types(auto) == []  # every box done...
    assert interactive_at(auto) > place2  # ...and the verdict only on the pieces deposited after the last send


def facts(w):
    from debussy.card import journal as jr

    lines, held = w.cards._journal(1)
    return jr.facts("framing", lines, held, "work")


def open_types(w):
    return list(facts(w).unresolved)


def interactive_at(w):
    return facts(w).interactive_at


def waits(w):
    return w.cards.get("1").activity.waits_for


def test_the_card_waits_for_the_director_only_with_a_box_ready_or_reopened_else_for_the_agent(auto, tmp_path):
    rest(auto)
    dashed_only = "[[nodes]]\nid = 'a'\nlabel = 'A'\nneeds = []\n"
    put(auto, "plan", tmp_path, "dag.toml", dashed_only)
    assert waits(auto) != "director"  # a box dashed: the agent fills it
    rest(auto)
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    assert waits(auto) == "director"  # `a` is ready
    auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2")]), DIRECTOR)
    auto.cards.write("1", ans(place, "q3"), DIRECTOR)
    rest(auto)
    assert waits(auto) != "director"  # only `c`, dashed, is left: the agent's


def test_the_shelf_counts_the_boxes_ready_or_reopened_as_open(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    shelf = lambda: next(t for g in auto.cards.get("1").groups for t in g.types if t.type == "plan")  # noqa: E731
    assert shelf().open == 1
    auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2")]), DIRECTOR)
    assert shelf().open == 1  # `b` is ready now


# ---- the follow-up of a box sent: sent, working, taken (vN)


def test_a_box_sent_is_followed_from_sent_to_working_to_taken_with_the_version_that_took_it(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    rest(auto)
    assert (box(auto, "a").progress, box(auto, "a").taken) == ("", 0)
    auto.cards.write("1", Answers(answers=[ans(place, "q1"), ans(place, "q2")]), DIRECTOR)
    assert (box(auto, "a").progress, box(auto, "b").progress) == ("working", "")  # the handler was woken: a run is going
    rest(auto)
    assert (box(auto, "a").progress, box(auto, "a").taken) == ("sent", 0)
    put(auto, "plan", tmp_path, "dag.toml", V1.replace("À préciser.", "Les routes."))
    assert (box(auto, "a").progress, box(auto, "a").taken) == ("taken", 2)
    assert box(auto, "b").progress == ""


# ---- commenting a box: said to the handler, nothing else moves


def test_a_comment_on_a_blocked_box_is_told_to_the_handler_and_changes_no_state(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    before = [(n.id, n.state) for n in [a for a in auto.cards.get("1").artifacts if a.type == "plan"][-1].nodes]
    told = auto.cards.write("1", Comment(artifact=place, box="b", text="Pense au cache."), DIRECTOR)
    assert told.count == 1
    assert mail(auto)[-1] == "Commentaire, boîte `b` « Données » : Pense au cache."
    assert [(n.id, n.state) for n in [a for a in auto.cards.get("1").artifacts if a.type == "plan"][-1].nodes] == before
    assert [c.text for c in box(auto, "b").comments] == ["Pense au cache."]
    assert open_types(auto) == ["plan"]


def test_the_comments_of_a_box_come_from_every_version(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    auto.cards.write("1", Comment(artifact=place, box="b", text="Un."), DIRECTOR)
    v2 = put(auto, "plan", tmp_path, "dag.toml", V1.replace("Périmètre", "Cadre")).id
    auto.cards.write("1", Comment(artifact=v2, box="b", text="Deux."), DIRECTOR)
    assert [c.text for c in box(auto, "b").comments] == ["Un.", "Deux."]
    assert box(auto, "a").comments == []


def test_a_box_comment_is_refused_on_another_artifact_an_unknown_box_a_line_or_a_verdict(auto, tmp_path):
    place = put(auto, "plan", tmp_path, "dag.toml", V1).id
    note = put(auto, "notes", tmp_path, "n.md", "x").id
    assert kind_of(lambda: auto.cards.write("1", Comment(artifact=note, box="b", text="x"), DIRECTOR))[0] == Kind.INVALID
    assert kind_of(lambda: auto.cards.write("1", Comment(artifact=place, box="zz", text="x"), DIRECTOR))[0] == Kind.INVALID
    assert kind_of(lambda: auto.cards.write("1", Comment(artifact=place, box="b", text="x", line=3), DIRECTOR))[0] == Kind.INVALID
    assert kind_of(lambda: auto.cards.write("1", Comment(artifact=place, box="b", text="x", mark="conform"), DIRECTOR))[0] == Kind.INVALID
    assert kind_of(lambda: auto.cards.write("1", Comment(artifact=place, box="b", text=" "), DIRECTOR))[0] == Kind.INVALID
