"""The grammar of a board's file and its rules, pure: `parse` reads it whole or refuses the first mistake with its place, `admit` says
whether a card may enter a state, `moves` asks it of every state, `allow` whether a decision may be taken, `awaited` which a card
awaits."""

import pytest

from debussy.board import model as m
from debussy.board.model import Facts
from debussy.kernel.errors import DomainError, Kind

FULL = """
[board]
name = "Livraison"
description = "Du brouillon à la livraison."

[[artifacts]]
id = "diff"
label = "Le changement"

[[artifacts]]
id = "proof"

[[states]]
id = "todo"
label = "À faire"

[[states]]
id = "doing"
label = "En cours"
start = true
from = ["todo", "review"]

[[states]]
id = "review"
from = ["doing"]

[[states]]
id = "done"
from = ["review"]

[[columns]]
id = "backlog"
label = "Réserve"
states = ["todo"]

[[columns]]
id = "work"
label = "Travail"
states = ["doing", "review", "done"]

[master]
model = "opus"
instructions = \"\"\"
Veille sur la livraison.
\"\"\"
"""

# A board with decisions: a card is framed, a decision on its framing lets it be built, a demo and its validation deliver it.
GATED = """
[board]
name = "Auto"

[[artifacts]]
id = "framing"
label = "Le cadrage"

[[artifacts]]
id = "demo"
label = "La démo"

[[decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
by = "director"
options = [
  { id = "go", label = "Go", green = true },
  { id = "revise", label = "Réviser le cadrage", note = true },
]

[[decisions]]
id = "validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]

[[states]]
id = "framing"

[[states]]
id = "build"
from = ["framing", "review"]
when = { decision = "framing" }

[[states]]
id = "review"
from = ["build"]
when = [{ artifact = "demo" }]

[[states]]
id = "delivered"
from = ["review"]
when = { decision = "validation" }

[orchestrator]
model = "sonnet"
instructions = "Fais avancer la carte."
"""


def refused(text):
    with pytest.raises(DomainError) as e:
        m.parse(text)
    assert e.value.kind == Kind.INVALID and e.value.code == "DEFINITION"
    return e.value.why


def minimal(extra="", states='[[states]]\nid = "todo"\n'):
    return f'[board]\nname = "B"\n{states}{extra}'


DECISION = '[[decisions]]\nid = "d"\noptions = [{options}]\n'


# ---- parse


def test_a_full_board_is_read_whole():
    d = m.parse(FULL)
    assert (d.name, d.description, d.start) == ("Livraison", "Du brouillon à la livraison.", "doing")
    assert [(s.id, s.label) for s in d.states] == [("todo", "À faire"), ("doing", "En cours"), ("review", "review"), ("done", "done")]
    todo, doing, review, done = d.states
    assert todo.sources is None and doing.sources == ("todo", "review") and d.state("review") is review
    assert review.sources == ("doing",) and done.sources == ("review",)
    assert [(c.id, c.states) for c in d.columns] == [("backlog", ("todo",)), ("work", ("doing", "review", "done"))]
    assert [(a.id, a.label) for a in d.artifacts] == [("diff", "Le changement"), ("proof", "proof")]
    assert (d.master.model, d.master.instructions) == ("opus", "Veille sur la livraison.")
    assert d.state("nowhere") is None


def test_the_least_board_is_a_name_and_a_state_and_its_columns_are_its_states():
    d = m.parse(minimal(states='[[states]]\nid = "a"\n[[states]]\nid = "b"\nlabel = "Bé"\n'))
    assert d.start == "a" and [(c.id, c.label, c.states) for c in d.columns] == [("a", "a", ("a",)), ("b", "Bé", ("b",))]
    assert d.master == m.Master() and d.artifacts == () and d.repository == ""
    assert d.decisions == () and d.orchestrator is None and d.states[0].when == ()
    assert d.activity == m.Activity(m.AWAITS, 0) and not d.states[0].end


