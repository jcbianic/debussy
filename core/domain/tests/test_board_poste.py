"""A board without a Board Steward (`steward = false`) and a board that takes the post model (`model = "poste"`, ADR 0051): the grammar
reads both, the model's definition is the core's, `Boards` refuses to speak to a steward that is not there."""

import pytest

from debussy.board import Boards, GroupIssues, NewType, Synced, grammar, poste
from debussy.ids import is_issued
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.schema import open_ledger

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


# ---- steward = false


def test_a_board_has_the_core_s_board_steward_unless_its_file_says_it_has_none():
    assert grammar.parse(ORDINARY).steward is not None
    x = grammar.parse(ORDINARY.replace('name = "Livraison"', 'name = "Livraison"\nsteward = false'))
    assert x.steward is None
    assert "Board Steward" not in [label for label, _ in x.posts()]


@pytest.mark.parametrize("value", ["true", "0", '""', "[]"])
def test_steward_is_false_or_a_post_nothing_else(value):
    assert "board.steward" in refusal(ORDINARY.replace('name = "Livraison"', f'name = "Livraison"\nsteward = {value}'))


def test_a_board_without_steward_shows_none_and_refuses_to_be_spoken_to(world):
    b = world.define("seul", ORDINARY.replace('name = "Livraison"', 'name = "Seul"\nsteward = false'))
    assert b.steward is None
    assert kind_of(lambda: world.boards.tell("seul", "bonjour")) == (Kind.REFUSED, "NO_STEWARD")
    assert kind_of(lambda: world.boards.ask_type("seul", NewType(id="analyse"))) == (Kind.REFUSED, "NO_STEWARD")
    assert world.boards.get("seul").steward is None and world.boards.steward_conversations("seul") == []
    assert [p for p in world.boards.posts() if p.scope == "board:seul"] == []


def test_a_board_with_a_steward_still_has_it_in_its_view_and_its_posts(world):
    b = world.define("livraison", ORDINARY)
    assert b.steward is not None and b.steward.function == "board-steward"
    assert [p.post for p in world.boards.posts() if p.scope == "board:livraison"] == ["Board Steward"]


# ---- model = "poste"


def test_the_stub_of_a_post_s_board_is_three_lines_and_reads_as_the_model():
    text = poste.stub("Requêtes du Board Steward de livraison")
    assert len(text.splitlines()) == 3 and 'model = "poste"' in text
    x = grammar.parse(text, agents={})
    assert x.name == "Requêtes du Board Steward de livraison" and x.steward is None and x.default_repository == ""
    assert [s.id for s in x.cards.states] == ["cadrage", "en-cours", "fait", "sans-suite"]
    assert x.cards.start == "cadrage" and [t.id for t in x.cards.types] == ["requete"]
    assert x.cards.types[0].handler is None and x.icon == "inbox"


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
    assert x.steward is None and len(x.cards.states) == 4


@pytest.mark.parametrize(
    ("extra", "key"),
    [
        ('\n[[states]]\nid = "x"\n', "states"),
        ('\n[[types]]\nid = "x"\n', "types"),
        ('\n[watch]\nsteward = "g"\nstalled = "30m"\n', "watch"),
        ("\n[activity]\nlate = 5\n", "activity"),
    ],
)
def test_a_file_that_takes_the_model_may_not_say_what_the_model_says(extra, key):
    why = refusal('[board]\nmodel = "poste"\nname = "Courrier"\n' + extra)
    assert key in why and "modèle poste" in why


@pytest.mark.parametrize("key", ['repository = "acme/x"', "steward = false", 'steward = "chef"'])
def test_nor_the_keys_of_its_board_table_that_are_the_model_s(key):
    why = refusal(f'[board]\nmodel = "poste"\nname = "Courrier"\n{key}\n')
    assert key.split(" ")[0] in why and "modèle poste" in why


def test_an_unknown_model_is_refused_with_the_known_ones_and_the_name_is_still_required():
    assert "poste" in refusal('[board]\nmodel = "inconnu"\nname = "X"\n') and "modèle" in refusal(
        '[board]\nmodel = "inconnu"\nname = "X"\n'
    )
    assert "board.model" in refusal('[board]\nmodel = 3\nname = "X"\n')
    assert "board.name" in refusal('[board]\nmodel = "poste"\n')


