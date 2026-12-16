"""What a card's page draws, through `Cards`: its course on its board's states, its artifacts by category and type with their versions,
the decisions it awaits (since when, on which deposits), how long the Director took; and its questionnaires, deposited, checked and
answered. On an in-memory ledger shared with `Sessions` and `Boards`."""

import pytest

from conftest import card_branch, git, seen_of, tree_of
from debussy.card import Answer, Answers, Ask, Change, Comment, Comments, Decide, Measure, NewCard
from debussy.journal import Entry
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

SELF = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"
group = "Cadrage"

[[types.artifacts]]
id = "questions"
label = "Questions"
group = "Cadrage"
form = "questionnaire"

[[types.artifacts]]
id = "demo"
label = "La démo"
group = "Revue"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "build"
label = "Construction"
from = ["framing", "validation"]
when = { decision = "framing" }

[[states]]
id = "validation"
label = "À valider"
from = ["build"]
when = { artifact = "demo" }

[[states]]
id = "delivered"
label = "Livrée"
from = ["validation"]
when = { decision = "validation" }

"""

QUESTIONS = """
[[questions]]
id = "mobile"
text = "Sur mobile, garder la colonne Activité ?"
context = "Elle prend 30 % de la largeur."
options = [{ id = "keep", label = "La garder" }, { id = "drop", label = "La retirer" }]
recommend = "keep"
why = "Elle sert à trier."

