"""The grammar of a board's file and its rules, pure: `parse` reads it whole or refuses the first mistake with its place; `birth` says
the type and the state a new card is born in, `admit` whether a card of a type may enter a state, `moves` asks it of every state;
`retype` whether a card may change type, `retypes` asks it of every type; `outcome` where a card at a state stands."""

import pytest

from debussy.board import model as m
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
from = ["todo", "review"]

[[states]]
id = "review"
from = ["doing"]

[[states]]
id = "done"
from = ["review"]
outcome = "success"

[[states]]
id = "dropped"
outcome = "failure"

[[columns]]
id = "backlog"
label = "Réserve"
states = ["todo"]

[[columns]]
id = "work"
label = "Travail"
states = ["doing", "review", "done", "dropped"]

[[types]]
id = "evolution"
label = "Évolution"
description = "Un changement relu."
states = ["todo", "doing", "review", "done", "dropped"]

[[types]]
id = "analyse"
states = ["todo", "doing", "done", "dropped"]
from = { done = ["doing"] }

[[types]]
id = "suite"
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


TWO = '[[states]]\nid = "a"\n[[states]]\nid = "b"\noutcome = "success"\n'  # a board's states with a success, for its types


def typed(*types, states=TWO):
    """A board with `states` and these `[[types]]` entries, each its body."""
    return minimal("".join(f"[[types]]\n{t}" for t in types), states=states)


# ---- parse


def test_a_full_board_is_read_whole():
    d = m.parse(FULL)
    assert (d.name, d.description) == ("Livraison", "Du cadrage à la livraison.")
    assert [(s.id, s.label) for s in d.states][:3] == [("todo", "À faire"), ("doing", "En cours"), ("review", "review")]
    todo, doing, review, done, _ = d.states
    assert todo.sources is None and doing.sources == ("todo", "review") and d.state("review") is review
    assert review.sources == ("doing",) and done.sources == ("review",)
    assert [s.outcome for s in d.states] == ["", "", "", "success", "failure"]
    assert [(c.id, c.states) for c in d.columns] == [("backlog", ("todo",)), ("work", ("doing", "review", "done", "dropped"))]
    evolution, analyse, suite = d.types
    assert (evolution.id, evolution.label, evolution.description, evolution.birth) == (
        "evolution",
        "Évolution",
        "Un changement relu.",
        "todo",
    )
    assert (analyse.label, analyse.states, analyse.sources) == ("analyse", ("todo", "doing", "done", "dropped"), (("done", ("doing",)),))
    assert suite.birth == "doing" and d.card_type("suite") is suite and d.card_type("x") is None and d.births() == {"todo", "doing"}
    assert [(a.id, a.label) for a in d.artifacts] == [("diff", "Le changement"), ("proof", "proof")]
    assert (d.master.model, d.master.instructions) == ("opus", "Veille sur la livraison.")
    assert d.state("nowhere") is None


def test_the_least_board_is_a_name_and_a_state_and_its_columns_are_its_states():
    d = m.parse(minimal(states='[[states]]\nid = "a"\n[[states]]\nid = "b"\nlabel = "Bé"\n'))
    assert [(c.id, c.label, c.states) for c in d.columns] == [("a", "a", ("a",)), ("b", "Bé", ("b",))]
    assert d.master == m.Master() and d.artifacts == () and d.repository == "" and d.types == ()


def test_a_board_may_name_its_repository():
    assert m.parse('[board]\nname = "B"\nrepository = "acme/site.v2"\n[[states]]\nid = "a"\n').repository == "acme/site.v2"
    assert m.checked_repository(" acme/site ") == "acme/site" and m.checked_repository("") == ""
    with pytest.raises(DomainError) as e:
        m.checked_repository("acme")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "REPOSITORY")