def test_a_board_that_takes_the_model_is_a_board_whose_steward_nobody_speaks_to(world):
    b = world.define("poste-instance", poste.stub("Requêtes de l'Instance Steward"))
    assert b.steward is None and [s.id for s in b.states] == ["cadrage", "en-cours", "fait", "sans-suite"]
    assert kind_of(lambda: world.boards.tell("poste-instance", "bonjour")) == (Kind.REFUSED, "NO_STEWARD")


# ---- the boards of the posts, written by the pass (ADR 0051, D5)

TWO = '[board]\nname = "Livraison"\n[[types]]\nid = "carte"\n[[states]]\nid = "todo"\n'


def test_the_pass_writes_the_three_line_file_of_each_post_that_has_none_and_registers_it(world):
    world.define("livraison", TWO)
    assert world.boards.sync().registered == []  # the first pass wrote them and registered them already
    boards = {b.id: b for b in world.boards.list().boards}
    instance, requests = world.post_of(), world.post_of("livraison")
    assert set(boards) == {"livraison", instance, requests}
    assert all(is_issued(i) and world.registry.known(i, "board") for i in (instance, requests))  # emitted, not composed (ADR 0076)
    assert (world.folder / f"{requests}.toml").read_text() == poste.stub("Requêtes du Board Steward de Livraison", "steward:livraison")
    assert boards[instance].name == "Requêtes de l'Instance Steward"
    assert boards[requests].model == "poste" and boards["livraison"].model == ""
    assert {i: b.post for i, b in boards.items()} == {"livraison": False, instance: True, requests: True}


def test_the_pass_never_rewrites_a_file_that_is_there_and_makes_a_deleted_one_again(world):
    world.define("livraison", TWO)
    mine = '[board]\nmodel = "poste"\nname = "Courrier du chef"\ncolor = "teal"\nfor = "steward:livraison"\n'
    requests, instance = world.post_of("livraison"), world.post_of()
    (world.folder / f"{requests}.toml").write_text(mine)
    world.boards.sync()
    assert (world.folder / f"{requests}.toml").read_text() == mine
    assert world.boards.get(requests).board.name == "Courrier du chef"
    (world.folder / f"{instance}.toml").unlink()
    world.boards.sync()
    assert (world.folder / f"{instance}.toml").read_text() == poste.stub("Requêtes de l'Instance Steward", "instance")  # at its own id


def test_a_board_without_a_steward_has_no_board_of_post_and_a_board_of_post_has_none(world):
    world.define("seul", TWO.replace('name = "Livraison"', 'name = "Seul"\nsteward = false'))
    assert sorted(b.id for b in world.boards.list().boards) == sorted(["seul", world.post_of()])
    assert [b for b in world.boards.list().boards if world.boards.addressee(b.id) == ("steward", "seul")] == []


def test_a_board_whose_id_is_long_still_gets_a_board_of_post_of_an_id_that_is_short(world):
    long = "b" * 30  # an id composed from it would not have fitted: the id of a post's board is emitted, whatever the board's
    world.define(long, TWO)
    requests = world.post_of(long)
    assert len(requests) == 6 and world.boards.addressee(requests) == ("steward", long)


def test_the_pass_without_an_instance_writes_nothing(world):
    bare = Boards(open_ledger(":memory:"), world.assignments, None)
    assert bare.sync() == Synced()


