"""The grammar of a board's file and its rules, pure: `parse` reads it whole or refuses the first mistake with its place, `admit` says
whether a card may enter a state, `moves` asks it of every state, `allow` whether a decision may be taken, `awaited` which a card
awaits."""

from dataclasses import dataclass, field

import pytest

from debussy.artifact import ArtifactType
from debussy.board import grammar, poste, prompts
from debussy.board import model as m
from debussy.board.definition import Repository
from debussy.card import BOARD_ID
from debussy.cycle import Cycles, Facts, fold
from debussy.cycle import model as c
from debussy.kernel.errors import DomainError, Kind

FULL = """
[board]
name = "Livraison"
description = "Du brouillon à la livraison."

[[types]]
id = "change"
label = "Changement"

[[types.artifacts]]
id = "diff"
label = "Le changement"

[[types.artifacts]]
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

"""

# A board with decisions: a card is framed, a decision on its framing lets it be built, a demo and its validation deliver it.
GATED = """
[board]
name = "Auto"

[[types]]
id = "idea"
handler = "card-handler"
label = "Idée"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "demo"
label = "La démo"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [
  { id = "go", label = "Go", green = true },
  { id = "revise", label = "Réviser le cadrage", note = true },
]

[[types.decisions]]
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

[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"

[[types.journal]]
id = "answer"
label = "Réponse"
by = "director"

[[types.journal]]
id = "phase"

[[types]]
id = "fix"
label = "Correction"
"""


def refused(text, agents=None):
    with pytest.raises(DomainError) as e:
        grammar.parse(text, agents)
    assert e.value.kind == Kind.INVALID and e.value.code == "DEFINITION"
    return e.value.why


def minimal(extra="", states='[[states]]\nid = "todo"\n'):
    return f'[board]\nname = "B"\n{states}{extra}'


TYPE = '[[types]]\nid = "t"\n'
DECISION = TYPE + '[[types.decisions]]\nid = "d"\noptions = [{options}]\n'


# ---- parse


def test_a_full_board_is_read_whole():
    d = grammar.parse(FULL)
    assert (d.name, d.description, d.cards.start) == ("Livraison", "Du brouillon à la livraison.", "doing")
    assert [(s.id, s.label) for s in d.cards.states] == [("todo", "À faire"), ("doing", "En cours"), ("review", "review"), ("done", "done")]
    todo, doing, review, done = d.cards.states
    assert todo.sources is None and doing.sources == ("todo", "review") and d.cards.state("review") is review
    assert review.sources == ("doing",) and done.sources == ("review",)
    assert [(c.id, c.states) for c in d.columns] == [("backlog", ("todo",)), ("work", ("doing", "review", "done"))]
    [change] = d.cards.types
    assert (change.id, change.label) == ("change", "Changement") and d.cards.type("") is change and d.cards.type("change") is change
    assert [(a.id, a.label) for a in change.artifacts] == [("diff", "Le changement"), ("proof", "proof")]
    assert d.steward == c.Post(m.BOARD_STEWARD, m.STEWARD_ROLE)
    assert d.cards.state("nowhere") is None


def test_the_least_board_is_a_name_and_a_state_and_its_columns_are_its_states():
    d = grammar.parse(minimal(states='[[states]]\nid = "a"\n[[states]]\nid = "b"\nlabel = "Bé"\n'))
    assert d.cards.start == "a" and [(c.id, c.label, c.states) for c in d.columns] == [("a", "a", ("a",)), ("b", "Bé", ("b",))]
    assert (
        d.steward is not None
        and d.steward.agent == m.STEWARD_ROLE
        and (d.repositories, d.default_repository) == ((), "")
        and d.cards.states[0].when == ()
    )
    assert d.cards.types == () and d.cards.type("") is None  # no type declared: the board takes no card (ADR 0030)


def test_a_board_declares_its_card_types_with_their_decisions_journal_and_handler_and_its_conditions():
    d = grammar.parse(GATED)
    idea, fix = d.cards.types
    assert (idea.id, idea.label, fix.id, fix.label) == ("idea", "Idée", "fix", "Correction") and d.cards.type("") is idea
    assert fix.artifacts == () and fix.decisions == () and fix.journal == () and fix.handler is None
    assert d.cards.type("nope") is None and d.cards.type_of(Facts(type="nope")) is c.OFF and d.cards.type_of(Facts(type="fix")) is fix
    framing, validation = idea.decisions
    assert (framing.id, framing.label, framing.on) == ("framing", "Verdict de cadrage", ("framing",))
    assert framing.options == (c.Option("go", "Go", green=True), c.Option("revise", "Réviser le cadrage", note=True))
    assert (validation.label, validation.option("fix"), validation.option("x")) == (
        "validation",
        c.Option("fix", "Corriger", note=True),
        None,
    )
    assert [s.when for s in d.cards.states] == [(), (c.Decided("framing"),), (c.Deposited("demo"),), (c.Decided("validation"),)]
    assert idea.handler == c.Post(m.HANDLER, m.HANDLER_ROLE)
    assert idea.decision("framing") is framing and idea.decision("x") is None and idea.artifact("demo") == ArtifactType("demo", "La démo")
    assert idea.journal == (
        c.JournalKind("question", "Question au Directeur", "session"),
        c.JournalKind("answer", "Réponse", "director"),
        c.JournalKind("phase", "phase"),
    )
    assert idea.kind("phase") is idea.journal[2] and idea.kind("x") is None


def test_a_journal_kind_may_say_the_kind_it_answers_even_when_it_is_declared_after_it():
    asked = TYPE + '[[types.journal]]\nid = "answer"\nby = "director"\nanswers = "question"\n[[types.journal]]\nid = "question"\n'
    t = grammar.parse(minimal(asked)).cards.types[0]
    assert [(k.id, k.answers) for k in t.journal] == [("answer", "question"), ("question", "")]


def test_a_repository_is_checked_as_owner_slash_name():
    assert m.checked_repository(" acme/site ") == "acme/site" and m.checked_repository("") == ""
    with pytest.raises(DomainError) as e:
        m.checked_repository("acme")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "REPOSITORY")


REPOSITORIES = """[[repositories]]
id = "app"
repository = "acme/app"
role = "l'app mobile"
default = true

[[repositories]]
id = "api"
repository = "acme/api"
"""


def test_a_board_declares_its_repositories():
    d = grammar.parse(minimal(REPOSITORIES))
    assert d.repositories == (Repository("app", "acme/app", "l'app mobile", True), Repository("api", "acme/api", "", False))
    assert d.default_repository == "acme/app"
    second_first = REPOSITORIES.replace("default = true", "").replace('repository = "acme/api"', 'repository = "acme/api"\ndefault = true')
    assert grammar.parse(minimal(second_first)).default_repository == "acme/api"


def test_no_repositories_is_the_product_by_default():
    d = grammar.parse(minimal())
    assert (d.repositories, d.default_repository) == ((), "")


@pytest.mark.parametrize(
    ("extra", "where"),
    [
        (REPOSITORIES.replace("default = true", ""), "repositories : un dépôt, et un seul, est par défaut (default = true)"),
        (
            REPOSITORIES.replace('repository = "acme/api"', 'repository = "acme/api"\ndefault = true'),
            "repositories : un dépôt, et un seul, est par défaut",
        ),
        (REPOSITORIES.replace('id = "api"', 'id = "app"'), "repositories : app est déclaré deux fois"),
        (REPOSITORIES.replace('id = "api"', 'id = "Deux mots"'), "repositories[1].id : un mot est attendu"),
        (REPOSITORIES.replace('"acme/api"', '"api"'), "repositories[1].repository : un dépôt, owner/name"),
        (REPOSITORIES.replace('"acme/api"', '"acme/app"'), "repositories : acme/app est déclaré deux fois"),
        (REPOSITORIES.replace('role = "l\'app mobile"', 'role = "x\\ny"'), "repositories[0].role : une ligne"),
        (REPOSITORIES + "color = 3\n", "repositories[1].color : clé inconnue"),
        ("\n", "repositories : une liste de tables est attendue"),
    ],
)
def test_a_repositories_list_is_refused_with_its_place(extra, where):
    text = minimal(extra) if "[[" in extra else "repositories = 3\n" + minimal()
    with pytest.raises(DomainError) as e:
        grammar.parse(text)
    assert e.value.kind is Kind.INVALID and where in e.value.why


SLOT = """[[repositories]]
id = "produit"
repository = ""
role = "le dépôt du produit"
default = true
"""


def test_an_empty_repository_is_a_slot_in_a_template_and_refused_anywhere_else():
    d = grammar.parse(minimal(SLOT), template=True)
    assert d.repositories == (Repository("produit", "", "le dépôt du produit", True),)
    for text in (minimal(SLOT), minimal(SLOT.replace('repository = ""', 'repository = "  "'))):
        with pytest.raises(DomainError) as e:
            grammar.parse(text)
        assert e.value.code == "DEFINITION" and "repositories[0].repository" in e.value.why
        assert "un emplacement vide ne vit que dans un template de la Bibliothèque" in e.value.why
    with pytest.raises(DomainError) as e:  # no key at all is no slot, in a template either
        grammar.parse(minimal(SLOT.replace('repository = ""\n', "")), template=True)
    assert "repositories[0].repository : un texte est attendu" in e.value.why


def test_the_rules_of_the_repositories_hold_for_the_slots_two_slots_being_no_repository_twice():
    two = SLOT + '[[repositories]]\nid = "api"\nrepository = ""\n[[repositories]]\nid = "docs"\nrepository = "acme/docs"\n'
    assert [r.id for r in grammar.parse(minimal(two), template=True).repositories] == ["produit", "api", "docs"]
    for text, why in (
        (SLOT + '[[repositories]]\nid = "api"\nrepository = ""\ndefault = true\n', "un dépôt, et un seul, est par défaut"),
        (SLOT + '[[repositories]]\nid = "produit"\nrepository = ""\n', "produit est déclaré deux fois"),
    ):
        with pytest.raises(DomainError) as e:
            grammar.parse(minimal(text), template=True)
        assert why in e.value.why


BRIEFED = """[board]
name = "B"
steward = { agents = "board-steward", brief = \"\"\"
Rappel : un template écrit
repository = ""
pour chaque dépôt à nommer.
\"\"\" }

[[states]]
id = "todo"

[[repositories]]
id = "docs"
repository = "acme/docs"

[[repositories]]  # le dépôt du produit
id = "produit"
role = "le produit"
repository = ""   # nommé au tirage
default = true
"""


def test_slots_filled_writes_only_the_repository_line_of_each_slot_and_keeps_the_rest_byte_for_byte():
    filled = grammar.slots_filled(BRIEFED, {"produit": "acme/app"})
    assert filled == BRIEFED.replace('repository = ""   # nommé', 'repository = "acme/app"   # nommé')
    assert 'Rappel : un template écrit\nrepository = ""\npour' in filled  # the brief's text is no table
    d = grammar.parse(filled)
    assert [(r.id, r.repository, r.default) for r in d.repositories] == [("docs", "acme/docs", False), ("produit", "acme/app", True)]
    assert grammar.slots_filled(minimal(), {}) == minimal()


def test_a_board_may_have_a_look_its_icon_and_its_colour_each_among_those_the_console_draws():
    d = grammar.parse('[board]\nname = "B"\nicon = "rocket"\ncolor = "teal"\n[[states]]\nid = "a"\n')
    assert (d.icon, d.color) == ("rocket", "teal")
    least = grammar.parse(minimal())
    assert (least.icon, least.color) == ("kanban", "")  # none declared: the default icon, no colour
    assert m.ICONS[0] == m.DEFAULT_ICON == "kanban" and len(set(m.ICONS)) == len(m.ICONS) > 30
    assert len(set(m.COLORS)) == len(m.COLORS) == 8 and all(BOARD_ID.fullmatch(x) for x in (*m.ICONS, *m.COLORS))


GROUPS = (m.IssueGroup("backlog", "À cadrer", "open", "@me", "v5"), m.IssueGroup("all-bugs", "all-bugs", "all", "octo-cat"))


def test_an_issue_group_is_checked_and_trimmed_with_its_defaults():
    assert m.checked_group(" backlog ", " À cadrer ", "open", " @me ", " v5 ") == GROUPS[0]
    assert m.checked_group("all-bugs", "", "all", "octo-cat") == GROUPS[1]  # its label: the id
    assert m.checked_group("b") == m.IssueGroup("b", "b")  # open issues, anyone's, any milestone
    assert [m.criteria(g) for g in GROUPS] == [
        "ouvertes · assignées à vous (@me) · milestone « v5 »",
        "ouvertes ou fermées · assignées à octo-cat",
    ]
    assert m.checked_group("b", status=" Todo ").status == "Todo"
    assert m.criteria(m.IssueGroup("x", "x", "open", "", "", "Todo")) == "ouvertes · statut « Todo »"
    assert m.criteria(m.IssueGroup("x", "x", "closed")) == "fermées"


@pytest.mark.parametrize(
    ("args", "code"),
    [
        (("B",), "GROUP"),
        (("",), "GROUP"),
        (("b", "x" * 61), "LABEL"),
        (("b", "deux\nlignes"), "LABEL"),
        (("b", "", "opened"), "STATE"),
        (("b", "", "open", "pas un login"), "ASSIGNEE"),
        (("b", "", "open", "-x"), "ASSIGNEE"),
        (("b", "", "open", "", "x" * 121), "MILESTONE"),
        (("b", "", "open", "", "", "x" * 61), "STATUS"),
    ],
)
def test_an_issue_group_out_of_its_rules_is_refused(args, code):
    with pytest.raises(DomainError) as e:
        m.checked_group(*args)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, code)


def test_issue_groups_are_no_part_of_a_boards_file():
    assert refused(minimal('[[issues]]\nid = "b"\n')).startswith("issues : clé inconnue")


def test_a_board_puts_agents_at_its_posts_declared_by_the_instance_or_the_core():
    text = minimal(TYPE + 'handler = "dev-lead"\n').replace('name = "B"\n', 'name = "B"\nsteward = "chef"\n', 1)
    d = grammar.parse(text, agents=["dev-lead", "chef"])  # the instance's (agents/dev-lead.toml): the board declares none
    assert (d.steward, d.cards.types[0].handler) == (c.Post("board-steward", "chef"), c.Post("handler", "dev-lead"))
    with pytest.raises(DomainError) as e:
        grammar.parse(text, agents=["chef"])
    assert e.value.why.startswith("types[0].handler : l'agent 'dev-lead' n'est déclaré ni par l'instance (agents/dev-lead.toml)")
    assert (
        steward := grammar.parse(text).steward
    ) is not None and steward.agent == "chef"  # an adopted definition: its agents are not checked again
    core = minimal(TYPE + 'handler = "card-handler"\n')
    with pytest.raises(DomainError) as e:  # the core declares no agent: the default roles are the instance's, from its templates
        grammar.parse(core, agents=["board-steward"])
    assert "l'agent 'card-handler' n'est déclaré ni par l'instance (agents/card-handler.toml)" in e.value.why
    assert grammar.parse(core, agents=["board-steward", "card-handler"]).cards.types[0].handler == c.Post(m.HANDLER, m.HANDLER_ROLE)


def test_a_post_says_its_brief_in_its_long_form_with_or_without_its_threshold():
    text = minimal(TYPE + "handler = {post}\n")
    p = grammar.parse(text.format(post='{ agents = "satie", brief = "Fais ceci.\\n\\nPuis cela." }')).cards.types[0].handler
    assert p == c.Post("handler", "satie", brief="Fais ceci.\n\nPuis cela.")
    p = grammar.parse(text.format(post='{ agents = "satie", threshold = 60, brief = " Fais ceci. " }')).cards.types[0].handler
    assert p is not None and (p.threshold, p.brief, p.agent) == (60, "Fais ceci.", "satie")
    assert (plain := grammar.parse(text.format(post='"satie"')).cards.types[0].handler) is not None and plain.brief == ""
    assert "types[0].handler.brief : un texte non vide" in refused(text.format(post='{ agents = "satie", brief = " " }'))