def test_a_board_marks_its_end_states_and_weighs_its_cards_activity():
    d = m.parse(
        minimal(
            '[activity]\nfirst = "failed"\nlate = 60\n',
            states='[[states]]\nid = "a"\n[[states]]\nid = "done"\nend = true\n[[states]]\nid = "closed"\nend = true\n',
        )
    )
    assert [s.end for s in d.states] == [False, True, True]
    assert d.activity == m.Activity(first=m.FAILED, late=60)
    assert m.parse(minimal('[activity]\nfirst = "awaits"\n')).activity == m.Activity(m.AWAITS, 0)  # no threshold: never late


def test_a_board_declares_its_decisions_its_conditions_and_its_orchestrator():
    d = m.parse(GATED)
    framing, validation = d.decisions
    assert (framing.id, framing.label, framing.on, framing.by) == ("framing", "Verdict de cadrage", ("framing",), "director")
    assert framing.options == (m.Option("go", "Go", green=True), m.Option("revise", "Réviser le cadrage", note=True))
    assert (validation.label, validation.by, validation.option("fix"), validation.option("x")) == (
        "validation",
        "",
        m.Option("fix", "Corriger", note=True),
        None,
    )
    assert [s.when for s in d.states] == [(), (m.Decided("framing"),), (m.Deposited("demo"),), (m.Decided("validation"),)]
    assert d.orchestrator == m.Orchestrator("sonnet", "Fais avancer la carte.")
    assert d.decision("framing") is framing and d.decision("x") is None and d.artifact("demo") == m.ArtifactType("demo", "La démo")


def test_a_board_may_name_its_repository():
    assert m.parse('[board]\nname = "B"\nrepository = "acme/site.v2"\n[[states]]\nid = "a"\n').repository == "acme/site.v2"
    assert m.checked_repository(" acme/site ") == "acme/site" and m.checked_repository("") == ""
    with pytest.raises(DomainError) as e:
        m.checked_repository("acme")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "REPOSITORY")


def test_the_starter_is_a_valid_board_with_its_name():
    d = m.parse(m.starter('Mon "board"'))
    assert d.name == 'Mon "board"' and [s.id for s in d.states] == ["todo", "doing", "done"] and d.master.instructions
    assert [s.id for s in d.states if s.end] == ["done"]