def test_the_starter_is_a_valid_board_with_its_name():
    d = m.parse(m.starter('Mon "board"'))
    assert d.name == 'Mon "board"' and [s.id for s in d.states] == ["todo", "doing", "done"] and d.master.instructions
    assert [(t.id, t.states) for t in d.types] == [("carte", ("todo", "doing", "done"))] and m.outcome(d, "done") == "success"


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
        (minimal(states='[[states]]\nid = "a"\nstart = true\n'), "states[0].start : start n'existe plus"),
        (minimal(states='[[states]]\nid = "a"\noutcome = "done"\n'), 'states[0].outcome : "success" ou "failure", pas \'done\''),
        (minimal(states='[[states]]\nid = "a"\noutcome = ""\n'), 'states[0].outcome : "success" ou "failure"'),
        (typed('id = "t"\nstates = []\n'), "types[0].states : un type passe par au moins un état"),
        (typed('id = "t"\nstates = ["a", "x"]\n'), "types[0].states : 'x' n'est pas un état du board"),
        (typed('id = "t"\nstates = ["b", "a"]\n'), "types[0].states : un chemin suit l'ordre du board : a, b"),
        (typed('id = "t"\nstates = ["a", "a", "b"]\n'), "types[0].states : a est déclaré deux fois"),
        (typed('id = "t"\nstates = ["a"]\n'), "types[0].states : son chemin n'a pas d'état de succès"),
        (typed('id = "t"\nstates = ["a", "b"]\n', 'id = "t"\nstates = ["b"]\n'), "types : t est déclaré deux fois"),
        (typed('id = "Deux"\nstates = ["b"]\n'), "types[0].id : un mot"),
        (typed('id = "t"\nstates = ["b"]\ncolor = 1\n'), "types[0].color : clé inconnue"),
        (typed('id = "t"\nstates = ["a", "b"]\nfrom = { c = ["a"] }\n'), "types[0].from.c : 'c' n'est pas un état de son chemin"),
        (typed('id = "t"\nstates = ["b"]\nfrom = { b = ["a"] }\n'), "types[0].from.b : 'a' n'est pas un état de son chemin"),
        (typed('id = "t"\nstates = ["a", "b"]\nfrom = { b = [] }\n'), "b est inatteignable depuis a, où une carte t naît : le from du"),
        (typed('id = "t"\nstates = ["b"]\n'), "states : a n'est dans le chemin d'aucun type"),
        (
            typed('id = "t"\nstates = ["a", "c"]\n', states=TWO + '[[states]]\nid = "c"\nfrom = ["b"]\noutcome = "success"\n'),
            "types[0].states : c est inatteignable depuis a, où une carte t naît : le from du board, réduit au chemin, est vide",
        ),
        (
            typed(
                'id = "t"\nstates = ["a", "b", "c"]\n',
                states='[[states]]\nid = "a"\n[[states]]\nid = "b"\nfrom = ["c"]\n[[states]]\nid = "c"\nfrom = ["b"]\noutcome = "success"\n',
            ),
            "types[0].states : b est inatteignable depuis a, où une carte t naît : rien n'y mène",
        ),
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


def test_a_new_card_is_of_the_type_named_or_else_the_first_and_born_at_its_paths_first_state():
    d = m.parse(FULL)
    assert [(t.id, state) for t, state in (m.birth(d), m.birth(d, "suite"))] == [("evolution", "todo"), ("suite", "doing")]
    with pytest.raises(DomainError) as e:
        m.birth(d, "bug")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "TYPE") and "pas de type 'bug' : evolution, analyse, suite" in e.value.why


def test_a_board_without_a_type_takes_no_card():
    with pytest.raises(DomainError) as e:
        m.birth(m.parse(minimal()))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "NO_TYPE") and "pas encore de type de carte : créez-en un" in e.value.why


def test_a_card_enters_a_state_of_its_path_from_where_its_type_or_else_the_board_allows():
    d = m.parse(FULL)
    m.admit(d, "evolution", "todo", "doing")
    m.admit(d, "evolution", "doing", "todo")  # no `from`: from anywhere
    m.admit(d, "evolution", "review", "done")
    m.admit(d, "analyse", "doing", "done")  # its own `from` replaces the board's
    m.admit(d, "suite", "review", "doing")  # the board's `from` (todo, review), kept to its path


@pytest.mark.parametrize(
    ("type", "state", "to", "code", "why"),
    [
        ("evolution", "todo", "shipped", "STATE", "le board « Livraison » n'a pas d'état 'shipped' : todo, doing, review, done, dropped"),
        ("evolution", "todo", "review", "FROM", "on n'entre dans review que depuis doing, pas depuis todo"),
        ("evolution", "doing", "done", "FROM", "on n'entre dans done que depuis review, pas depuis doing"),
        ("analyse", "doing", "review", "PATH", "une carte analyse ne passe pas par review : son chemin est todo → doing → done → dropped"),
        ("analyse", "todo", "done", "FROM", "on n'entre dans done que depuis doing, pas depuis todo"),
        ("suite", "todo", "review", "FROM", "pas depuis todo ; hors de son chemin, une carte suite revient d'abord à doing"),
        ("", "todo", "review", "FROM", "on n'entre dans review que depuis doing, pas depuis todo"),
        ("gone", "", "done", "FROM", "on n'entre dans done que depuis review, pas depuis sans état"),
    ],
)
def test_a_card_is_refused_with_the_reason(type, state, to, code, why):
    with pytest.raises(DomainError) as e:
        m.admit(m.parse(FULL), type, state, to)
    assert e.value.kind == (Kind.INVALID if code == "STATE" else Kind.REFUSED) and e.value.code == code and why in e.value.why