def test_a_post_has_one_agent_and_a_list_or_a_table_of_weights_is_refused_saying_so():
    text = minimal(TYPE + "handler = {post}\n")
    assert grammar.parse(text.format(post='"satie"')).cards.types[0].handler == c.Post("handler", "satie")
    for post, why in (
        ('["satie"]', "types[0].handler : un poste n'a qu'un agent"),
        ('["satie", "poulenc"]', "types[0].handler : un poste n'a qu'un agent"),
        ("[]", "types[0].handler : un poste n'a qu'un agent"),
        ("{ satie = 2, ravel = 1 }", "types[0].handler : un poste n'a qu'un agent"),
        ('{ agents = ["satie", "ravel"], threshold = 60 }', "types[0].handler.agents : un poste n'a qu'un agent"),
        ("{ agents = { satie = 2 } }", "types[0].handler.agents : un poste n'a qu'un agent"),
        ("3", "types[0].handler : un poste prend un agent"),
    ):
        assert refused(text.format(post=post)).startswith(why), post
    steward = minimal().replace('name = "B"\n', 'name = "B"\nsteward = ["ravel", "messiaen"]\n', 1)
    assert refused(steward).startswith("board.steward : un poste n'a qu'un agent")
    assert refused(text.format(post='"Satie"')).startswith("types[0].handler : le nom d'un agent")


def test_a_post_may_say_its_threshold_in_its_long_form():
    text = minimal(TYPE + "handler = {post}\n")
    long = grammar.parse(text.format(post='{ agents = "satie", threshold = 60 }')).cards.types[0].handler
    assert long == c.Post("handler", "satie", threshold=60)
    bare = grammar.parse(text.format(post='{ agents = "satie" }')).cards.types[0].handler
    assert bare is not None and bare.threshold == 0  # none: the model's or the instance's
    for post, why in (
        ('{ agents = "satie", threshold = 0 }', "types[0].handler.threshold : une part de la fenêtre de contexte"),
        ('{ agents = "satie", threshold = 101 }', "types[0].handler.threshold : une part"),
        ('{ agents = "satie", threshold = "60" }', "types[0].handler.threshold : une part"),
        ('{ agents = "satie", seuil = 60 }', "types[0].handler.seuil : clé inconnue"),
        ("{ threshold = 60 }", "types[0].handler : la forme longue d'un poste nomme ses agents"),
        ("{ satie = 1, threshold = 60 }", "types[0].handler : la forme longue d'un poste nomme ses agents"),
    ):
        assert refused(text.format(post=post)).startswith(why), post


def test_a_post_takes_any_agent_the_instance_declares_whatever_the_post():
    text = minimal(TYPE + 'handler = "ravel"\n')
    assert grammar.parse(text, agents=["board-steward", "satie", "ravel"]).cards.types[0].handler == c.Post("handler", "ravel")
    stage = minimal().replace('id = "todo"\n', 'id = "todo"\nsteward = "satie"\n', 1)
    assert grammar.parse(stage, agents=["board-steward", "satie"]).cards.states[0].steward == c.Post("stage-steward", "satie")
    assert "states[0].steward : l'agent 'satie' n'est déclaré ni" in refused(stage, agents=["board-steward"])


def test_the_former_agents_and_roles_tables_are_refused_saying_where_an_agent_and_its_brief_are_written():
    for table in ('[roles.chef]\nmodel = "opus"\n', '[agents.chef]\nmodel = "opus"\n'):
        with pytest.raises(DomainError) as e:
            grammar.parse(minimal(table))
        assert "ne se lit plus : un agent s'écrit dans agents/<id>.toml de l'instance" in e.value.why and "brief du poste" in e.value.why


def test_the_starter_is_a_valid_board_with_its_name():
    d = grammar.parse(grammar.starter('Mon "board"'))
    assert d.name == 'Mon "board"' and [s.id for s in d.cards.states] == ["todo", "doing", "done"]
    assert (d.icon, d.color) == ("kanban", "blue")


@pytest.mark.parametrize(
    ("text", "where"),
    [
        ("name = ", "TOML illisible"),
        ('[[states]]\nid = "a"\n', "board : une table est attendue"),
        ('[board]\nname = ""\n[[states]]\nid = "a"\n', "board.name : un texte non vide"),
        ('[board]\nname = "B"\nemoji = "x"\n[[states]]\nid = "a"\n', "board.emoji : clé inconnue"),
        ('[board]\nname = "B"\n[[states]]\nid = "a"\nfold = "oui"\n', "states[0].fold : true ou false"),
        ('[board]\nname = "B"\nicon = "fusée"\n[[states]]\nid = "a"\n', "board.icon : une icône parmi kanban, rocket, "),
        ('[board]\nname = "B"\nicon = ""\n[[states]]\nid = "a"\n', "board.icon : une icône parmi"),
        ('[board]\nname = "B"\ncolor = "fuchsia"\n[[states]]\nid = "a"\n', "board.color : une couleur parmi red, orange, "),
        ('[board]\nname = "B"\ncolor = 3\n[[states]]\nid = "a"\n', "pas 3"),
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
        (minimal('[[columns]]\nid = "c"\nstates = ["todo"]\ndrain = "yes"\n'), "columns[0].drain : true ou false"),
        (minimal('[[columns]]\nid = "c"\nstates = ["todo"]\ndrain = 1\n'), "columns[0].drain : true ou false"),
        (minimal(TYPE + '[[types.artifacts]]\nid = "d"\n[[types.artifacts]]\nid = "d"\n'), "types[0].artifacts : d est déclaré deux fois"),
        (minimal('[[artifacts]]\nid = "d"\n'), "artifacts : se déclare dans un type de carte : [[types]] puis [[types.artifacts]]"),
        (minimal('[[decisions]]\nid = "d"\n'), "decisions : se déclare dans un type de carte : [[types]] puis [[types.decisions]]"),
        (minimal(TYPE * 2), "types : t est déclaré deux fois"),
        (minimal(TYPE + 'kind = "x"\n'), "types[0].kind : clé inconnue"),
        (minimal(TYPE + '[[types.journal]]\nid = "state"\n'), "types[0].journal[0].id : state est un genre du core"),
        (minimal(TYPE + '[[types.journal]]\nid = "q"\nby = "engine"\n'), "types[0].journal[0].by : director, session, ou rien"),
        (minimal(TYPE + '[[types.journal]]\nid = "q"\n[[types.journal]]\nid = "q"\n'), "types[0].journal : q est déclaré deux fois"),
        (
            minimal(TYPE + '[[types.journal]]\nid = "q"\n[[types.journal]]\nid = "a"\nanswers = "ask"\n'),
            "types[0].journal[1].answers : 'ask' n'est pas un genre de ce type de carte ([[types.journal]])",
        ),
        (
            minimal(TYPE + '[[types.journal]]\nid = "a"\nanswers = "state"\n'),
            "types[0].journal[0].answers : state est un genre du core, qui n'attend aucune réponse",
        ),
        (
            minimal(TYPE + '[[types.journal]]\nid = "a"\nanswers = "a"\n'),
            "types[0].journal[0].answers : a ne peut pas se répondre à lui-même",
        ),
        (minimal(TYPE + '[[types.journal]]\nid = "q"\n[[types.journal]]\nid = "a"\nanswers = 3\n'), "types[0].journal[1].answers : un mot"),
        ('[board]\nname = "B"\nsteward = "Deux mots"\n[[states]]\nid = "a"\n', "board.steward : le nom d'un agent, un mot en minuscules"),
        ('[board]\nname = "B"\nsteward = 3\n[[states]]\nid = "a"\n', "board.steward : un poste prend un agent"),
        ('[board]\nname = "deux\\nlignes"\n[[states]]\nid = "a"\n', "board.name : une ligne"),
        ('stages = 2\n[board]\nname = "B"\n[[states]]\nid = "a"\n', "stages : clé inconnue"),
        (minimal(TYPE + '[types.handler]\nprompt = "x"\n'), "types[0].handler : un poste n'a qu'un agent"),
        (minimal(DECISION.format(options='{ id = "go" }')), "types[0].decisions[0].options : au moins une option verte"),
        (minimal(DECISION.format(options='{ id = "go", green = "yes" }')), "types[0].decisions[0].options[0].green : true ou false"),
        (minimal(DECISION.format(options='{ id = "go", green = true }, { id = "go" }')), "options : go est déclaré deux fois"),
        (minimal(DECISION.format(options='{ id = "go", green = true, to = "x" }')), "options[0].to : clé inconnue"),
        (
            minimal(DECISION.format(options="") + 'on = ["diff"]\n'),
            "types[0].decisions[0].on : 'diff' n'est pas un type d'artefact de ce type de carte",
        ),
        (
            minimal(
                DECISION.format(options='{ id = "go", green = true }')
                + '[[types.decisions]]\nid = "d"\noptions = [{ id = "go", green = true }]\n'
            ),
            "types[0].decisions : d est déclaré deux fois",
        ),
    ],
)
def test_a_mistake_is_refused_with_its_place(text, where):
    assert where in refused(text)


# ---- a state's sort (card 84)


def sorting(sort):
    """The state of a minimal board that declares `sort` (TOML), as parsed."""
    return grammar.parse(minimal(states=f'[[states]]\nid = "todo"\n{sort}\n')).cards.states[0].sort


def test_a_state_reads_its_sort():
    assert sorting('sort = { activity = ["asks", "idle"], by = "entered" }') == c.Sort(activity=("asks", "idle"), by="entered")
    assert sorting('sort = { by = "newest" }') == c.Sort()


def test_a_state_that_declares_no_sort_or_an_empty_one_has_the_default():
    assert sorting("") == c.Sort() and sorting("sort = {}") == c.Sort() and sorting("sort = { activity = [] }") == c.Sort()


@pytest.mark.parametrize(
    ("sort", "where"),
    [
        ('sort = { activity = ["asked"] }', "states[0].sort.activity : 'asked' n'est pas un mot d'activité (connus : done,"),
        ('sort = { activity = ["running", "idle", "running"] }', "states[0].sort.activity : running est cité deux fois"),
        ('sort = { by = "oldest" }', "states[0].sort.by : 'oldest' n'est pas un départage (newest ou entered)"),
        ("sort = { when = 1 }", "states[0].sort.when : clé inconnue (connues : activity, by)"),
        ('sort = "entered"', "states[0].sort : une table est attendue"),
        ('sort = { activity = "asks" }', "states[0].sort.activity : une liste est attendue"),
        ("sort = { activity = [3] }", "states[0].sort.activity[0] : un mot est attendu"),
    ],
)
def test_a_sort_that_is_a_mistake_is_refused_with_its_place_and_its_state(sort, where):
    why = refused(minimal(states=f'[[states]]\nid = "todo"\n{sort}\n'))
    assert where in why and "todo" in why


def test_the_grammar_teaches_the_sort_to_the_steward_who_writes_a_board():
    assert "sort = {" in grammar.__doc__
    assert "sort = {" in prompts.founding("b", "B", "un brief", "inst")


def test_the_states_of_a_post_s_board_declare_no_sort():
    states = grammar.parse(poste.stub("Requêtes")).cards.states
    assert states and all(s.sort == c.Sort() for s in states)


# ---- conditions, admit, moves


@pytest.mark.parametrize(
    ("when", "where"),
    [
        ('{ verdict = "go", by = "director" }', "states[1].when : une condition est"),
        ('{ parent = "a" }', "states[1].when : une condition est"),
        ('{ event = "state" }', "states[1].when : une condition est"),
        ('{ artifact = "diff", decision = "d" }', "states[1].when : une condition est"),
        ("[]", "states[1].when : au moins une condition"),
        ('{ artifact = "proof" }', "states[1].when.artifact : 'proof' n'est pas un type d'artefact"),
        ('[{ decision = "d" }]', "states[1].when[0].decision : 'd' n'est pas une décision d'un type de carte"),
        ('"diff"', "states[1].when : une table est attendue"),
    ],
)
def test_a_condition_is_an_artifact_or_a_decision_the_board_declares(when, where):
    board = minimal(TYPE + '[[types.artifacts]]\nid = "diff"\n', states=f'[[states]]\nid = "a"\n[[states]]\nid = "b"\nwhen = {when}\n')
    assert where in refused(board)


def test_a_card_enters_a_declared_state_from_where_the_board_allows():
    d = grammar.parse(FULL)
    d.cards.admit(Facts("todo"), "doing")
    d.cards.admit(Facts("doing"), "todo")  # no `from`: from anywhere
    d.cards.admit(Facts("doing"), "review")
    d.cards.admit(Facts("review"), "done")


@pytest.mark.parametrize(
    ("state", "to", "code", "why"),
    [
        ("todo", "shipped", "STATE", "le board « Livraison » n'a pas d'état 'shipped' : todo, doing, review, done"),
        ("todo", "review", "FROM", "on n'entre dans review que depuis doing, pas depuis todo"),
    ],
)
def test_a_card_is_refused_with_the_reason(state, to, code, why):
    with pytest.raises(DomainError) as e:
        grammar.parse(FULL).cards.admit(Facts(state), to)
    assert e.value.kind == (Kind.INVALID if code == "STATE" else Kind.REFUSED) and e.value.code == code and why in e.value.why


def test_a_stray_card_may_move_to_any_state_of_its_board_whatever_its_from():
    d = grammar.parse(FULL)  # `review` is entered only from doing, `done` only from review
    d.cards.admit(Facts("gone"), "review")
    d.cards.admit(Facts(""), "done")
    with pytest.raises(DomainError) as e:
        d.cards.admit(Facts("todo"), "done")  # a state of the board: its `from` holds
    assert e.value.why == "on n'entre dans done que depuis review, pas depuis todo"
    with pytest.raises(DomainError) as e:
        d.cards.admit(Facts("gone"), "shipped")  # but only to a state of its board
    assert e.value.code == "STATE"


def test_a_state_entered_from_nowhere_says_so():
    d = grammar.parse(minimal(states='[[states]]\nid = "a"\n[[states]]\nid = "b"\nfrom = []\n'))
    with pytest.raises(DomainError) as e:
        d.cards.admit(Facts("a"), "b")
    assert "que depuis aucun état" in e.value.why


def test_the_moves_are_every_other_state_with_admits_refusal():
    d = grammar.parse(FULL)
    assert [(s.id, why) for s, why in d.cards.moves(Facts("doing"))] == [
        ("todo", ""),
        ("review", ""),
        ("done", "on n'entre dans done que depuis review, pas depuis doing"),
    ]
    assert [(s.id, why) for s, why in d.cards.moves(Facts("gone"))] == [
        ("todo", ""),
        ("doing", ""),
        ("review", ""),
        ("done", ""),
    ]  # a stray


def framed(**decisions):
    """A card at `framing` whose framing was deposited at line 2, with the decisions given (option, line)."""
    return Facts("framing", {"framing": 2}, decisions)


def test_a_state_behind_a_decision_is_entered_once_the_decision_is_green_and_fresh():
    d = grammar.parse(GATED)
    with pytest.raises(DomainError) as e:
        d.cards.admit(Facts("framing"), "build")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "CONDITION")
    assert e.value.why == "pour entrer dans build, il faut une décision verte « Verdict de cadrage »"
    d.cards.admit(framed(framing=("go", 3)), "build")
    x = d.cards.types[0].decision("framing")
    assert x is not None and c.green(x, framed(framing=("go", 3)))
    for stale in (framed(framing=("revise", 3)), framed(framing=("go", 1)), framed(framing=("gone", 3)), framed()):
        assert not c.green(x, stale)  # not green, taken before the last deposit, an option the board no longer has, none taken
    d.cards.admit(Facts("framing", type="fix"), "build")  # a correction declares no framing decision: the condition does not concern it


def test_a_state_behind_an_artifact_is_entered_once_one_was_deposited():
    d = grammar.parse(GATED)
    assert [(s.id, why) for s, why in d.cards.moves(Facts("build"))][1] == (
        "review",
        "pour entrer dans review, il faut un artefact « La démo »",
    )
    d.cards.admit(Facts("build", {"demo": 5}), "review")