[[questions]]
id = "default"
text = "Quel tri par défaut ?"
context = "Ce qui est demandé, et ce qui change selon l option."
options = [{ id = "activity", label = "Activité" }, { id = "created", label = "Création" }]
"""

HANDLER = Caller("session", "id-0001")


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def auto(world):
    world.define("self", SELF)
    world.cards.create(NewCard(title="Le tri", board="self"))  # its handler, id-0001
    return world


def deposit(w, type, tmp_path, name, body="x"):
    f = tmp_path / name
    f.write_text(body)
    return w.cards.deposits.deposit("1", type, [f], HANDLER)[0]


def deposit_set(w, type, tmp_path, *names):
    fs = [tmp_path / n for n in names]
    for f in fs:
        f.write_text("x")
    return w.cards.deposits.deposit("1", type, fs, HANDLER)


def decide(w, decision, option, note=""):
    return w.cards.write("1", Decide(seen=seen_of(w.cards, "1"), decision=decision, option=option, note=note), DIRECTOR)


def shelves(w):
    return {s.type: s for g in w.cards.get("1").groups for s in g.types}


# ---- the course, cut by the decisions of its board's type


def walk(w, tmp_path):
    deposit(w, "framing", tmp_path, "cadrage.md")
    decide(w, "framing", "go")
    w.cards.set("1", Change.to_state("build"), HANDLER)
    deposit(w, "demo", tmp_path, "a.png")
    w.cards.set("1", Change.to_state("validation"), HANDLER)
    decide(w, "validation", "fix", "La colonne déborde.")
    w.cards.set("1", Change.to_state("build"), HANDLER)


def test_a_card_carries_the_icon_of_its_board_the_default_one_or_the_one_it_declares(auto, world):
    assert auto.cards.get("1").board_icon == "kanban"  # the board's default look
    world.define("loud", SELF.replace('name = "Auto"', 'name = "Loud"\nicon = "rocket"'))
    world.cards.create(NewCard(title="Le bruit", board="loud"))
    assert world.cards.get("2").board_icon == "rocket"
    world.cards.create(NewCard(title="Hors board"))
    assert world.cards.get("3").board_icon == ""  # on no board: none, as for its name


def test_the_course_is_a_stage_per_decision_of_its_type_with_the_cards_visits(auto, tmp_path):
    walk(auto, tmp_path)
    c = auto.cards.get("1")
    assert c.board_name == "Auto"  # its board's name, for the header's crumbs
    assert [(g.stage, g.label, g.status, g.result, [(s.state, s.label, s.status, len(s.visits)) for s in g.steps]) for g in c.course] == [
        ("framing", "Cadrage", "visited", False, [("framing", "Cadrage", "visited", 1)]),
        ("build", "Construction", "current", False, [("build", "Construction", "current", 2)]),
        # the waiting room entered on the deposit of the demo starts the stage that judges the result, up to the end
        ("validation", "À valider", "visited", True, [("validation", "À valider", "visited", 1), ("delivered", "Livrée", "never", 0)]),
    ]
    build = c.course[1].steps[0]
    assert build.visits[-1].left is None and build.visits[0].left == c.course[2].steps[0].visits[0].entered
    assert [g.seconds for g in c.course] == [sum(s.seconds for s in g.steps) for g in c.course]
    assert c.since == build.visits[-1].entered


def test_a_decision_is_to_come_awaited_or_taken_with_its_option_and_names_the_stage_its_green_option_opens(auto, tmp_path):
    def decisions():
        return [(x.decision, x.status, x.option, x.green, x.opens) for g in auto.cards.get("1").course for x in g.decisions]

    assert decisions() == [("framing", "upcoming", "", False, "build"), ("validation", "upcoming", "", False, "validation")]
    deposit(auto, "framing", tmp_path, "cadrage.md")
    assert decisions()[0][:3] == ("framing", "awaited", "")
    decide(auto, "framing", "revise", "Plus court.")
    assert decisions()[0] == ("framing", "taken", "revise", False, "build")  # taken, and not green: the stage it opens stays shut
    deposit(auto, "framing", tmp_path, "cadrage.md", "y")
    decide(auto, "framing", "go")
    assert decisions()[0] == ("framing", "taken", "go", True, "build")
    (build,) = [g for g in auto.cards.get("1").course if g.stage == "build"]
    (x,) = build.decisions
    assert (x.label, x.option_label, x.before) == ("Verdict de cadrage", "Go", "build")
    assert [(p.type, p.role) for p in x.pieces] == [("framing", "judged")]  # nothing deposited and the Go is green: questions is spared


def test_a_piece_to_answer_comes_back_when_the_director_demands_it_after_the_go(world, tmp_path):
    asking = SELF.replace('when = { decision = "framing" }', 'when = { decision = "framing" }\ndemandable = ["questions"]', 1)
    world.define("self", asking)
    world.cards.create(NewCard(title="Le tri", board="self"))
    auto = world

    def answers():
        (build,) = [g for g in auto.cards.get("1").course if g.stage == "build"]
        return [p.type for x in build.decisions for p in x.pieces if p.role == "answer"]

    deposit(auto, "framing", tmp_path, "cadrage.md")
    decide(auto, "framing", "go")
    assert answers() == []
    auto.cards.write("1", Ask(optional=["questions"]))
    assert answers() == ["questions"]


def test_a_free_piece_stands_in_the_stage_where_the_card_deposited_it_and_in_the_first_until_then(world, tmp_path):
    plan = '[[types.artifacts]]\nid = "plan"\nlabel = "Le plan"\n\n[[types.decisions]]\nid = "framing"'
    world.define("self", SELF.replace('[[types.decisions]]\nid = "framing"', plan, 1))
    world.cards.create(NewCard(title="Le tri", board="self"))

    def where():
        return [g.stage for g in world.cards.get("1").course if ("plan", "free") in [(p.type, p.role) for p in g.pieces]]

    assert where() == ["framing"]
    deposit(world, "framing", tmp_path, "cadrage.md")
    decide(world, "framing", "go")
    world.cards.set("1", Change.to_state("build"), HANDLER)
    deposit(world, "plan", tmp_path, "plan.md")
    assert where() == ["build"]  # filed under the state the card was at, as its journal says
    deposit(world, "plan", tmp_path, "plan.md", "v2")
    assert where() == ["build"]  # its first deposit counts
    framing = world.cards.get("1").course[0]
    assert [(p.type, p.role) for p in framing.pieces] == []


def test_a_stage_lasts_the_sum_of_its_states_and_stays_visited_once_the_card_is_back(world, tmp_path):
    world.at = "2026-11-08T10:00:00Z"
    world.define("self", SELF)
    world.cards.create(NewCard(title="Le tri", board="self"))
    deposit(world, "framing", tmp_path, "cadrage.md")
    decide(world, "framing", "go")
    deposit(world, "demo", tmp_path, "a.png")
    for at, state in (("11:00", "build"), ("13:00", "validation"), ("13:30", "build")):  # build → validation → build, then now is 14:00
        world.at = f"2026-11-08T{at}:00Z"
        world.cards.set("1", Change.to_state(state), HANDLER)
    world.at = "2026-11-08T14:00:00Z"
    framing, build, result = world.cards.get("1").course
    assert (framing.status, framing.seconds) == ("visited", 3600)
    assert [s.seconds for s in build.steps] == [7200 + 1800]  # build, twice, the second to now
    assert (build.status, build.seconds) == ("current", 9000)
    assert [s.seconds for s in result.steps] == [1800, 0]
    assert (result.status, result.seconds) == ("visited", 1800)  # the card left it and came back to the stage before: visited


def test_a_state_the_board_no_longer_declares_comes_in_a_last_stage(world):
    c = world.cards.create(NewCard(title="Sans board", state="draft"))
    stages = world.cards.get(str(c.id)).course
    assert [(g.stage, g.label, g.status, [(s.state, s.status) for s in g.steps]) for g in stages] == [
        ("off-board", "Hors du board", "current", [("draft", "current")])
    ]


def test_a_card_that_went_to_a_state_since_gone_has_it_after_the_stages(world, tmp_path):
    world.define("self", SELF)
    world.cards.create(NewCard(title="Le tri", board="self"))
    walk(world, tmp_path)
    kept = SELF.replace('from = ["framing", "validation"]\n', 'from = ["framing"]\n')
    world.define("self", kept[: kept.index('[[states]]\nid = "validation"')])
    stages = world.cards.get("1").course
    assert [(g.stage, g.status, [s.state for s in g.steps]) for g in stages] == [
        ("framing", "visited", ["framing"]),
        ("build", "current", ["build"]),
        ("off-board", "visited", ["validation"]),
    ]


# ---- the artifacts, by category and type, with their versions


def test_the_artifacts_are_filed_by_category_then_type_every_type_its_board_declares(auto, tmp_path):
    deposit(auto, "demo", tmp_path, "a.png")
    groups = auto.cards.get("1").groups
    assert [(g.label, [(t.type, t.label, t.form, t.count) for t in g.types]) for g in groups] == [
        ("Cadrage", [("framing", "Le cadrage", "file", 0), ("questions", "Questions", "questionnaire", 0)]),
        ("Revue", [("demo", "La démo", "file", 1)]),
    ]


def test_an_optional_type_is_shown_from_its_first_deposit_and_a_group_of_hidden_types_is_omitted(world, tmp_path):
    optional = (
        '[[types.artifacts]]\nid = "screens"\nlabel = "Les écrans"\ngroup = "Revue"\noptional = true\n\n'
        '[[types.artifacts]]\nid = "notes"\nlabel = "Notes"\ngroup = "Annexes"\noptional = true\n\n'
    )
    world.define("self", SELF.replace('[[types.decisions]]\nid = "framing"', optional + '[[types.decisions]]\nid = "framing"', 1))
    world.cards.create(NewCard(title="Le tri", board="self"))
    assert [(g.label, [t.type for t in g.types]) for g in world.cards.get("1").groups] == [
        ("Cadrage", ["framing", "questions"]),
        ("Revue", ["demo"]),  # `demo` is not optional: shown with nothing deposited; `screens` and « Annexes » are hidden
    ]
    deposit(world, "screens", tmp_path, "a.png")
    seen = shelves(world)
    assert (seen["screens"].count, [len(v.deposits) for v in seen["screens"].versions]) == (1, [1])
    assert [g.label for g in world.cards.get("1").groups] == ["Cadrage", "Revue"]


def test_536_a_wished_optional_type_takes_its_shelf_on_the_cards_page_and_its_demand_has_no_step_label(world):
    optional = '[[types.artifacts]]\nid = "screens"\nlabel = "Les écrans"\ngroup = "Revue"\noptional = true\n\n'
    world.define("self", SELF.replace('[[types.decisions]]\nid = "framing"', optional + '[[types.decisions]]\nid = "framing"', 1))
    world.cards.create(NewCard(title="Le tri", board="self"))
    world.cards.write("1", Ask(anytime=True, optional=["screens"]))
    page = world.cards.get("1")
    assert [(g.label, [(t.type, t.count) for t in g.types]) for g in page.groups][1] == ("Revue", [("demo", 0), ("screens", 0)])
    assert [(x.type, x.state, x.state_label, x.required) for x in page.demands] == [("screens", "", "", False)]


def staged(world, board):
    world.define("self", board)
    world.cards.create(NewCard(title="Le tri", board="self"))
    return [(g.label, [t.type for t in g.types]) for g in world.cards.get("1").groups]


def test_without_a_group_the_artifacts_are_filed_by_the_stage_where_they_are_deposited(world):
    plain = SELF.replace('group = "Cadrage"\n', "").replace('group = "Revue"\n', "")
    board = plain.replace(
        '[[types.decisions]]\nid = "framing"',
        '[[types.artifacts]]\nid = "screens"\nlabel = "Écrans"\n\n[[types.decisions]]\nid = "framing"',
        1,
    )
    assert staged(world, board) == [
        ("Cadrage", ["framing"]),  # asked by the decision that opens `build`
        ("Construction", ["demo"]),  # asked by the entry of `validation`
        ("Autres artefacts", ["questions", "screens"]),  # asked by no entry
    ]


def test_a_group_the_board_declares_is_kept_and_follows_the_stages(world):
    board = SELF.replace('group = "Revue"\n', "")  # `demo` is left to the stages, the others stay where the board files them
    assert staged(world, board) == [("Construction", ["demo"]), ("Cadrage", ["framing", "questions"])]


def test_a_board_that_asks_for_no_artifact_keeps_its_order(world):
    board = SELF.replace('group = "Cadrage"\n', "").replace('group = "Revue"\n', "").replace("when = ", "# when = ")
    assert staged(world, board) == [("", ["framing", "questions", "demo"])]


def test_a_decision_closes_a_version_and_the_next_deposit_opens_the_next(auto, tmp_path):
    deposit(auto, "framing", tmp_path, "cadrage.md")
    decide(auto, "framing", "revise", "Garde le tri actuel.")
    deposit_set(auto, "framing", tmp_path, "cadrage.md", "annexe.md")
    framing = shelves(auto)["framing"]
    assert [(v.n, [x.name for x in v.deposits], v.decision and v.decision.text) for v in framing.versions] == [
        (1, ["cadrage.md"], "Verdict de cadrage : Réviser"),
        (2, ["cadrage.md", "annexe.md"], None),
    ]
    assert framing.versions[0].decision.note == "Garde le tri actuel." and framing.awaited  # its decision is awaited again
    assert framing.versions[1].deposits[0].actor_name == "card-handler · Le tri"  # a session by its label


def test_each_deposit_is_a_version_with_or_without_a_decision_between_and_its_files_stay_together(auto, tmp_path):
    deposit(auto, "framing", tmp_path, "v1.md")
    deposit(auto, "framing", tmp_path, "v2.md")
    deposit_set(auto, "framing", tmp_path, "gif.gif", "capture.png")
    framing = shelves(auto)["framing"]
    assert [(v.n, [x.name for x in v.deposits], v.decision) for v in framing.versions] == [
        (1, ["v1.md"], None),
        (2, ["v2.md"], None),
        (3, ["gif.gif", "capture.png"], None),
    ]


def test_a_deposit_set_with_no_file_deposits_nothing(auto):
    assert kind_of(lambda: auto.cards.deposits.deposit("1", "framing", [], HANDLER)) == (Kind.INVALID, "FILE")
    assert shelves(auto)["framing"].versions == []


def test_what_a_card_awaits_says_since_when_and_on_which_deposits(auto, tmp_path):
    first = deposit(auto, "framing", tmp_path, "cadrage.md")
    [x] = auto.cards.get("1").awaited
    assert (x.id, x.label, x.since, [a.id for a in x.deposits]) == ("framing", "Verdict de cadrage", first.at, [first.id])
    assert x.waiting > 0 and [o.id for o in x.options] == ["go", "revise"]
    decide(auto, "framing", "go")
    c = auto.cards.get("1")
    assert c.awaited == [] and c.waited > 0  # the Director took that long


# ---- questionnaires


def test_a_questionnaire_is_read_at_its_deposit_and_its_questions_are_answered(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    assert [x.id for x in q.questions] == ["mobile", "default"] and q.questions[0].recommend == "keep"
    assert shelves(auto)["questions"].open == 2
    told = auto.cards.write("1", Answer(artifact=q.id, question="mobile", option="drop", note="Trop large."), DIRECTOR)
    assert (told.text, told.told) == ("Sur mobile, garder la colonne Activité ? : La retirer", "queued")
    assert auto.sessions.get("card-1").messages[-1].body.startswith("Réponse, Sur mobile")
    auto.cards.write("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR)  # the last answer counts
    auto.cards.write("1", Answer(artifact=q.id, question="default", note="Celui de la page d'avant."), DIRECTOR)
    shelf = shelves(auto)["questions"]
    mobile, default = shelf.versions[-1].deposits[0].questions
    assert (mobile.answer.option, mobile.answer.label, mobile.answer.note, mobile.answer.actor_name) == (
        "keep",
        "La garder",
        "",
        "director",
    )
    assert (default.answer.option, default.answer.note) == ("", "Celui de la page d'avant.") and shelf.open == 0
    line = auto.cards.get("1").journal[-1]
    assert (line.kind, line.text, line.note) == ("reply", "Quel tri par défaut ? : Celui de la page d'avant.", "Celui de la page d'avant.")


def test_an_answer_the_handler_gives_itself_is_not_told_to_it(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    assert auto.cards.write("1", Answer(artifact=q.id, question="mobile", option="keep"), HANDLER).told == ""


def test_an_answer_is_refused_with_why(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    f = deposit(auto, "framing", tmp_path, "cadrage.md")
    answer = lambda **kw: auto.cards.write("1", Answer(**{"artifact": q.id, "question": "mobile", **kw}), DIRECTOR)  # noqa: E731
    assert kind_of(lambda: answer(artifact=f.id)) == (Kind.NOT_FOUND, "QUESTIONNAIRE")
    assert kind_of(lambda: answer(artifact=999)) == (Kind.NOT_FOUND, "QUESTIONNAIRE")
    assert kind_of(lambda: answer(question="ailleurs")) == (Kind.INVALID, "QUESTION")
    assert kind_of(lambda: answer(option="peut-etre")) == (Kind.INVALID, "OPTION")
    assert kind_of(lambda: answer(note="  ")) == (Kind.INVALID, "ANSWER")
    auto.cards.set("1", Change.archived(reason="fini"), DIRECTOR)
    assert kind_of(lambda: answer(option="keep")) == (Kind.REFUSED, "ARCHIVED")


def test_an_answer_with_no_handler_to_tell_is_only_written(world, tmp_path):
    world.define("self", SELF.replace('handler = "card-handler"\n', ""))
    world.cards.create(NewCard(title="Le tri", board="self"))
    q = deposit(world, "questions", tmp_path, "questions.toml", QUESTIONS)
    assert world.cards.write("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR).told == ""


def test_an_answer_whose_telling_is_refused_stays_written(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    auto.paused = True
    told = auto.cards.write("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR)
    assert told.told == "" and told.why and auto.cards.get("1").journal[-1].kind == "reply"


def placed_card(w):
    on = w.cards.reads.on_board("self")
    return next(p for col in on.columns for s in col.states for p in s.cards)


def rest(w):
    """The handler's runs end, those its told answers started too: it rests, so nothing but what is asked of the Director comes before `idle`."""
    while w.sessions.get("card-1").runs[-1].status in ("starting", "running"):
        w.agent.finish(w.sessions.get("card-1").runs[-1].id)
        w.sessions.sweep()