def test_a_stray_card_may_always_go_back_to_where_its_type_is_born():
    d = m.parse(FULL)  # `doing`, where a `suite` is born, is entered (on its path) only from review
    m.admit(d, "suite", "todo", "doing")
    m.admit(d, "suite", "gone", "doing")
    with pytest.raises(DomainError):
        m.admit(d, "suite", "done", "doing")  # a state of its path: its `from` holds


def test_a_card_off_its_type_moves_by_the_board_alone():
    d = m.parse(FULL)
    m.admit(d, "", "doing", "review")  # off the `analyse` path, but the board allows it
    m.admit(d, "gone", "review", "done")


def test_a_state_entered_from_nowhere_says_so():
    d = m.parse(minimal(states='[[states]]\nid = "a"\n[[states]]\nid = "b"\nfrom = []\n'))
    with pytest.raises(DomainError) as e:
        m.admit(d, "", "a", "b")
    assert "que depuis aucun état" in e.value.why


def test_the_moves_are_every_other_state_with_admits_refusal():
    d = m.parse(FULL)
    assert [(s.id, why) for s, why in m.moves(d, "analyse", "doing")] == [
        ("todo", ""),
        ("review", "une carte analyse ne passe pas par review : son chemin est todo → doing → done → dropped"),
        ("done", ""),
        ("dropped", ""),
    ]
    off_path = "une carte suite ne passe pas par todo : son chemin est doing → review → done"
    assert [(s.id, why) for s, why in m.moves(d, "suite", "gone")][:2] == [("todo", off_path), ("doing", "")]  # back where it is born


def test_a_card_may_take_a_type_whose_path_holds_its_state():
    d = m.parse(FULL)
    assert m.retype(d, "evolution", "todo", "analyse").id == "analyse"
    assert m.retype(d, "", "review", "analyse").id == "analyse"  # off its type: any
    assert m.retype(d, "gone", "review", "analyse").id == "analyse"
    with pytest.raises(DomainError) as e:
        m.retype(d, "evolution", "review", "analyse")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "PATH")
    assert e.value.why == "une carte analyse ne passe pas par review : depuis review, une carte peut devenir suite"
    with pytest.raises(DomainError) as e:
        m.retype(d, "evolution", "todo", "bug")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "TYPE")


def test_the_retypes_are_every_other_type_with_retypes_refusal():
    d = m.parse(FULL)
    assert [(t.id, why) for t, why in m.retypes(d, "evolution", "todo")] == [
        ("analyse", ""),
        ("suite", "une carte suite ne passe pas par todo : depuis todo, une carte peut devenir analyse"),
    ]


def test_a_card_at_a_state_of_success_or_failure_has_finished():
    d = m.parse(FULL)
    assert [m.outcome(d, s) for s in ("todo", "done", "dropped", "gone")] == ["", "success", "failure", ""]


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
    assert "- `doing` En cours ; depuis todo, review" in text and "- `done` done (une carte y finit : success) ; depuis review" in text
    assert "- `analyse` analyse : todo → doing → done → dropped ; done depuis doing" in text and "  Un changement relu." in text
    assert "debussy card list --board livraison" in text and "Du cadrage à la livraison." in text
    assert m.brief("b", m.parse(minimal())).startswith(m.INSTRUCTIONS)
    assert "Pas encore de type de carte : aucune carte ne s'y pose." in m.brief("b", m.parse(minimal()))


def test_the_author_is_told_to_add_a_type_at_the_end_of_the_file():
    text = m.type_prompt("livraison", "analyse", "Analyse", "Une question, une réponse.")
    assert text.startswith("Le Directeur demande un nouveau type de carte pour le board `livraison` : `analyse` (« Analyse »)")
    assert "Une question, une réponse." in text and "[[types]]" in text and "à la fin de `boards/livraison.toml`" in text
    assert "debussy board check --file boards/livraison.toml" in text and 'git commit -m "board livraison : le type analyse"' in text
    assert "Un type « Analyse » : choisis son chemin" in m.type_prompt("b", "analyse", "Analyse", "")


def test_a_type_is_a_word():
    assert m.checked_type(" analyse ") == "analyse"
    with pytest.raises(DomainError) as e:
        m.checked_type("Deux mots")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "TYPE")