def test_a_card_awaits_the_decisions_a_state_it_may_come_to_asks_for_once_their_artifacts_are_there():
    d = grammar.parse(GATED)
    assert d.cards.awaited(Facts("framing")) == ()  # no framing deposited yet
    assert [x.id for x in d.cards.awaited(framed())] == ["framing"]
    assert d.cards.awaited(framed(framing=("revise", 3))) == ()  # answered: the handler's turn
    assert [x.id for x in d.cards.awaited(framed(framing=("revise", 1)))] == ["framing"]  # a new framing since
    assert d.cards.awaited(Facts("build", {"framing": 2, "demo": 4})) == ()  # validation is asked from review only
    assert [x.id for x in d.cards.awaited(Facts("review", {"demo": 4}))] == ["validation"]


@pytest.mark.parametrize(
    ("facts", "decision", "option", "note", "kind", "code", "why"),
    [
        (
            framed(),
            "shipping",
            "go",
            "",
            Kind.INVALID,
            "DECISION",
            "le type « Idée » n'a pas de décision 'shipping' : framing, validation",
        ),
        (framed(), "framing", "maybe", "", Kind.INVALID, "OPTION", "« Verdict de cadrage » n'a pas d'option 'maybe' : go, revise"),
        (framed(), "framing", "revise", " ", Kind.INVALID, "NOTE", "« Réviser le cadrage » se prend avec une note"),
        pytest.param(
            Facts("framing"),
            "framing",
            "go",
            "",
            Kind.REFUSED,
            "NOT_RECEIVABLE",
            "déposer « Le cadrage »",
            marks=pytest.mark.proves("544:C1"),
        ),
        (framed(framing=("go", 3)), "framing", "go", "", Kind.REFUSED, "NOT_RECEIVABLE", "pas demandée maintenant"),
    ],
)
def test_a_decision_is_refused_with_the_reason(facts, decision, option, note, kind, code, why):
    with pytest.raises(DomainError) as e:
        grammar.parse(GATED).cards.allow(facts, decision, option, note)
    assert (e.value.kind, e.value.code) == (kind, code) and why in e.value.why


FEEDBACK = """
[board]
name = "Retours"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "a"
label = "A"

[[types.artifacts]]
id = "b"
label = "B"

[[types.decisions]]
id = "d"
label = "Verdict"
on = ["a", "b"]
options = [{ id = "go", label = "Go", green = true }]

[[states]]
id = "todo"

[[states]]
id = "done"
when = { decision = "d" }
"""


def _held(facts):
    return [(r.kind, r.type, r.count, r.what) for _, why in grammar.parse(FEEDBACK).cards.held(facts) for r in why]


@pytest.mark.proves("544:C2")
def test_a_feedback_on_a_piece_makes_it_owed_again_and_a_new_deposit_of_it_alone_opens_the_gate():
    cards = grammar.parse(FEEDBACK).cards
    sent = Facts("todo", {"a": 2, "b": 3}, feedback={"a": (4, 5)})
    assert [x.id for x in cards.awaited(sent)] == []
    assert _held(sent) == [("stale", "a", 2, "redéposer « A » (antérieur aux retours du Directeur)")]  # B is not owed
    assert [(o.label, o.after) for o in cards._owed(sent)] == [("A", 5)]
    with pytest.raises(DomainError) as e:
        cards.allow(sent, "d", "go", "")
    assert e.value.code == "NOT_RECEIVABLE" and "retours du Directeur" in e.value.why
    again = Facts("todo", {"a": 6, "b": 3})  # A deposited again: no feedback on the new one
    assert [x.id for x in cards.awaited(again)] == ["d"] and cards.held(again) == ()  # the gate opens, B untouched


def test_a_decision_the_board_declares_is_allowed():
    d = grammar.parse(GATED)
    x, o = d.cards.allow(framed(), "framing", "revise", "trop large")
    assert (x.id, o.id, o.green) == ("framing", "revise", False)
    x, o = d.cards.allow(Facts("review", {"demo": 4}), "validation", "ok", "")
    assert (x.label, o.label, o.green) == ("validation", "Validé", True)


def test_a_board_without_decisions_says_so():
    with pytest.raises(DomainError) as e:
        grammar.parse(FULL).cards.allow(Facts("todo"), "x", "y", "")
    assert e.value.why.endswith(": aucune")


def test_an_id_is_a_word_for_a_file_and_an_owner():
    assert m.key("self") == "self" and BOARD_ID.fullmatch("livraison.v2")
    for bad in ("", "Self", "a/b", "x" * 41, "-a"):
        with pytest.raises(DomainError) as e:
            m.key(bad)
        assert e.value.kind == Kind.NOT_FOUND
        assert not BOARD_ID.fullmatch(bad)  # the form Card refuses a new card's board by (INVALID, ID)


BRIEF_BEFORE_ADR_0056 = (
    "## Le board « B » (`b`)\nUn board.\n\nSes états, dans l'ordre :\n- `todo` todo (une carte y naît)\n"
    "- `done` done (une carte y a fini, réussie) ; depuis todo\n\n"
    "Ses types de carte (le premier est celui d'une carte qui n'en nomme pas ; le cadrage peut en changer) :\n"
    "- `t` Type : todo → done\n\n"
    "L'équipe du board : `board-steward`.\n\n"
    "Le board lui-même et son journal : `debussy board show --id b`."
)


def test_the_brief_of_a_board_is_what_it_was_before_the_repositories():
    body = '[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\nend = "success"\n[[types]]\nid = "t"\nlabel = "Type"\n'
    d = grammar.parse(f'[board]\nname = "B"\ndescription = "Un board."\n{body}')
    assert prompts.brief("b", d) == BRIEF_BEFORE_ADR_0056
    declared = grammar.parse(f'[board]\nname = "B"\ndescription = "Un board."\n{body}' + REPOSITORIES)
    assert prompts.brief("b", declared) == BRIEF_BEFORE_ADR_0056


def test_the_steward_is_told_its_board_and_where_to_read_it_and_nothing_to_do():
    text = prompts.brief("livraison", grammar.parse(FULL))
    assert text.startswith("## Le board « Livraison » (`livraison`)") and "Veille sur la livraison." not in text
    assert "- `doing` En cours (une carte y naît) ; depuis todo, review" in text and "il faut" not in text
    assert "`debussy board show --id livraison`" in text and "Du brouillon à la livraison." in text
    assert "board note" not in text and "annotate" not in text and "debussy card" not in text  # what to do is its agent's (ADR 0017, A12)
    assert "Tu es" not in prompts.brief("b", grammar.parse(minimal())) and "groupes d'issues" not in text
    armed = prompts.brief("b", grammar.parse(minimal()), groups=GROUPS)
    assert "- `backlog` À cadrer : ouvertes · assignées à vous (@me) · milestone « v5 »" in armed


def test_the_handler_is_sent_to_the_two_commands_that_say_the_board_and_its_card_type():
    d = grammar.parse(GATED)
    told = prompts.handler("auto", d, d.cards.types[0])
    assert told.startswith("## Le board « Auto » (`auto`)") and "Fais avancer la carte." not in told  # its role says what it is
    assert "debussy board show --id auto --workflow" in told and "debussy board show --id auto --card-type idea" in told
    assert "Ses états" not in told and "Ses décisions" not in told  # described by the commands, not here


def test_a_board_that_declares_test_steps_points_its_handler_to_them():
    d = grammar.parse(GATED + '\n[[test]]\nid = "unit"\nrun = "make test"\n')
    told = prompts.handler("auto", d, d.cards.types[0])
    assert (
        "`debussy test --list`" in told and "make test" not in told
    )  # the steps are not copied here: `--list` says them as the file does now
    assert "debussy run" not in told and "--detach" not in told  # how to run them is its agent's (ADR 0017, A12)
    assert told.index("debussy test --list") > told.index("--card-type idea")  # after the bearings, not before


def test_a_board_that_declares_no_test_step_tells_nothing_of_testing():
    d = grammar.parse(GATED)
    assert "Tester" not in prompts.handler("auto", d, d.cards.types[0])


TEAM = GATED.replace('name = "Auto"\n', 'name = "Auto"\nsteward = "ravel"\n').replace('handler = "card-handler"', 'handler = "lucie"')


def test_the_team_is_the_holders_then_the_recruits_each_once_and_only_the_holders_without_the_key():
    d = grammar.parse(TEAM)
    assert d.team() == ("ravel", "lucie") and d.recruits is None
    listed = grammar.parse(TEAM.replace('steward = "ravel"\n', 'steward = "ravel"\nrecruits = ["satie", "lucie"]\n'))
    assert listed.team() == ("ravel", "lucie", "satie")  # the holders in the posts' order, then the listed that hold none
    assert grammar.parse(TEAM.replace('steward = "ravel"\n', 'steward = "ravel"\nrecruits = []\n')).team() == ("ravel", "lucie")


def test_the_handler_and_the_steward_are_told_the_team_as_data_beside_the_pointer_that_names_them():
    d = grammar.parse(TEAM.replace('steward = "ravel"\n', 'steward = "ravel"\nrecruits = ["satie"]\n'))
    for told in (prompts.handler("auto", d, d.cards.types[0]), prompts.brief("auto", d)):
        assert "L'équipe du board : `ravel`, `lucie`, `satie`." in told and "debussy board show --id auto" in told
    bare = grammar.parse(
        minimal('[[types]]\nid = "t"\n', '[[states]]\nid = "todo"\n').replace('name = "B"\n', 'name = "B"\nsteward = false\n')
    )
    assert bare.team() == ()  # no holder, no recruit: nothing to say
    assert "L'équipe" not in prompts.brief("b", bare) and "L'équipe" not in prompts.handler("b", bare, bare.cards.types[0])


def test_the_workflow_and_the_card_type_say_the_board_its_conditions_artifacts_and_decisions():
    d = grammar.parse(GATED)
    text = prompts.workflow("auto", d, {}) + "\n" + prompts.card_type(d.cards.types[0])
    assert text.startswith("## Le board « Auto » (`auto`)") and "Fais avancer la carte." not in text  # its role says what it is
    assert "- `build` build ; depuis framing, review ; il faut une décision verte « Verdict de cadrage »" in text
    assert "- `demo` La démo" in text
    assert (
        "- `framing` Verdict de cadrage, sur Le cadrage, prise par le Directeur : `go` Go (verte), `revise` Réviser le cadrage (avec une note)"
        in text
    )
    assert "- `validation` validation, sur La démo, prise par le Directeur :" in text
    assert (
        "- `idea` Idée, handler card-handler : framing → build → review → delivered" in text
        and "## Le type de carte « Idée » (`idea`)" in text
    )
    assert (
        "- `question` Question au Directeur, écrit par une session seule" in text
        and "- `answer` Réponse, écrit par le Directeur seul" in text
    )
    assert "- `phase` phase, écrit par le Directeur ou une session" in text
    plain = grammar.parse(minimal(TYPE))
    assert "Tu es" not in prompts.workflow("b", plain, {}) + prompts.card_type(plain.cards.types[0])
    assert "Pas encore de type de carte : aucune carte ne s'y pose" in prompts.brief("b", grammar.parse(minimal()))


def test_a_card_types_journal_takes_the_kinds_it_declares_from_the_authors_it_allows():
    d = grammar.parse(GATED)
    idea = Facts("framing")
    assert d.cards.allow_write(idea, "question", "session").label == "Question au Directeur"
    assert d.cards.allow_write(idea, "phase", "director").id == "phase"
    assert [k.id for k in d.cards.writable(idea, "director")] == ["answer", "phase"]
    assert [k.id for k in d.cards.writable(idea, "session")] == ["question", "phase"]
    assert d.cards.writable(Facts("framing", type="fix"), "director") == ()
    for kind, author, code, why in (
        ("question", "director", "NOT_YOURS", "« Question au Directeur » s'écrit par une session seulement"),
        ("answer", "session", "NOT_YOURS", "« Réponse » s'écrit par le Directeur seulement"),
        ("state", "director", "KIND", "ne prend pas de ligne 'state' : question, answer, phase"),
    ):
        with pytest.raises(DomainError) as e:
            d.cards.allow_write(idea, kind, author)
        assert e.value.code == code and why in e.value.why
    with pytest.raises(DomainError) as e:
        d.cards.allow_write(Facts(type="fix"), "phase", "session")
    assert e.value.why.endswith(": aucun")


ASKING = (
    TYPE
    + """
[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"

[[types.journal]]
id = "answer"
label = "Réponse du Directeur"
by = "director"
answers = "question"

[[types.journal]]
id = "advice"
label = "Avis d'une session"
by = "session"
answers = "question"

[[types.journal]]
id = "phase"
"""
)


def asking(*lines):
    """The card's journal as the board reads it: (place, kind, to) of each line it has of the kinds its type declares."""
    return Facts("todo", lines=tuple(c.Line(*x) for x in lines))


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code, e.value.why


def test_a_line_of_a_kind_that_is_answered_waits_until_a_line_that_answers_it_names_it():
    d = grammar.parse(minimal(ASKING))
    ask = d.cards.waiting
    assert ask(asking()) == ()
    [first] = ask(asking((3, "question", 0), (4, "phase", 0)))  # a line of a kind nobody answers waits for nothing
    assert (first.line, first.kind.id, [k.id for k in first.answering]) == (c.Line(3, "question"), "question", ["answer", "advice"])
    both = ask(asking((3, "question", 0), (5, "question", 0), (6, "answer", 3)))
    assert [w.line.id for w in both] == [5]  # the line 3 is answered: no longer awaited, and the answer waits for nothing
    assert ask(asking((3, "question", 0), (6, "advice", 3), (7, "answer", 3))) == ()  # by either kind that answers it
    assert [w.line.id for w in ask(asking((3, "question", 0), (6, "answer", 2)))] == [3]  # it names another line: line 3 still waits
    assert [w.line.id for w in ask(asking((3, "question", 0), (6, "phase", 3)))] == [3]  # only a kind that answers answers
    assert ask(Facts("todo", type="nope")) == ()


def test_an_answer_names_the_waiting_line_it_answers_or_is_refused_with_its_reason():
    d = grammar.parse(minimal(ASKING))
    allow = d.cards.allow_write
    waiting = asking((1, "created", 0), (3, "question", 0), (4, "phase", 0), (5, "question", 0), (6, "answer", 3))
    assert allow(waiting, "answer", "director", 5).id == "answer"
    assert allow(waiting, "advice", "session", 5).id == "advice"
    assert allow(waiting, "question", "session").id == "question"  # a kind that answers nothing takes no `to`
    assert refusal(lambda: allow(waiting, "answer", "director")) == (
        Kind.INVALID,
        "TO",
        "une ligne « Réponse du Directeur » répond à une ligne « Question au Directeur » du journal : --to en donne la place (celles qui attendent : 5)",
    )
    assert refusal(lambda: allow(waiting, "question", "session", 5))[:2] == (Kind.INVALID, "TO")
    assert "ne répond à rien" in refusal(lambda: allow(waiting, "phase", "director", 3))[2]
    for place in (1, 4, 6):  # a line of the journal, but not of the kind it answers (the core's, a phase, an answer): malformed
        kind, code, why = refusal(lambda place=place: allow(waiting, "answer", "director", place))
        assert (kind, code) == (Kind.INVALID, "TO")
        assert why == f"la ligne {place} n'est pas une ligne « Question au Directeur » (celles qui attendent : 5)"
    kind, code, why = refusal(lambda: allow(waiting, "answer", "director", 99))  # no such line: it does not exist
    assert (kind, code, why) == (Kind.NOT_FOUND, "TO", "le journal n'a pas de ligne 99 (celles qui attendent : 5)")
    assert refusal(lambda: allow(waiting, "answer", "director", 3)) == (
        Kind.REFUSED,
        "ANSWERED",
        "la ligne 3 « Question au Directeur » a déjà sa réponse (celles qui attendent : 5)",
    )
    assert refusal(lambda: allow(asking((3, "question", 0), (4, "answer", 3)), "advice", "session", 3))[:2] == (Kind.REFUSED, "ANSWERED")
    assert "(aucune n'attend)" in refusal(lambda: allow(asking(), "answer", "director", 3))[2]
    assert refusal(lambda: allow(waiting, "answer", "session", 5))[:2] == (Kind.REFUSED, "NOT_YOURS")  # `by` first, as before