def test_a_questionnaire_with_open_questions_makes_the_card_ask_until_all_are_answered(auto, tmp_path):
    assert auto.cards.get("1").activity.word != "asks"
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    assert auto.cards.get("1").activity.word == "asks"  # a reply is due even while its handler works
    rest(auto)
    for read in (lambda: auto.cards.get("1").activity, lambda: placed_card(auto).activity):  # the card's page and its board's
        assert (read().word, read().since, read().late) == ("asks", q.at, False)
    assert [a.card.id for a in auto.cards.reads.awaiting().cards] == [
        1
    ]  # the Director owes an answer: the card is in his queue (ADR 0023, D16)
    assert auto.cards.reads.counts().awaiting == {"self": 1}  # and on its board's badge
    auto.cards.write("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR)
    rest(auto)
    assert placed_card(auto).activity.word == "asks"  # one question is still open
    auto.cards.write("1", Answer(artifact=q.id, question="default", note="Libre."), DIRECTOR)
    rest(auto)
    assert auto.cards.get("1").activity.word == "idle" and placed_card(auto).activity.word == "idle"


def test_open_questions_come_before_the_verdict_and_the_verdict_is_awaited_once_the_pieces_are_deposited_after_the_last_answer(
    auto, tmp_path
):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    deposit(auto, "framing", tmp_path, "framing.md")
    rest(auto)
    assert placed_card(auto).activity.word == "asks"  # the answers come first, the verdict waits for the last
    auto.cards.write("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR)
    auto.cards.write("1", Answer(artifact=q.id, question="default", note="Libre."), DIRECTOR)
    rest(auto)
    assert placed_card(auto).activity.word == "idle"  # the answers make the framing stale: no verdict yet
    deposit(auto, "framing", tmp_path, "framing-v2.md")
    rest(auto)
    assert placed_card(auto).activity.word == "awaits"


def test_only_the_current_version_of_a_questionnaire_makes_the_card_ask(auto, tmp_path):
    first = deposit(auto, "questions", tmp_path, "v1.toml", QUESTIONS)
    second = deposit(auto, "questions", tmp_path, "v2.toml", "[[questions]]" + QUESTIONS.split("[[questions]]")[1])
    rest(auto)
    assert placed_card(auto).activity.word == "asks"
    auto.cards.write("1", Answer(artifact=second.id, question="mobile", option="keep"), DIRECTOR)
    rest(auto)
    assert placed_card(auto).activity.word == "idle"  # the first version's open questions are no longer asked
    assert first.id != second.id


def test_an_archived_card_with_an_open_questionnaire_asks_nothing(auto, tmp_path):
    deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    auto.cards.set("1", Change.archived(reason="fini"), DIRECTOR)
    rest(auto)
    assert auto.cards.get("1").activity.word != "asks"


def test_answers_in_a_batch_write_a_line_each_and_tell_the_handler_once(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    before = len(auto.sessions.get("card-1").messages)
    told = auto.cards.write(
        "1",
        Answers(
            answers=[
                Answer(artifact=q.id, question="mobile", option="drop", note="Trop large."),
                Answer(artifact=q.id, question="default", note="Autre."),
            ]
        ),
        DIRECTOR,
    )
    assert told.told == "queued" and told.count == 2
    assert told.text == "Sur mobile, garder la colonne Activité ? : La retirer\nQuel tri par défaut ? : Autre."
    messages = auto.sessions.get("card-1").messages
    assert len(messages) == before + 1  # one message for the batch
    assert messages[-1].body.startswith("Réponses :\n- Sur mobile") and "Note : Trop large." in messages[-1].body
    replies = [e for e in auto.cards.get("1").journal if e.kind == "reply"]
    assert [e.text for e in replies] == told.text.split("\n")
    assert [x.answer.note for x in shelves(auto)["questions"].versions[-1].deposits[0].questions] == ["Trop large.", "Autre."]
    rest(auto)
    assert placed_card(auto).activity.word != "asks"


def test_a_batch_is_written_whole_or_not_at_all(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    good = Answer(artifact=q.id, question="mobile", option="keep")
    for bad, code in (
        (Answer(artifact=q.id, question="default", option="nope"), "OPTION"),
        (Answer(artifact=q.id, question="default"), "ANSWER"),
        (Answer(artifact=q.id, question="ailleurs", option="x"), "QUESTION"),
    ):
        assert kind_of(lambda bad=bad: auto.cards.write("1", Answers(answers=[good, bad]), DIRECTOR)) == (Kind.INVALID, code)
    assert kind_of(lambda: auto.cards.write("1", Answers(answers=[]), DIRECTOR)) == (Kind.INVALID, "ANSWER")
    assert [e for e in auto.cards.get("1").journal if e.kind == "reply"] == []
    assert len(auto.sessions.get("card-1").messages) == 1  # only its brief: nothing was told


def test_a_free_answer_is_valid_for_any_question_with_options_or_without(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    told = auto.cards.write("1", Answer(artifact=q.id, question="mobile", note="  Ni l'un ni l'autre.  "), DIRECTOR)
    assert told.text == "Sur mobile, garder la colonne Activité ? : Ni l'un ni l'autre."
    answer = shelves(auto)["questions"].versions[-1].deposits[0].questions[0].answer
    assert (answer.option, answer.label, answer.note) == ("", "", "Ni l'un ni l'autre.")


def test_a_malformed_questionnaire_is_refused_and_nothing_is_kept(auto, tmp_path):
    assert kind_of(lambda: deposit(auto, "questions", tmp_path, "q.toml", "pas = du toml = du tout")) == (Kind.INVALID, "QUESTIONNAIRE")
    assert kind_of(lambda: auto.cards.deposits.deposit("1", "questions", [tmp_path / "absent.toml"], HANDLER)[0]) == (
        Kind.NOT_FOUND,
        "FILE",
    )
    (tmp_path / "bin.toml").write_bytes(b"\xff\xfe")
    assert kind_of(lambda: auto.cards.deposits.deposit("1", "questions", [tmp_path / "bin.toml"], HANDLER)[0]) == (Kind.INVALID, "FILE")
    assert auto.cards.get("1").artifacts == [] and not auto.media.exists()


# ---- questionnaires: a question that follows an option (ADR 0025, D2 bis)

BRANCH = (
    QUESTIONS
    + """
[[questions]]
id = "why"
text = "Pourquoi la retirer ?"
context = "Ce qui est demandé, et ce qui change selon l option."
options = [{ id = "wide", label = "Trop large" }, { id = "ugly", label = "Peu lisible" }]
after = { question = "mobile", option = "drop" }
"""
)


def test_the_branch_of_a_question_is_in_its_view_and_only_asked_questions_are_open(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", BRANCH)
    assert [x.after and (x.after.question, x.after.option) for x in q.questions] == [None, None, ("mobile", "drop")]
    assert shelves(auto)["questions"].open == 2  # « why » is not asked yet
    auto.cards.write("1", Answer(artifact=q.id, question="mobile", option="drop"), DIRECTOR)
    assert shelves(auto)["questions"].open == 2  # « default » and now « why »
    auto.cards.write("1", Answer(artifact=q.id, question="default", note="Libre."), DIRECTOR)
    rest(auto)
    assert placed_card(auto).activity.word == "asks"  # « why » is asked, and open
    auto.cards.write("1", Answer(artifact=q.id, question="why", option="wide"), DIRECTOR)
    rest(auto)
    assert placed_card(auto).activity.word != "asks" and shelves(auto)["questions"].open == 0


def test_a_question_whose_condition_is_not_met_does_not_make_the_card_ask(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", BRANCH)
    auto.cards.write(
        "1",
        Answers(answers=[Answer(artifact=q.id, question="mobile", option="keep"), Answer(artifact=q.id, question="default", note="x")]),
        DIRECTOR,
    )
    rest(auto)
    assert placed_card(auto).activity.word != "asks" and shelves(auto)["questions"].open == 0


def test_an_answer_that_changes_a_branch_closes_the_question_it_hides(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", BRANCH)
    auto.cards.write(
        "1",
        Answers(
            answers=[Answer(artifact=q.id, question=i, option=o) for i, o in (("mobile", "drop"), ("default", "created"), ("why", "wide"))]
        ),
        DIRECTOR,
    )
    rest(auto)
    assert placed_card(auto).activity.word != "asks"
    auto.cards.write("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR)  # « why » is no longer asked
    rest(auto)
    assert placed_card(auto).activity.word != "asks" and shelves(auto)["questions"].open == 0
    auto.cards.write("1", Answer(artifact=q.id, question="mobile", option="drop"), DIRECTOR)  # asked again: its answer stands
    assert shelves(auto)["questions"].open == 0


def test_an_answer_to_a_question_that_is_not_asked_is_refused_and_a_batch_counts_its_own_answers(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", BRANCH)
    refused = Answer(artifact=q.id, question="why", option="wide")
    assert kind_of(lambda: auto.cards.write("1", refused, DIRECTOR)) == (Kind.INVALID, "QUESTION")
    keep = Answer(artifact=q.id, question="mobile", option="keep")
    assert kind_of(lambda: auto.cards.write("1", Answers(answers=[keep, refused]), DIRECTOR)) == (Kind.INVALID, "QUESTION")
    assert [e for e in auto.cards.get("1").journal if e.kind == "reply"] == []  # whole or nothing
    drop = Answer(artifact=q.id, question="mobile", option="drop")
    assert auto.cards.write("1", Answers(answers=[refused, drop]), DIRECTOR).count == 2  # the batch itself says « drop »


# ---- captures

SHOTS = (
    SELF.replace(
        '[[types.artifacts]]\nid = "demo"',
        '[[types.artifacts]]\nid = "screens"\nlabel = "Les écrans"\ngroup = "Revue"\nform = "captures"\n'
        'axes = { device = ["mobile", "desktop"], theme = ["dark", "light"] }\n\n[[types.artifacts]]\nid = "demo"',
    ).replace(
        '[[states]]\nid = "framing"',
        '[[types.decisions]]\nid = "screens"\nlabel = "Les écrans"\non = ["screens"]\n'
        'options = [{ id = "ok", label = "Validé", green = true }]\n\n[[states]]\nid = "framing"',
        1,
    )
    + '\n[[states]]\nid = "shown"\nlabel = "Montrée"\nwhen = [{ decision = "screens" }, { decision = "validation" }]\n'
)  # asks both verdicts

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 8


def shot(file, key="home", description="Accueil", side="after", **more):
    more = {k: v for k, v in {"config": "", "expect": "", "ref": "", **more}.items() if v}
    extra = "".join(f'{k} = "{v}"\n' for k, v in more.items())
    return f'\n[[shots]]\nfile = "{file}"\nkey = "{key}"\ndescription = "{description}"\nside = "{side}"\n{extra}'


@pytest.fixture
def shots(world):
    world.define("self", SHOTS)
    world.cards.create(NewCard(title="Le tri", board="self"))
    return world


def put(w, tmp_path, manifest, images=("a.png",), body=PNG, type="screens", commit=""):
    """One captures deposit: a manifest and its images (`images`: the names of its files, drawn alike); `commit`, the one the manifest
    declares (none: it declares none)."""
    m = tmp_path / "plan.toml"
    m.write_text((f'commit = "{commit}"\n' if commit else "") + manifest)
    files = [m]
    for name in images:
        (tmp_path / name).write_bytes(body)
        files.append(tmp_path / name)
    return w.cards.deposits.deposit("1", type, files, HANDLER)


def versions(w):
    return shelves(w)["screens"].versions


def test_two_deposits_at_one_commit_are_one_version_paired_by_key_and_config(shots, tmp_path):
    head = "0123456789abcdef0123456789abcdef01234567"  # declared by whoever deposits: Debussy reads no branch
    [before] = put(shots, tmp_path, shot("v5.png", side="before", ref="v5", config="theme=dark, device=mobile"), ["v5.png"], commit=head)
    after, desktop = put(
        shots,
        tmp_path,
        shot("a.png", config="device=mobile,theme=dark") + shot("b.png", key="empty", description="Vide"),
        ["a.png", "b.png"],
        commit=head,
    )
    assert (before.key, before.config, before.side, before.ref) == ("home", "device=mobile,theme=dark", "before", "v5")
    assert (after.description, after.commit, after.ref, desktop.ref) == ("Accueil", head, head[:7], head[:7])
    [v] = versions(shots)
    assert (v.commit, v.commit_at) == (head, "")
    [home, empty] = v.proofs
    assert (home.key, home.label, home.config, home.before.id, home.after.id) == (
        "home",
        "Accueil",
        "device=mobile,theme=dark",
        before.id,
        after.id,
    )
    assert (empty.key, empty.config, empty.before, empty.after.id) == ("empty", "device=mobile,theme=dark", None, desktop.id)
    assert home.reference and empty.reference  # no axis named: the first value of each, the reference


def test_a_before_capture_without_ref_comes_from_the_default_branch_and_the_last_capture_wins(shots, tmp_path):
    [first] = put(shots, tmp_path, shot("a.png", side="before"), commit="aaaaaaa")
    [second] = put(shots, tmp_path, shot("a.png", side="before", description="Accueil, repris", ref="v5"), commit="aaaaaaa")
    assert (first.ref, second.ref) == ("origin/HEAD", "v5")
    [v] = versions(shots)
    assert len(v.deposits) == 2 and [(p.label, p.before.id) for p in v.proofs] == [("Accueil, repris", second.id)]


def test_the_recap_counts_the_versions_the_page_shows(shots, tmp_path):
    put(shots, tmp_path, shot("a.png"), commit="un")
    put(shots, tmp_path, shot("b.png", key="empty", description="Vide"), ["b.png"], commit="un")  # a second deposit at the same commit
    put(shots, tmp_path, shot("a.png"), commit="deux")
    assert len(versions(shots)) == 2
    shots.cards.set("1", Change.archived())
    assert "- artefacts déposés : screens (2)\n" in shots.cards.recap("1", "Fini.").text  # one rule, Artefact's, for both


def test_a_new_commit_opens_a_new_version_that_asks_nothing_of_the_last(shots, tmp_path):
    first, second = "aaaaaaa", "bbbbbbb"
    put(shots, tmp_path, shot("a.png"), commit=first)
    put(shots, tmp_path, shot("a.png"), commit=second)
    v1, v2 = versions(shots)
    assert (v1.n, v1.commit, v2.n, v2.commit) == (1, first, 2, second) and first != second
    assert [p.after is not None for p in v1.proofs + v2.proofs] == [True, True]


def test_a_decision_on_the_type_closes_the_version_even_at_the_same_commit(shots, tmp_path):
    put(shots, tmp_path, shot("a.png"), commit="aaaaaaa")
    shots.cards.write("1", Decide(seen=seen_of(shots.cards, "1"), decision="screens", option="ok"), DIRECTOR)
    put(shots, tmp_path, shot("a.png"), commit="aaaaaaa")
    v1, v2 = versions(shots)
    assert v1.decision is not None and v2.decision is None


def test_a_deposit_that_declares_no_commit_is_its_own_version_and_a_bad_commit_is_refused(shots, tmp_path):
    [a] = put(shots, tmp_path, shot("a.png"))  # no repository, no branch: nothing is asked of either
    put(shots, tmp_path, shot("a.png"))
    assert (a.commit, a.ref, len(versions(shots))) == ("", "", 2)
    assert kind_of(lambda: put(shots, tmp_path, shot("a.png"), commit="un commit")) == (Kind.INVALID, "COMMIT")
    assert len(shots.cards.get("1").artifacts) == 2


def test_the_manifest_itself_is_not_a_line_of_the_journal(shots, tmp_path):
    lines = put(shots, tmp_path, shot("a.png") + shot("b.png", key="b"), ["a.png", "b.png"])
    assert [a.name for a in lines] == ["a.png", "b.png"] and all(a.key for a in lines)


def test_a_captures_deposit_is_refused_with_why_and_nothing_is_kept(shots, tmp_path):
    refuse = lambda manifest, images=("a.png",), **kw: kind_of(lambda: put(shots, tmp_path, manifest, images, **kw))  # noqa: E731
    assert refuse(shot("a.png", key="Ailleurs")) == (Kind.INVALID, "KEY")
    assert refuse(shot("a.png").replace('key = "home"\n', "")) == (Kind.INVALID, "KEY")
    assert refuse(shot("a.png", description="")) == (Kind.INVALID, "DESCRIPTION")
    assert refuse(shot("a.png", description="x" * 121)) == (Kind.INVALID, "DESCRIPTION")
    assert refuse(shot("a.png").replace('side = "after"\n', "")) == (Kind.INVALID, "SIDE")
    assert refuse(shot("a.png", side="avant")) == (Kind.INVALID, "SIDE")
    assert refuse(shot("a.png", config="device")) == (Kind.INVALID, "CONFIG")
    assert refuse(shot("a.png", config="device=mobile")) == (Kind.INVALID, "CONFIG")  # every axis gets a value
    assert refuse(shot("a.png", config="device=tablet,theme=dark")) == (Kind.INVALID, "CONFIG")
    assert refuse(shot("a.png", config="device=mobile,theme=dark,size=big")) == (Kind.INVALID, "CONFIG")
    assert refuse(shot("a.png", ref="une branche")) == (Kind.INVALID, "REF")
    assert refuse(shot("absent.png")) == (Kind.INVALID, "SHOT")
    assert refuse(shot("a.png"), body=b"pas une image") == (Kind.INVALID, "IMAGE")
    assert refuse("") == (Kind.INVALID, "SHOT")  # a manifest with no capture means nothing
    assert refuse(shot("a.png") + shot("a.png")) == (Kind.INVALID, "PLAN")
    assert refuse(shot("a.png") + shot("b.png", key="b"), ["a.png", "b.png", "c.png"]) == (Kind.INVALID, "PLAN")  # c.png: no shot
    assert refuse(shot("a.png") + '\n[[shots]]\nfile = "a.png"\nfoo = 1\n') == (Kind.INVALID, "PLAN")
    assert refuse(shot("a.png") + "shots = 3") == (Kind.INVALID, "PLAN")
    assert refuse("pas du toml = =", ()) == (Kind.INVALID, "PLAN")
    for old in ("[axes]\ndevice = ['a']\n", "[[keys]]\nid = 'home'\n"):  # the board declares the axes now; keys are born of captures
        with pytest.raises(DomainError) as e:
            put(shots, tmp_path, old + shot("a.png"))
        assert (e.value.kind, e.value.code) == (Kind.INVALID, "PLAN") and "déclaration du type" in e.value.why
    f, g = tmp_path / "a.png", tmp_path / "b.toml"
    f.write_bytes(PNG)
    g.write_text(shot("a.png"))
    h = tmp_path / "sub"
    h.mkdir()
    (h / "a.png").write_bytes(PNG)
    deposit = lambda files: kind_of(lambda: shots.cards.deposits.deposit("1", "screens", files, HANDLER))  # noqa: E731
    assert deposit([f]) == (Kind.INVALID, "MANIFEST") and deposit([g, g.with_name("c.toml")]) == (Kind.INVALID, "MANIFEST")
    assert deposit([g, f, h / "a.png"]) == (Kind.INVALID, "SHOT")  # two files of one name
    g.write_text(shot("absent.png"))
    assert deposit([g, tmp_path / "absent.png"]) == (Kind.NOT_FOUND, "FILE")
    assert shots.cards.get("1").artifacts == [] and not shots.media.exists()


def test_a_comment_on_a_capture_is_written_told_and_shown_with_it(shots, tmp_path):
    [capture] = put(shots, tmp_path, shot("a.png", config="device=mobile,theme=dark"))
    told = shots.cards.write("1", Comment(artifact=capture.id, text="  Le bandeau déborde. "), DIRECTOR)
    assert (told.count, told.told) == (1, "queued")
    body = shots.sessions.get("card-1").messages[-1].body
    assert (
        body.startswith("Retour :\n- home · device=mobile,theme=dark (")
        and "home · device=mobile,theme=dark" in body
        and "« Le bandeau déborde. »" in body
    )
    [c] = versions(shots)[-1].proofs[0].after.comments
    assert (c.text, c.actor_name, c.mark) == ("Le bandeau déborde.", "director", None)
    assert shots.cards.get("1").journal[-1].kind == "comment"
    assert shots.cards.write("1", Comment(artifact=capture.id, text="ok"), HANDLER).told == ""


def test_a_comment_is_refused_with_why(shots, tmp_path):
    [capture] = put(shots, tmp_path, shot("a.png"))
    comment = lambda **kw: shots.cards.write("1", Comment(**{"artifact": capture.id, "text": "ok", **kw}), DIRECTOR)  # noqa: E731
    assert kind_of(lambda: comment(artifact=999)) == (Kind.NOT_FOUND, "CAPTURE")
    assert kind_of(lambda: comment(text="x" * 1001)) == (Kind.INVALID, "TEXT")
    assert kind_of(lambda: comment(text="  ")) == (Kind.INVALID, "COMMENT")  # neither a text nor a mark
    assert kind_of(lambda: shots.cards.write("1", Comments(comments=[]), DIRECTOR)) == (Kind.INVALID, "COMMENT")
    shots.cards.set("1", Change.archived(reason="fini"), DIRECTOR)
    assert kind_of(lambda: comment()) == (Kind.REFUSED, "ARCHIVED")


def feedback_put(w, tmp_path):
    """Two keys, one of them in two configs, at one commit: the captures' places."""
    return [
        c.id
        for c in put(
            w,
            tmp_path,
            shot("a.png", config="device=mobile,theme=dark")
            + shot("b.png", config="device=desktop,theme=light")
            + shot("c.png", key="empty", description="Vide"),
            ["a.png", "b.png", "c.png"],
            commit="aaaaaaa",
        )
    ]


def test_a_batch_of_marks_and_comments_is_written_whole_and_told_once(shots, tmp_path):
    a, b, c = feedback_put(shots, tmp_path)
    shots.sessions.get("card-1")  # the handler exists: the deposit woke it
    sent = len(shots.sessions.get("card-1").messages)
    out = shots.cards.write(
        "1",
        Comments(
            comments=[
                Comment(artifact=a, mark="conform"),
                Comment(artifact=b, text="Trop bas."),
                Comment(artifact=c, text="Vu", mark="conform"),
            ]
        ),
        DIRECTOR,
    )
    assert out.count == 3 and out.told == "queued"
    messages = shots.sessions.get("card-1").messages
    assert len(messages) == sent + 1  # one message for the batch
    body = messages[-1].body
    assert "home · device=mobile,theme=dark (aaaaaaa) : conforme\n" in body and "« Trop bas. »" in body and "conforme, « Vu »" in body
    assert "À ajuster" not in body  # no adjust, no closing line
    assert [x.kind for x in shots.cards.get("1").journal[-3:]] == ["comment"] * 3
    proofs = {(p.key, p.config): p for p in versions(shots)[-1].proofs}
    assert [p.mark for p in proofs.values()] == ["conform", None, "conform"]
    assert (versions(shots)[-1].conform, versions(shots)[-1].adjust) == (2, 0)


def test_an_adjust_tells_what_was_expected_and_ends_the_message_once_with_what_the_handler_must_know(shots, tmp_path):
    [a, b] = [
        c.id
        for c in put(
            shots,
            tmp_path,
            shot("a.png", expect="Le bandeau tient.", config="device=mobile,theme=dark") + shot("b.png", key="empty", description="Vide"),
            ["a.png", "b.png"],
            commit="aaaaaaa",
        )
    ]
    shots.cards.write(
        "1", Comments(comments=[Comment(artifact=a, mark="adjust"), Comment(artifact=b, mark="adjust", text="Rien à voir.")]), DIRECTOR
    )
    lines = shots.sessions.get("card-1").messages[-1].body.split("\n")
    assert "- home · device=mobile,theme=dark (aaaaaaa) : à ajuster — attendu : « Le bandeau tient. »" in lines
    [empty] = [x for x in lines if x.startswith("- empty")]  # no expect: no « attendu »
    assert empty.endswith("(aaaaaaa) : à ajuster, « Rien à voir. »") and "attendu" not in empty
    ending = (
        "À ajuster : ces écrans ne tiennent pas l'attendu ou la note. Redéposer au nouveau commit ouvre une nouvelle version ; "
        "un dépôt partiel y laisse manquer les écrans conformes. Ce n'est pas un verdict : la carte ne bouge pas."
    )
    assert lines[-1] == ending and lines.count(ending) == 1


@pytest.mark.proves("349:C3")
def test_an_adjust_sent_with_a_decision_keeps_the_statement_and_drops_the_sentence_that_the_card_stays(shots, tmp_path):
    [a] = [c.id for c in put(shots, tmp_path, shot("a.png"), commit="aaaaaaa")]
    (tmp_path / "d.txt").write_text("d")
    shots.cards.deposits.deposit("1", "demo", [tmp_path / "d.txt"], HANDLER)
    shots.cards.write(
        "1",
        Decide(seen=seen_of(shots.cards, "1"), decision="validation", option="fix", comments=[Comment(artifact=a, mark="adjust")]),
        DIRECTOR,
    )
    told = shots.sessions.get("card-1").messages[-1].body
    assert told.startswith("Décision, Validation : Corriger.") and "À ajuster : ces écrans ne tiennent pas l'attendu" in told
    assert "la carte ne bouge pas" not in told


def test_a_mark_with_a_text_and_an_expect_says_both(shots, tmp_path):
    [a] = [c.id for c in put(shots, tmp_path, shot("a.png", expect="Ça tient."), commit="aaaaaaa")]
    shots.cards.write("1", Comment(artifact=a, mark="adjust", text="Trop haut"), DIRECTOR)
    assert "(aaaaaaa) : à ajuster — attendu : « Ça tient. », « Trop haut »" in shots.sessions.get("card-1").messages[-1].body


def test_a_mark_is_written_as_mark_and_a_bare_text_writes_none(shots, tmp_path):
    a, b, _ = feedback_put(shots, tmp_path)
    shots.cards.write("1", Comments(comments=[Comment(artifact=a, mark="adjust"), Comment(artifact=b, text="Un mot")]), DIRECTOR)
    first, second = [e for e in shots.journal.of("card:1") if e.kind == "comment"][-2:]
    assert (first.data["mark"], "validated" not in first.data) == ("adjust", True)
    assert "mark" not in second.data and "validated" not in second.data  # none: the key is absent, never ""


def test_a_line_written_before_marks_reads_conform_and_is_not_rewritten(shots, tmp_path):
    [a, *_] = feedback_put(shots, tmp_path)
    old = Entry("card:1", "2026-11-08T11:00:00Z", DIRECTOR, "comment", "", data={"artifact": str(a), "validated": "1"}, state="build")
    with shots.ledger.lock, shots.ledger.transaction():
        written = shots.journal.write(old)
    [p] = [p for p in versions(shots)[-1].proofs if (p.key, p.config) == ("home", "device=mobile,theme=dark")]
    assert p.mark == "conform" and versions(shots)[-1].conform == 1
    assert [c.mark for c in p.after.comments] == ["conform"]
    assert written.data == {"artifact": str(a), "validated": "1"}  # read as conform, written as it was


def test_two_marks_of_one_config_in_a_batch_are_refused_and_write_nothing(shots, tmp_path):
    a, b, _ = feedback_put(shots, tmp_path)
    before = shots.journal.page("card:1").model_dump()
    twice = [Comment(artifact=a, mark="conform"), Comment(artifact=a, mark="adjust")]
    assert kind_of(lambda: shots.cards.write("1", Comments(comments=twice), DIRECTOR)) == (Kind.INVALID, "COMMENT")
    assert shots.journal.page("card:1").model_dump() == before
    assert (
        shots.cards.write(
            "1", Comments(comments=[Comment(artifact=a, mark="conform"), Comment(artifact=b, mark="conform")]), DIRECTOR
        ).count
        == 2
    )


def test_the_old_key_is_refused_with_a_word_that_points_to_mark(shots):
    with pytest.raises(ValueError, match="mark"):
        Comment.model_validate({"artifact": 1, "validated": True})
    with pytest.raises(ValueError, match="mark"):
        Comment.model_validate({"artifact": 1, "text": "x", "validated": False})


def test_the_last_mark_counts_in_the_order_of_the_journal_and_a_text_changes_nothing(shots, tmp_path):
    [a, *_] = feedback_put(shots, tmp_path)
    mark = lambda m: shots.cards.write("1", Comment(artifact=a, mark=m), DIRECTOR)  # noqa: E731
    state = lambda: next(p.mark for p in versions(shots)[-1].proofs)  # noqa: E731
    mark("conform")
    assert state() == "conform"
    mark("adjust")
    assert (state(), versions(shots)[-1].conform, versions(shots)[-1].adjust) == ("adjust", 0, 1)
    shots.cards.write("1", Comment(artifact=a, text="Encore un mot"), DIRECTOR)
    assert state() == "adjust"
    mark("conform")
    assert state() == "conform"


def test_the_last_mark_wins_across_the_two_sides_whichever_came_last(shots, tmp_path):
    before, after = put(shots, tmp_path, shot("v.png", side="before", ref="v5") + shot("a.png"), ["v.png", "a.png"])
    shots.cards.write("1", Comment(artifact=after.id, mark="conform"), DIRECTOR)
    shots.cards.write("1", Comment(artifact=before.id, mark="adjust"), DIRECTOR)
    [p] = versions(shots)[-1].proofs
    assert p.mark == "adjust"
    shots.cards.write("1", Comment(artifact=after.id, mark="conform"), DIRECTOR)
    [p] = versions(shots)[-1].proofs
    assert p.mark == "conform"


def test_a_batch_with_one_bad_line_leaves_the_journal_as_it_was(shots, tmp_path):
    a, b, _ = feedback_put(shots, tmp_path)
    before = shots.journal.page("card:1").model_dump()
    assert kind_of(
        lambda: shots.cards.write("1", Comments(comments=[Comment(artifact=a, mark="conform"), Comment(artifact=999, text="x")]), DIRECTOR)
    ) == (
        Kind.NOT_FOUND,
        "CAPTURE",
    )
    assert kind_of(
        lambda: shots.cards.write("1", Comments(comments=[Comment(artifact=a, mark="conform"), Comment(artifact=b)]), DIRECTOR)
    ) == (
        Kind.INVALID,
        "COMMENT",
    )
    assert shots.journal.page("card:1").model_dump() == before


def test_a_mark_is_the_directors_alone_and_a_refusal_leaves_the_journal(shots, tmp_path):
    a, b, _ = feedback_put(shots, tmp_path)
    before = shots.journal.page("card:1").model_dump()
    refusal = kind_of(
        lambda: shots.cards.write("1", Comments(comments=[Comment(artifact=a, text="ok"), Comment(artifact=b, mark="adjust")]), HANDLER)
    )
    assert refusal == (Kind.REFUSED, "NOT_YOURS")
    assert shots.journal.page("card:1").model_dump() == before
    assert shots.cards.write("1", Comment(artifact=a, text="Un mot"), HANDLER).count == 1  # a text stays open to it


def test_the_messages_of_a_refused_comment_say_appreciation_never_verdict_or_validate(shots, tmp_path):
    a, *_ = feedback_put(shots, tmp_path)
    seen = []
    for batch, who in (([Comment(artifact=a)], DIRECTOR), ([Comment(artifact=a, mark="conform")], HANDLER)):
        with pytest.raises(DomainError) as e:
            shots.cards.write("1", Comments(comments=batch), who)
        seen.append(e.value.why.lower())
    assert all("appréciation" in w for w in seen)
    assert not any(w in " ".join(seen) for w in ("verdict", "valid"))


def test_a_mark_holds_for_the_commit_of_its_capture_alone(shots, tmp_path):
    [a, *_] = feedback_put(shots, tmp_path)
    shots.cards.write("1", Comment(artifact=a, mark="conform"), DIRECTOR)
    put(shots, tmp_path, shot("a.png", config="device=mobile,theme=dark"), commit="bbbbbbb")
    first, second = versions(shots)
    assert (first.conform, second.conform, second.adjust) == (1, 0, 0)
    assert [p.mark for p in second.proofs] == [None]


def test_a_mark_moves_neither_the_card_nor_the_decision_of_its_version(shots, tmp_path):
    [a, *_] = feedback_put(shots, tmp_path)
    before = shots.cards.get("1")
    shots.cards.write("1", Comment(artifact=a, mark="adjust"), DIRECTOR)
    after = shots.cards.get("1")
    assert after.card.state == before.card.state
    assert versions(shots)[-1].decision is None


def test_the_last_mark_counts_whichever_side_it_was_given_on(shots, tmp_path):
    before, _ = put(shots, tmp_path, shot("v.png", side="before", ref="v5") + shot("a.png"), ["v.png", "a.png"])
    shots.cards.write("1", Comment(artifact=before.id, mark="conform"), DIRECTOR)
    [p] = versions(shots)[-1].proofs
    assert p.mark == "conform" and versions(shots)[-1].conform == 1


# ---- questionnaires: the count of a type's questions, and the closing word of a batch of answers


def test_a_type_counts_the_questions_asked_and_those_answered_a_free_answer_included(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", BRANCH)
    count = lambda: (shelves(auto)["questions"].questions, shelves(auto)["questions"].answered)  # noqa: E731
    assert count() == (2, 0)  # `why` follows `drop`: not asked yet
    auto.cards.write("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR)
    assert count() == (2, 1)
    auto.cards.write("1", Answer(artifact=q.id, question="default", note="Le mien."), DIRECTOR)
    assert count() == (2, 2)
    auto.cards.write("1", Answer(artifact=q.id, question="mobile", option="drop"), DIRECTOR)
    assert count() == (3, 2)  # `why` is asked now, and open


def test_a_closing_word_is_a_line_of_its_own_and_ends_the_one_message_to_the_handler(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    sent = [Answer(artifact=q.id, question="mobile", option="keep"), Answer(artifact=q.id, question="default", note="Le mien.")]
    before = len(auto.sessions.get("card-1").messages)
    told = auto.cards.write("1", Answers(answers=sent, closing="  Merci, allez-y.  "), DIRECTOR)
    assert told.count == 2
    assert [(e.kind, e.text) for e in auto.cards.get("1").journal[-3:]] == [
        ("reply", "Sur mobile, garder la colonne Activité ? : La garder"),
        ("reply", "Quel tri par défaut ? : Le mien."),
        ("closing", "Merci, allez-y."),
    ]
    messages = auto.sessions.get("card-1").messages
    assert len(messages) == before + 1 and "\nMessage du Directeur : Merci, allez-y." in messages[-1].body


def test_a_blank_closing_word_writes_nothing_and_a_refused_batch_keeps_it_out(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    auto.cards.write("1", Answers(answers=[Answer(artifact=q.id, question="mobile", option="keep")], closing="  \n"), DIRECTOR)
    assert auto.cards.get("1").journal[-1].kind == "reply"
    assert "Message du Directeur" not in auto.sessions.get("card-1").messages[-1].body
    bad = [Answer(artifact=q.id, question="mobile", option="z")]
    assert kind_of(lambda: auto.cards.write("1", Answers(answers=bad, closing="Un mot"), DIRECTOR)) == (Kind.INVALID, "OPTION")
    assert [e.kind for e in auto.cards.get("1").journal].count("closing") == 0


def test_a_config_is_refused_whole_with_what_is_allowed_and_whole_or_nothing(shots, tmp_path):

    def why(manifest):
        with pytest.raises(DomainError) as e:
            put(shots, tmp_path, manifest, ["a.png", "b.png"])
        assert (e.value.kind, e.value.code) == (Kind.INVALID, "CONFIG")
        return e.value.why

    assert "device (mobile, desktop)" in why(shot("a.png", config="theme=dark") + shot("b.png", key="b"))
    assert "tablet" in why(shot("a.png", config="device=tablet,theme=dark") + shot("b.png", key="b"))
    assert "size" in why(shot("a.png", config="device=mobile,theme=dark,size=big") + shot("b.png", key="b"))
    ok, other = shot("a.png", config="theme=dark,device=mobile"), shot("b.png", key="b", config="device=mobile")
    assert "theme" in why(ok + other)  # one good, one short: nothing is kept
    assert shots.cards.get("1").artifacts == []


def test_a_config_is_refused_when_the_board_declares_no_axis(world, tmp_path):
    world.define("self", SHOTS.replace('axes = { device = ["mobile", "desktop"], theme = ["dark", "light"] }\n', ""))
    world.cards.create(NewCard(title="Le tri", board="self"))
    with pytest.raises(DomainError) as e:
        put(world, tmp_path, shot("a.png", config="device=mobile"))
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "CONFIG") and "aucun axe" in e.value.why
    assert [x.config for x in put(world, tmp_path, shot("a.png"))] == [""]


def test_an_artifact_says_whether_its_author_is_a_session_the_director_or_the_engine(auto, tmp_path):
    for who, name in ((HANDLER, "a.png"), (DIRECTOR, "b.png"), (Caller("engine"), "c.png")):
        f = tmp_path / name
        f.write_text("x")
        auto.cards.deposits.deposit("1", "demo", [f], who)
    made = [a for v in shelves(auto)["demo"].versions for a in v.deposits]
    assert [(a.actor, a.actor_kind) for a in made] == [("id-0001", "session"), ("director", "director"), ("engine", "engine")]


# ---- the measure (ADR 0072)

METRICS = ["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"]


def test_a_card_never_measured_has_no_measure_rather_than_eight_absent_rows(world):
    world.define("auto", SELF)
    n = world.cards.create(NewCard(title="Une", board="auto")).id
    assert world.cards.get(str(n)).measure is None  # « pas encore mesurée »: no row at all


def test_a_measured_card_fills_the_lines_and_concentration_metrics_and_leaves_the_six_others_absent(world):
    world.define("auto", SELF)
    n = world.cards.create(NewCard(title="Une", board="auto")).id
    world.cards.write(str(n), Measure(tree_of(card_branch(world, n))))
    rows = {r.metric: r for r in world.cards.get(str(n)).measure.rows}
    assert list(rows) == METRICS
    figures = lambda r: {f.name: f.value for f in r}  # noqa: E731
    assert figures(rows["lines"].card) == {"source_added": 3, "source_removed": 1, "test_added": 0, "test_removed": 0}
    assert figures(rows["lines"].repo) == {
        "source": 5,
        "test": 0,
        "ratio": 0.0,
    }  # no test: the ratio is 0, a measure (absent only with no source to divide by)
    assert figures(rows["concentration"].repo) == {"source_p95": 3, "source_top5": 0.6}  # 3 and 2 lines; no test file: absent
    assert figures(rows["concentration"].card) == {"source_grown": 0} and rows["concentration"].files == []
    assert all(rows[m].card is None and rows[m].repo is None for m in METRICS[2:])


def test_the_page_says_when_on_which_commit_by_which_suite_and_against_which_card_its_measure_was_taken(world):
    world.define("auto", SELF + '[[states]]\nid = "done"\nend = "success"\n')
    ref = world.cards.create(NewCard(title="Avant", board="auto")).id
    repo = card_branch(world, ref)
    world.cards.write(str(ref), Measure(tree_of(repo)))
    world.at = "2026-11-01T12:00:00Z"
    world.cards.set(str(ref), Change.to_state("done"))
    n = world.cards.create(NewCard(title="Une", board="auto")).id
    repo = card_branch(world, n)
    world.cards.write(str(n), Measure(tree_of(repo)))
    (repo / "c_test.py").write_text("t\nt\n")
    git(repo, "add", "-A")  # a file not tracked is not counted
    world.at = "2026-11-02T08:30:00Z"
    tree = tree_of(repo)
    world.cards.write(str(n), Measure(tree, suite="fast"))
    got = world.cards.get(str(n)).measure
    assert (got.at, got.commit, got.dirty, got.suite, got.reference) == ("2026-11-02T08:30:00Z", tree.commit[:7], True, "fast", ref)
    rows = {r.metric: r for r in got.rows}
    assert {f.name: f.value for f in rows["lines"].repo} == {"source": 5, "test": 2, "ratio": 0.4}


def test_the_gates_of_a_card_say_what_its_handler_owes_while_it_runs(auto, tmp_path):
    page = auto.cards.get("1")
    assert page.activity.word == "running"  # the handler's run is open: no `waits_on` says what it owes, the gates do
    (gate,) = page.gates
    assert (gate.state, gate.label, gate.open) == ("build", "Construction", False)
    assert [(h.who, h.what) for h in gate.holds] == [("handler", "déposer « Le cadrage »")]
    deposit(auto, "framing", tmp_path, "framing.md")
    (gate,) = auto.cards.get("1").gates
    assert [(h.who, h.what) for h in gate.holds] == [("director", "verdict « Verdict de cadrage »")]