@pytest.mark.parametrize(
    ("text", "where"),
    [
        ("name = ", "TOML illisible"),
        ('[[states]]\nid = "a"\n', "board : une table est attendue"),
        ('[board]\nname = ""\n[[states]]\nid = "a"\n', "board.name : un texte non vide"),
        ('[board]\nname = "B"\ncolor = "red"\n[[states]]\nid = "a"\n', "board.color : clé inconnue"),
        ('[board]\nname = "B"\n', "au moins un état"),
        (minimal(states='[states]\nid = "a"\n'), "states : une liste de tables"),
        (minimal(states='[[states]]\nid = "Deux Mots"\n'), "states[0].id : un mot"),
        (minimal(states='[[states]]\nid = "a"\n[[states]]\nid = "a"\n'), "a est déclaré deux fois"),
        (minimal(states='[[states]]\nid = "a"\nfrom = ["b"]\n'), "states[0].from : 'b' n'est pas un état du board"),
        (minimal(states='[[states]]\nid = "a"\nfrom = "b"\n'), "states[0].from : une liste est attendue"),
        (minimal(states='[[states]]\nid = "a"\nstart = "yes"\n'), "states[0].start : true ou false"),
        (minimal(states='[[states]]\nid = "a"\nstart = true\n[[states]]\nid = "b"\nstart = true\n'), "un seul état porte start"),
        (minimal(states='[[states]]\nid = "a"\nlabel = "x"\nkind = "y"\n'), "states[0].kind : clé inconnue"),
        (minimal(states='[[states]]\nid = "a"\nlabel = "' + "x" * 61 + '"\n'), "states[0].label : 60 caractères"),
        (minimal('[[columns]]\nid = "c"\nstates = ["todo", "todo"]\n'), "todo est déjà dans la colonne c"),
        (minimal('[[columns]]\nid = "c"\nstates = []\n'), "todo n'est dans aucune"),
        (minimal('[[columns]]\nid = "c"\nstates = ["todo"]\n[[columns]]\nid = "c"\nstates = []\n'), "c est déclaré deux fois"),
        (minimal('[[artifacts]]\nid = "d"\n[[artifacts]]\nid = "d"\n'), "artifacts : d est déclaré deux fois"),
        (minimal("[master]\nmodel = 4\n"), "master.model : un texte est attendu"),
        (minimal('[master]\nprompt = "x"\n'), "master.prompt : clé inconnue"),
        ('master = "x"\n' + minimal(), "master : une table est attendue"),
        ('[board]\nname = "deux\\nlignes"\n[[states]]\nid = "a"\n', "board.name : une ligne"),
        ('swimlanes = 2\n[board]\nname = "B"\n[[states]]\nid = "a"\n', "swimlanes : clé inconnue"),
        ('[board]\nname = "B"\nrepository = "site"\n[[states]]\nid = "a"\n', "board.repository : un dépôt, owner/name"),
        (minimal('[orchestrator]\nprompt = "x"\n'), "orchestrator.prompt : clé inconnue"),
        (minimal(DECISION.format(options='{ id = "go" }')), "decisions[0].options : au moins une option verte"),
        (minimal(DECISION.format(options='{ id = "go", green = "yes" }')), "decisions[0].options[0].green : true ou false"),
        (minimal(DECISION.format(options='{ id = "go", green = true }, { id = "go" }')), "options : go est déclaré deux fois"),
        (minimal(DECISION.format(options='{ id = "go", green = true, to = "x" }')), "options[0].to : clé inconnue"),
        (minimal(DECISION.format(options="") + 'on = ["diff"]\n'), "decisions[0].on : 'diff' n'est pas un type d'artefact"),
        (minimal(DECISION.format(options='{ id = "go", green = true }') + 'by = "session"\n'), "decisions[0].by : director, ou rien"),
        (minimal(DECISION.format(options='{ id = "go", green = true }') * 2), "decisions : d est déclaré deux fois"),
        (minimal(states='[[states]]\nid = "a"\nend = "yes"\n'), "states[0].end : true ou false"),
        ('activity = "x"\n' + minimal(), "activity : une table est attendue"),
        (minimal("[activity]\nshow = true\n"), "activity.show : clé inconnue"),
        (minimal('[activity]\nfirst = "running"\n'), "activity.first : awaits ou failed, pas 'running'"),
        (minimal("[activity]\nlate = 0\n"), "activity.late : des minutes, de 1 à 10080"),
        (minimal("[activity]\nlate = 10081\n"), "activity.late : des minutes"),
        (minimal('[activity]\nlate = "1h"\n'), "activity.late : des minutes"),
        (minimal("[activity]\nlate = true\n"), "activity.late : des minutes"),
    ],
)
def test_a_mistake_is_refused_with_its_place(text, where):
    assert where in refused(text)


# ---- conditions, admit, moves


@pytest.mark.parametrize(
    ("when", "where"),
    [
        ('{ verdict = "go", by = "director" }', "states[1].when : une condition est"),
        ('{ children = "a" }', "states[1].when : une condition est"),
        ('{ event = "state" }', "states[1].when : une condition est"),
        ('{ artifact = "diff", decision = "d" }', "states[1].when : une condition est"),
        ("[]", "states[1].when : au moins une condition"),
        ('{ artifact = "proof" }', "states[1].when.artifact : 'proof' n'est pas un type d'artefact"),
        ('[{ decision = "d" }]', "states[1].when[0].decision : 'd' n'est pas une décision du board"),
        ('"diff"', "states[1].when : une table est attendue"),
    ],
)
def test_a_condition_is_an_artifact_or_a_decision_the_board_declares(when, where):
    board = minimal('[[artifacts]]\nid = "diff"\n', states=f'[[states]]\nid = "a"\n[[states]]\nid = "b"\nwhen = {when}\n')
    assert where in refused(board)


def test_a_card_enters_a_declared_state_from_where_the_board_allows():
    d = m.parse(FULL)
    m.admit(d, Facts("todo"), "doing")
    m.admit(d, Facts("doing"), "todo")  # no `from`: from anywhere
    m.admit(d, Facts("doing"), "review")
    m.admit(d, Facts("review"), "done")


