"""What a card's page draws, through `Cards`: its course on its board's states, its artifacts by category and type with their versions,
the decisions it awaits (since when, on which deposits), how long the Director took; and its questionnaires, deposited, checked and
answered. On an in-memory ledger shared with `Sessions` and `Boards`."""

import pytest

from debussy.card import Answer, Decide, NewCard
from debussy.card import model as d
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

SELF = """
[board]
name = "Auto"

[[types]]
id = "work"
orchestrator = "card-orchestrator"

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
by = "director"
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
by = "director"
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

[roles.card-orchestrator]
instructions = "Fais avancer la carte."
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
options = [{ id = "activity", label = "Activité" }, { id = "created", label = "Création" }]
"""

ORCHESTRATOR = Caller("session", "id-0001")


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def auto(world):
    world.define("self", SELF)
    world.cards.create(NewCard(title="Le tri", board="self"))  # its orchestrator, id-0001
    return world


def deposit(w, type, tmp_path, name, body="x"):
    f = tmp_path / name
    f.write_text(body)
    return w.cards.deposit("1", type, f, ORCHESTRATOR)


def deposit_set(w, type, tmp_path, *names):
    fs = [tmp_path / n for n in names]
    for f in fs:
        f.write_text("x")
    return w.cards.deposit_set("1", type, fs, ORCHESTRATOR)


def decide(w, decision, option, note=""):
    return w.cards.decide("1", Decide(decision=decision, option=option, note=note), DIRECTOR)


def shelves(w):
    return {s.type: s for g in w.cards.get("1").groups for s in g.types}


# ---- the course


def test_the_course_is_each_state_of_the_board_with_the_cards_visits(auto, tmp_path):
    deposit(auto, "framing", tmp_path, "cadrage.md")
    decide(auto, "framing", "go")
    auto.cards.set_state("1", "build", ORCHESTRATOR)
    deposit(auto, "demo", tmp_path, "a.png")
    auto.cards.set_state("1", "validation", ORCHESTRATOR)
    decide(auto, "validation", "fix", "La colonne déborde.")
    auto.cards.set_state("1", "build", ORCHESTRATOR)
    c = auto.cards.get("1")
    assert [(s.state, s.label, s.status, len(s.visits)) for s in c.course] == [
        ("framing", "Cadrage", "visited", 1),
        ("build", "Construction", "current", 2),
        ("validation", "À valider", "visited", 1),
        ("delivered", "Livrée", "never", 0),
    ]
    build = c.course[1]
    assert build.visits[-1].left is None and build.visits[0].left == c.course[2].visits[0].entered
    assert all(s.seconds >= 0 for s in c.course) and c.course[-1].seconds == 0
    assert c.since == build.visits[-1].entered


def test_a_state_the_board_no_longer_declares_comes_after_its_states(world):
    c = world.cards.create(NewCard(title="Sans board", state="draft"))
    assert [(s.state, s.status) for s in world.cards.get(str(c.id)).course] == [("draft", "current")]


# ---- the artifacts, by category and type, with their versions


def test_the_artifacts_are_filed_by_category_then_type_every_type_its_board_declares(auto, tmp_path):
    deposit(auto, "demo", tmp_path, "a.png")
    groups = auto.cards.get("1").groups
    assert [(g.label, [(t.type, t.label, t.form, t.count) for t in g.types]) for g in groups] == [
        ("Cadrage", [("framing", "Le cadrage", "file", 0), ("questions", "Questions", "questionnaire", 0)]),
        ("Revue", [("demo", "La démo", "file", 1)]),
    ]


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
    assert framing.versions[1].deposits[0].actor_name == "card-1"  # a session by its name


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
    assert kind_of(lambda: auto.cards.deposit_set("1", "framing", [], ORCHESTRATOR)) == (Kind.INVALID, "FILE")
    assert shelves(auto)["framing"].versions == []


def test_what_a_card_awaits_says_since_when_and_on_which_deposits(auto, tmp_path):
    first = deposit(auto, "framing", tmp_path, "cadrage.md")
    [x] = auto.cards.get("1").awaited
    assert (x.id, x.label, x.since, [a.id for a in x.deposits]) == ("framing", "Verdict de cadrage", first.at, [first.id])
    assert x.waiting > 0 and [o.id for o in x.options] == ["go", "revise"]
    decide(auto, "framing", "go")
    c = auto.cards.get("1")
    assert c.awaited == [] and c.waited > 0  # the Director took that long


def test_a_decision_a_session_takes_is_no_wait_of_the_directors(world, tmp_path):
    world.define("self", SELF.replace('on = ["demo"]\nby = "director"', 'on = ["demo"]'))
    world.cards.create(NewCard(title="Le tri", board="self"))
    deposit(world, "demo", tmp_path, "a.png")
    world.cards.decide("1", Decide(decision="validation", option="ok"), ORCHESTRATOR)
    assert world.cards.get("1").waited == 0


# ---- questionnaires