def test_an_artifact_type_may_be_filed_under_a_group_and_be_a_questionnaire():
    typed = (
        '[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "questions"\nlabel = "Questions"\ngroup = "Cadrage"\nform = "questionnaire"\n'
    )
    d = grammar.parse(minimal(typed + '[[types.artifacts]]\nid = "diff"\n'))
    t = d.cards.types[0]
    assert [(a.id, a.group, a.form) for a in t.artifacts] == [("questions", "Cadrage", "questionnaire"), ("diff", "", "file")]
    text = prompts.card_type(t)
    assert "`questions` Questions (un questionnaire)" in text and "[[questions]]" in text
    plain = grammar.parse(minimal('[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "diff"\n'))
    assert "un questionnaire" not in prompts.card_type(plain.cards.types[0])
    assert ".form" in refused(minimal('[[types]]\nid = "i"\n[[types.artifacts]]\nid = "x"\nform = "video"\n'))


def test_a_dag_type_is_always_interactive_so_its_unanswered_boxes_always_hold_the_verdict():
    typed = '[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "plan"\nform = "dag"\n'
    t = grammar.parse(minimal(typed)).cards.types[0]
    assert [(a.form, a.interactive) for a in t.artifacts] == [("dag", "always")]  # the default of a dag, as of a questionnaire
    assert [a.interactive for a in grammar.parse(minimal(typed + 'interactive = "always"\n')).cards.types[0].artifacts] == ["always"]
    for other in ("optional", "never"):
        why = refused(minimal(typed + f'interactive = "{other}"\n'))
        assert ".interactive" in why and "DAG" in why and "always" in why


def test_an_artifact_type_may_be_optional_and_a_board_cannot_ask_for_one():
    typed = '[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "screens"\noptional = true\n[[types.artifacts]]\nid = "diff"\n'
    t = grammar.parse(minimal(typed)).cards.types[0]
    assert [(a.id, a.optional) for a in t.artifacts] == [("screens", True), ("diff", False)]
    assert "true ou false" in refused(minimal(typed.replace("optional = true", 'optional = "oui"')))
    asked = typed + '[[states]]\nid = "done"\nwhen = {{ artifact = "{}" }}\n'
    assert grammar.parse(minimal(asked.format("diff"))).cards.types[0].artifacts[1].id == "diff"
    why = refused(minimal(asked.format("screens")))
    assert "un artefact optionnel ne peut pas être exigé" in why and "screens" in why
    on = typed + '[[types.decisions]]\nid = "d"\non = ["screens"]\noptions = [{ id = "ok", green = true }]\n'
    assert grammar.parse(minimal(on)).cards.types[0].decisions[0].on == ("screens",)  # a decision may cover an optional type (card 67)
    assert "(s'il est déposé)" in prompts.card_type(grammar.parse(minimal(on)).cards.types[0])


def test_an_id_optional_in_one_type_cannot_be_asked_by_an_entry_though_the_other_type_declares_it_plain():
    two = '[[types]]\nid = "a"\n[[types.artifacts]]\nid = "screens"\noptional = true\n[[types]]\nid = "b"\n[[types.artifacts]]\nid = "screens"\n'
    assert "un artefact optionnel ne peut pas être exigé" in refused(
        minimal(two + '[[states]]\nid = "done"\nwhen = { artifact = "screens" }\n')
    )
    plain = two + '[[types.decisions]]\nid = "d"\non = ["screens"]\noptions = [{ id = "ok", green = true }]\n'
    assert grammar.parse(minimal(plain)).cards.types[1].decisions[0].on == ("screens",)  # a decision's `on` is free of it (card 67)


@pytest.mark.proves("518:C6")
def test_a_type_of_every_form_is_told_each_form_s_mention_and_paragraph_once_in_order():
    artifacts = "".join(f'[[types.artifacts]]\nid = "{f}"\nlabel = "L{f}"\nform = "{f}"\n' for f in ("file", *FORM_MENTIONS))
    d = grammar.parse(
        minimal(RECIPE + '[[types]]\nid = "idea"\n' + artifacts.replace('form = "server"\n', 'form = "server"\nrecipe = "apercu"\n'))
    )
    text = prompts.card_type(d.cards.types[0])
    for form, mention in FORM_MENTIONS.items():
        assert f"`{form}` L{form}{mention}" in text
    assert "`file` Lfile" in text
    heads = [prompts.QUESTIONNAIRE, prompts.DAG, prompts.CAPTURES, prompts.PROTOTYPE, prompts.SERVER]
    assert [text.count(h) for h in heads] == [1] * 5
    assert [text.index(h) for h in heads] == sorted(text.index(h) for h in heads)


FORM_MENTIONS = {
    "questionnaire": " (un questionnaire)",
    "link": " (un lien)",
    "captures": " (des captures)",
    "prototype": " (un prototype)",
    "dag": " (un DAG)",
    "server": " (un serveur)",
}


def test_an_artifact_type_may_be_a_link_and_the_session_is_told_to_give_an_address():
    d = grammar.parse(minimal('[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "pr"\nlabel = "La PR"\nform = "link"\n'))
    t = d.cards.types[0]
    assert [(a.id, a.form) for a in t.artifacts] == [("pr", "link")]
    assert "`pr` La PR (un lien)" in prompts.card_type(t) and "--url" not in prompts.card_type(t)
    assert ".group" in refused(minimal('[[types]]\nid = "i"\n[[types.artifacts]]\nid = "x"\ngroup = ""\n'))


# ---- end states and the activity (ADR 0023)


def test_a_board_marks_its_end_states_and_weighs_its_cards_activity():
    d = grammar.parse(
        minimal(
            '[activity]\nfirst = "failed"\nlate = 60\n',
            states='[[states]]\nid = "a"\n[[states]]\nid = "done"\nend = "success"\n[[states]]\nid = "closed"\nend = "success"\n',
        )
    )
    assert [s.end for s in d.cards.states] == ["", "success", "success"]
    assert d.activity == c.Activity(first=c.FAILED, late=60)
    assert (
        grammar.parse(minimal()).activity == c.Activity(c.AWAITS, 0) and not grammar.parse(minimal()).cards.states[0].end
    )  # no threshold: never late
    assert [s.id for s in grammar.parse(grammar.starter("B")).cards.states if s.end] == ["done"]


def test_a_card_whose_sub_session_waits_for_a_place_is_queued_unless_something_runs_or_comes_first():
    def word(*, sub_waiting=1, active=0, handler_status="idle", awaits=False, end=False, asks=False):
        return c.activity(
            end=end,
            awaits=awaits,
            asks=asks,
            failed_first=False,
            handled=True,
            handler_status=handler_status,
            active=active,
            waiting=sub_waiting,
        )

    assert word() == "queued"
    assert word(active=1) == "running"
    assert word(sub_waiting=0) == "idle"
    assert word(awaits=True) == "awaits"
    assert word(asks=True) == "asks" and word(asks=True, sub_waiting=0) == "asks"  # asking comes before the queue of a sub-session
    assert (
        word(asks=True, active=1) == "asks" and word(asks=True, awaits=True) == "asks"
    )  # a reply is due before the work and the verdict (ADR 0023, D16)
    assert word(handler_status="failed") == "failed"
    assert word(end=True) == "done"


@pytest.mark.parametrize(
    ("text", "where"),
    [
        (minimal(states='[[states]]\nid = "a"\nend = "yes"\n'), 'states[0].end : comment une carte y finit : "success" ou "failure", pas'),
        (
            minimal(states='[[states]]\nid = "a"\nend = true\n'),
            'states[0].end : comment une carte y finit : "success" ou "failure", pas True',
        ),
        ('activity = "x"\n' + minimal(), "activity : une table est attendue"),
        (minimal("[activity]\nshow = true\n"), "activity.show : clé inconnue"),
        (minimal('[activity]\nfirst = "running"\n'), "activity.first : awaits ou failed, pas 'running'"),
        (minimal("[activity]\nlate = 0\n"), "activity.late : des minutes, de 1 à 10080"),
        (minimal("[activity]\nlate = 10081\n"), "activity.late : des minutes"),
        (minimal('[activity]\nlate = "1h"\n'), "activity.late : des minutes"),
        (minimal("[activity]\nlate = true\n"), "activity.late : des minutes"),
    ],
)
def test_an_activity_out_of_the_grammar_is_refused_with_its_place(text, where):
    assert where in refused(text)


def test_the_handler_is_told_which_states_are_end_states():
    d = grammar.parse(
        minimal(TYPE, states='[[states]]\nid = "a"\n[[states]]\nid = "done"\nend = "success"\n[[states]]\nid = "x"\nend = "failure"\n')
    )
    text = prompts.workflow("b", d, {})
    assert (
        "- `done` done (une carte y a fini, réussie)" in text
        and "- `x` x (une carte y a fini, échouée)" in text
        and "- `a` a (une carte y naît)\n" in text + "\n"
    )


def test_renamed_is_a_kind_of_the_core_a_type_may_not_declare():
    assert "renamed" in m.CORE_KINDS
    assert "renamed" in refused(minimal(TYPE + '[[types.journal]]\nid = "renamed"\n'))


def test_progress_is_a_kind_of_the_core_a_type_may_not_declare():
    assert "progress" in m.CORE_KINDS
    assert "progress" in refused(minimal(TYPE + '[[types.journal]]\nid = "progress"\n'))


def test_branch_is_a_kind_of_the_core_a_type_may_not_declare():
    assert "branch" in m.CORE_KINDS
    assert "branch" in refused(minimal(TYPE + '[[types.journal]]\nid = "branch"\n'))


# ---- a card type's path (ADR 0030)

PATHS = """
[board]
name = "Livraison"

[[states]]
id = "todo"
[[states]]
id = "doing"
from = ["todo", "review"]
[[states]]
id = "review"
from = ["doing"]
[[states]]
id = "done"
from = ["review"]
end = "success"
[[states]]
id = "dropped"
end = "failure"

[[types]]
id = "evolution"
label = "Évolution"

[[types]]
id = "analyse"
label = "Analyse"
states = ["todo", "doing", "done", "dropped"]
from = { done = ["doing"] }

[[types]]
id = "suite"
states = ["doing", "review", "done"]
"""


def test_a_type_goes_through_its_path_every_state_unless_it_names_some():
    d = grammar.parse(PATHS)
    evolution, analyse, suite = d.cards.types
    assert evolution.states == ("todo", "doing", "review", "done", "dropped") and evolution.sources == ()
    assert (analyse.states, analyse.sources) == (("todo", "doing", "done", "dropped"), (("done", ("doing",)),))
    assert [d.cards.birth(t) for t in (evolution, analyse, suite)] == ["todo", "todo", "doing"]  # off its path, the board's first
    assert [d.cards.outcome(s) for s in ("todo", "done", "dropped", "gone")] == ["", "success", "failure", ""]


def test_a_card_enters_a_state_of_its_path_from_where_its_type_or_else_the_board_allows():
    cards = grammar.parse(PATHS).cards
    cards.admit(Facts("doing", type="analyse"), "done")  # its own `from` replaces the board's
    cards.admit(Facts("review", type="suite"), "doing")  # the board's `from` (todo, review), kept to its path
    with pytest.raises(DomainError) as e:
        cards.admit(Facts("doing", type="analyse"), "review")
    assert (e.value.code, e.value.why) == (
        "PATH",
        "une carte « Analyse » ne passe pas par review : son chemin est todo → doing → done → dropped",
    )
    with pytest.raises(DomainError) as e:
        cards.admit(Facts("doing", type="evolution"), "done")
    assert e.value.code == "FROM"


def test_a_stray_goes_anywhere_on_its_path_and_a_card_off_its_type_by_the_board_alone():
    cards = grammar.parse(PATHS).cards
    cards.admit(Facts("todo", type="suite"), "done")  # todo is off the path of a suite: it goes anywhere on it
    cards.admit(Facts("gone", type="analyse"), "done")
    cards.admit(Facts("todo", type="gone"), "dropped")  # off its type: the board alone, every state
    assert [(s.id, why) for s, why in cards.moves(Facts("todo", type="suite"))][:2] == [
        ("doing", ""),
        ("review", ""),
    ]


def test_a_card_takes_a_type_whose_path_holds_its_state():
    cards = grammar.parse(PATHS).cards
    assert cards.retype(Facts("todo", type="evolution"), "analyse").id == "analyse"
    assert cards.retype(Facts("review", type="gone"), "analyse").id == "analyse"  # off its type: any
    with pytest.raises(DomainError) as e:
        cards.retype(Facts("review", type="evolution"), "analyse")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "PATH")
    assert e.value.why == "une carte « Analyse » ne passe pas par review : depuis review, une carte peut devenir suite"
    with pytest.raises(DomainError) as e:
        cards.retype(Facts("todo", type="evolution"), "bug")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "TYPE")
    assert [(t.id, why) for t, why in cards.retypes(Facts("todo", type="evolution"))] == [
        ("analyse", ""),
        ("suite", "une carte « suite » ne passe pas par todo : depuis todo, une carte peut devenir analyse"),
    ]


@pytest.mark.parametrize(
    ("types", "where"),
    [
        ('[[types]]\nid = "t"\nstates = []\n', "types[0].states : un type passe par au moins un état"),
        ('[[types]]\nid = "t"\nstates = ["todo", "x"]\n', "types[0].states : 'x' n'est pas un état du board"),
        ('[[types]]\nid = "t"\nstates = ["done", "todo"]\n', "types[0].states : un chemin suit l'ordre du board : todo, done"),
        ('[[types]]\nid = "t"\nstates = ["todo", "todo"]\n', "types[0].states : todo est déclaré deux fois"),
        (
            '[[types]]\nid = "t"\nstates = ["todo", "done"]\nfrom = { x = ["todo"] }\n',
            "types[0].from.x : 'x' n'est pas un état de son chemin",
        ),
        ('[[types]]\nid = "t"\nstates = ["todo", "done"]\nfrom = { done = ["doing"] }\n', "'doing' n'est pas un état de son chemin"),
        (
            '[[types]]\nid = "t"\nstates = ["todo", "done"]\n',
            "types[0].states : done est inatteignable depuis todo, où naît une carte « t » : le from du board, réduit au chemin, est vide",
        ),
        ('[[types]]\nid = "t"\nfrom = { done = [] }\n', "types[0].states : done est inatteignable depuis todo, où naît une carte « t »"),
    ],
)
def test_a_path_out_of_the_grammar_is_refused_with_its_place(types, where):
    states = '[[states]]\nid = "todo"\n[[states]]\nid = "doing"\nfrom = ["todo"]\n[[states]]\nid = "done"\nfrom = ["doing"]\n'
    assert where in refused(minimal(types, states=states))


@pytest.mark.proves("456:C3")
def test_a_board_without_a_type_tells_its_sessions_and_the_steward_is_asked_for_one():
    text = prompts.type_prompt("livraison", "analyse", "Analyse", "Une question, une réponse.")
    assert text.startswith("Le Directeur demande un type de carte pour ce board : `analyse` (« Analyse »)")
    assert "Une question, une réponse." in text and "`boards/livraison.toml`" in text
    assert "Commite" not in text and "## Comment faire" not in text and "1. " not in text  # the method is the skill's
    assert "Le skill `manage-board` dit comment" in text and "## La grammaire d'un board (TOML)" in text
    assert "Le premier type reste celui d'une carte qui n'en nomme pas" in text and "Debussy l'adopte à sa prochaine passe" in text
    assert "propose-lui son chemin" in prompts.type_prompt("b", "analyse", "Analyse", "")
    assert [t.id for t in grammar.parse(grammar.starter("B")).cards.types] == ["carte"]