@pytest.mark.parametrize(
    ("state", "to", "code", "why"),
    [
        ("todo", "shipped", "STATE", "le board « Livraison » n'a pas d'état 'shipped' : todo, doing, review, done"),
        ("todo", "review", "FROM", "on n'entre dans review que depuis doing, pas depuis todo"),
    ],
)
def test_a_card_is_refused_with_the_reason(state, to, code, why):
    with pytest.raises(DomainError) as e:
        m.admit(m.parse(FULL), Facts(state), to)
    assert e.value.kind == (Kind.INVALID if code == "STATE" else Kind.REFUSED) and e.value.code == code and why in e.value.why


def test_a_stray_card_may_move_to_any_state_of_its_board_whatever_its_from():
    d = m.parse(FULL)  # `review` is entered only from doing, `done` only from review
    m.admit(d, Facts("gone"), "review")
    m.admit(d, Facts(""), "done")
    with pytest.raises(DomainError) as e:
        m.admit(d, Facts("todo"), "done")  # a state of the board: its `from` holds
    assert e.value.why == "on n'entre dans done que depuis review, pas depuis todo"
    with pytest.raises(DomainError) as e:
        m.admit(d, Facts("gone"), "shipped")  # but only to a state of its board
    assert e.value.code == "STATE"


def test_a_state_entered_from_nowhere_says_so():
    d = m.parse(minimal(states='[[states]]\nid = "a"\n[[states]]\nid = "b"\nfrom = []\n'))
    with pytest.raises(DomainError) as e:
        m.admit(d, Facts("a"), "b")
    assert "que depuis aucun état" in e.value.why


def test_the_moves_are_every_other_state_with_admits_refusal():
    d = m.parse(FULL)
    assert [(s.id, why) for s, why in m.moves(d, Facts("doing"))] == [
        ("todo", ""),
        ("review", ""),
        ("done", "on n'entre dans done que depuis review, pas depuis doing"),
    ]
    assert [(s.id, why) for s, why in m.moves(d, Facts("gone"))] == [("todo", ""), ("doing", ""), ("review", ""), ("done", "")]  # a stray


def framed(**decisions):
    """A card at `framing` whose framing was deposited at line 2, with the decisions given (option, line)."""
    return Facts("framing", {"framing": 2}, decisions)


def test_a_state_behind_a_decision_is_entered_once_the_decision_is_green_and_fresh():
    d = m.parse(GATED)
    with pytest.raises(DomainError) as e:
        m.admit(d, Facts("framing"), "build")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "CONDITION")
    assert e.value.why == "pour entrer dans build, il faut une décision verte « Verdict de cadrage »"
    m.admit(d, framed(framing=("go", 3)), "build")
    for stale in (framed(framing=("revise", 3)), framed(framing=("go", 1)), framed(framing=("gone", 3))):
        assert not m.green(d, "framing", stale)  # not green, taken before the last deposit, an option the board no longer has
    assert not m.green(d, "nothing", framed(nothing=("go", 3)))


def test_a_state_behind_an_artifact_is_entered_once_one_was_deposited():
    d = m.parse(GATED)
    assert [(s.id, why) for s, why in m.moves(d, Facts("build"))][1] == (
        "review",
        "pour entrer dans review, il faut un artefact « La démo »",
    )
    m.admit(d, Facts("build", {"demo": 5}), "review")


def test_a_card_awaits_the_decisions_a_state_it_may_come_to_asks_for_once_their_artifacts_are_there():
    d = m.parse(GATED)
    assert m.awaited(d, Facts("framing")) == ()  # no framing deposited yet
    assert [x.id for x in m.awaited(d, framed())] == ["framing"]
    assert m.awaited(d, framed(framing=("revise", 3))) == ()  # answered: the orchestrator's turn
    assert [x.id for x in m.awaited(d, framed(framing=("revise", 1)))] == ["framing"]  # a new framing since
    assert m.awaited(d, Facts("build", {"framing": 2, "demo": 4})) == ()  # validation is asked from review only
    assert [x.id for x in m.awaited(d, Facts("review", {"demo": 4}))] == ["validation"]