def test_a_questionnaire_is_read_at_its_deposit_and_its_questions_are_answered(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    assert [x.id for x in q.questions] == ["mobile", "default"] and q.questions[0].recommend == "keep"
    assert shelves(auto)["questions"].open == 2
    told = auto.cards.answer("1", Answer(artifact=q.id, question="mobile", option="drop", note="Trop large."), DIRECTOR)
    assert (told.text, told.told) == ("Sur mobile, garder la colonne Activité ? : La retirer", "queued")
    assert auto.sessions.get("card-1").messages[-1].body.startswith("Réponse sur ta carte 1 « Le tri » : Sur mobile")
    auto.cards.answer("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR)  # the last answer counts
    auto.cards.answer("1", Answer(artifact=q.id, question="default", note="Celui de la page d'avant."), DIRECTOR)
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


def test_an_answer_the_orchestrator_gives_itself_is_not_told_to_it(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    assert auto.cards.answer("1", Answer(artifact=q.id, question="mobile", option="keep"), ORCHESTRATOR).told == ""


def test_an_answer_is_refused_with_why(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    f = deposit(auto, "framing", tmp_path, "cadrage.md")
    answer = lambda **kw: auto.cards.answer("1", Answer(**{"artifact": q.id, "question": "mobile", **kw}), DIRECTOR)  # noqa: E731
    assert kind_of(lambda: answer(artifact=f.id)) == (Kind.NOT_FOUND, "QUESTIONNAIRE")
    assert kind_of(lambda: answer(artifact=999)) == (Kind.NOT_FOUND, "QUESTIONNAIRE")
    assert kind_of(lambda: answer(question="ailleurs")) == (Kind.INVALID, "QUESTION")
    assert kind_of(lambda: answer(option="peut-etre")) == (Kind.INVALID, "OPTION")
    assert kind_of(lambda: answer(note="  ")) == (Kind.INVALID, "ANSWER")
    auto.cards.archive("1", DIRECTOR, "fini")
    assert kind_of(lambda: answer(option="keep")) == (Kind.REFUSED, "ARCHIVED")


def test_an_answer_with_no_orchestrator_to_tell_is_only_written(world, tmp_path):
    world.define("self", SELF.replace('orchestrator = "card-orchestrator"\n', ""))
    world.cards.create(NewCard(title="Le tri", board="self"))
    q = deposit(world, "questions", tmp_path, "questions.toml", QUESTIONS)
    assert world.cards.answer("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR).told == ""


def test_an_answer_whose_telling_is_refused_stays_written(auto, tmp_path):
    q = deposit(auto, "questions", tmp_path, "questions.toml", QUESTIONS)
    auto.paused = True
    told = auto.cards.answer("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR)
    assert told.told == "" and told.why and auto.cards.get("1").journal[-1].kind == "reply"


def test_a_malformed_questionnaire_is_refused_and_nothing_is_kept(auto, tmp_path):
    assert kind_of(lambda: deposit(auto, "questions", tmp_path, "q.toml", "pas = du toml = du tout")) == (Kind.INVALID, "QUESTIONNAIRE")
    assert kind_of(lambda: auto.cards.deposit("1", "questions", tmp_path / "absent.toml", ORCHESTRATOR)) == (Kind.NOT_FOUND, "FILE")
    (tmp_path / "bin.toml").write_bytes(b"\xff\xfe")
    assert kind_of(lambda: auto.cards.deposit("1", "questions", tmp_path / "bin.toml", ORCHESTRATOR)) == (Kind.INVALID, "FILE")
    assert auto.cards.get("1").artifacts == [] and not auto.media.exists()


@pytest.mark.parametrize(
    ("text", "where"),
    [
        ("titre = 'x'", "clé inconnue 'titre'"),
        ("questions = []", "au moins une question"),
        ("[[questions]]\nid = 'A'\ntext = 't'\noptions = [{id='a',label='A'},{id='b',label='B'}]", "questions[0].id"),
        ("[[questions]]\nid = 'a'\ntext = ''\noptions = [{id='a',label='A'},{id='b',label='B'}]", "questions[0].text"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'}]", "questions[0].options"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'},{id='b'}]", "questions[0].options[1]"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'},{id='a',label='B'}]", "même id"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'},{id='b',label='B'}]\nrecommend = 'c'", "recommend"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'},{id='b',label='B'}]\nwhy = 3", "questions[0].why"),
        ("[[questions]]\nid = 'a'\ntext = 't'\nvoir = 1\noptions = []", "questions[0].voir"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'},{id='b',label='B'}]\n" * 2, "a est posée deux fois"),
        ("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='a',label='A'},{id='b',label='B'}]\n" * 21, "20 questions au plus"),
    ],
)
def test_a_questionnaire_mistake_is_refused_with_its_place(text, where):
    with pytest.raises(DomainError) as e:
        d.questionnaire(text)
    assert e.value.code == "QUESTIONNAIRE" and where in e.value.why


def test_a_question_says_its_options_label():
    [q] = d.questionnaire("[[questions]]\nid = 'a'\ntext = 't'\noptions = [{id='x',label='X'},{id='y',label='Y'}]")
    assert (q.option("y"), q.option("z"), q.context, q.recommend) == ("Y", None, "", "")