def test_captures_are_a_form_whose_grammar_the_session_is_told_and_comment_is_a_core_kind():
    d = grammar.parse(minimal('[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "screens"\nlabel = "Écrans"\nform = "captures"\n'))
    text = prompts.card_type(d.cards.types[0])
    assert "`screens` Écrans (des captures)" in text and "commit" in text and "[[shots]]" in text
    assert "comment" in m.CORE_KINDS


def test_507_the_agents_are_told_a_capture_may_be_a_clip_and_its_rules():
    d = grammar.parse(minimal('[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "screens"\nlabel = "Écrans"\nform = "captures"\n'))
    text = prompts.card_type(d.cards.types[0])
    assert all(word in text for word in ("clip", "MP4", "H.264", "HEVC", "WebM", "50 Mo", "60 s"))


def test_a_prototype_is_a_form_the_session_is_told_and_another_word_is_refused_with_the_forms():
    d = grammar.parse(minimal('[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "maquette"\nlabel = "Maquette"\nform = "prototype"\n'))
    text = prompts.card_type(d.cards.types[0])
    assert "`maquette` Maquette (un prototype)" in text and "fichier `.html`" in text and "200 Ko" in text
    assert 'parent.postMessage(message, "*")' in text and '{type: "choice", artifact:' in text and '{type: "note", text:' in text
    assert "ne te renvoie rien" not in text
    assert "200 caractères" in text and "4000" in text and "clic sur Envoyer" in text and "ne sait pas si son message a été accepté" in text
    with pytest.raises(DomainError, match="prototype"):
        grammar.parse(minimal('[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "maquette"\nform = "proto"\n'))


# ---- the fold of a journal into what a board reads


@dataclass(frozen=True)
class Said:
    """A line of a journal as another brick than the Card's might keep it: only what the board reads of one."""

    id: int | None
    kind: str
    data: dict[str, str] = field(default_factory=dict)


def test_a_board_reads_a_journal_as_the_last_deposit_of_each_type_and_the_last_decision_of_each():
    lines = [
        Said(1, "created"),
        Said(2, "artifact", {"type": "diff", "file": "1-a.diff"}),
        Said(3, "artifact", {"type": "proof"}),
        Said(4, "artifact", {"type": "diff"}),
        Said(5, "decision", {"decision": "framing", "option": "revise", "note": "non"}),
        Said(6, "phase"),  # a kind of its card's type: it says nothing the board folds
        Said(7, "decision", {"decision": "framing", "option": "go"}),
        Said(8, "decision", {"decision": "landing", "option": "fix"}),
    ]
    assert fold(lines) == ({"diff": 4, "proof": 3}, {"framing": ("go", 7), "landing": ("fix", 8)}, {}, 0, 0, {})
    assert fold(iter(lines[:3])) == ({"diff": 2, "proof": 3}, {}, {}, 0, 0, {})  # any iterable, once


def test_a_line_that_has_no_place_yet_is_not_folded_and_an_empty_journal_folds_to_nothing():
    assert fold([Said(None, "artifact", {"type": "diff"}), Said(None, "decision", {"decision": "framing", "option": "go"})]) == (
        {},
        {},
        {},
        0,
        0,
        {},
    )
    assert fold([]) == ({}, {}, {}, 0, 0, {})


# ---- the demand: what the Director asks for the entry into a state (card 54)

ASKED = minimal(
    TYPE
    + '[[types.artifacts]]\nid = "framing"\n[[types.artifacts]]\nid = "shots"\nlabel = "Captures"\n[[types.artifacts]]\nid = "proto"\n',
    states='[[states]]\nid = "framing"\n[[states]]\nid = "review"\ndemandable = ["shots", "proto"]\n'
    '[[states]]\nid = "validation"\nwhen = [{ artifact = "framing" }, { demanded = true }]\ndemandable = ["shots", "framing", "proto"]\n'
    '[[states]]\nid = "done"\n',
)


def asked(place=5, required=("shots",), optional=("proto",)):
    return {"validation": c.Demand(place, tuple(required), tuple(optional))}


def test_a_demand_is_a_line_the_board_folds_by_the_state_it_aims_at_the_last_of_a_state_replacing_the_one_before():
    lines = [
        Said(3, "demand", {"for": "validation", "required": "shots", "optional": "proto"}),
        Said(4, "demand", {"for": "review", "required": "", "optional": "proto"}),
        Said(6, "demand", {"for": "validation", "required": "shots proto", "optional": ""}),
        Said(None, "demand", {"for": "done", "required": "shots", "optional": ""}),  # not placed yet
    ]
    _, _, demands, _, _, _ = fold(lines)
    assert demands == {"review": c.Demand(4, (), ("proto",)), "validation": c.Demand(6, ("shots", "proto"), ())}


def test_536_fold_a_demand_with_no_step_adds_to_the_wishes_type_by_type_and_never_to_the_demands():
    lines = [
        Said(3, "demand", {"for": "", "required": "", "optional": "proto"}),
        Said(4, "demand", {"for": "", "required": "", "optional": "shots"}),
        Said(6, "demand", {"for": "", "required": "", "optional": "proto framing"}),
        Said(7, "demand", {"for": "validation", "required": "shots", "optional": ""}),
    ]
    _, _, demands, _, _, wishes = fold(lines)
    assert wishes == {"proto": 6, "shots": 4, "framing": 6}
    assert demands == {"validation": c.Demand(7, ("shots",), ())}


def test_a_state_asks_for_what_was_demanded_for_it_and_that_alone():
    d = grammar.parse(ASKED)
    framed = {"framing": 2}
    d.cards.admit(Facts("review", framed, type="t"), "validation")  # nothing demanded: it holds
    with pytest.raises(DomainError) as e:
        d.cards.admit(Facts("review", framed, demands=asked(), type="t"), "validation")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "CONDITION")
    assert e.value.why == "pour entrer dans validation, il faut les artefacts demandés : « Captures »"
    d.cards.admit(Facts("review", {**framed, "shots": 6}, demands=asked(), type="t"), "validation")
    d.cards.admit(Facts("review", framed, demands={"done": c.Demand(5, ("shots",), ())}, type="t"), "validation")  # asked of another state


def test_an_artifact_deposited_before_the_demand_does_not_answer_it():
    d = grammar.parse(ASKED)
    old = Facts("review", {"framing": 2, "shots": 4}, demands=asked(place=5), type="t")
    with pytest.raises(DomainError):
        d.cards.admit(old, "validation")
    d.cards.admit(Facts("review", {"framing": 2, "shots": 6}, demands=asked(place=5), type="t"), "validation")


def test_an_optional_artifact_never_stops_a_card_and_a_type_the_card_does_not_declare_does_not_concern_it():
    d = grammar.parse(ASKED)
    d.cards.admit(Facts("review", {"framing": 2}, demands=asked(required=(), optional=("proto",)), type="t"), "validation")
    d.cards.admit(Facts("review", {"framing": 2}, demands=asked(required=("gone",), optional=()), type="t"), "validation")


def test_a_demand_adds_to_the_boards_rules_and_never_lifts_them():
    d = grammar.parse(ASKED)
    with pytest.raises(DomainError) as e:  # the framing is the board's rule: always there, whatever is demanded
        d.cards.admit(Facts("review", {"shots": 6}, demands=asked(), type="t"), "validation")
    assert e.value.why == "pour entrer dans validation, il faut un artefact « framing »"


def test_a_state_that_declares_demandable_applies_the_demands_once_and_one_that_does_not_asks_nothing():
    by_id = {x.id: x for x in grammar.parse(ASKED).cards.states}
    assert by_id["review"].demandable == ("shots", "proto")
    assert by_id["review"].when == (c.Demanded(),)  # added: what may be demanded is applied
    assert by_id["validation"].when == (c.Deposited("framing"), c.Demanded())  # written already: not doubled
    assert by_id["framing"].demandable == () and by_id["done"].demandable == ()
    with pytest.raises(DomainError) as e:  # a state that only applies demands, with nothing declared, offers no type
        grammar.parse(ASKED.replace('demandable = ["shots", "proto"]', "when = { demanded = true }")).cards.demand(
            Facts("framing", type="t"), "review", ["shots"], []
        )
    assert "ne se laisse rien demander" in e.value.why


def test_a_demand_names_only_the_types_the_step_makes_demandable():
    c = grammar.parse(ASKED).cards
    assert c.demand(Facts("framing", type="t"), "review", ["shots"], ["proto"])[0] == "review"
    with pytest.raises(DomainError) as e:
        c.demand(Facts("framing", type="t"), "review", ["shots"], ["framing"])  # declared by the type, not demandable for `review`
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "DEMAND")
    assert e.value.why == "« framing » ne se demande pas pour l'état « review » : shots, proto"


@pytest.mark.proves("536:C7")
def test_536_c7_cycle_demand_anytime_refuses_a_step_or_a_required_type():
    cards = grammar.parse(ASKED).cards
    f = Facts("framing", type="t")
    for to, required in (("review", []), ("", ["shots"])):
        with pytest.raises(DomainError) as e:
            cards.demand(f, to, required, ["proto"], anytime=True)
        assert (e.value.kind, e.value.code) == (Kind.INVALID, "DEMAND")
        assert e.value.why == "un souhait est sans étape et facultatif"
    with pytest.raises(DomainError) as e:
        cards.demand(f, "", [], [], anytime=True)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "DEMAND")
    with pytest.raises(DomainError) as e:
        cards.demand(f, "", [], ["gone"], anytime=True)  # a type the card does not declare
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "ARTIFACT")


@pytest.mark.proves("536:C3")
def test_536_c3_cycle_demand_anytime_takes_a_type_no_state_makes_demandable_and_returns_no_step():
    cards = grammar.parse(ASKED).cards
    # `framing` is demandable nowhere from `done`, and a card at `done` has no step ahead: a wish is still taken
    assert cards.demand(Facts("done", type="t"), "", [], ["framing", "proto", "framing"], anytime=True) == ("", (), ("framing", "proto"))


@pytest.mark.proves("536:C3")
def test_536_c3_a_wish_leaves_every_gate_as_it_was():
    d = grammar.parse(ASKED)
    framed = {"framing": 2}
    plain = Facts("review", framed, type="t")
    wished = Facts("review", framed, wishes={"shots": 9, "proto": 9}, type="t")
    assert d.cards.gates(wished) == d.cards.gates(plain)
    d.cards.admit(wished, "validation")  # `shots` was wished, not demanded: nothing holds the door


def test_536_cycle_demands_a_wish_is_wanted_with_no_state_optional_deposited_once_a_deposit_follows_it():
    cards = grammar.parse(ASKED).cards
    assert cards.demands(Facts("review", {"shots": 4}, wishes={"shots": 6}, type="t")) == [c.Wanted("", "shots", False, False, False)]
    assert cards.demands(Facts("review", {"shots": 7}, wishes={"shots": 6, "gone": 6}, type="t")) == [
        c.Wanted("", "shots", False, True, False)
    ]  # a type the card does not declare is left out


@pytest.mark.parametrize(
    ("value", "where"),
    [
        ('["plan"]', "states[1].demandable : 'plan' n'est pas un type d'artefact"),
        ('["diff", "diff"]', "states[1].demandable : diff est déclaré deux fois"),
        ("[]", "states[1].demandable : au moins un type d'artefact"),
        ('"diff"', "states[1].demandable : une liste est attendue"),
        ("[3]", "states[1].demandable"),
    ],
)
def test_demandable_is_a_list_of_artifact_types_the_board_declares_once_each(value, where):
    board = minimal(
        TYPE + '[[types.artifacts]]\nid = "diff"\n', states=f'[[states]]\nid = "a"\n[[states]]\nid = "b"\ndemandable = {value}\n'
    )
    assert where in refused(board)


@pytest.mark.parametrize(
    ("when", "where"),
    [
        ("{ demanded = false }", "states[1].when.demanded : true"),
        ('{ demanded = "oui" }', "states[1].when.demanded : true"),
        ('{ demanded = true, artifact = "diff" }', "states[1].when : une condition est"),
    ],
)
def test_the_demanded_condition_has_one_form(when, where):
    board = minimal(TYPE + '[[types.artifacts]]\nid = "diff"\n', states=f'[[states]]\nid = "a"\n[[states]]\nid = "b"\nwhen = {when}\n')
    assert where in refused(board)


def test_a_demand_aims_at_the_next_state_of_the_path_unless_one_ahead_is_named():
    c = grammar.parse(ASKED).cards
    here = Facts("framing", type="t")
    assert c.demand(here, "", ["shots"], ["proto"]) == ("review", ("shots",), ("proto",))
    assert c.demand(here, "validation", ["shots", "shots"], []) == ("validation", ("shots",), ())  # each type once
    assert c.demand(Facts("review", type="t"), "", [], ["proto"])[0] == "validation"


@pytest.mark.parametrize(
    ("state", "to", "required", "optional", "why"),
    [
        ("framing", "", [], [], "une demande nomme au moins un type d'artefact"),
        ("framing", "", ["shots"], ["shots"], "« shots » est demandé obligatoire et facultatif"),
        ("framing", "", ["plan"], [], "n'a pas de type d'artefact 'plan' : framing, shots, proto"),
        ("framing", "mars", ["shots"], [], "n'a pas d'état 'mars'"),
        ("review", "done", ["shots"], [], "l'état « done » ne se laisse rien demander"),
        ("framing", "", ["shots"], ["plan"], "n'a pas de type d'artefact 'plan'"),
        ("review", "framing", ["shots"], [], "une demande vise une étape à venir : validation, done"),
        ("review", "review", ["shots"], [], "une demande vise une étape à venir"),
        ("done", "", ["shots"], [], "une demande vise une étape à venir : aucune"),
        ("gone", "", ["shots"], [], "hors du chemin"),
    ],
)
def test_a_demand_is_refused_with_the_reason(state, to, required, optional, why):
    with pytest.raises(DomainError) as e:
        grammar.parse(ASKED).cards.demand(Facts(state, type="t"), to, required, optional)
    assert e.value.kind == Kind.INVALID and why in e.value.why


def test_the_demands_of_a_card_say_for_each_type_whether_it_is_required_deposited_and_asked_anyway_by_the_board():
    d = grammar.parse(ASKED)
    f = Facts("review", {"framing": 2, "proto": 7}, demands={"validation": c.Demand(5, ("shots", "framing"), ("proto",))}, type="t")
    got = [(x.state, x.type, x.required, x.deposited, x.missing, x.always) for x in d.cards.demands(f)]
    assert got == [
        ("validation", "shots", True, False, True, False),
        ("validation", "framing", True, False, True, True),  # the board asks it anyway; deposited before the demand: not an answer
        ("validation", "proto", False, True, False, False),  # deposited after it
    ]
    assert d.cards.demands(Facts("review", type="t")) == []


def test_a_demand_is_pending_while_it_is_not_served_and_its_step_is_still_ahead_and_required_wins_over_optional():
    cards = Cycles.of(grammar.parse(ASKED).cards).cards
    ask = {"validation": c.Demand(5, ("shots",), ("proto",))}
    assert cards.pending(Facts("framing", demands=ask, type="t")) == {"shots": "required", "proto": "optional"}
    served = Facts("framing", {"shots": 7}, demands=ask, type="t")
    assert cards.pending(served) == {"proto": "optional"}  # deposited after the demand: served
    early = Facts("framing", {"shots": 3}, demands=ask, type="t")
    assert cards.pending(early) == {"shots": "required", "proto": "optional"}  # deposited before it: not an answer
    gone = Facts("validation", demands={"review": c.Demand(5, ("shots",), ("proto",))}, type="t")
    assert cards.pending(gone) == {}  # its step is behind the card: an optional one never served would show for ever
    both = {"review": c.Demand(5, (), ("shots",)), "validation": c.Demand(6, ("shots",), ())}
    assert cards.pending(Facts("framing", demands=both, type="t")) == {"shots": "required"}
    assert cards.pending(Facts("framing", type="t")) == {}