@pytest.mark.parametrize(
    ("facts", "decision", "option", "note", "director", "kind", "code", "why"),
    [
        (framed(), "shipping", "go", "", True, Kind.INVALID, "DECISION", "« Auto » n'a pas de décision 'shipping' : framing, validation"),
        (framed(), "framing", "maybe", "", True, Kind.INVALID, "OPTION", "« Verdict de cadrage » n'a pas d'option 'maybe' : go, revise"),
        (framed(), "framing", "revise", " ", True, Kind.INVALID, "NOTE", "« Réviser le cadrage » se prend avec une note"),
        (framed(), "framing", "go", "", False, Kind.REFUSED, "DIRECTOR_ONLY", "« Verdict de cadrage » est prise par le Directeur seul"),
        (Facts("framing"), "framing", "go", "", True, Kind.REFUSED, "NO_ARTIFACT", "se prend sur « Le cadrage » : pas encore déposé"),
    ],
)
def test_a_decision_is_refused_with_the_reason(facts, decision, option, note, director, kind, code, why):
    with pytest.raises(DomainError) as e:
        m.allow(m.parse(GATED), facts, decision, option, note, director)
    assert (e.value.kind, e.value.code) == (kind, code) and why in e.value.why


def test_a_decision_the_board_declares_is_allowed():
    d = m.parse(GATED)
    x, o = m.allow(d, framed(), "framing", "revise", "trop large", director=True)
    assert (x.id, o.id, o.green) == ("framing", "revise", False)
    x, o = m.allow(d, Facts("review", {"demo": 4}), "validation", "ok", "", director=False)  # no `by`: a session takes it too
    assert (x.label, o.label, o.green) == ("validation", "Validé", True)


def test_a_board_without_decisions_says_so():
    with pytest.raises(DomainError) as e:
        m.allow(m.parse(FULL), Facts("todo"), "x", "y", "", director=True)
    assert e.value.why.endswith(": aucune")


def test_an_id_is_a_word_for_a_file_and_an_owner():
    assert m.key("self") == "self" and m.checked_id("  livraison.v2 ") == "livraison.v2"
    for bad in ("", "Self", "a/b", "x" * 41, "-a"):
        with pytest.raises(DomainError) as e:
            m.key(bad)
        assert e.value.kind == Kind.NOT_FOUND
        with pytest.raises(DomainError) as e:
            m.checked_id(bad)
        assert e.value.kind == Kind.INVALID and e.value.code == "ID"


def test_the_master_is_briefed_on_its_board():
    text = m.brief("livraison", m.parse(FULL))
    assert text.startswith("Veille sur la livraison.") and "## Le board « Livraison » (`livraison`)" in text
    assert "- `doing` En cours (une carte y naît) ; depuis todo, review" in text and "il faut" not in text
    assert "debussy card list --board livraison" in text and "Du brouillon à la livraison." in text
    assert m.brief("b", m.parse(minimal())).startswith(m.INSTRUCTIONS)


def test_the_orchestrator_is_briefed_on_the_board_its_conditions_artifacts_and_decisions():
    text = m.orchestration("auto", m.parse(GATED))
    assert text.startswith("Fais avancer la carte.") and "## Le board « Auto » (`auto`)" in text
    assert "- `build` build ; depuis framing, review ; il faut une décision verte « Verdict de cadrage »" in text
    assert "- `demo` La démo" in text
    assert (
        "- `framing` Verdict de cadrage, sur Le cadrage, prise par le Directeur seul : `go` Go (verte), `revise` Réviser le cadrage (avec une note)"
        in text
    )
    assert "- `validation` validation, sur La démo, prise par le Directeur ou une session" in text
    assert "y a fini" not in text
    ended = m.orchestration("b", m.parse(minimal(states='[[states]]\nid = "a"\n[[states]]\nid = "done"\nend = true\n')))
    assert "- `done` done (une carte y a fini)" in ended and "- `a` a (une carte y naît)\n" in ended + "\n"
    assert m.orchestration("b", m.parse(minimal())).startswith(m.ORCHESTRATION)
