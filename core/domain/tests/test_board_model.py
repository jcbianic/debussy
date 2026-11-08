"""The grammar of a board's file and its rules, pure: `parse` reads it whole or refuses the first mistake with its place, `admit` says
whether a card may enter a state, `holds` and `describe` judge and say a condition."""

import pytest

from debussy.board import model as m
from debussy.board.model import AllOf, AnyOf, Artifact, Children, Event, Facts, Verdict
from debussy.kernel.errors import DomainError, Kind

FULL = """
[board]
name = "Livraison"
description = "Du cadrage à la livraison."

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
when = { artifact = "diff" }

[[states]]
id = "done"
from = ["review"]
when = [{ verdict = "go", by = "director" }, { any = [{ artifact = "proof" }, { children = "done" }] }]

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


def refused(text):
    with pytest.raises(DomainError) as e:
        m.parse(text)
    assert e.value.kind == Kind.INVALID and e.value.code == "DEFINITION"
    return e.value.why


def minimal(extra="", states='[[states]]\nid = "todo"\n'):
    return f'[board]\nname = "B"\n{states}{extra}'


# ---- parse


def test_a_full_board_is_read_whole():
    d = m.parse(FULL)
    assert (d.name, d.description, d.start) == ("Livraison", "Du cadrage à la livraison.", "doing")
    assert [(s.id, s.label) for s in d.states] == [("todo", "À faire"), ("doing", "En cours"), ("review", "review"), ("done", "done")]
    todo, doing, review, done = d.states
    assert todo.sources is None and doing.sources == ("todo", "review") and d.state("review") is review
    assert review.when == Artifact("diff")
    assert done.when == AllOf((Verdict("go", "director"), AnyOf((Artifact("proof"), Children("done")))))
    assert [(c.id, c.states) for c in d.columns] == [("backlog", ("todo",)), ("work", ("doing", "review", "done"))]
    assert [(a.id, a.label) for a in d.artifacts] == [("diff", "Le changement"), ("proof", "proof")]
    assert (d.master.model, d.master.instructions) == ("opus", "Veille sur la livraison.")
    assert d.state("nowhere") is None


def test_the_least_board_is_a_name_and_a_state_and_its_columns_are_its_states():
    d = m.parse(minimal(states='[[states]]\nid = "a"\n[[states]]\nid = "b"\nlabel = "Bé"\n'))
    assert d.start == "a" and [(c.id, c.label, c.states) for c in d.columns] == [("a", "a", ("a",)), ("b", "Bé", ("b",))]
    assert d.master == m.Master() and d.artifacts == () and d.repository == ""


def test_a_board_may_name_its_repository():
    assert m.parse('[board]\nname = "B"\nrepository = "acme/site.v2"\n[[states]]\nid = "a"\n').repository == "acme/site.v2"
    assert m.checked_repository(" acme/site ") == "acme/site" and m.checked_repository("") == ""
    with pytest.raises(DomainError) as e:
        m.checked_repository("acme")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "REPOSITORY")


def test_the_starter_is_a_valid_board_with_its_name():
    d = m.parse(m.starter('Mon "board"'))
    assert d.name == 'Mon "board"' and [s.id for s in d.states] == ["todo", "doing", "done"] and d.master.instructions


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
        (minimal(states='[[states]]\nid = "a"\nwhen = { artifact = "diff" }\n'), "'diff' n'est pas un type d'artefact"),
        (minimal(states='[[states]]\nid = "a"\nwhen = { color = "red" }\n'), "une condition est une de"),
        (minimal(states='[[states]]\nid = "a"\nwhen = { event = "x", children = "a" }\n'), "une condition est une de"),
        (minimal(states='[[states]]\nid = "a"\nwhen = { event = "x", by = "director" }\n'), "states[0].when.by : clé inconnue"),
        (minimal(states='[[states]]\nid = "a"\nwhen = { verdict = "go", by = "boss" }\n'), "un auteur : director, session, engine"),
        (minimal(states='[[states]]\nid = "a"\nwhen = { children = "z" }\n'), "'z' n'est pas un état du board"),
        (minimal(states='[[states]]\nid = "a"\nwhen = { all = [] }\n'), "states[0].when.all : au moins une condition"),
        (minimal(states='[[states]]\nid = "a"\nwhen = "toujours"\n'), "states[0].when : une table est attendue"),
        (minimal('[[columns]]\nid = "c"\nstates = ["todo", "todo"]\n'), "todo est déjà dans la colonne c"),
        (minimal('[[columns]]\nid = "c"\nstates = []\n'), "todo n'est dans aucune"),
        (minimal('[[columns]]\nid = "c"\nstates = ["todo"]\n[[columns]]\nid = "c"\nstates = []\n'), "c est déclaré deux fois"),
        (minimal('[[artifacts]]\nid = "d"\n[[artifacts]]\nid = "d"\n'), "artifacts : d est déclaré deux fois"),
        (minimal("[master]\nmodel = 4\n"), "master.model : un texte est attendu"),
        (minimal('[master]\nprompt = "x"\n'), "master.prompt : clé inconnue"),
        ('master = "x"\n' + minimal(), "master : une table est attendue"),
        ('[board]\nname = "deux\\nlignes"\n[[states]]\nid = "a"\n', "board.name : une ligne"),
        ('[board]\nname = "B"\nrepository = "site"\n[[states]]\nid = "a"\n', "board.repository : un dépôt, owner/name"),
        ('swimlanes = 2\n[board]\nname = "B"\n[[states]]\nid = "a"\n', "swimlanes : clé inconnue"),
    ],
)
def test_a_mistake_is_refused_with_its_place(text, where):
    assert where in refused(text)


# ---- admit, holds, describe


def test_a_card_enters_a_declared_state_from_where_the_board_allows_when_its_conditions_hold():
    d = m.parse(FULL)
    m.admit(d, Facts(state="todo"), "doing")
    m.admit(d, Facts(state=""), "todo")  # no `from`: from anywhere, even no state
    m.admit(d, Facts(state="doing", artifacts=frozenset({"diff"})), "review")
    m.admit(d, Facts(state="review", verdicts=frozenset({("go", "director")}), children=("done", "done")), "done")


@pytest.mark.parametrize(
    ("facts", "to", "code", "why"),
    [
        (Facts(state="todo"), "shipped", "STATE", "le board « Livraison » n'a pas d'état 'shipped' : todo, doing, review, done"),
        (Facts(state="todo"), "review", "FROM", "on n'entre dans review que depuis doing, pas depuis todo"),
        (Facts(state=""), "review", "FROM", "pas depuis sans état"),
        (Facts(state="doing"), "review", "CONDITION", "pour entrer dans review, il faut un artefact « diff »"),
        (
            Facts(state="review", verdicts=frozenset({("go", "session")}), artifacts=frozenset({"proof"})),
            "done",
            "CONDITION",
            "il faut un verdict go (director) et (un artefact « proof » ou toutes les cartes enfants à done)",
        ),
        (Facts(state="review", verdicts=frozenset({("go", "director")}), children=("doing",)), "done", "CONDITION", "il faut"),
    ],
)
def test_a_card_is_refused_with_the_reason(facts, to, code, why):
    with pytest.raises(DomainError) as e:
        m.admit(m.parse(FULL), facts, to)
    assert e.value.kind == Kind.INVALID and e.value.code == code and why in e.value.why


def test_a_state_entered_from_nowhere_says_so():
    d = m.parse(minimal(states='[[states]]\nid = "a"\n[[states]]\nid = "b"\nfrom = []\n'))
    with pytest.raises(DomainError) as e:
        m.admit(d, Facts(state="a"), "b")
    assert "que depuis aucun état" in e.value.why


def test_the_four_forms_and_their_combinations():
    f = Facts(events=frozenset({"note"}), artifacts=frozenset({"diff"}), verdicts=frozenset({("go", "director")}))
    assert m.holds(Event("note"), f) and not m.holds(Event("ask"), f)
    assert m.holds(Verdict("go"), f) and m.holds(Verdict("go", "director"), f) and not m.holds(Verdict("go", "session"), f)
    assert m.holds(Children("done"), f)  # no child: every child is done
    assert not m.holds(Children("done"), Facts(children=("done", "doing")))
    assert m.holds(AnyOf((Event("ask"), Artifact("diff"))), f) and not m.holds(AllOf((Event("ask"), Artifact("diff"))), f)
    assert m.describe(AllOf((Event("note"),))) == "une ligne « note » au journal"
    assert m.describe(AnyOf((Verdict("go"), AllOf((Artifact("a"), Children("x")))))) == (
        "un verdict go ou (un artefact « a » et toutes les cartes enfants à x)"
    )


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
    assert "- `doing` En cours (une carte y naît) ; depuis todo, review" in text and "il faut un artefact « diff »" in text
    assert "debussy card list --board livraison" in text and "Du cadrage à la livraison." in text
    assert m.brief("b", m.parse(minimal())).startswith(m.INSTRUCTIONS)