def test_the_steps_a_demand_may_aim_at_are_the_states_ahead_on_the_path_that_apply_demands():
    c = grammar.parse(ASKED).cards
    assert [(s.id, s.demandable) for s in c.ask_steps(Facts("framing", type="t"))] == [
        ("review", ("shots", "proto")),
        ("validation", ("shots", "framing", "proto")),
    ]  # `done` declares none
    assert [s.id for s in c.ask_steps(Facts("review", type="t"))] == ["validation"]  # `review` itself is where the card is
    assert c.ask_steps(Facts("validation", type="t")) == ()  # nothing ahead applies demands
    assert c.ask_steps(Facts("gone", type="t")) == ()  # a stray has no step to come


def test_a_board_lists_its_posts_its_steward_its_stage_stewards_and_its_handlers():
    text = minimal(
        TYPE + 'label = "Idée"\nhandler = "satie"\n',
        states='[[states]]\nid = "todo"\nlabel = "À faire"\nsteward = "veilleur"\n',
    )
    assert [(label, p.function, [p.agent]) for label, p in grammar.parse(text).posts()] == [
        ("Board Steward", "board-steward", [m.STEWARD_ROLE]),
        ("Stage Steward de l'état « À faire »", "stage-steward", ["veilleur"]),
        ("Handler des cartes « Idée »", "handler", ["satie"]),
    ]


CAPTURES = '[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "screens"\nform = "captures"\n'


def test_a_captures_artifact_declares_its_axes_a_table_of_words_and_the_view_tells_them():
    d = grammar.parse(minimal(CAPTURES + 'axes = { device = ["mobile", "desktop"], theme = ["clair", "sombre"] }\n'))
    [a, *_] = d.cards.types[0].artifacts
    assert a.axes == (("device", ("mobile", "desktop")), ("theme", ("clair", "sombre")))
    assert [x.axes for x in grammar.parse(minimal(CAPTURES)).cards.types[0].artifacts] == [()]
    from debussy.cycle import ArtifactTypeView

    assert ArtifactTypeView.of(a).axes == {"device": ["mobile", "desktop"], "theme": ["clair", "sombre"]}


def test_axes_are_refused_outside_captures_and_when_they_are_not_a_few_words():
    risky = '[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "doc"\n'
    assert "captures" in refused(minimal(risky + 'axes = { device = ["a"] }\n'))
    bad = lambda axes: refused(minimal(CAPTURES + f"axes = {axes}\n"))  # noqa: E731
    assert "axes" in bad('["device"]')  # a table is expected
    assert "axes.Device" in bad('{ Device = ["a"] }')  # an axis is a word
    assert "axes.device" in bad("{ device = [] }")  # at least one value
    assert "axes.device" in bad('{ device = "mobile" }')  # a list
    assert "axes.device" in bad('{ device = ["a", "a"] }')  # unique values
    assert "axes.device" in bad('{ device = ["A b"] }')  # values are words
    assert "axes" in bad("{ a = ['x'], b = ['x'], c = ['x'], d = ['x'], e = ['x'] }")  # a few axes


FRAMING = '[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "framing"\n'


def test_a_file_artifact_declares_the_section_of_its_contract_and_the_view_tells_it():
    d = grammar.parse(minimal(FRAMING + 'contract = "Critères d\'acceptation"\n'))
    [a, *_] = d.cards.types[0].artifacts
    assert a.contract == "Critères d'acceptation"
    assert grammar.parse(minimal(FRAMING)).cards.types[0].artifacts[0].contract == ""
    from debussy.cycle import ArtifactTypeView

    assert ArtifactTypeView.of(a).contract == "Critères d'acceptation"


def test_a_contract_is_refused_outside_a_file_and_when_it_is_not_a_title_on_one_line():
    assert "file" in refused(minimal(CAPTURES + 'contract = "Critères"\n'))
    assert "contract" in refused(minimal(FRAMING + 'contract = ""\n'))
    assert "contract" in refused(minimal(FRAMING + 'contract = "a\\nb"\n'))
    assert "contract" in refused(minimal(FRAMING + "contract = 3\n"))


PLAN = 'id = "build-plan"\nplan = true\n'


def test_a_file_artifact_declares_it_carries_the_plan_block_of_a_card_type_with_a_contract():  # 311:C11
    both = minimal(FRAMING + 'contract = "Critères"\n[[types.artifacts]]\n' + PLAN)
    d = grammar.parse(both)
    assert [a.plan for a in d.cards.types[0].artifacts] == [False, True]
    from debussy.cycle import ArtifactTypeView

    assert ArtifactTypeView.of(d.cards.types[0].artifacts[1]).plan is True


def test_a_plan_is_refused_outside_a_file_twice_in_a_type_or_without_a_contract_beside_it():  # 311:C11
    contract = FRAMING + 'contract = "Critères"\n[[types.artifacts]]\n'
    assert "file" in refused(minimal(contract + PLAN + 'form = "link"\n'))
    assert "plan" in refused(minimal(contract + PLAN + '[[types.artifacts]]\nid = "other"\nplan = true\n'))
    assert "contrat" in refused(minimal(FRAMING + "\n[[types.artifacts]]\n" + PLAN))
    assert "plan" in refused(minimal(contract + PLAN.replace("true", "3")))


def test_the_plan_is_another_artifact_than_the_one_that_carries_the_contract():  # 311:C11
    both = minimal(FRAMING + 'contract = "Critères"\nplan = true\n')
    assert "contrat" in refused(both)


# ---- the handler: the key of a card type's post (ADR 0073)


def test_a_card_type_says_its_handler():
    d = grammar.parse(minimal(TYPE + 'handler = { agents = "x", brief = "Fais ceci." }\n'))
    assert d.cards.types[0].handler == c.Post("handler", "x", brief="Fais ceci.")


# ---- the steward: the key of the four posts that watch over a scope (ADR 0074)

STEWARDED = (
    '[board]\nname = "B"\nsteward = "chef"\n[[states]]\nid = "todo"\nsteward = "veilleur"\nsteward_after = "7d"\n'
    '[watch]\nsteward = "gardien"\nstalled = "30m"\n'
)


def test_a_board_says_its_stewards_at_each_scope():
    d = grammar.parse(STEWARDED)
    assert [(label, p.function, [p.agent]) for label, p in d.posts()] == [
        ("Board Steward", "board-steward", ["chef"]),
        ("Stage Steward de l'état « todo »", "stage-steward", ["veilleur"]),
        ("Task Steward", "task-steward", ["gardien"]),
    ]
    assert d.cards.states[0].steward_after == 7 * 24 * 60
    assert {k: v for k, v in m.FUNCTIONS.items() if "steward" in k} == {
        "board-steward": "Board Steward",
        "stage-steward": "Stage Steward",
        "task-steward": "Task Steward",
    }


def test_a_board_that_says_steward_false_has_none():
    assert grammar.parse('[board]\nname = "B"\nsteward = false\n[[states]]\nid = "todo"\n').steward is None


def test_a_board_whose_posts_name_an_agent_the_instance_lacks_says_the_key_it_writes():
    assert refused(STEWARDED, agents=["veilleur", "gardien"]).startswith("board.steward : l'agent 'chef' n'est déclaré ni")
    assert refused(STEWARDED, agents=["chef", "gardien"]).startswith("states[0].steward : l'agent 'veilleur'")
    assert refused(STEWARDED, agents=["chef", "veilleur"]).startswith("watch.steward : l'agent 'gardien'")


def test_a_steward_delay_without_a_stage_steward_says_to_add_the_steward_key():
    why = refused('[board]\nname = "B"\n[[states]]\nid = "todo"\nsteward_after = "1d"\n')
    assert "steward_after" in why and 'steward = "<agent>"' in why


@pytest.mark.proves("456:C3")
def test_the_grammar_of_a_dag_cites_its_bounds_its_refusals_and_says_no_method():
    from debussy.artifact import NODE_QUESTIONS_MAX, NODES_MAX

    typed = '[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "plan"\nlabel = "Le DAG"\nform = "dag"\ninteractive = "always"\n'
    text = prompts.card_type(grammar.parse(minimal(typed)).cards.types[0])
    assert "`plan` Le DAG (un DAG)" in text and "[[nodes]]" in text and "[[nodes.questions]]" in text
    assert f"{NODES_MAX} au plus" in text and f"de 1 à {NODE_QUESTIONS_MAX}" in text  # the constants, not figures copied by hand
    assert "reopen = true" in prompts.DAG and "dropped" in prompts.DAG  # the refusals
    assert not any(w in prompts.DAG for w in ("une fois par run", "sans raison", "rouvre toi-même", "ta relecture", "se suffisent"))
    assert "debussy " not in prompts.DAG
    plain = grammar.parse(minimal('[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "diff"\n'))
    assert "[[nodes]]" not in prompts.card_type(plain.cards.types[0])


def test_the_questionnaire_grammar_describes_the_background_and_cites_its_bound():
    from debussy.artifact import BACKGROUND_MAX

    assert "`background`" in prompts.QUESTIONNAIRE and str(BACKGROUND_MAX) in prompts.QUESTIONNAIRE


@pytest.mark.proves("456:C3")
def test_the_questionnaire_grammar_cites_the_bound_of_the_context_and_not_a_length_to_aim_at():
    from debussy.artifact import CONTEXT_MAX

    assert "`context`" in prompts.QUESTIONNAIRE and str(CONTEXT_MAX) in prompts.QUESTIONNAIRE
    assert "environ 250" not in prompts.QUESTIONNAIRE


@pytest.mark.proves("456:C3")
def test_the_questionnaire_grammar_says_only_what_the_deposit_checks():
    text = prompts.QUESTIONNAIRE
    assert "ne commence pas par un numéro" in text and "le dépôt le refuse" in text and "suspend le verdict" in text
    assert not any(w in text for w in ("se suffisent", "ta relecture", "Aucun renvoi", "ne renvoie pas à `background`"))


@pytest.mark.proves("456:C3")
def test_the_prototype_captures_and_server_grammars_keep_their_behaviour_and_say_no_method():
    assert "un seul message attend" in prompts.PROTOTYPE.lower() and "le dernier remplace" in prompts.PROTOTYPE
    assert not any(w in prompts.PROTOTYPE for w in ("n'en envoie pas deux", "ne bâtis pas sur un accusé"))
    assert "une seule version" in prompts.CAPTURES and "config de référence" in prompts.CAPTURES
    assert not any(w in prompts.CAPTURES for w in ("N'écris pas de `config`", "redéposer tout le flux"))
    assert "Le Directeur lance" in prompts.SERVER and "Pousse ce commit" not in prompts.SERVER


# ---- { children = "ended" } (ADR 0069, D7)

SPLIT = minimal(
    TYPE + '[[types.artifacts]]\nid = "framing"\n',
    states='[[states]]\nid = "framing"\n[[states]]\nid = "validation"\nwhen = { children = "ended" }\n[[states]]\nid = "done"\nend = "success"\n',
)


def mother(*children):
    return Facts("framing", type="t", children=tuple(children))


def test_the_children_condition_is_read_from_the_file():
    by_id = {x.id: x for x in grammar.parse(SPLIT).cards.states}
    assert by_id["validation"].when == (c.ChildrenEnded(),)


def test_a_card_enters_a_state_that_asks_its_sub_cards_ended_when_each_is_at_an_end_state_whatever_its_outcome():
    d = grammar.parse(SPLIT)
    d.cards.admit(mother(c.Child(2, "success"), c.Child(3, "failure")), "validation")


def test_a_card_with_no_sub_card_holds_the_children_condition():
    grammar.parse(SPLIT).cards.admit(mother(), "validation")


def test_a_sub_card_still_at_work_stops_its_parent_and_the_refusal_names_it():
    d = grammar.parse(SPLIT)
    with pytest.raises(DomainError) as e:
        d.cards.admit(mother(c.Child(2, "success"), c.Child(3, ""), c.Child(4, "")), "validation")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "CONDITION")
    assert e.value.why == "pour entrer dans validation, il faut que toutes ses sous-cartes soient terminées : 3, 4 sont en cours"


def test_the_children_condition_is_described_in_words():
    assert {s.id: s.when for s in Cycles.of(grammar.parse(SPLIT).cards).cards.states}["validation"] == "toutes ses sous-cartes terminées"


@pytest.mark.parametrize(
    ("when", "where"),
    [
        ('{ children = "all" }', 'states[1].when.children : "ended"'),
        ("{ children = true }", 'states[1].when.children : "ended"'),
        ('{ children = "ended", demanded = true }', "states[1].when : une condition est"),
    ],
)
def test_the_children_condition_has_one_form(when, where):
    assert where in refused(minimal(TYPE, states=f'[[states]]\nid = "a"\n[[states]]\nid = "b"\nwhen = {when}\n'))


# ---- { children = { decision = "<id>" } } (card 274)

FRAMED = minimal(
    TYPE
    + '[[types.artifacts]]\nid = "framing"\n[[types.decisions]]\nid = "framing"\non = ["framing"]\noptions = [{ id = "go", green = true }]\n',
    states='[[states]]\nid = "framing"\n[[states]]\nid = "ongoing"\nwhen = { children = { decision = "framing" } }\n[[states]]\nid = "done"\nend = "success"\n',
)


def test_a_condition_on_the_sub_cards_may_name_a_declared_decision():
    by_id = {x.id: x for x in grammar.parse(FRAMED).cards.states}
    assert by_id["ongoing"].when == (c.ChildrenDecided("framing"),)


@pytest.mark.parametrize(
    "when",
    ['{ children = { decision = "nope" } }', '{ children = "framed" }', '{ children = { decision = "framing", x = 1 } }'],
)
def test_a_condition_on_the_sub_cards_refuses_an_undeclared_decision_framed_and_any_other_key(when):
    text = FRAMED.replace('{ children = { decision = "framing" } }', when)
    why = refused(text)
    assert "children" in why and ('"ended"' in why or "décision" in why)


def test_an_ended_sub_card_counts_whatever_its_outcome():
    d = grammar.parse(FRAMED)
    for outcome in ("success", "failure"):
        d.cards.admit(mother(c.Child(2, outcome, ("framing",))), "ongoing")


def test_a_sub_card_whose_type_declares_no_such_decision_counts():
    grammar.parse(FRAMED).cards.admit(mother(c.Child(2, "", ())), "ongoing")


def test_no_sub_card_holds():
    grammar.parse(FRAMED).cards.admit(mother(), "ongoing")


def test_the_refusal_names_the_sub_cards_without_the_decision():
    d = grammar.parse(FRAMED)
    with pytest.raises(DomainError) as e:
        d.cards.admit(mother(c.Child(2, "", ()), c.Child(3, "", ("framing",)), c.Child(4, "", ("framing",))), "ongoing")
    assert e.value.why == (
        "pour entrer dans ongoing, il faut que toutes ses sous-cartes aient une décision verte « framing » : 3, 4 ne l'ont pas"
    )
    with pytest.raises(DomainError) as e:
        d.cards.admit(mother(c.Child(3, "", ("framing",))), "ongoing")
    assert e.value.why.endswith(": 3 ne l'a pas")


def test_the_sub_cards_decision_condition_is_described_in_words():
    assert {s.id: s.when for s in Cycles.of(grammar.parse(FRAMED).cards).cards.states}["ongoing"] == (
        "toutes ses sous-cartes avec une décision verte « framing »"
    )


def test_ended_implies_decided():
    import itertools

    outcomes, pendings = ("", "success", "failure"), ((), ("framing",))
    t = grammar.parse(FRAMED).cards.type("t")
    assert t is not None
    kids = [c.Child(n, o, p) for n, (o, p) in enumerate(itertools.product(outcomes, pendings), 1)]
    for r in range(len(kids) + 1):
        for sub in itertools.combinations(kids, r):
            f = mother(*sub)
            if c.holds(t, c.ChildrenEnded(), f):
                assert c.holds(t, c.ChildrenDecided("framing"), f)


# ---- [split] parent (ADR 0069)

