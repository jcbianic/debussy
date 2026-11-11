"""A board without a Board Master (`master = false`) and a board that takes the post model (`model = "poste"`, ADR 0051): the grammar
reads both, the model's definition is the core's, `Boards` refuses to speak to a master that is not there."""

import pytest

from debussy.board import NewType, grammar, poste
from debussy.kernel.errors import DomainError, Kind

ORDINARY = '[board]\nname = "Livraison"\n[[types]]\nid = "carte"\n[[states]]\nid = "todo"\n'


def refusal(text):
    with pytest.raises(DomainError) as e:
        grammar.parse(text, agents={})
    assert e.value.kind is Kind.INVALID and e.value.code == "DEFINITION"
    return e.value.why


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


# ---- master = false


def test_a_board_has_the_core_s_board_master_unless_its_file_says_it_has_none():
    assert grammar.parse(ORDINARY).master is not None
    x = grammar.parse(ORDINARY.replace('name = "Livraison"', 'name = "Livraison"\nmaster = false'))
    assert x.master is None
    assert "Board Master" not in [label for label, _ in x.posts()]


@pytest.mark.parametrize("value", ["true", "0", '""', "[]"])
def test_master_is_false_or_a_post_nothing_else(value):
    assert "board.master" in refusal(ORDINARY.replace('name = "Livraison"', f'name = "Livraison"\nmaster = {value}'))


def test_a_board_without_master_shows_none_and_refuses_to_be_spoken_to(world):
    b = world.define("seul", ORDINARY.replace('name = "Livraison"', 'name = "Seul"\nmaster = false'))
    assert b.master is None
    assert kind_of(lambda: world.boards.tell("seul", "bonjour")) == (Kind.REFUSED, "NO_MASTER")
    assert kind_of(lambda: world.boards.ask_type("seul", NewType(id="analyse"))) == (Kind.REFUSED, "NO_MASTER")
    assert world.boards.get("seul").master is None and world.boards.get("seul").conversations == []
    assert [p for p in world.boards.posts() if p.scope == "board:seul"] == []


def test_a_board_with_a_master_still_has_it_in_its_view_and_its_posts(world):
    b = world.define("livraison", ORDINARY)
    assert b.master is not None and b.master.function == "board-master"
    assert [p.post for p in world.boards.posts() if p.scope == "board:livraison"] == ["Board Master"]


# ---- model = "poste"


def test_the_stub_of_a_post_s_board_is_three_lines_and_reads_as_the_model():
    text = poste.stub("Requêtes du Board Master de livraison")
    assert len(text.splitlines()) == 3 and 'model = "poste"' in text
    x = grammar.parse(text, agents={})
    assert x.name == "Requêtes du Board Master de livraison" and x.master is None and x.repository == ""
    assert [s.id for s in x.cards.states] == ["cadrage", "en-cours", "fait", "sans-suite"]
    assert x.cards.start == "cadrage" and [t.id for t in x.cards.types] == ["requete"]
    assert x.cards.types[0].orchestrator is None and x.icon == "inbox"


def test_a_request_goes_one_step_at_a_time_and_ends_done_or_without_follow_up():
    x = grammar.parse(poste.stub("Requêtes"))
    s = {s.id: s for s in x.cards.states}
    assert {k: v.sources for k, v in s.items()} == {
        "cadrage": ("en-cours", "sans-suite"),
        "en-cours": ("cadrage", "fait"),
        "fait": ("en-cours",),
        "sans-suite": ("cadrage", "en-cours"),
    }
    assert (s["fait"].end, s["sans-suite"].end) == ("success", "failure") and s["fait"].fold and s["sans-suite"].fold
    assert not s["cadrage"].end and not s["en-cours"].end


def test_a_request_s_board_has_three_columns_the_last_holding_both_ends_as_two_states():
    x = grammar.parse(poste.stub("Requêtes"))
    assert [(c.id, c.states) for c in x.columns] == [
        ("cadrage", ("cadrage",)),
        ("en-cours", ("en-cours",)),
        ("termine", ("fait", "sans-suite")),
    ]
    assert [s.id for s in x.cards.states if s.end] == ["fait", "sans-suite"]  # still two states, two outcomes


def test_a_file_that_takes_the_model_may_still_say_its_name_description_icon_and_color():
    x = grammar.parse('[board]\nmodel = "poste"\nname = "Courrier"\ndescription = "Ce qu\'on lui demande"\nicon = "star"\ncolor = "teal"\n')
    assert (x.name, x.description, x.icon, x.color) == ("Courrier", "Ce qu'on lui demande", "star", "teal")
    assert x.master is None and len(x.cards.states) == 4


@pytest.mark.parametrize(
    ("extra", "key"),
    [
        ('\n[[states]]\nid = "x"\n', "states"),
        ('\n[[types]]\nid = "x"\n', "types"),
        ('\n[watch]\nmaster = "g"\nstalled = "30m"\n', "watch"),
        ('\n[agents.x]\nmodel = "sonnet"\n', "agents"),
        ("\n[activity]\nlate = 5\n", "activity"),
    ],
)
def test_a_file_that_takes_the_model_may_not_say_what_the_model_says(extra, key):
    why = refusal('[board]\nmodel = "poste"\nname = "Courrier"\n' + extra)
    assert key in why and "modèle poste" in why


@pytest.mark.parametrize("key", ['repository = "acme/x"', "master = false", 'master = "chef"'])
def test_nor_the_keys_of_its_board_table_that_are_the_model_s(key):
    why = refusal(f'[board]\nmodel = "poste"\nname = "Courrier"\n{key}\n')
    assert key.split(" ")[0] in why and "modèle poste" in why


def test_an_unknown_model_is_refused_with_the_known_ones_and_the_name_is_still_required():
    assert "poste" in refusal('[board]\nmodel = "inconnu"\nname = "X"\n') and "modèle" in refusal(
        '[board]\nmodel = "inconnu"\nname = "X"\n'
    )
    assert "board.model" in refusal('[board]\nmodel = 3\nname = "X"\n')
    assert "board.name" in refusal('[board]\nmodel = "poste"\n')


def test_the_ids_of_the_posts_boards_are_the_core_s_alone():
    assert poste.INSTANCE == "poste-instance" and poste.master_of("livraison") == "poste-master-livraison"


def test_a_board_that_takes_the_model_is_a_board_whose_master_nobody_speaks_to(world):
    b = world.define("poste-instance", poste.stub("Requêtes de l'Instance Master"))
    assert b.master is None and [s.id for s in b.states] == ["cadrage", "en-cours", "fait", "sans-suite"]
    assert kind_of(lambda: world.boards.tell("poste-instance", "bonjour")) == (Kind.REFUSED, "NO_MASTER")
