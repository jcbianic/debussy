"""The grammar of a board's file and its rules, pure: `parse` reads it whole or refuses the first mistake with its place, `admit` says
whether a card may enter a state, `moves` asks it of every state."""

import pytest

from debussy.board import model as m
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
    ],
)
def test_a_mistake_is_refused_with_its_place(text, where):
    assert where in refused(text)


# ---- admit, moves


@pytest.mark.parametrize(
    "when",
    [
        '{ artifact = "diff" }',
        '{ verdict = "go", by = "director" }',
        '{ children = "a" }',
        '{ event = "state" }',
        '{ all = [{ event = "created" }] }',
        '[{ event = "created" }]',
    ],
)
def test_a_condition_of_entry_is_refused_until_a_card_carries_what_it_would_read(when):
    why = refused(minimal(states=f'[[states]]\nid = "a"\n[[states]]\nid = "b"\nwhen = {when}\n'))
    assert why.startswith("states[1].when : pas de condition d'entrée") and "seul `from`" in why


def test_a_card_enters_a_declared_state_from_where_the_board_allows():
    d = m.parse(FULL)
    m.admit(d, "todo", "doing")
    m.admit(d, "doing", "todo")  # no `from`: from anywhere
    m.admit(d, "doing", "review")
    m.admit(d, "review", "done")


@pytest.mark.parametrize(
    ("state", "to", "code", "why"),
    [
        ("todo", "shipped", "STATE", "le board « Livraison » n'a pas d'état 'shipped' : todo, doing, review, done"),
        ("todo", "review", "FROM", "on n'entre dans review que depuis doing, pas depuis todo"),
    ],
)
def test_a_card_is_refused_with_the_reason(state, to, code, why):
    with pytest.raises(DomainError) as e:
        m.admit(m.parse(FULL), state, to)
    assert e.value.kind == (Kind.INVALID if code == "STATE" else Kind.REFUSED) and e.value.code == code and why in e.value.why


def test_a_stray_card_may_move_to_any_state_of_its_board_whatever_its_from():
    d = m.parse(FULL)  # `review` is entered only from doing, `done` only from review
    m.admit(d, "gone", "review")
    m.admit(d, "", "done")
    with pytest.raises(DomainError) as e:
        m.admit(d, "todo", "done")  # a state of the board: its `from` holds
    assert e.value.why == "on n'entre dans done que depuis review, pas depuis todo"
    with pytest.raises(DomainError) as e:
        m.admit(d, "gone", "shipped")  # but only to a state of its board
    assert e.value.code == "STATE"


def test_a_state_entered_from_nowhere_says_so():
    d = m.parse(minimal(states='[[states]]\nid = "a"\n[[states]]\nid = "b"\nfrom = []\n'))
    with pytest.raises(DomainError) as e:
        m.admit(d, "a", "b")
    assert "que depuis aucun état" in e.value.why


def test_the_moves_are_every_other_state_with_admits_refusal():
    d = m.parse(FULL)
    assert [(s.id, why) for s, why in m.moves(d, "doing")] == [
        ("todo", ""),
        ("review", ""),
        ("done", "on n'entre dans done que depuis review, pas depuis doing"),
    ]
    assert [(s.id, why) for s, why in m.moves(d, "gone")] == [("todo", ""), ("doing", ""), ("review", ""), ("done", "")]  # a stray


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