SPLIT_STATES = '[[states]]\nid = "framing"\n[[states]]\nid = "build"\n[[states]]\nid = "delivered"\nend = "success"\nwhen = { children = "ended" }\n[[states]]\nid = "closed"\nend = "failure"\n'
SPLIT_TYPES = (
    '[[types]]\nid = "work"\nlabel = "Travail"\n[[types]]\nid = "large"\nlabel = "Large"\nstates = ["framing", "build", "delivered"]\n'
)


def split_board(split='[split]\nparent = "large"\n'):
    return grammar.parse(minimal(SPLIT_TYPES + split, states=SPLIT_STATES))


def test_split_parent_is_read_from_the_file():
    assert split_board().cards.parent == "large"


def test_a_board_without_split_has_no_parent_type():
    d = split_board("")
    assert d.cards.parent == "" and d.cards.parent_type(Facts(state="framing", type="work")) is None


def test_without_a_key_no_type_is_a_parent_type_whatever_the_card_s_type():
    d = split_board("")
    assert d.cards.parent_type(Facts(state="framing", type="large")) is None


def test_a_split_that_names_no_type_of_the_board_is_refused():
    why = refused(minimal(SPLIT_TYPES + '[split]\nparent = "huge"\n', states=SPLIT_STATES))
    assert "split.parent" in why and "work, large" in why


def test_an_unknown_key_of_split_is_refused():
    assert "split" in refused(minimal(SPLIT_TYPES + '[split]\nparent = "large"\nnope = 1\n', states=SPLIT_STATES))


def test_split_without_parent_is_refused():
    assert "split.parent" in refused(minimal(SPLIT_TYPES + "[split]\n", states=SPLIT_STATES))


def test_the_parent_type_is_none_without_a_key_or_for_a_card_already_of_it_else_the_type_its_path_holds():
    d = split_board()
    assert d.cards.parent_type(Facts(state="framing", type="large")) is None
    mother = Facts(state="framing", type="work")
    assert [t.id for t in (d.cards.parent_type(mother), Cycles.of(d.cards).cards.parent_type(mother)) if t] == ["large", "large"]