def test_the_addressee_of_a_board_of_post_is_its_post(world):
    world.define("livraison", TWO)
    assert world.boards.addressee(world.post_of()) == ("instance", "")
    assert world.boards.addressee(world.post_of("livraison")) == ("steward", "livraison")
    assert world.boards.addressee("livraison") is None
    world.define("poste-master-main", TWO)  # an ordinary file by that name, written by hand: not a board of post
    assert world.boards.addressee("poste-master-main") is None
    assert kind_of(lambda: world.boards.addressee("absent")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_board_of_post_has_no_repository_to_designate_a_clone_of_or_to_read_issues_in(world):
    world.define("livraison", TWO)
    post = world.post_of()
    for verb in (
        lambda: world.boards.designate(post, "/tmp/x"),
        lambda: world.boards.group(post, GroupIssues(id="a", label="A")),
        lambda: world.boards.ungroup(post, "a"),
    ):
        assert kind_of(verb) == (Kind.REFUSED, "MODEL")
    assert world.boards.designate("livraison", "/tmp/x").path == "/tmp/x"


def test_a_board_that_says_steward_false_after_its_conversations_began_has_them_no_more_relieved(world):
    world.define("livraison", TWO)
    world.boards.tell("livraison", "bonjour")
    world.define("livraison", TWO.replace('name = "Livraison"', 'name = "Livraison"\nsteward = false'))
    a = next(a for a in world.assignments.owned_by(["board:livraison"])["board:livraison"].assignments if a.name == "steward-livraison")
    assert world.boards._birth_of(world.boards._store.board("livraison"), a) is None


def test_the_relief_of_a_board_steward_is_found_by_its_thread_whatever_its_assignment_is_called(world):
    world.define("livraison", TWO)
    world.boards.tell("livraison", "bonjour")
    world.ledger.db.execute("UPDATE assignments SET name = 'autre' WHERE name = 'steward-livraison'")
    a = next(a for a in world.assignments.owned_by(["board:livraison"])["board:livraison"].assignments if a.name == "autre")
    assert a.thread == "steward"
    birth = world.boards._birth_of(world.boards._store.board("livraison"), a)
    assert birth is not None and birth.thread == "steward"
    assert [c.name for c in world.boards.steward_conversations("livraison")] == ["autre"]


def test_a_board_steward_s_post_says_the_board_that_holds_its_requests_and_no_other_post_does(world):
    world.define("livraison", TWO)
    held = [(p.post, p.requests) for p in world.boards.posts() if p.scope == "board:livraison"]
    assert held == [("Board Steward", world.post_of("livraison"))]
    assert [
        p for p in world.boards.posts() if p.scope in {f"board:{world.post_of()}", f"board:{world.post_of('livraison')}"}
    ] == []  # a board of post has no steward, so no post


def test_a_post_s_board_whose_definition_no_longer_reads_is_still_known_by_its_model(world):
    world.define("poste-instance", poste.stub("Requêtes de l'Instance Steward", "instance"))
    world.define("livraison", TWO)
    broken = '[[decisions]]\nid = "go"\noptions = [{ id = "ok", green = true }]\n'
    world.outdate("poste-instance", poste.stub("Requêtes", "instance") + broken)  # it still says it takes the model
    world.outdate("livraison", TWO + broken)
    assert {b.id: (bool(b.problem), b.post) for b in world.boards.list().boards if b.id in ("poste-instance", "livraison")} == {
        "livraison": (True, False),
        "poste-instance": (True, True),
    }


# ---- `for`: the board of post says whose requests it holds (card 58); its id says nothing


def test_a_board_of_post_says_whose_requests_it_holds_in_for():
    for value in ("instance", "steward:livraison"):
        assert grammar.parse(poste.stub("Requêtes", value)).addressee == poste.addressed(value)
    assert grammar.parse(poste.stub("Requêtes")).addressee is None  # a file that says nothing: written before `for`
    assert poste.stub("Requêtes", "steward:b").splitlines()[-1] == 'for = "steward:b"'


@pytest.mark.parametrize("value", ['"chef"', '"steward:"', '"steward:Bad Id"', '"instance:x"', "3", "true"])
def test_for_is_the_instance_or_a_steward_and_its_board(value):
    assert "board.for" in refusal(f'[board]\nmodel = "poste"\nname = "X"\nfor = {value}\n')


def test_a_file_that_does_not_take_the_model_may_not_say_for():
    why = refusal(ORDINARY.replace('name = "Livraison"', 'name = "Livraison"\nfor = "instance"'))
    assert "board.for" in why and "modèle poste" in why


def post_file(name, value):
    return poste.stub(name, value)


def test_a_board_of_post_with_any_id_receives_the_requests_of_the_steward_it_names(world):
    world.folder.mkdir(parents=True, exist_ok=True)
    (world.folder / "zz9.toml").write_text(post_file("Courrier de Livraison", "steward:livraison"))
    world.define("livraison", TWO)
    assert world.boards.addressee("zz9") == ("steward", "livraison")
    assert not (world.folder / "poste-master-livraison.toml").exists()  # one board designates it already: none is made
    assert [(p.post, p.requests) for p in world.boards.posts() if p.scope == "board:livraison"] == [("Board Steward", "zz9")]
    assert world.boards.get("zz9").board.post is True


def test_a_request_made_in_such_a_board_wakes_the_steward_it_names(world):
    from debussy.card import NewCard

    world.folder.mkdir(parents=True, exist_ok=True)
    (world.folder / "zz9.toml").write_text(post_file("Courrier de Livraison", "steward:livraison"))
    world.define("livraison", TWO)
    n = world.cards.create(NewCard(title="Où en est-on ?", board="zz9")).id
    world.cards.sweep()
    assert any(f"La requête {n}" in m.body for m in world.sessions.get("steward-livraison").messages)


def test_a_board_deleted_takes_the_board_of_requests_that_names_it_whatever_its_id(world):
    world.folder.mkdir(parents=True, exist_ok=True)
    (world.folder / "zz9.toml").write_text(post_file("Courrier", "steward:livraison"))
    world.define("livraison", TWO)
    assert kind_of(lambda: world.boards.delete("zz9", DIRECTOR)) == (Kind.REFUSED, "POSTE")  # while its board is there
    world.boards.delete("livraison", DIRECTOR)
    assert "zz9" not in [b.id for b in world.boards.list().boards] and not (world.folder / "zz9.toml").exists()


def test_a_board_of_post_whose_board_is_gone_is_orphan_and_may_be_deleted(world):
    world.define("zz8", post_file("Courrier orphelin", "steward:disparu"))
    world.boards.delete("zz8", DIRECTOR)
    assert "zz8" not in [b.id for b in world.boards.list().boards]


def test_the_first_message_of_a_board_steward_says_the_board_that_holds_its_requests(world):
    world.folder.mkdir(parents=True, exist_ok=True)
    (world.folder / "zz9.toml").write_text(post_file("Courrier", "steward:livraison"))
    world.define("livraison", TWO)
    world.boards.tell("livraison", "bonjour")
    first = world.sessions.get("steward-livraison").messages[0].body
    assert "`zz9`" in first and "requêtes" in first


def test_the_pure_model_reads_ids_as_the_board_does():
    from debussy.card import BOARD_ID, BOARD_ID_MAX

    assert (poste.ID.pattern, poste.ID_MAX) == (BOARD_ID.pattern, BOARD_ID_MAX)


# ---- an instance with an own board has no board of post (ADR 0101, card 206)

OWN = TWO.replace('name = "Livraison"', 'name = "Auto-amélioration"\nself = true')


def posts_of(world):
    return [b.id for b in world.boards.list().boards if world.boards.addressee(b.id) is not None]


def test_with_an_own_board_the_pass_writes_no_file_of_post_and_does_not_make_a_deleted_one_again(world):
    world.define("moi", OWN)
    world.define("livraison", TWO)
    world.boards.sync()
    assert posts_of(world) == [] and sorted(p.name for p in world.folder.glob("*.toml")) == ["livraison.toml", "moi.toml"]
    (world.folder / "zz9.toml").write_text(post_file("Courrier", "steward:livraison"))
    world.boards.sync()
    (world.folder / "zz9.toml").unlink()
    world.boards.sync()
    assert not (world.folder / "zz9.toml").exists()  # a file that went is not written again


def test_with_an_own_board_every_request_of_a_post_goes_to_it(world):
    world.define("moi", OWN)
    world.define("livraison", TWO)
    assert [p.requests for p in world.boards.posts() if p.scope == "board:livraison"] == ["moi"]


def test_without_an_own_board_nothing_changes(world):
    world.define("livraison", TWO)
    assert len(posts_of(world)) == 2


def test_a_board_of_post_may_be_deleted_with_an_own_board_and_still_not_without(world):
    world.folder.mkdir(parents=True, exist_ok=True)
    (world.folder / "zz9.toml").write_text(post_file("Courrier", "steward:livraison"))
    world.define("livraison", TWO)
    assert kind_of(lambda: world.boards.delete("zz9", DIRECTOR)) == (Kind.REFUSED, "POSTE")
    world.define("moi", OWN)
    world.boards.delete("zz9", DIRECTOR)
    assert "zz9" not in [b.id for b in world.boards.list().boards]


def test_the_first_message_of_a_board_steward_names_the_own_board_once(world):
    world.define("moi", OWN)
    world.define("livraison", TWO)
    world.boards.tell("livraison", "bonjour")
    first = world.sessions.get("steward-livraison").messages[0].body
    assert first.count("`moi`") == 1 and "Les requêtes qu'on t'adresse" not in first