def test_a_parent_type_whose_path_misses_the_state_refuses_the_split_in_french():
    with pytest.raises(DomainError) as e:
        split_board().cards.parent_type(Facts(state="closed", type="work"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "PATH") and "ne se découpe pas à cet état" in e.value.why


GATE = '[[states]]\nid = "delivered"\nend = "success"\nwhen = { children = "ended" }\n'
LARGE = '[[types]]\nid = "work"\nlabel = "Travail"\n[[types]]\nid = "large"\nlabel = "Large"\nfrom = {{ delivered = {src} }}\n'
LEVELS = '[[states]]\nid = "framing"\n[[states]]\nid = "go"\n' + GATE


@pytest.mark.proves("418:C4")
def test_a_split_parent_with_no_gate_reading_its_sub_cards_ahead_of_its_birth_is_refused():
    why = refused(minimal(LARGE.format(src='["go"]') + '[split]\nparent = "large"\n', states=LEVELS))
    assert "split.parent" in why and "large" in why and "framing" in why


def test_the_board_of_debussy_reads_its_split_parent_delivered_from_framing_and_go():
    d = grammar.parse(minimal(LARGE.format(src='["framing", "go"]') + '[split]\nparent = "large"\n', states=LEVELS))
    large = d.cards.type("large")
    assert large is not None and d.cards.reunites(large, "framing")


WIDE = (
    '[[states]]\nid = "framing"\n[[states]]\nid = "plan"\n[[states]]\nid = "build"\n'
    '[[states]]\nid = "delivered"\nend = "success"\nwhen = { children = "ended" }\n'
)


def wide(large):
    return minimal('[[types]]\nid = "work"\nlabel = "Travail"\n' + large + '[split]\nparent = "large"\n', states=WIDE)


@pytest.mark.proves("573:C8")
def test_a_split_parent_that_misses_a_state_another_type_goes_through_is_refused_with_its_name():
    why = refused(wide('[[types]]\nid = "large"\nlabel = "Large"\nstates = ["framing", "plan", "delivered"]\n'))
    assert "split.parent" in why and "build" in why and "large" in why


@pytest.mark.proves("573:C8")
def test_a_split_parent_with_no_reunion_in_one_step_from_a_state_it_goes_through_is_refused_with_its_name():
    large = '[[types]]\nid = "large"\nlabel = "Large"\nfrom = { delivered = ["framing"] }\n'
    why = refused(wide(large))
    assert "split.parent" in why and "plan" in why


@pytest.mark.proves("573:C8")
def test_a_split_parent_widened_to_every_state_with_a_reunion_from_each_is_read():
    large = '[[types]]\nid = "large"\nlabel = "Large"\nfrom = { delivered = ["framing", "plan", "build"] }\n'
    assert grammar.parse(wide(large)).cards.parent == "large"


def test_a_split_parent_alone_on_its_board_is_checked_at_its_birth_only():
    states = '[[states]]\nid = "framing"\n[[states]]\nid = "build"\n[[states]]\nid = "delivered"\nend = "success"\nwhen = { children = "ended" }\n'
    large = '[[types]]\nid = "large"\nlabel = "Large"\nstates = ["framing", "delivered"]\n[split]\nparent = "large"\n'
    assert grammar.parse(minimal(large, states=states)).cards.parent == "large"


def tied(types, states):
    return grammar.parse(minimal(types, states=states)).cards


HEAD = '[[types]]\nid = "work"\nlabel = "Travail"\n'


def test_a_state_with_no_from_has_a_gate_that_reads_its_sub_cards_ahead():
    cards = tied(HEAD, '[[states]]\nid = "framing"\n' + GATE)
    assert cards.reunites(cards.types[0], "framing")


def test_a_gate_is_ahead_in_one_step_not_in_the_graph():
    cards = tied(HEAD, '[[states]]\nid = "framing"\n[[states]]\nid = "go"\n' + GATE.replace("\n", '\nfrom = ["go"]\n', 1))
    t = cards.types[0]
    assert not cards.reunites(t, "framing") and cards.reunites(t, "go")


def test_a_gate_on_the_decision_of_the_sub_cards_counts_as_well():
    gate = '[[states]]\nid = "ongoing"\nwhen = { children = { decision = "framing" } }\n'
    types = (
        HEAD
        + '[[types.artifacts]]\nid = "framing"\nlabel = "Cadrage"\n[[types.decisions]]\nid = "framing"\nlabel = "Cadrage"\non = ["framing"]\noptions = [{ id = "go", label = "Go", green = true }]\n'
    )
    cards = tied(types, '[[states]]\nid = "framing"\n' + gate)
    assert cards.reunites(cards.types[0], "framing")


def test_a_gate_that_reads_no_sub_card_is_no_reunion_and_the_state_itself_is_not_ahead():
    cards = tied(HEAD, '[[states]]\nid = "framing"\nwhen = { children = "ended" }\n[[states]]\nid = "go"\n')
    assert not cards.reunites(cards.types[0], "framing") and cards.reunites(cards.types[0], "go")


def test_parent_type_refuses_a_mother_with_no_reunion_through_the_cycles_too():
    d = grammar.parse(minimal(SPLIT_TYPES, states=SPLIT_STATES.replace('when = { children = "ended" }\n', "")))
    for cards in (d.cards, Cycles.of(d.cards).cards):
        with pytest.raises(DomainError) as e:
            cards.parent_type(Facts(state="framing", type="work"))
        assert (e.value.kind, e.value.code) == (Kind.REFUSED, "NO_REUNION")


# ---- the form `server` (ADR 0097): it cites a recipe, and takes no command of its own

SERVER = '[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "app"\nlabel = "L\'application"\nform = "server"\n'


def test_a_server_without_a_recipe_is_refused_on_recipe():
    assert refused(minimal(SERVER)).startswith("types[0].artifacts[0].recipe : un serveur cite une recette")


# ---- the recipe (ADR 0099): `[[recipes]]`, cited by a `server` with `recipe =`

RECIPE = '[[recipes]]\nid = "apercu"\nlabel = "Aperçu"\nrun = "node preview.mjs --port {port}"\ncwd = "core/console"\nready = "3m"\n'
CITING = '[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "app"\nform = "server"\nrecipe = "apercu"\n'


def test_a_server_cites_a_recipe_and_takes_its_command_folder_repository_and_delay():
    repos = '[[repositories]]\nid = "api"\nrepository = "acme/api"\ndefault = true\n'
    d = grammar.parse(minimal(repos + RECIPE.replace('ready = "3m"', 'ready = "3m"\nrepository = "api"') + CITING))
    [r] = d.recipes
    assert (r.id, r.label, r.argv, r.cwd, r.repository, r.ready) == (
        "apercu",
        "Aperçu",
        ("node", "preview.mjs", "--port", "{port}"),
        "core/console",
        "api",
        180,
    )
    [a] = d.cards.types[0].artifacts
    assert (a.recipe, a.run, a.cwd, a.repository, a.ready) == ("apercu", r.argv, "core/console", "api", 180)


def test_a_recipe_with_no_ready_leaves_the_default_of_the_chantier():
    d = grammar.parse(minimal(RECIPE.replace('ready = "3m"\n', "") + CITING))
    assert (d.recipes[0].ready, d.cards.types[0].artifacts[0].ready) == (0, 0)


def test_one_recipe_cited_by_two_types_gives_both_the_same_command():
    two = CITING + CITING.replace('id = "idea"', 'id = "other"')
    d = grammar.parse(minimal(RECIPE + two))
    a, b = (t.artifacts[0] for t in d.cards.types)
    assert (a.run, a.cwd, a.ready, a.recipe) == (b.run, b.cwd, b.ready, b.recipe) and a.run


@pytest.mark.parametrize(
    ("text", "place"),
    [
        (RECIPE + CITING.replace('"apercu"\n', '"inconnue"\n'), "types[0].artifacts[0].recipe"),
        (RECIPE + RECIPE + CITING, "recipes"),  # two at one id
        (RECIPE.replace("cwd", "dir") + CITING, "recipes[0].dir"),  # an unknown key
        (RECIPE + RECIPE.replace("apercu", "autre") + CITING, "recipes[1]"),  # nobody cites it
        (RECIPE + CITING.replace("server", "questionnaire"), "types[0].artifacts[0].recipe"),  # not on a form that cites none
        (RECIPE + CITING + 'run = "make"\n', "types[0].artifacts[0].run"),  # a recipe and flat keys
        (RECIPE + CITING + 'cwd = "web"\n', "types[0].artifacts[0].cwd"),
        (RECIPE + CITING + 'repository = ""\n', "types[0].artifacts[0].repository"),
        (RECIPE.replace("{port}", "{out}") + CITING, "recipes[0].run"),  # `{out}` is for what produces files
        (RECIPE.replace('"3m"', '"30s"') + CITING, "recipes[0].ready"),
        (RECIPE.replace('"3m"', '"2h"') + CITING, "recipes[0].ready"),
        (RECIPE.replace('run = "node preview.mjs --port {port}"', 'run = "make; make"') + CITING, "recipes[0].run"),
        (RECIPE.replace('cwd = "core/console"', 'cwd = "../x"') + CITING, "recipes[0].cwd"),
        (RECIPE.replace('ready = "3m"', 'repository = "web"') + CITING, "recipes[0].repository"),
    ],
)
def test_a_recipe_out_of_the_grammar_is_refused_with_its_place(text, place):
    assert place in refused(minimal(text))


def test_an_unknown_recipe_is_refused_listing_the_recipes():
    assert "apercu" in refused(minimal(RECIPE + CITING.replace('"apercu"\n', '"inconnue"\n')))


# ---- the recipe of captures and files (ADR 0099): `{out}` is where they leave what they produce

SHOTS = (
    '[[recipes]]\nid = "parcours"\nlabel = "Parcours réel (e2e)"\nrun = "env E2E_SHOTS={out} pnpm e2e"\ncwd = "core/console"\n'
    'skill = "demo"\n'
)
CAPTURING = '[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "demo"\nform = "captures"\nrecipe = "parcours"\n'


def test_captures_cite_a_recipe_with_out_and_take_its_command_and_skill():
    d = grammar.parse(minimal(SHOTS + CAPTURING))
    a = d.cards.types[0].artifacts[0]
    assert (a.recipe, a.run, a.cwd, a.skill, a.ready) == ("parcours", ("env", "E2E_SHOTS={out}", "pnpm", "e2e"), "core/console", "demo", 0)
    assert d.recipes[0].skill == "demo"


def test_a_file_type_cites_a_recipe_with_out():
    d = grammar.parse(minimal(SHOTS + CAPTURING.replace("captures", "file")))
    assert d.cards.types[0].artifacts[0].recipe == "parcours"


@pytest.mark.parametrize(
    ("text", "place"),
    [
        (SHOTS.replace("E2E_SHOTS={out}", "E2E_SHOTS=x") + CAPTURING, "recipes[0].run"),  # no {out}
        (SHOTS + CAPTURING + '[[types.artifacts]]\nid = "app"\nform = "server"\nrecipe = "parcours"\n', "recipes[0].run"),  # both
        (SHOTS + 'ready = "3m"\n' + CAPTURING, "recipes[0].ready"),  # ready, no server
        (SHOTS + CAPTURING.replace("captures", "questionnaire"), "types[0].artifacts[0].recipe"),
        (SHOTS + CAPTURING.replace("captures", "link"), "recipes[0].run"),  # a link's recipe takes no {out}
        (SHOTS + CAPTURING.replace("captures", "prototype"), "types[0].artifacts[0].recipe"),
        (SHOTS + CAPTURING.replace("captures", "dag"), "types[0].artifacts[0].recipe"),
        (SHOTS + CAPTURING + 'skill = "other"\n', "types[0].artifacts[0].skill"),  # one source
        (SHOTS.replace('skill = "demo"', 'skill = "a b"') + CAPTURING, "recipes[0].skill"),
    ],
)
def test_a_recipe_of_captures_or_files_out_of_the_grammar_is_refused_with_its_place(text, place):
    assert place in refused(minimal(text))


def test_a_recipe_cited_by_a_server_and_by_captures_is_refused_saying_why():
    both = SHOTS + CAPTURING + '[[types.artifacts]]\nid = "app"\nform = "server"\nrecipe = "parcours"\n'
    assert "{out}" in refused(minimal(both))


# ---- the recipe of a link (card 471): the command that merges a pull request, launched by the Director

MERGE = '[[recipes]]\nid = "fusion"\nlabel = "Fusion"\nrun = "gh pr merge {url} --squash"\n'
LINKING = '[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "pull"\nform = "link"\nrecipe = "fusion"\n'


@pytest.mark.proves("471:C2")
def test_a_link_cites_a_recipe_with_the_four_variables():
    run = 'run = "sh merge.sh {url} {number} {repository} {card}"\n'
    d = grammar.parse(minimal(MERGE.replace('run = "gh pr merge {url} --squash"\n', run) + LINKING))
    a = d.cards.types[0].artifacts[0]
    assert (a.form, a.recipe, a.run[-4:], a.cwd, a.repository, a.ready) == (
        "link",
        "fusion",
        ("{url}", "{number}", "{repository}", "{card}"),
        "",
        "",
        0,
    )


@pytest.mark.proves("471:C2")
@pytest.mark.parametrize(
    ("text", "place"),
    [
        (MERGE.replace("{url}", "{out}") + LINKING, "recipes[0].run"),
        (MERGE.replace("{url}", "{port}") + LINKING, "recipes[0].run"),
        (MERGE.replace("{url}", "{branch}") + LINKING, "recipes[0].run"),
        (MERGE + 'ready = "3m"\n' + LINKING, "recipes[0].ready"),
        (MERGE + 'cwd = "core"\n' + LINKING, "recipes[0].cwd"),
        (MERGE + 'repository = "api"\n' + LINKING, "recipes[0].repository"),
        (
            MERGE + LINKING + '[[types.artifacts]]\nid = "app"\nform = "server"\nrecipe = "fusion"\n',
            "recipes[0].run",
        ),  # a link and a server
        (
            SHOTS + CAPTURING + LINKING.replace("fusion", "parcours").replace('[[types]]\nid = "idea"\n', "").replace("pull", "p2"),
            "recipes[0].run",
        ),
    ],
)
def test_a_recipe_cited_by_a_link_is_refused_with_its_place(text, place):
    assert place in refused(minimal(text))


# ---- the recipe of publication (card 545): the command that publishes a review on a pull request

PUBLISH = '[[recipes]]\nid = "revue"\nlabel = "Revue"\nrun = "gh api --input {review} repos/{repository}/pulls/{number}/reviews"\n'
PUBLISHING = LINKING.replace('recipe = "fusion"\n', 'recipe = "fusion"\npublish = "revue"\n')


def test_a_link_cites_a_publish_recipe_with_the_review_variable():
    d = grammar.parse(minimal(MERGE + PUBLISH + PUBLISHING))
    a = d.cards.types[0].artifacts[0]
    assert (a.recipe, a.publish, a.publish_run[0], "{review}" in a.publish_run) == ("fusion", "revue", "gh", True)
    assert "{review}" not in " ".join(a.run)


@pytest.mark.parametrize(
    ("text", "place"),
    [
        (MERGE.replace("{url}", "{review}") + PUBLISH + PUBLISHING, "recipes[0].run"),  # {review} in a merge recipe
        (MERGE + PUBLISH.replace("{number}", "{branch}") + PUBLISHING, "recipes[1].run"),  # unknown variable
        (MERGE + PUBLISH.replace("{number}", "{out}") + PUBLISHING, "recipes[1].run"),
        (MERGE + PUBLISH + PUBLISHING.replace('publish = "revue"', 'publish = "fusion"'), "recipes[0].run"),  # one use
        (MERGE + PUBLISH + '[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "f"\npublish = "revue"\n', "publish"),  # not a link
        (MERGE + PUBLISH + "cwd = 'core'\n" + PUBLISHING, "recipes[1].cwd"),
    ],
)
def test_a_publish_recipe_is_refused_with_its_place(text, place):
    assert place in refused(minimal(text))


def test_the_card_type_text_tells_the_handler_the_director_publishes():
    d = grammar.parse(minimal(MERGE + PUBLISH + PUBLISHING))
    assert "Publiée par le Directeur depuis la carte, PR par PR." in prompts.card_type(d.cards.types[0], d.recipes)


def test_the_card_type_text_tells_the_handler_the_director_merges():
    d = grammar.parse(minimal(MERGE + LINKING))
    text = prompts.card_type(d.cards.types[0], d.recipes)
    assert "Recette `fusion` « Fusion » : `gh pr merge {url} --squash`" in text
    assert "Lancée par le Directeur depuis la carte, PR par PR ; le résultat t'est dit par un message." in text


def test_the_card_type_text_says_the_recipe_of_an_artifact():
    d = grammar.parse(minimal(SHOTS + CAPTURING))
    text = prompts.card_type(d.cards.types[0], d.recipes)
    assert "Recette `parcours` « Parcours réel (e2e) » : `env E2E_SHOTS={out} pnpm e2e`, dans `core/console`" in text
    assert "charge le skill `demo`" in text
    assert "Produit par sa recette : Debussy la lance" in text and "il ne se dépose pas à la main" in text
    assert "debussy card" not in text  # no command of the CLI told to the agent


def test_captures_that_cite_a_recipe_are_still_captures_in_the_grammar():
    d = grammar.parse(minimal(SHOTS + CAPTURING))
    assert d.cards.types[0].artifacts[0].form == "captures"  # the deposit by hand is refused by Card (T3)


# ---- { tested = true } (card 187, T4)

TESTED = minimal(
    TYPE,
    states='[[states]]\nid = "build"\n[[states]]\nid = "validation"\nwhen = { tested = true }\n[[states]]\nid = "done"\nend = "success"\n',
)


def test_fold_keeps_the_last_clean_measure():
    lines = [
        Said(1, "measured", {"dirty": ""}),
        Said(2, "measured", {"dirty": "1"}),  # a dirty tree proves nothing
        Said(3, "measured", {"dirty": ""}),
        Said(4, "measured", {"dirty": "1"}),
    ]
    assert fold(lines)[3] == 3
    assert fold(lines[1:2])[3] == 0 and fold([Said(None, "measured", {"dirty": ""})])[3] == 0


def test_the_tested_condition_is_read_from_the_file_and_described_in_words():
    by_id = {x.id: x for x in grammar.parse(TESTED).cards.states}
    assert by_id["validation"].when == (c.Tested(),)
    assert {s.id: s.when for s in Cycles.of(grammar.parse(TESTED).cards).cards.states}["validation"] == (
        "des tests verts, mesurés depuis son entrée dans l'état"
    )


@pytest.mark.parametrize("when", ["{ tested = false }", '{ tested = "yes" }', "{ tested = true, demanded = true }"])
def test_the_tested_condition_has_one_form(when):
    assert "states[1].when" in refused(minimal(TYPE, states=f'[[states]]\nid = "a"\n[[states]]\nid = "b"\nwhen = {when}\n'))


def test_tested_holds_only_after_a_clean_measure_since_the_card_entered_its_state():
    cards = grammar.parse(TESTED).cards

    def at(*lines, tested):
        moved = max((i for i, k in lines if k == "state"), default=0)
        return Facts("build", type="t", lines=tuple(c.Line(i, k) for i, k in lines), tested=tested, moved=moved)

    def refusal(f):
        with pytest.raises(DomainError) as e:
            cards.admit(f, "validation")
        assert (e.value.kind, e.value.code) == (Kind.REFUSED, "CONDITION")
        return e.value.why

    assert (
        refusal(at((1, "state"), tested=0)) == "pour entrer dans validation, il faut des tests verts, mesurés depuis son entrée dans l'état"
    )
    refusal(at((1, "measured"), (2, "state"), tested=1))  # measured before the card entered its state
    cards.admit(at((1, "state"), (2, "measured"), tested=2), "validation")
    refusal(at((1, "state"), (2, "measured"), tested=0))  # the measure after was dirty


def test_the_page_of_a_board_reads_measured_lines_only_if_it_asks_tested():
    assert "measured" in Cycles.of(grammar.parse(TESTED).cards).cards.weighed
    assert "measured" not in Cycles.of(grammar.parse(SPLIT).cards).cards.weighed


REVIEW_TYPE = 'id = "review"\nfindings = true\n'


@pytest.mark.proves("309:C3")
def test_a_board_marks_the_type_that_carries_findings():
    d = grammar.parse(minimal(FRAMING + 'contract = "Critères"\n[[types.artifacts]]\n' + REVIEW_TYPE))
    assert [a.findings for a in d.cards.types[0].artifacts] == [False, True]
    from debussy.cycle import ArtifactTypeView

    assert ArtifactTypeView.of(d.cards.types[0].artifacts[1]).findings is True


@pytest.mark.proves("309:C3")
def test_findings_are_refused_outside_a_file_twice_in_a_type_or_with_another_value_than_a_flag():
    body = FRAMING + "\n[[types.artifacts]]\n" + REVIEW_TYPE
    assert "file" in refused(minimal(body + 'form = "link"\n'))
    assert "findings" in refused(minimal(body + '[[types.artifacts]]\nid = "other"\nfindings = true\n'))
    assert "findings" in refused(minimal(body.replace("true", "3")))


HANDOFF_TYPE = 'id = "remise"\nhandoff = true\n'


def test_a_board_marks_the_type_that_is_its_handoff():
    d = grammar.parse(minimal(FRAMING + "\n[[types.artifacts]]\n" + HANDOFF_TYPE))
    assert [a.handoff for a in d.cards.types[0].artifacts] == [False, True]
    from debussy.cycle import ArtifactTypeView

    assert ArtifactTypeView.of(d.cards.types[0].artifacts[1]).handoff is True
    for form in ("link", "captures"):
        extra = 'axes = { theme = ["a"] }\n' if form == "captures" else ""
        grammar.parse(minimal(FRAMING + "\n[[types.artifacts]]\n" + HANDOFF_TYPE + f'form = "{form}"\n{extra}'))


def test_a_handoff_is_refused_twice_in_a_type_on_a_form_that_cannot_hold_it_or_with_another_value_than_a_flag():
    body = FRAMING + "\n[[types.artifacts]]\n" + HANDOFF_TYPE
    assert "une seule remise" in refused(minimal(body + '[[types.artifacts]]\nid = "other"\nhandoff = true\n'))
    assert "remise" in refused(minimal(body + 'form = "questionnaire"\n'))
    assert "handoff" in refused(minimal(body.replace("true", "3")))


# ---- the former forms (ADR 0056, 0073, 0074, 0097, 0065) are read no more: each is an unknown key, at its place


@pytest.mark.parametrize(
    ("text", "place"),
    [
        (minimal(TYPE + 'orchestrator = "a"\n'), "types[0].orchestrator"),
        ('[board]\nname = "B"\nmaster = "a"\n[[states]]\nid = "todo"\n', "board.master"),
        (minimal(states='[[states]]\nid = "todo"\nmaster = "a"\n'), "states[0].master"),
        (minimal(states='[[states]]\nid = "todo"\nmaster_after = "1d"\n'), "states[0].master_after"),
        (minimal('[watch]\nmaster = "a"\nstalled = "1h"\n'), "watch.master"),
        (minimal(DECISION.format(options='{ id = "ok", label = "Ok" }') + 'by = "director"\n'), "types[0].decisions[0].by"),
        ('[board]\nname = "B"\nrepository = "acme/site"\n[[states]]\nid = "todo"\n', "board.repository"),
        (minimal(SERVER + 'run = "make serve"\n'), "types[0].artifacts[0].run"),
        (minimal(SERVER + 'cwd = "web"\n'), "types[0].artifacts[0].cwd"),
        (minimal(SERVER + 'repository = "api"\n'), "types[0].artifacts[0].repository"),
        ('orchestrator = "x"\n' + minimal(), "orchestrator"),
        ('master = "x"\n' + minimal(), "master"),
    ],
)
def test_a_former_form_is_an_unknown_key_at_its_place(text, place):
    why = refused(text)
    assert why.startswith(f"{place} : clé inconnue"), why


WALKTHROUGH_TYPE = 'id = "visite"\nwalkthrough = true\n'


@pytest.mark.proves("457:C1")
def test_a_board_marks_the_type_that_carries_the_walkthrough():
    d = grammar.parse(minimal(FRAMING + "\n[[types.artifacts]]\n" + WALKTHROUGH_TYPE))
    assert [a.walkthrough for a in d.cards.types[0].artifacts] == [False, True]
    from debussy.cycle import ArtifactTypeView

    assert ArtifactTypeView.of(d.cards.types[0].artifacts[1]).walkthrough is True


@pytest.mark.proves("525:C3")
def test_a_type_that_carries_a_walkthrough_tells_its_grammar_and_one_that_does_not_says_nothing():
    from debussy.artifact import STEPS_MAX

    with_it = grammar.parse(minimal(FRAMING + "\n[[types.artifacts]]\n" + WALKTHROUGH_TYPE))
    told = prompts.card_type(with_it.cards.types[0])
    assert "`visite`" in told and "(une visite)" in told
    assert prompts.WALKTHROUGH in told and f"{STEPS_MAX} étapes" in told
    assert "légende" in prompts.WALKTHROUGH
    assert prompts.WALKTHROUGH not in prompts.card_type(grammar.parse(minimal(FRAMING)).cards.types[0])


@pytest.mark.proves("457:C1")
def test_a_walkthrough_is_refused_outside_a_file_twice_in_a_type_beside_a_plan_a_review_or_a_contract_and_with_another_value_than_a_flag():
    body = FRAMING + "\n[[types.artifacts]]\n" + WALKTHROUGH_TYPE
    assert "file" in refused(minimal(body + 'form = "link"\n'))
    assert "une seule visite" in refused(minimal(body + '[[types.artifacts]]\nid = "other"\nwalkthrough = true\n'))
    assert "walkthrough" in refused(minimal(body.replace("true", "3")))
    for other in ("plan = true\n", "findings = true\n", 'contract = "Critères"\n'):
        assert "visite" in refused(minimal(body + other))


QUESTIONS = FEEDBACK.replace(
    '[[states]]\nid = "todo"',
    '[[types.journal]]\nid = "question"\nlabel = "Question"\nby = "session"\n\n[[types.journal]]\nid = "answer"\nlabel = "Réponse"\nby = "director"\nanswers = "question"\n\n'
    '[[types.journal]]\nid = "ask"\nlabel = "Demande"\nby = "session"\n\n[[types.journal]]\nid = "feedback"\nlabel = "Retour"\nby = "session"\nanswers = "ask"\n\n[[states]]\nid = "todo"',
    1,
)


@pytest.mark.proves("544:C4")
def test_a_line_that_waits_for_its_answer_shuts_the_gate_in_the_hand_of_whoever_answers_it():
    cards = grammar.parse(QUESTIONS).cards
    pieces = {"a": 2, "b": 3}
    waiting = Facts("todo", pieces, lines=(c.Line(4, "question"),))
    assert [x.id for x in cards.awaited(waiting)] == []
    [(_, [r])] = [(x, why) for x, why in cards.held(waiting)]
    assert (r.kind, r.who, r.line) == ("question", "director", 4)
    with pytest.raises(DomainError) as e:
        cards.allow(waiting, "d", "go", "")
    assert e.value.code == "NOT_RECEIVABLE" and "question en attente (main : le Directeur)" in e.value.why  # the refusal names who answers
    answered = Facts("todo", pieces, lines=(c.Line(4, "question"), c.Line(5, "answer", 4)))
    assert [x.id for x in cards.awaited(answered)] == ["d"]  # the answer reopens it
    [(_, [r])] = cards.held(Facts("todo", pieces, lines=(c.Line(4, "ask"),)))
    assert (r.kind, r.who) == ("question", "handler")  # a kind that a session answers: the handler's hand
    with pytest.raises(DomainError) as e:
        cards.allow(Facts("todo", pieces, lines=(c.Line(4, "ask"),)), "d", "go", "")
    assert "question en attente (main : le handler)" in e.value.why


@pytest.mark.proves("544:C4")
def test_a_questionnaire_that_waits_is_named_by_its_label_and_its_type():
    cards = grammar.parse(QUESTIONS).cards
    [(_, [r])] = cards.held(Facts("todo", {"a": 2, "b": 3}, unresolved=("a",)))
    assert (r.kind, r.who, r.type, r.label) == ("question", "director", "a", "A")


@pytest.mark.proves("544:C9")
def test_a_verdict_is_awaited_from_the_handlers_rest_when_a_message_was_told_after_its_deposits():
    from debussy.cycle.model import awaiting_since

    at = {2: "2026-12-01T10:00:00Z"}
    on, rest = [["a"]], "2026-12-01T12:00:00Z"
    assert awaiting_since(on, {"a": 2}, at, "", (), "", rest) == "2026-12-01T10:00:00Z"  # nothing told
    assert awaiting_since(on, {"a": 2}, at, "", (), "2026-12-01T11:00:00Z", rest) == rest  # told after the deposit: from the rest
    assert (
        awaiting_since(on, {"a": 2}, at, "", (), "2026-12-01T09:00:00Z", rest) == "2026-12-01T10:00:00Z"
    )  # told before it: the deposit's date


def test_a_type_may_ask_not_to_be_named_in_a_thread_and_says_so_only_with_a_flag():  # card 555, the citations
    d = grammar.parse(minimal(FRAMING + '\n[[types.artifacts]]\nid = "discret"\ncite = false\n'))
    assert [a.cite for a in d.cards.types[0].artifacts] == [True, False]
    from debussy.cycle import ArtifactTypeView

    assert ArtifactTypeView.of(d.cards.types[0].artifacts[1]).cite is False
    with pytest.raises(Exception, match="true ou false"):
        grammar.parse(minimal(FRAMING + '\n[[types.artifacts]]\nid = "discret"\ncite = "non"\n'))
