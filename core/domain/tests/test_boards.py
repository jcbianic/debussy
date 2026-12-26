"""`Boards` through its interface, on an in-memory ledger shared with `Sessions` and a folder of files: create, edit, get, file,
list, tell (its steward), note (its journal), sync (the engine's pass over the files), and what the Card brick asks (rules, workdir,
issues: its issue groups read on GitHub)."""

import sqlite3
import threading

import pytest
from pydantic import ValidationError

from conftest import statted, write_agent
from debussy import board as board_brick
from debussy import ids
from debussy.board import (
    CAPACITY_MAX,
    HANDLER_ROLE,
    STEWARD_ROLE,
    BoardFiles,
    Boards,
    GroupIssues,
    NewBoard,
    NewIncident,
    NewType,
    SetCapacity,
    SetPause,
    Synced,
    wire,
)
from debussy.board.grammar import starter
from debussy.board.store import BoardStore
from debussy.cycle import Facts, MoveView, RetypeView
from debussy.git import Issue, history
from debussy.ids import is_issued
from debussy.journal import Entry, Journal
from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import Instance
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import TITLE_MAX
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import RateWindowView, Start, Tell


def before_the_rekey(path):
    """The ledger as the migration under test leaves it: opened to the entry before the rekey, which rewrites the keys of what it cites."""
    return Ledger(path, MIGRATIONS[: MIGRATIONS.index(ids.SCHEMA_V2)], migrate=True)


TWO = '[board]\nname = "Deux"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'


def forced(*drawn):
    """A draw that gives these ids in turn."""
    it = iter(drawn)
    return lambda: next(it)


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def test_a_board_initiated_makes_its_board_steward_born_an_agent_of_the_board_working_in_the_instances_repository(world):
    told = world.boards.create(NewBoard(name="Livraison", brief="Trois états, la revue exige un diff."))
    id = told.board
    assert is_issued(id) and world.registry.known(id, "board")  # emitted by the system, in the registry from its birth (ADR 0076)
    assert (told.outcome, told.name) == ("started", f"steward-{id}")
    s = world.sessions.get(f"steward-{id}").session
    steward = world.assignments.get(s.owner).assignment
    assert (steward.name, steward.owner, steward.role) == (f"steward-{id}", f"board:{id}", STEWARD_ROLE)
    assert (s.role, s.cwd, s.title) == (STEWARD_ROLE, str(world.folder.parent), "Trois états, la revue exige un diff.")
    prompt = world.sessions.get(f"steward-{id}").messages[0].body
    assert prompt.startswith(f"Le board `{id}` (« Livraison ») de l'instance Test est à écrire : son fichier `boards/{id}.toml`")
    assert "Trois états, la revue exige un diff." in prompt and "[[states]]" in prompt
    assert "debussy board check" not in prompt and "Commite" not in prompt  # how to write it is its agent's (ADR 0017, A12)
    assert "Les icônes : kanban, rocket, " in prompt and "Les couleurs : red, orange, " in prompt
    assert not (world.folder / f"{id}.toml").exists() and world.boards.list().boards == []


def test_the_steward_s_title_is_one_line_cut_to_the_title_s_limit_whatever_the_name(world):
    id = world.boards.create(NewBoard(name="Un nom\nsur deux lignes " + "x" * 200)).board
    title = world.sessions.get(f"steward-{id}").session.title
    assert title.startswith("Steward du board Un nom sur deux lignes x") and title.endswith("x…") and len(title) == TITLE_MAX


def test_a_board_being_created_is_pending_until_the_pass_registers_its_file_and_its_steward_stays_its_steward(world):
    told = world.boards.create(NewBoard(name="Flux"))
    id = told.board
    pending = [(p.id, p.session, p.session_name, p.status) for p in world.boards.list().pending]
    assert pending == [(id, told.session, "board-steward · steward", "starting")]
    assert kind_of(lambda: world.boards.rules(id)) == (Kind.NOT_FOUND, "UNKNOWN")
    world.written(id, TWO)
    listed = world.boards.list()
    assert [b.id for b in listed.boards if not b.model] == [id] and listed.pending == []
    d = world.boards.get(id)
    assert (d.board.requester, d.board.requester_name) == ("engine:sweep", "engine:sweep")
    assert d.steward is not None and d.steward.name == f"steward-{id}"
    assert world.boards.tell(id, "Et maintenant ?").name == f"steward-{id}"


def test_two_boards_asked_for_by_the_same_name_are_two_boards_with_two_ids(world):
    one, two = (world.boards.create(NewBoard(name="Essai")) for _ in range(2))
    assert one.board != two.board and one.name != two.name
    assert {p.id for p in world.boards.list().pending} == {one.board, two.board}
    for id in (one.board, two.board):
        world.written(id, TWO.replace("Deux", "Essai"))
    assert sorted(b.id for b in world.boards.list().boards if not b.model) == sorted([one.board, two.board])
    assert {b.name for b in world.boards.list().boards if not b.model} == {"Essai"}


def test_the_boards_among_owners_are_named_from_the_ledger_and_any_other_owner_is_left_out(world):
    world.define("b", TWO)
    asked = ["board:b", "board:nope", "ticket:7", "director"]
    assert world.boards.named(asked) == {"board:b": "Deux"}
    (world.folder / "b.toml").unlink()
    assert world.boards.named(asked) == {"board:b": "Deux"} and world.boards.named([]) == {}


def test_a_board_is_asked_for_by_a_name_and_no_id_is_taken(world):
    assert kind_of(lambda: world.boards.create(NewBoard(name="  "))) == (Kind.INVALID, "NAME")
    with pytest.raises(ValidationError):
        NewBoard(name="")
    assert "id" not in NewBoard.model_fields  # the creation reads no id typed (ADR 0076, D1)
    assert world.sessions.list().total == 0


def test_the_id_emitted_avoids_the_files_already_in_the_folder(world):
    world.folder.mkdir(parents=True)
    (world.folder / "k7m2qx.toml").write_text("# un fichier déjà là")
    world.boards._ids._draw = forced("k7m2qx", "m2k7qx")  # a draw that meets a file first
    assert world.boards.create(NewBoard(name="Essai")).board == "m2k7qx"


def test_without_an_instance_no_board_is_created_or_edited(world):
    bare = Boards(open_ledger(":memory:"), world.assignments, None)
    assert kind_of(lambda: bare.create(NewBoard(name="B"))) == (Kind.NOT_FOUND, "NO_INSTANCE")
    assert bare.sync() == Synced() and bare.list().unloaded == []
    world.define("b", TWO)  # a board the ledger holds, read by Debussy running for no instance: no file beside it
    bare_on_the_ledger = Boards(world.store._ledger, world.assignments, None)
    assert bare_on_the_ledger.file("b").status == "missing" and bare_on_the_ledger.cycles("b").cards.start == "todo"
    assert kind_of(lambda: bare_on_the_ledger.edit("b", TWO)) == (Kind.NOT_FOUND, "NO_INSTANCE")


def test_a_definition_is_checked_without_a_board(world):
    c = world.boards.check(TWO)
    assert (c.name, c.start, c.states) == ("Deux", "todo", ["todo", "done"])
    assert kind_of(lambda: world.boards.check("[board]\n")) == (Kind.INVALID, "DEFINITION")


def test_an_edit_replaces_the_definition_in_the_file_and_the_ledger(world):
    world.define("b", starter("b"))
    edited = world.boards.edit("b", TWO)
    assert edited.name == "Deux" and [s.id for s in edited.states] == ["todo", "done"]
    assert (world.folder / "b.toml").read_text() == TWO and world.boards.get("b").definition == TWO
    assert world.boards.edit("b", TWO).updated_at == edited.updated_at


def test_a_mistaken_edit_is_refused_and_changes_nothing(world):
    world.define("b", TWO)
    assert kind_of(lambda: world.boards.edit("b", TWO.replace('from = ["todo"]', 'from = ["nowhere"]'))) == (Kind.INVALID, "DEFINITION")
    assert (world.folder / "b.toml").read_text() == TWO
    assert kind_of(lambda: world.boards.edit("z", TWO)) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_file_edited_by_hand_is_shown_beside_the_active_definition_until_the_pass_adopts_it(world):
    world.define("b", TWO)
    f = world.folder / "b.toml"
    f.write_text(TWO.replace("Deux", "Deux bis"))
    assert (world.boards.get("b").board.name, world.boards.file("b").status, world.boards.file("b").problem) == ("Deux", "changed", "")
    assert world.boards.file("b").text == TWO.replace("Deux", "Deux bis")
    assert world.boards.sync().adopted == ["b"] and world.boards.get("b").board.name == "Deux bis"
    assert (world.boards.file("b").status, world.boards.file("b").path) == ("same", str(f))
    f.write_text("[board]\nname = 'cassé'\n")
    file = world.boards.file("b")
    assert (world.boards.get("b").board.name, file.status) == ("Deux bis", "invalid") and "au moins un état" in file.problem
    assert world.boards.sync().adopted == []
    f.unlink()
    assert world.boards.file("b").status == "missing" and world.boards.get("b").board.name == "Deux bis"


@pytest.mark.parametrize("n", [1, 10])
def test_at_rest_the_pass_over_the_boards_folder_reads_a_few_rows_and_takes_no_write_lock(world, n):
    for i in range(n):
        world.add_board(f"p{i}", "todo", "done")
    world.boards.sync()
    world.at = "2026-11-10T10:00:00Z"  # past the maximum age (ADR 0087, D7): the pass reads again, nothing having moved
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        with world.ledger.metered() as took:
            assert world.boards.sync().adopted == []
    finally:
        world.ledger.db.set_trace_callback(None)
    # every file equals its board's definition: the boards and their posts read once each, whatever their number (before: 14, 68 for
    # ten), the mark read first, and no `BEGIN IMMEDIATE`, which held SQLite's write lock against the CLI's processes for nothing
    assert took.statements <= 6 and not [x for x in sent if x.startswith("BEGIN")]  # one of them the mark


def test_a_board_is_found_by_its_id_only(world):
    for key in ("x", "Self", ""):
        for read in (world.boards.get, world.boards.rules, world.boards.file):
            assert kind_of(lambda k=key, r=read: r(k))[0] == Kind.NOT_FOUND


def test_the_list_is_by_id_searched_and_paged(world):
    world.add_board("self", "todo", name="Auto-amélioration")
    world.add_board("garden", "todo", name="Garden")
    world.add_board("tulip", "todo", name="Tulip")
    assert [b.id for b in world.boards.list().boards if not b.model] == ["garden", "self", "tulip"]
    assert [b.id for b in world.boards.list(query="AUTO").boards] == sorted(
        ["self", world.post_of("self")]
    )  # the name too (and the post's board, named after it), whatever the case
    assert [b.id for b in world.boards.list(query="tul").boards] == sorted(["tulip", world.post_of("tulip")])
    page = world.boards.list(query="Board Steward", limit=1, offset=1)
    posts = sorted(world.post_of(b) for b in ("self", "garden", "tulip"))
    assert [b.id for b in page.boards] == [posts[1]] and page.total == 3
    assert kind_of(lambda: world.boards.list(offset=-1)) == (Kind.INVALID, "PAGE")


LISTED = (
    '[board]\nname = "Deux"\ndescription = "Ce qu\'il livre."\nicon = "rocket"\ncolor = "teal"\n'
    '[[types]]\nid = "fix"\nlabel = "Correctif"\n[[types.artifacts]]\nid = "review"\n'
    '[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "done"\nlabel = "Fait"\nfrom = ["todo"]\nend = "success"\n'
    '[[columns]]\nid = "last"\nstates = ["done"]\n[[columns]]\nid = "first"\nstates = ["todo"]\n'
)


def test_the_list_says_of_a_board_what_a_list_draws_and_leaves_the_rest_to_the_board(world):
    world.define("b", LISTED)
    world.groups = (("Famille", ("b",)),)
    world.boards.pace.set_pause("b", SetPause(paused=True))
    (b,) = mine(world)
    assert b.model_dump() == {
        "id": "b",
        "name": "Deux",
        "icon": "rocket",
        "color": "teal",
        "is_self": False,
        "group": "Famille",
        "group_rank": 0,
        "paused": True,
        "hidden": False,
        "model": "",
        "post": False,
        "steward": True,
        "start": "todo",
        "states": [{"id": "todo", "label": "À faire", "end": ""}, {"id": "done", "label": "Fait", "end": "success"}],
        "columns": [{"states": ["done"]}, {"states": ["todo"]}],
        "types": [{"id": "fix", "label": "Correctif"}],
        "updated_at": world.boards.get("b").board.updated_at,
        "problem": "",
    }


def test_the_list_keeps_a_board_that_no_longer_reads_by_its_name_and_says_why(world):
    world.define("b", TWO)
    world.outdate("b", OLD)
    (b,) = mine(world)
    assert (b.name, b.icon, b.states, b.columns, b.types, b.steward) == ("Deux", "kanban", [], [], [], True)
    assert b.problem == world.boards.get("b").board.problem != ""


def test_the_list_reads_the_ledger_as_many_times_for_five_boards_as_for_one(world):
    def statements(n):
        w = type(world)()
        for i in range(n):
            w.define(f"b{i}", TWO.replace("Deux", f"Deux {i}"))
        with w.ledger.metered() as took:
            assert len(mine(w)) == n
        return took.statements

    assert statements(1) == statements(5)  # every page of the console reads it: nothing it says is asked a board at a time


def test_the_pass_registers_the_valid_files_of_the_folder_and_the_list_says_why_the_others_are_not_boards(world):
    world.folder.mkdir(parents=True)
    (world.folder / "deux.toml").write_text(TWO)
    (world.folder / "casse.toml").write_text("[board]\n")
    (world.folder / "Mauvais Nom.toml").write_text(TWO)
    (world.folder / "notes.md").write_text("pas un board")
    listed = world.boards.list()
    assert listed.boards == [] and [u.id for u in listed.unloaded] == ["Mauvais Nom", "casse", "deux"]
    why = [u.problem for u in listed.unloaded]
    assert why[0].startswith("ce nom de fichier") and why[1].startswith("board.name") and why[2].startswith("valide")
    synced = world.boards.sync()
    assert (synced.registered[0], len(synced.registered), synced.adopted) == (
        "deux",
        3,
        [],
    )
    b = world.boards.get("deux").board
    assert (b.name, b.requester) == ("Deux", "engine:sweep")
    assert [u.id for u in world.boards.list().unloaded] == ["Mauvais Nom", "casse"]
    assert world.boards.sync().registered == []


def test_a_file_that_is_not_utf8_text_is_no_board_and_says_so_without_stopping_the_list_or_the_pass(world):
    world.define("b", TWO)
    (world.folder / "latin.toml").write_bytes(TWO.replace("Deux", "Deux é").encode("latin-1"))
    (world.folder / "deux.toml").write_text(TWO)
    listed = world.boards.list()
    assert [(u.id, u.problem.startswith("ce fichier n'est pas du texte UTF-8")) for u in listed.unloaded] == [
        ("deux", False),
        ("latin", True),
    ]
    assert [world.boards.addressee(i) for i in world.boards.sync().registered] == [None, ("steward", "deux")]
    (world.folder / "b.toml").write_bytes(b"\xff\xfe")
    file = world.boards.file("b")
    assert (file.status, file.text) == ("invalid", "") and file.problem.startswith("ce fichier n'est pas du texte UTF-8")
    assert world.boards.sync().adopted == [] and world.boards.get("b").board.name == "Deux"


def test_an_empty_folder_has_no_boards(world):
    assert world.boards.list().unloaded == [] and [world.boards.addressee(i) for i in world.boards.sync().registered] == [("instance", "")]


def test_a_boards_rules_judge_by_the_definition_they_read_once(world):
    world.define("b", TWO)
    rules = world.boards.cycles("b")
    world.boards.edit("b", TWO.replace('from = ["todo"]', "from = []"))
    rules.cards.admit(Facts("todo"), "done")  # asked for before the edit: they judge by what they read
    assert kind_of(lambda: world.boards.cycles("b").cards.admit(Facts("todo"), "done")) == (Kind.REFUSED, "FROM")


def test_a_boards_rules_say_where_a_card_is_born_its_states_and_how_the_console_groups_them(world):
    world.define(
        "b",
        TWO.replace('id = "done"', 'id = "done"\nstart = true\nlabel = "Fait"')
        + '[[columns]]\nid = "all"\nlabel = "Tout"\nstates = ["todo", "done"]\n',
    )
    rules = world.boards.cycles("b")
    assert rules.cards.start == "done"
    assert [(s.id, s.label, s.start, s.sources) for s in rules.cards.states] == [
        ("todo", "todo", False, None),
        ("done", "Fait", True, ["todo"]),
    ]
    assert [(c.id, c.label, c.states) for c in rules.columns] == [("all", "Tout", ["todo", "done"])]


def test_a_board_says_where_a_card_is_born_and_which_state_it_may_enter(world):
    world.define("b", TWO)
    assert world.boards.cycles("b").cards.start == "todo"
    world.boards.cycles("b").cards.admit(Facts("todo"), "done")
    assert kind_of(lambda: world.boards.cycles("b").cards.admit(Facts("done"), "nowhere")) == (Kind.INVALID, "STATE")
    assert kind_of(lambda: world.boards.rules("z")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_the_moves_a_card_is_offered_are_what_its_board_admits(world):
    world.define("b", TWO + '[[states]]\nid = "late"\nlabel = "En retard"\nfrom = ["done"]\n')
    assert world.boards.cycles("b").cards.moves(Facts("todo")) == [
        MoveView(state="done", label="done"),
        MoveView(state="late", label="En retard", refused="on n'entre dans late que depuis done, pas depuis todo"),
    ]


GATED = """
[board]
name = "Auto"
[[types]]
id = "work"
handler = { agents = "card-handler", brief = "Fais avancer la carte." }
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]
[[states]]
id = "framing"
[[states]]
id = "build"
when = { decision = "framing" }
"""


def test_a_board_shows_its_end_states_and_how_it_weighs_its_cards_activity(world):
    world.define("fin", '[board]\nname = "F"\n[[states]]\nid = "a"\n[[states]]\nid = "z"\nend = "success"\n[activity]\nlate = 30\n')
    b = world.boards.get("fin").board
    assert [(s.id, s.end) for s in b.states] == [("a", ""), ("z", "success")]
    assert (b.activity.first, b.activity.late) == ("awaits", 30)
    world.define("b", TWO)
    activity = world.boards.get("b").board.activity
    assert (activity.first, activity.late) == ("awaits", 0)


def test_a_board_says_which_states_show_their_cards_folded_by_default(world):
    world.define("fin", '[board]\nname = "F"\n[[states]]\nid = "a"\n[[states]]\nid = "z"\nend = "success"\nfold = true\n')
    b = world.boards.get("fin").board
    assert [(s.id, s.end, s.fold) for s in b.states] == [("a", "", False), ("z", "success", True)]
    on = world.cards.reads.on_board("fin")
    assert [(s.state, s.fold) for c in on.columns for s in c.states] == [("a", False), ("z", True)]


def test_a_boards_rules_carry_its_end_states(world):
    # How the board weighs its cards' activity (`[activity]`) is judged by `rules.cards.doing`: `test_board_activity.py`.
    world.define(
        "fin", '[board]\nname = "F"\n[[states]]\nid = "a"\n[[states]]\nid = "z"\nend = "success"\n[activity]\nfirst = "failed"\nlate = 30\n'
    )
    rules = world.boards.cycles("fin")
    assert [(s.id, s.end) for s in rules.cards.states] == [("a", ""), ("z", "success")]


def test_a_board_shows_its_conditions_its_decisions_and_its_handler(world):
    world.define("auto", GATED)
    b = world.boards.get("auto").board
    assert [(s.id, s.when) for s in b.states] == [("framing", ""), ("build", "une décision verte « Verdict de cadrage »")]
    [t] = b.types
    [x] = t.decisions
    assert (x.id, x.label, x.on, [(o.id, o.label, o.green, o.note) for o in x.options]) == (
        "framing",
        "Verdict de cadrage",
        ["framing"],
        [("go", "Go", True, False), ("revise", "Réviser", False, True)],
    )
    assert t.handler is not None and t.handler.agent == HANDLER_ROLE
    world.define("b", TWO)
    plain = world.boards.get("b").board.types
    assert plain == []  # no type declared: none, the board takes no card (ADR 0030)


def test_a_board_judges_a_cards_artifacts_and_decisions(world):
    world.define("auto", GATED)
    cards = world.boards.cycles("auto").cards
    assert cards.artifact(Facts(), "framing").label == "Le cadrage"
    assert kind_of(lambda: cards.artifact(Facts(), "demo")) == (Kind.INVALID, "ARTIFACT")
    assert cards.type().id == "work" and cards.type("work").label == "work"
    assert kind_of(lambda: cards.type("bug")) == (Kind.INVALID, "TYPE")
    framed = Facts("framing", {"framing": 2})
    assert [x.id for x in cards.awaited(framed)] == ["framing"]
    ok = cards.allow(framed, "framing", "go", "")
    assert (ok.decision, ok.label, ok.option, ok.option_label, ok.green) == ("framing", "Verdict de cadrage", "go", "Go", True)
    cards.admit(Facts("framing", {"framing": 2}, {"framing": ("go", 3)}), "build")


def test_a_cards_type_is_its_own_the_boards_first_for_none_or_off_once_the_board_no_longer_declares_it(world):
    world.define("b", TWO + '[[types]]\nid = "idea"\n[[types]]\nid = "fix"\nlabel = "Correction"\n')
    cards = world.boards.cycles("b").cards
    assert [cards.type_of(Facts(type=t)).id for t in ("fix", "", "gone")] == ["fix", "idea", ""]
    assert cards.type_of(Facts(type="fix")).label == "Correction"


def test_a_boards_cycles_are_made_once_for_a_definition_and_no_reader_changes_what_they_show(world):
    world.define("auto", GATED)
    cycles = world.boards.cycles("auto")
    assert world.boards.cycles("auto") is cycles and cycles.cards.type() is cycles.cards.types[0]
    for shown in (cycles.cards.states[0], cycles.columns[0], cycles.cards.type(), cycles.cards.type().decisions[0]):
        with pytest.raises(ValidationError):
            shown.label = "Autre"
    post = cycles.cards.type().handler
    assert post.named({post.agent: "Fauré"}).agent_name == "Fauré" and post.agent_name == post.agent == "card-handler"
    world.define("auto", GATED.replace('label = "', 'label = "Autre ', 1))
    assert world.boards.cycles("auto") is not cycles


def test_a_cards_handler_works_in_the_boards_clone_once_it_is_there(world):
    world.define("auto", GATED)
    o = world.boards.rules("auto").cards.handler()
    assert o is not None and o.role == HANDLER_ROLE
    assert o.brief.startswith("Fais avancer la carte.\n\n## Le board « Auto » (`auto`)")
    assert "--card-type work" in o.brief
    assert "L'équipe du board : `board-steward`, `card-handler`." in o.brief  # the rules pass the team on
    assert world.boards.workdir("auto") == str(world.folder.parent)
    world.remote("acme/produit")
    where = world.clone("auto").path
    assert world.boards.workdir("auto") == where
    world.define("b", TWO)
    assert world.boards.rules("b").cards.handler() is None
    assert kind_of(lambda: world.boards.workdir("z")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_board_still_being_created_says_so_to_a_card(world):
    id = world.boards.create(NewBoard(name="Flux")).board
    with pytest.raises(DomainError) as e:
        world.boards.rules(id)
    assert e.value.kind == Kind.NOT_FOUND and f"encore en création (agent steward-{id})" in e.value.why
    world.written(id, TWO)
    assert world.boards.cycles(id).cards.start == "todo"


def test_the_first_message_to_the_steward_makes_it_born_an_agent_of_the_board_its_session_briefed(world):
    (world.folder.parent / "agents").mkdir()
    (world.folder.parent / "agents" / "board-steward.toml").write_text('model = "opus"\ninstructions = "Veille."\n')
    world.define("b", TWO)
    told = world.boards.tell("b", "Où en est-on ?")
    assert (told.outcome, told.name) == ("started", "steward-b")
    s = world.sessions.get("steward-b")
    steward = world.assignments.get(s.session.owner).assignment
    assert (steward.name, steward.owner, steward.role, steward.current.id) == ("steward-b", "board:b", STEWARD_ROLE, s.session.id)
    assert (s.session.role, s.session.model, s.session.title) == (STEWARD_ROLE, "opus", "Où en est-on ?")
    prompt = s.messages[0].body
    assert prompt.startswith("## Le board « Deux » (`b`)") and prompt.endswith("---\n\nOù en est-on ?")
    assert world.agent.launches[-1][0].kit.instructions == "Veille."
    assert (
        "`debussy board show --id b`" in prompt and "debussy card" not in prompt and "board note" not in prompt
    )  # data and a pointer, no consigne (ADR 0017, A12)
    d = world.boards.get("b")
    assert d.steward is not None and d.steward.name == "steward-b"


def test_a_message_to_a_closed_conversation_of_the_steward_erases_its_outcome_and_leaves_it_archived(world):
    (world.folder.parent / "agents").mkdir()
    (world.folder.parent / "agents" / "board-steward.toml").write_text('model = "opus"\ninstructions = "Veille."\n')
    world.define("b", TWO)
    told = world.boards.tell("b", "Où en est-on ?")
    world.agent.finish(told.run, result="Là.")
    world.sessions.sweep()
    world.assignments.archive("steward-b", outcome="done")
    assert world.assignments.get("assignment:1").assignment.outcome == "done"
    world.boards.tell("b", "Reviens.", conversation="steward-b")
    shown = world.assignments.get("assignment:1").assignment
    assert shown.outcome == "" and shown.archived  # Board's door goes through Agent's `tell` (ADR 0092, D4)


def test_a_steward_no_file_names_is_the_agent_that_comes_from_the_board_steward_template_whatever_its_id(world):
    (world.folder.parent / "agents").mkdir()
    (world.folder.parent / "agents" / "beethoven.toml").write_text('template = "board-steward"\nmodel = "opus"\ninstructions = "Veille."\n')
    world.define("b", TWO)  # its file names no steward: the core's default, a word of a template
    world.boards.tell("b", "Où en est-on ?")
    s = world.sessions.get("steward-b")
    assert (s.session.role, s.session.model) == ("beethoven", "opus")
    assert world.assignments.get(s.session.owner).assignment.role == "beethoven"


def test_the_steward_is_the_agent_the_board_names_as_the_instance_declares_it_and_its_post_brief_is_told_first(world):
    roles = world.folder.parent / "agents"
    roles.mkdir()
    write_agent(roles, "chef", 'model = "haiku"\ninstructions = "Tu diriges."\n', persona='name = "Ravel"\n')
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nsteward = { agents = "chef", brief = "Regarde les cartes." }\n'))
    world.boards.tell("b", "Où en est-on ?")
    s = world.sessions.get("steward-b")
    kit = world.agent.launches[-1][0].kit
    assert (s.session.role, s.session.model) == ("chef", "haiku") and kit.prompt() == "Tu t'appelles Ravel.\n\nTu diriges."
    assert s.messages[0].body.startswith("Regarde les cartes.\n\n## Le board")
    assert world.boards.get("b").steward.id == s.session.id and world.boards.tell("b", "Et ensuite ?").session == s.session.id


def test_each_conversation_of_the_steward_is_held_by_the_agent_of_the_boards_post(world):
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nsteward = "ravel"\n'))
    world.boards.tell("b", "Bonjour.")
    world.boards.tell("b", "Et ensuite ?")
    world.boards.tell("b", "Un autre sujet.", new=True)
    assert [(a.name, a.role) for a in world.assignments.list(owner="board:b").assignments] == [
        ("steward-b.2", "ravel"),
        ("steward-b", "ravel"),
    ]
    assert world.boards.get("b").board.steward.agent == "ravel"


def test_an_agent_holds_its_posts_on_every_board_that_reads(world):
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nsteward = "messiaen"\n'))
    world.define("c", TWO.replace('name = "Deux"\n', 'name = "Trois"\nsteward = "ravel"\n'))
    held = [(p.agent, p.scope, p.scope_name, p.post, p.function) for p in world.boards.posts()]
    assert held == [
        ("messiaen", "board:b", "Deux", "", "board-steward"),
        ("ravel", "board:c", "Trois", "", "board-steward"),
    ]
    assert world.assignments.agent("ravel").posts == [p for p in world.boards.posts() if p.agent == "ravel"]
    assert [p.on_duty for p in world.boards.posts()] == [False, False]


def test_the_agent_of_a_stewards_relief_not_archived_is_on_duty_at_its_post(world):
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nsteward = "messiaen"\n'))
    world.boards.tell("b", "Bonjour.")
    assert [(p.agent, p.on_duty) for p in world.boards.posts()] == [("messiaen", True)]
    assert [p.scope for p in world.assignments.agent("messiaen").posts] == ["board:b"]


def test_the_posts_read_the_reliefs_of_every_board_at_once(world):
    def statements(n):
        w = type(world)()
        for i in range(n):
            w.define(f"b{i}", TWO.replace('name = "Deux"\n', f'name = "Deux {i}"\nsteward = "messiaen"\n'))
            w.boards.tell(f"b{i}", "Bonjour.")
        with w.ledger.metered() as took:
            assert [p.on_duty for p in w.boards.posts()] == [True] * n
        return took.statements

    assert statements(1) == statements(5)  # the reliefs of all the boards in one read, not one a board


def test_the_listing_stats_the_agents_files_once_whatever_the_number_of_boards(world):
    def statted_by(n):
        w = type(world)()
        for i in range(n):
            w.define(f"b{i}", TWO.replace('name = "Deux"\n', f'name = "Deux {i}"\nsteward = "messiaen"\n'))
        w.boards.list()  # the cache of the names is warm
        with statted(w.folder.parent / "agents") as stats:
            w.boards.list()
        return len(stats)

    assert statted_by(1) == statted_by(5)  # one look at their files, however many boards


def test_a_board_declaring_an_agent_no_longer_reads_and_says_where_the_text_goes(world):
    with pytest.raises(DomainError) as e:
        world.boards.check(TWO + '[agents.chef]\ninstructions = "x"\n')
    assert e.value.code == "DEFINITION" and "agents/<id>.toml" in e.value.why and "brief du poste" in e.value.why


def test_a_board_naming_an_agent_declared_nowhere_does_not_check_until_the_instance_declares_it(world):
    text = TWO.replace('name = "Deux"\n', 'name = "Deux"\nsteward = "chef"\n')
    with pytest.raises(DomainError) as e:
        world.boards.check(text)
    assert e.value.why.startswith("board.steward : l'agent 'chef' n'est déclaré ni par l'instance")
    (world.folder.parent / "agents").mkdir()
    (world.folder.parent / "agents" / "chef.toml").write_text('model = "opus"\n')
    assert world.boards.check(text).name == "Deux"  # any agent the instance declares may hold any post


def test_the_steward_s_title_fits_the_title_s_limit_with_the_longest_board_name(world):
    from debussy.session import Attachment

    world.define("b", TWO.replace('"Deux"', '"' + "n" * 120 + '"'))
    world.boards.tell("b", "", files=[Attachment(name="n.txt", data=b"notes")])
    title = world.sessions.get("steward-b").session.title
    assert title.startswith("Steward du board nnn") and len(title) == TITLE_MAX


def test_a_message_naming_an_archived_conversation_wakes_it(world):
    world.define("b", starter("b"))
    world.boards.tell("b", "un")
    world.sessions.archive("steward-b")
    told = world.boards.tell("b", "deux", conversation="steward-b")
    assert told.name == "steward-b" and told.outcome in ("queued", "resumed")
    assert [m.body for m in world.sessions.get("steward-b").messages][-1] == "deux"
    assert (
        len(world.assignments.owned_by(["board:b"])["board:b"].sessions) == 1
        and world.assignments.list(owner="board:b", archived=None).total == 1
    )


def test_a_new_conversation_is_another_agent_and_a_message_goes_to_the_newest_not_archived(world):
    world.define("b", starter("b"))
    world.boards.tell("b", "un")
    second = world.boards.tell("b", "deux", new=True)
    assert (second.outcome, second.name) == ("started", "steward-b.2")
    d = world.boards.get("b")
    assert (
        [c.name for c in world.boards.steward_conversations("b")] == ["steward-b.2", "steward-b"]
        and d.steward is not None
        and d.steward.name == "steward-b.2"
    )
    assert world.boards.tell("b", "trois").name == "steward-b.2"
    assert world.boards.tell("b", "quatre", conversation="steward-b").name == "steward-b"
    assert world.assignments.get("steward-b.2").assignment.role == world.assignments.get("steward-b").assignment.role


def test_an_archived_conversation_leaves_the_default_and_with_none_left_a_message_makes_one_born(world):
    world.define("b", starter("b"))
    world.boards.tell("b", "un")
    world.boards.tell("b", "deux", new=True)
    world.sessions.archive("steward-b.2")
    d = world.boards.get("b")
    assert (
        [(c.name, c.archived) for c in world.boards.steward_conversations("b")] == [("steward-b.2", True), ("steward-b", False)]
        and d.steward is not None
        and d.steward.name == "steward-b"
    )
    assert world.boards.tell("b", "trois").name == "steward-b"
    world.sessions.archive("steward-b")
    assert world.boards.get("b").steward is None
    born = world.boards.tell("b", "quatre")
    assert (born.outcome, born.name) == ("started", "steward-b")
    assert [c.archived for c in world.boards.steward_conversations("b")] == [False, True, True]


def test_a_conversation_the_board_does_not_have_is_not_found(world):
    world.define("b", starter("b"))
    assert kind_of(lambda: world.boards.tell("b", "x", conversation="steward-z")) == (Kind.NOT_FOUND, "CONVERSATION")


def test_a_blank_message_to_the_steward_is_refused_even_when_the_board_adds_its_own_words(world):
    assert kind_of(lambda: world.boards.tell("b", "")) == (Kind.INVALID, "TEXT")
    assert kind_of(lambda: world.boards.tell("b", "  \n ")) == (Kind.INVALID, "TEXT")
    assert world.assignments.owned_by(["board:b"])["board:b"].assignments == []


def test_a_steward_is_told_only_for_a_board(world):
    assert kind_of(lambda: world.boards.tell("z", "x")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_two_messages_in_a_row_start_one_steward_and_the_second_is_queued(world):
    world.define("b", starter("b"))
    first, second = world.boards.tell("b", "un"), world.boards.tell("b", "deux")
    assert (first.outcome, second.outcome, second.name) == ("started", "queued", "steward-b")
    assert (
        len(world.assignments.owned_by(["board:b"])["board:b"].sessions) == 1
        and world.assignments.list(owner="board:b", archived=None).total == 1
    )
    assert world.sessions.get("steward-b").messages[-1].body == "deux"


def test_a_session_named_like_the_steward_but_not_the_boards_does_not_block_it(world):
    world.define("b", starter("b"))
    squatter = world.sessions.tell(Tell(name="steward-b", text="x", start=Start()))
    told = world.boards.tell("b", "Bonjour")
    assert told.outcome == "started" and told.name != "steward-b"  # the brick named it: the name was taken
    d = world.boards.get("b")
    assert d.steward is not None and d.steward.name == told.name and world.assignments.get(d.steward.owner).assignment.owner == "board:b"
    assert [m.body for m in world.sessions.get("steward-b").messages] == ["x"]
    assert world.sessions.get(squatter.session).session.owner == "director"


OLD = TWO + '[[decisions]]\nid = "go"\noptions = [{ id = "ok", green = true }]\n'  # ADR 0021's decisions, a card type's since 0022


def test_a_board_whose_definition_no_longer_reads_is_still_shown_with_why(world):
    world.define("b", TWO)
    world.add_board("c", "todo")
    world.outdate("b", OLD)
    d = world.boards.get("b")
    assert d.board.problem.startswith("decisions : se déclare dans un type de carte") and d.definition == OLD
    assert (d.board.name, d.board.start, d.board.states, d.board.columns, d.board.types) == ("Deux", "", [], [], [])
    assert [(b.id, bool(b.problem)) for b in world.boards.list().boards if not b.model] == [
        ("b", True),
        ("c", False),
    ]
    file = world.boards.file("b")
    assert (file.status, file.problem, file.text) == ("same", d.board.problem, OLD)  # the file is it: the problem is the file's
    assert world.boards.sync() == Synced() and world.boards.get("c").board.problem == ""


def test_a_card_is_refused_on_a_board_that_no_longer_reads_until_its_file_is_repaired(world):
    world.define("b", TWO)
    world.outdate("b", OLD)
    assert kind_of(lambda: world.boards.rules("b")) == (Kind.REFUSED, "UNREADABLE")
    with pytest.raises(DomainError) as e:
        world.boards.rules("b")
    assert e.value.why.startswith("le board b ne se lit plus (decisions : ") and "boards/b.toml" in e.value.why and "steward" in e.value.why
    (world.folder / "b.toml").write_text(TWO.replace("Deux", "Deux réparé"))
    assert world.boards.file("b").status == "changed" and world.boards.sync().adopted == ["b"]
    assert world.boards.get("b").board.problem == "" and world.boards.cycles("b").cards.start == "todo"
    world.outdate("b", OLD)
    assert world.boards.edit("b", TWO).states and world.boards.get("b").board.problem == ""
    assert world.boards.cycles("b").cards.start == "todo"


@pytest.mark.proves("456:C3")
def test_the_steward_of_a_board_that_no_longer_reads_is_started_to_repair_it_and_told_why_until_it_reads(world):
    world.define("b", TWO + "")
    world.outdate("b", OLD + "")
    problem = world.boards.get("b").board.problem
    told = world.boards.tell("b", "Aide-moi à le réparer.")
    assert (told.outcome, told.name) == ("started", "steward-b")
    s = world.sessions.get("steward-b")
    assert (world.assignments.get(s.session.owner).assignment.owner, s.session.role, s.session.title) == (
        "board:b",
        STEWARD_ROLE,
        "Aide-moi à le réparer.",
    )
    assert s.session.model == "sonnet"  # Debussy's default: its file's model no longer reads either
    first = s.messages[0].body
    assert f"Le board `b` ne se lit plus : sa définition active ne suit plus la grammaire de Debussy ({problem})" in first
    assert (
        "## La grammaire d'un board (TOML)" in first
        and "debussy board check --file boards/b.toml" in first
        and "Le skill `manage-board` dit comment" in first
    )
    assert "Commite" not in first and "Ne touche à aucun autre fichier" not in first and "## Comment le réparer" not in first
    assert first.endswith("---\n\nAide-moi à le réparer.")
    world.boards.tell("b", "Et maintenant ?")
    again = world.sessions.get("steward-b").messages[-1].body
    assert again.startswith("Le board `b` ne se lit plus") and "## La grammaire" not in again and again.endswith("---\n\nEt maintenant ?")
    world.boards.edit("b", TWO)
    world.boards.tell("b", "Merci.")
    assert world.sessions.get("steward-b").messages[-1].body == "Merci."


def journal(world, id):
    return [(x.actor, x.actor_name, x.kind, x.text) for x in world.journal.page(f"board:{id}").lines]


def test_a_boards_journal_begins_with_the_pass_that_registered_it(world):
    world.define("b", TWO)
    [line] = world.journal.page("board:b").lines
    assert (line.actor, line.actor_name, line.kind, line.text, line.id > 0) == ("engine:sweep", "engine:sweep", "created", "Deux", True)


def test_each_definition_adopted_is_a_line_signed_by_who_adopted_it_with_the_states_it_gained_and_lost(world):
    world.define("b", starter("b"))
    world.boards.edit("b", TWO, Caller("director"))
    world.boards.edit("b", TWO)
    assert kind_of(lambda: world.boards.edit("b", "[board]\n")) == (Kind.INVALID, "DEFINITION")
    (world.folder / "b.toml").write_text(TWO.replace('"Deux"', '"Deux bis"'))
    world.boards.sync()
    assert journal(world, "b")[1:] == [
        ("director", "director", "defined", "-doing"),
        ("engine:sweep", "engine:sweep", "defined", ""),
    ]
    world.boards.edit("b", starter("b").replace('id = "done"', 'id = "shipped"').replace('"done"', '"shipped"'))
    assert journal(world, "b")[-1][2:] == ("defined", "+doing +shipped -done")


def test_what_is_told_to_the_steward_is_a_line_of_the_journal_signed_by_who_told_it(world):
    world.define("b", TWO)
    world.boards.tell("b", "Où en est-on ?")  # it starts the steward: the line keeps the message, not the brief before it
    world.boards.tell("b", "Et la revue ?", Caller("session", "s1"))
    assert journal(world, "b")[1:] == [("director", "director", "told", "Où en est-on ?"), ("s1", "s1", "told", "Et la revue ?")]


def test_a_note_is_a_line_in_the_words_of_who_writes_it_and_the_steward_is_shown_by_its_name(world):
    world.define("b", TWO)
    world.boards.tell("b", "Veille.")
    steward = world.sessions.get("steward-b").session.id
    line = world.boards.note("b", "  Deux cartes attendent la revue.\n", Caller("session", steward))
    assert (line.actor, line.actor_name, line.kind, line.text) == (
        steward,
        "board-steward · steward · Deux",
        "note",
        "Deux cartes attendent la revue.",
    )
    world.boards.note("b", "D'ailleurs.", Caller("session", "s9"))
    assert journal(world, "b")[-2:] == [
        (steward, "board-steward · steward · Deux", "note", "Deux cartes attendent la revue."),
        ("s9", "s9", "note", "D'ailleurs."),
    ]
    assert [x.id for x in world.journal.page("board:b").lines] == sorted(x.id for x in world.journal.page("board:b").lines)


def test_a_card_type_asked_of_the_steward_is_a_short_line_of_the_journal_not_the_whole_prompt(world):
    world.define("b", TWO)
    world.boards.ask_type("b", NewType(id="analyse", brief="Des analyses, en trois temps."))
    assert journal(world, "b")[-1] == ("director", "director", "told", "un type de carte « analyse » à écrire dans le board")
    assert "analyse" in world.sessions.get("steward-b").messages[-1].body


def test_an_empty_note_a_note_to_no_board_or_the_directors_is_refused_and_writes_nothing(world):
    world.define("b", TWO)
    s = Caller("session", "s1")
    assert kind_of(lambda: world.boards.note("b", " \n", s)) == (Kind.INVALID, "TEXT")
    assert kind_of(lambda: world.boards.note("z", "x", s)) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: world.boards.note("b", "Vu.")) == (Kind.REFUSED, "NOT_AN_ACT")  # his lines are his acts' (ADR 0065)
    assert kind_of(lambda: world.boards.tell("z", "x")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert [x.kind for x in world.journal.page("board:b").lines] == ["created"]


def test_the_stewards_opening_message_is_the_board_and_where_to_read_it_never_what_to_do(world):
    world.define("b", TWO)
    world.boards.tell("b", "Veille.")
    opening = world.sessions.get("steward-b").messages[0].body
    assert "`debussy board show --id b`" in opening and "board note" not in opening and "session annotate" not in opening


def test_the_migration_that_brings_the_journal_gives_each_board_its_first_line(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(board_brick.SCHEMA_V5)], migrate=True)
    old.db.execute(
        "INSERT INTO boards (id, name, definition, created_at, updated_at, requester_kind, requester_ref) "
        "VALUES ('b', 'Deux', ?, '2026-11-01T10:00:00Z', 't', 'engine', 'sweep')",
        (TWO,),
    )
    del old
    [line] = Journal(before_the_rekey(path)).of("board:b")
    assert (line.at, line.actor, line.kind, line.text) == ("2026-11-01T10:00:00Z", Caller("engine", "sweep"), "created", "Deux")


def test_the_migration_hands_each_boards_journal_to_the_module_journal_in_its_order_with_no_state(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(board_brick.SCHEMA_V14)], migrate=True)
    for id, name in (("a", "Un"), ("b", "Deux")):
        old.db.execute(
            "INSERT INTO boards (id, name, definition, created_at, updated_at, requester_kind, requester_ref) "
            "VALUES (?, ?, ?, '2026-11-01T10:00:00Z', 't', 'director', '')",
            (id, name, TWO),
        )
    lines = [("b", "director", "", "created", "Deux"), ("a", "director", "", "created", "Un"), ("b", "session", "s1", "note", "Vu.")]
    old.db.executemany(
        "INSERT INTO board_journal (board, at, actor_kind, actor_ref, kind, text) VALUES (?, '2026-11-02T10:00:00Z', ?, ?, ?, ?)", lines
    )
    old.db.execute(
        "INSERT INTO journal (owner_kind, owner_ref, at, actor_kind, kind) VALUES ('card', '1', '2026-11-02T10:00:00Z', 'director', 'created')"
    )
    old.db.commit()
    del old
    ledger = before_the_rekey(path)
    journals = Journal(ledger).of_each(["board:a", "board:b", "card:1"])
    assert [(x.actor, x.kind, x.text, x.state) for x in journals["board:b"]] == [
        (Caller("director"), "created", "Deux", ""),
        (Caller("session", "s1"), "note", "Vu.", ""),
    ]
    assert [(x.kind, x.text) for x in journals["board:a"]] == [("created", "Un")]
    assert (journals["board:a"][0].id or 0) > (journals["card:1"][0].id or 0)
    assert not ledger.db.execute("SELECT 1 FROM sqlite_master WHERE name = 'board_journal'").fetchone()


class _Watched(BoardFiles):
    """The boards' folder, noting each use and whether another thread could take the ledger's lock meanwhile."""

    def __init__(self, world):
        super().__init__(world.folder)
        self.world, self.used = world, []

    def _use(self, verb):
        self.used.append((verb, self.world.lock_free()))

    def read(self, id):
        self._use("read")
        return super().read(id)

    def write(self, id, text):
        self._use("write")
        super().write(id, text)

    def ids(self):
        self._use("ids")
        return super().ids()


def test_the_folder_is_used_and_the_sessions_launched_with_the_lock_released(world):
    files = _Watched(world)
    boards = Boards(world.store._ledger, world.assignments, files, cwd=str(world.folder.parent), instance="Test", clock=world.clock)
    launch, launched = world.agent.launch, []

    def watched(x):
        launched.append(world.lock_free())
        return launch(x)

    world.agent.launch = watched
    boards.create(NewBoard(name="A"))
    world.folder.mkdir()
    world.folder.joinpath("b.toml").write_text(TWO)
    world.registry.adopt(["b"], "board")
    boards.list()
    boards.sync()
    boards.get("b")
    boards.file("b")
    boards.edit("b", starter("b"))
    boards.tell("b", "x")
    assert {verb for verb, _ in files.used} == {"read", "write", "ids"} and all(free for _, free in files.used)
    assert launched == [True, True]


class _Held:
    """The brick's connection, noting at each use whether another thread could take the ledger's lock meanwhile."""

    def __init__(self, world, db):
        self.world, self.db, self.used = world, db, []

    def execute(self, sql, *args):
        self.used.append((" ".join(sql.split())[:70], self.world.lock_free()))
        return self.db.execute(sql, *args)


def test_the_ledger_is_read_and_written_by_the_boards_with_its_lock_held(world):
    # The ledger's one connection is shared by every brick and every thread of the gateway: its lock is what serialises its use.
    world.define("a", TWO)
    held = _Held(world, world.boards._store._db)
    world.boards._store._db = held
    boards = world.boards
    boards.create(NewBoard(name="Z"))
    boards.list()
    boards.get("a")
    boards.rules("a")
    boards.pace.capacity("a")
    boards.file("a")
    boards.workdir("a")
    boards.pace.set_capacity("a", SetCapacity(value=2))
    boards.issue_groups.set("a", GroupIssues(id="backlog"))
    boards.issue_groups.source("a", "backlog")
    boards.issue_groups.remove("a", "backlog")
    boards.designate("a", "/srv/a")
    boards.edit("a", TWO + "# édité\n")
    boards.note("a", "Un mot.", Caller("session", "s1"))
    boards.tell("a", "Où en est-on ?")
    boards.sync()
    assert len(held.used) > 30 and [sql for sql, free in held.used if free] == []  # what it did with the lock free, if anything


def test_boards_read_by_several_threads_while_another_writes_never_trip_the_shared_connection(world):
    for id in "abc":
        world.define(id, TWO)
    readers, rounds = 8, 100
    start, errors = threading.Barrier(readers + 1), []

    def reading():
        start.wait()
        for i in range(rounds):
            try:
                assert world.boards.list(query="Board Steward").total == 3
                world.boards.get("abc"[i % 3])
                world.boards.rules("abc"[i % 3])
            except Exception as e:
                errors.append(repr(e))

    def writing():
        start.wait()
        for i in range(rounds):
            try:
                world.boards.pace.set_capacity("a", SetCapacity(value=i % 4))
            except Exception as e:
                errors.append(repr(e))

    threads = [threading.Thread(target=reading) for _ in range(readers)] + [threading.Thread(target=writing)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []


class Counted(BoardFiles):
    """The boards' folder, counting what is read in it."""

    def __init__(self, folder):
        super().__init__(folder)
        self.reads = 0

    def read(self, id):
        self.reads += 1
        return super().read(id)

    def ids(self):
        self.reads += 1
        return super().ids()


def test_what_the_console_polls_and_a_card_asks_of_a_board_touches_no_file(world):
    files = Counted(world.folder)
    boards = Boards(world.store._ledger, world.assignments, files, product="acme/p", clock=world.clock)
    world.define("b", TWO)
    files.reads = 0
    assert [r.repository for r in boards.get("b").board.repositories] == ["acme/p"]
    rules = boards.cycles("b")
    assert rules.cards.start == "todo" and [m.state for m in rules.cards.moves(Facts("todo"))] == ["done"]
    rules.cards.admit(Facts("todo"), "done")
    assert files.reads == 0  # what the console polls, and what a card asks, comes from the ledger alone
    assert boards.file("b").status == "same" and files.reads == 1  # the file is a read of its own


def adopting(*names):
    """A ledger of its own whose registry has these boards: files a test writes by hand at readable ids (nothing emitted them)."""
    ledger = open_ledger(":memory:")
    ids.Ids(ledger).adopt(names, "board")
    return ledger


def test_wire_reads_the_instances_boards_folder_and_works_in_its_repository(world, tmp_path):
    inst = Instance(folder=tmp_path, id="i", name="Inst", version="0.1.0", product="acme/inst")
    boards = wire(adopting("b"), Settings(home=None, runtime=tmp_path / "r", instance=inst), world.assignments, history=history)
    (tmp_path / "boards").mkdir()
    (tmp_path / "boards" / "b.toml").write_text(TWO)
    assert boards.sync().registered[0] == "b" and boards.file("b").path == str(tmp_path / "boards" / "b.toml")
    b = boards.get("b")
    assert [r.repository for r in b.board.repositories] == ["acme/inst"] and b.clones[0].path == str(tmp_path / "r" / "clones" / "b")
    told = boards.create(NewBoard(name="C"))
    assert world.sessions.get(told.name).session.cwd == str(tmp_path)
    assert "de l'instance Inst" in world.sessions.get(told.name).messages[0].body


def test_a_file_written_by_hand_at_the_form_of_an_id_is_adopted(world):
    world.folder.mkdir(parents=True)
    (world.folder / "k7m2qx.toml").write_text(TWO)  # the form of an id: a file carries it, so it exists (ADR 0076 amended)
    world.boards.sync()
    assert "k7m2qx" in {b.id for b in world.boards.list().boards} and world.boards.get("k7m2qx").board.id == "k7m2qx"
    assert not [u for u in world.boards.list().unloaded if u.id == "k7m2qx"]


@pytest.mark.proves("322:C3")
def test_a_file_at_an_id_the_system_emitted_is_adopted_and_one_at_a_word_is_refused_with_its_reason(world):
    world.registry.lenient = False  # nothing adopts the word: it is a file written by hand
    emitted = world.boards.create(NewBoard(name="Essai")).board
    world.written(emitted, TWO)
    world.folder.joinpath("medicis.toml").write_text(TWO)
    world.boards.sync()
    assert emitted in {b.id for b in world.boards.list().boards} and "medicis" not in {b.id for b in world.boards.list().boards}
    [refused] = [u for u in world.boards.list().unloaded if u.id == "medicis"]
    assert refused.problem == "id non émis par Debussy : un board se crée par `debussy board create --name`"
    assert kind_of(lambda: world.boards.get("medicis")) == (Kind.NOT_FOUND, "UNKNOWN")


@pytest.mark.proves("322:C2")
def test_the_boards_listed_are_the_files_committed_on_a_new_ledger_and_on_one_that_knows_some_of_them(world, tmp_path):
    inst = Instance(folder=tmp_path, id="i", name="Inst", version="0.1.0", product="acme/inst")
    settings = Settings(home=None, runtime=tmp_path / "r", instance=inst)
    (tmp_path / "boards").mkdir()
    (tmp_path / "boards" / "k7m2qx.toml").write_text(TWO)
    open_ledger(tmp_path / "r" / "debussy.sqlite")  # created by another process (`debussy start`), the boards not wired
    ledger = open_ledger(tmp_path / "r" / "debussy.sqlite")  # opened again, up to date: wired now, as the gateway does
    assert ledger.migrated_from != 0
    boards = wire(ledger, settings, world.assignments, history=history)
    assert boards.sync().registered[0] == "k7m2qx"
    (tmp_path / "boards" / "m2k7qx.toml").write_text(TWO)  # a file the registry does not know, on a ledger that knows another
    again = wire(open_ledger(tmp_path / "r" / "debussy.sqlite"), settings, world.assignments, history=history)
    again.sync()
    assert {b.id for b in again.list().boards if not b.model} == {"k7m2qx", "m2k7qx"} and not again.list().unloaded


@pytest.mark.proves("322:C1")
def test_a_board_and_an_agent_committed_after_the_ledger_s_backup_are_read_after_its_restoration(world):
    from debussy import agent as agent_brick
    from debussy.agent import NewAgent

    board = world.boards.create(NewBoard(name="Après")).board
    world.written(board, TWO)
    agent = world.assignments.create(NewAgent(name="Venue après"), DIRECTOR).id
    world.boards.sync()
    # the ledger goes back to a backup older than both: it knows neither in its registry, nor the board in its table, nor the agent
    # in its assignments (the files stay, they are committed)
    world.ledger.db.execute("DELETE FROM ids WHERE id IN (?, ?)", (board, agent))
    world.ledger.db.execute("DELETE FROM boards WHERE id = ?", (board,))
    world.ledger.db.execute("DELETE FROM assignments WHERE agent = ?", (agent,))
    world.ledger.db.commit()
    assert kind_of(lambda: world.boards.get(board)) == (Kind.NOT_FOUND, "UNKNOWN")
    fresh = agent_brick.Assignments(world.ledger, world.sessions, agents=world.folder.parent / "agents")
    world.boards.sync()
    assert world.boards.get(board).board.id == board
    assert board in {b.id for b in world.boards.list().boards} and not [u for u in world.boards.list().unloaded if u.id == board]
    assert fresh.agent(agent).agent.id == agent and not [a for a in fresh.agents().agents if a.error]


def test_a_file_pulled_while_the_boards_are_wired_is_adopted_by_the_next_pass(world):
    world.folder.mkdir(parents=True)
    world.boards.sync()
    (world.folder / "m2k7qx.toml").write_text(TWO)  # a `git pull` brings it while Debussy runs
    assert "m2k7qx" in world.boards.sync().registered
    assert "m2k7qx" in {b.id for b in world.boards.list().boards}


def test_wire_without_an_instance_has_no_folder(world, tmp_path):
    bare = wire(open_ledger(":memory:"), Settings(home=tmp_path, runtime=tmp_path / "runtime"), world.assignments, history=history)
    assert kind_of(lambda: bare.create(NewBoard(name="B"))) == (Kind.NOT_FOUND, "NO_INSTANCE")


def test_a_board_shows_the_look_its_file_declares_or_the_default_one(world):
    world.define("b", TWO.replace('name = "Deux"', 'name = "Deux"\nicon = "rocket"\ncolor = "teal"'))
    b = world.boards.get("b").board
    assert (b.icon, b.color) == ("rocket", "teal")
    assert (next(x for x in world.boards.list().boards if x.id == "b").icon, world.boards.get("b").board.color) == ("rocket", "teal")
    world.define("c", TWO)
    b = world.boards.get("c").board
    assert (b.icon, b.color) == ("kanban", "")


def shown(b):
    return [(r.id, r.repository, r.role, r.default) for r in b.repositories]


def test_a_board_without_a_repository_reads_as_before(world):
    world.define("b", TWO)
    b = world.boards.get("b").board
    assert shown(b) == [("product", "acme/produit", "", True)]
    assert [r.product for r in b.repositories] == [True]
    world.define("p", TWO + '[[repositories]]\nid = "product"\nrepository = "acme/autre"\ndefault = true\n')
    declared = world.boards.get("p").board
    assert [r.product for r in declared.repositories] == [False]  # an id says nothing: only a file that names none gets the Product
    bare = Boards(world.store._ledger, world.assignments, None)
    assert shown(bare.get("b").board) == []


def test_the_board_view_lists_its_repositories(world):
    two = (
        TWO
        + '[[repositories]]\nid = "app"\nrepository = "acme/app"\nrole = "l\'app"\ndefault = true\n'
        + '[[repositories]]\nid = "api"\nrepository = "acme/api"\n'
    )
    world.define("c", two)
    b = world.boards.get("c").board
    assert shown(b) == [("app", "acme/app", "l'app", True), ("api", "acme/api", "", False)]


def test_a_definition_stored_in_a_former_form_no_longer_reads_and_its_cards_are_refused(world):
    world.define("old", TWO + '[[types]]\nid = "card"\nlabel = "Carte"\n')
    world.outdate("old", TWO.replace('name = "Deux"', 'name = "Deux"\nrepository = "acme/site"'))
    restarted = Boards(world.store._ledger, world.assignments, BoardFiles(world.folder), product="acme/produit", clock=world.clock)
    assert restarted.get("old").board.problem.startswith("board.repository : clé inconnue")
    assert kind_of(lambda: restarted.rules("old")) == (Kind.REFUSED, "UNREADABLE")


def test_a_board_asked_for_with_its_repository_and_its_clone(world, tmp_path):
    site = world.boards.create(NewBoard(name="Site", repository="acme/site", clone=str(tmp_path / "site"))).board
    assert "un `[[repositories]]` à `default = true`" in world.sessions.get(f"steward-{site}").messages[0].body
    assert 'repository = "acme/site"' in world.sessions.get(f"steward-{site}").messages[0].body
    world.written(site, TWO + '[[repositories]]\nid = "site"\nrepository = "acme/site"\ndefault = true\n')
    c = world.boards.get(site).clones[0]
    assert (c.path, c.designated, c.present) == (str(tmp_path / "site"), True, False)  # designated before the board existed
    flux = world.boards.create(NewBoard(name="Flux", repository="acme/produit")).board
    assert "Son dépôt : le Product de l'instance" in world.sessions.get(f"steward-{flux}").messages[0].body


def test_a_board_asked_for_with_a_bad_repository_or_a_relative_clone_is_refused(world):
    assert kind_of(lambda: world.boards.create(NewBoard(name="B", repository="acme"))) == (Kind.INVALID, "REPOSITORY")
    assert kind_of(lambda: world.boards.create(NewBoard(name="B", clone="clones/b"))) == (Kind.INVALID, "PATH")
    assert world.sessions.list().total == 0


def test_without_a_path_designated_the_clone_is_in_the_instances_runtime_once_an_agent_makes_it(world):
    world.remote("acme/produit")
    world.define("b", TWO)
    runtime = world.folder.parent / "runtime" / "clones" / "b"
    c = world.boards.get("b").clones[0]
    assert (c.path, c.designated, c.present) == (str(runtime), False, False)
    c = world.clone("b")
    assert c.present and c == world.boards.get("b").clones[0]


def test_a_path_designated_is_where_the_clone_is_made_and_undesignated_it_is_debussys_again(world, tmp_path):
    world.remote("acme/produit")
    world.define("b", TWO)
    c = world.boards.designate("b", str(tmp_path / "ailleurs" / "b"))
    assert (c.path, c.designated, c.present) == (str(tmp_path / "ailleurs" / "b"), True, False)
    assert world.clone("b").present and (tmp_path / "ailleurs" / "b" / ".git").is_dir()
    assert not world.boards.designate("b", "~/b").path.startswith("~")
    c = world.boards.designate("b", "")
    assert (c.designated, c.path) == (False, str(world.folder.parent / "runtime" / "clones" / "b"))
    assert kind_of(lambda: world.boards.designate("b", "relatif")) == (Kind.INVALID, "PATH")
    assert kind_of(lambda: world.boards.designate("z", "/x")) == (Kind.NOT_FOUND, "UNKNOWN")


APP_API = (
    TWO
    + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n'
    + '[[repositories]]\nid = "api"\nrepository = "acme/api"\n'
)


def clones_of(world, board):
    return {c.repository: c for c in world.boards.get(board).clones}


def test_a_board_shows_a_clone_for_each_of_its_repositories_the_default_one_first(world):
    world.define("b", APP_API)
    runtime = world.folder.parent / "runtime" / "clones"
    assert [(c.repository, c.path, c.designated, c.present) for c in world.boards.get("b").clones] == [
        ("app", str(runtime / "b"), False, False),
        ("api", str(runtime / "b+api"), False, False),
    ]
    world.define("c", TWO)
    assert [(c.repository, c.path) for c in world.boards.get("c").clones] == [("product", str(runtime / "c"))]


def test_a_connected_repository_s_clone_is_beside_the_default_one(world):
    world.remote("acme/app")
    world.remote("acme/api")
    world.define("b", APP_API)
    runtime = world.folder.parent / "runtime" / "clones"
    api = world.clone("b", repository="api")
    assert (api.repository, api.path, api.present) == ("api", str(runtime / "b+api"), True) and (runtime / "b+api" / ".git").is_dir()
    assert not (runtime / "b").exists()
    app = world.clone("b")
    assert (app.repository, app.path, app.present) == ("app", str(runtime / "b"), True)


def test_a_repository_the_board_does_not_have_is_refused(world):
    world.define("b", APP_API)
    assert kind_of(lambda: world.boards.designate("b", "/x", repository="web")) == (Kind.INVALID, "REPOSITORY")


def groups_of(world, board):
    return {g.id: g for g in world.boards.get(board).board.issues}


def test_a_group_of_a_connected_repository_reads_the_issues_of_that_repository(world):
    world.define("b", APP_API)
    world.on_github["acme/api"] = [Issue(3, "Une route", "https://github.com/acme/api/issues/3")]
    world.boards.issue_groups.set("b", GroupIssues(id="front", assignee=""))
    shown = world.boards.issue_groups.set("b", GroupIssues(id="back", assignee="", repository="api"))
    assert [(g.id, g.repository, g.connected) for g in shown.groups] == [("front", "app", False), ("back", "api", True)]
    listing = world.cards.arming.issues("b", "back")
    assert (listing.repository, listing.group.repository, [i.issue.ref for i in listing.issues]) == ("acme/api", "api", ["acme/api#3"])
    assert world.github_asked[-1][0] == "acme/api" and world.boards.issue_groups.source("b", "front").repository == "acme/app"
    assert world.boards.issue_groups.source("b").group.id == "front"


def test_a_group_names_the_default_repository_as_a_role_not_as_an_id(world):
    world.define("b", APP_API)
    world.boards.issue_groups.set("b", GroupIssues(id="g", repository="app"))  # the default's id: kept as '' (the default one)
    assert BoardStore(world.store._ledger).groups("b")[0].repository == ""
    renamed = APP_API.replace('id = "app"', 'id = "site"').replace('"acme/app"', '"acme/other"')
    world.define("b", renamed)
    listing = world.boards.issue_groups.source("b", "g")
    assert (listing.repository, listing.group.repository) == ("acme/other", "site")


def test_a_group_for_a_repository_the_board_does_not_have_is_refused(world):
    world.define("b", APP_API)
    assert kind_of(lambda: world.boards.issue_groups.set("b", GroupIssues(id="g", repository="web"))) == (Kind.INVALID, "REPOSITORY")
    assert kind_of(lambda: world.boards.issue_groups.set("b", GroupIssues(id="g", repository="Deux mots"))) == (Kind.INVALID, "REPOSITORY")
    assert not BoardStore(world.store._ledger).groups("b")


def test_a_group_whose_repository_left_the_file_is_refused_not_read_elsewhere(world):
    world.define("b", APP_API)
    world.boards.issue_groups.set("b", GroupIssues(id="back", repository="api"))
    world.define("b", TWO + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n')
    world.github_asked.clear()
    with pytest.raises(DomainError) as e:
        world.cards.arming.issues("b", "back")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "REPOSITORY") and "le dépôt api n'est plus dans le board" in e.value.why
    assert world.github_asked == []
    assert world.boards.get("b").board.issues[0].repository == "api"  # the console still shows it, to be set again or removed


def test_a_group_set_again_takes_its_new_repository_and_keeps_its_place(world):
    world.define("b", APP_API)
    world.boards.issue_groups.set("b", GroupIssues(id="one"))
    world.boards.issue_groups.set("b", GroupIssues(id="two"))
    again = world.boards.issue_groups.set("b", GroupIssues(id="one", repository="api"))
    assert [(g.id, g.repository) for g in again.groups] == [("one", "api"), ("two", "app")]


def test_the_repositories_of_a_board_with_their_clones(world, tmp_path):
    world.remote("acme/api")
    swapped = TWO + (
        '[[repositories]]\nid = "api"\nrepository = "acme/api"\nrole = "l\'API"\n'
        '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\nrole = "l\'app"\n'
    )
    world.define("b", swapped)
    runtime = world.folder.parent / "runtime" / "clones"
    got = world.boards.repositories("b")
    assert [(r.id, r.repository, r.role, r.default, r.path, r.present) for r in got] == [
        ("app", "acme/app", "l'app", True, str(runtime / "b"), False),
        ("api", "acme/api", "l'API", False, str(runtime / "b+api"), False),
    ]
    world.clone("b", repository="api")
    world.boards.designate("b", str(tmp_path / "mine"))
    got = world.boards.repositories("b")
    assert [(r.id, r.path, r.present) for r in got] == [("app", str(tmp_path / "mine"), False), ("api", str(runtime / "b+api"), True)]


def test_the_repositories_of_a_board_that_names_none_are_the_product_or_nothing(world):
    world.define("b", TWO)
    assert [(r.id, r.repository, r.default) for r in world.boards.repositories("b")] == [("product", "acme/produit", True)]
    bare = Boards(world.store._ledger, world.assignments, None)
    assert bare.repositories("b") == []
    assert kind_of(lambda: world.boards.repositories("zz")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_the_repositories_of_a_board_that_does_not_read_or_takes_a_model_are_none(world):
    world.define("b", APP_API)
    world.outdate("b", OLD)
    assert world.boards.repositories("b") == []
    assert world.boards.repositories(world.post_of()) == []  # a post's board has no repository (ADR 0051)


def test_designating_a_path_for_a_repository_leaves_the_default_one_alone(world, tmp_path):
    world.define("b", APP_API)
    world.boards.designate("b", str(tmp_path / "app"))
    api = world.boards.designate("b", str(tmp_path / "api"), repository="api")
    assert (api.repository, api.path, api.designated) == ("api", str(tmp_path / "api"), True)
    got = clones_of(world, "b")
    assert (got["app"].path, got["app"].designated) == (str(tmp_path / "app"), True)
    assert (got["api"].path, got["api"].designated) == (str(tmp_path / "api"), True)
    world.boards.designate("b", "", repository="api")
    got = clones_of(world, "b")
    assert (got["app"].designated, got["api"].designated) == (True, False)
    assert world.boards.designate("b", "", repository="app").designated is False
    assert not clones_of(world, "b")["app"].designated


def test_a_path_designated_belongs_to_the_default_repository_whatever_the_file_calls_it(world, tmp_path):
    world.define("b", APP_API)
    world.boards.designate("b", str(tmp_path / "x"))
    renamed = APP_API.replace('id = "app"', 'id = "site"').replace('"acme/app"', '"acme/other"')
    world.define("b", renamed)
    assert clones_of(world, "b")["site"].path == str(tmp_path / "x")


def test_workdir_stays_the_default_repositorys_clone(world):
    world.remote("acme/app")
    world.remote("acme/api")
    world.define("b", APP_API)
    inst = str(world.folder.parent)
    assert world.boards.workdir("b") == inst
    world.clone("b", repository="api")
    assert world.boards.workdir("b") == inst  # a connected clone is not where the cards' sessions work
    app = world.clone("b")
    assert world.boards.workdir("b") == app.path == str(world.folder.parent / "runtime" / "clones" / "b")


def test_without_an_instance_a_clone_is_nowhere_until_a_path_is_designated(world, tmp_path):
    world.define("b", TWO)
    bare = Boards(world.store._ledger, world.assignments, None)
    product_only = Boards(world.store._ledger, world.assignments, None, product="acme/produit")
    assert product_only.get("b").clones[0].path == ""
    bare.designate("b", str(tmp_path / "b"))
    assert bare.get("b").clones[0].path == str(tmp_path / "b")


BACKLOG = GroupIssues(id="backlog", label="À cadrer", milestone="v5")  # open issues assigned to @me, by default
CLOSED = GroupIssues(id="closed", state="closed", assignee="")


def grouped(world, id="b", text=TWO):
    """The board `id`, its groups set as the Director would from its configuration: `backlog` then `closed`."""
    world.define(id, text)
    world.boards.issue_groups.set(id, BACKLOG)
    return world.boards.issue_groups.set(id, CLOSED)


def test_a_boards_issue_groups_are_set_in_the_ledger_and_shown_with_their_filters_in_words(world):
    groups = grouped(world)
    assert groups.board == "b"
    assert [(g.id, g.label, g.state, g.assignee, g.milestone, g.criteria) for g in groups.groups] == [
        ("backlog", "À cadrer", "open", "@me", "v5", "ouvertes · assignées à vous (@me) · milestone « v5 »"),
        ("closed", "closed", "closed", "", "", "fermées"),
    ]
    assert [g.id for g in world.boards.get("b").board.issues] == ["backlog", "closed"] and world.boards.get("b").board.issues[
        1
    ].state == "closed"
    assert world.boards.issue_groups.on_every_board() == {"b": ["backlog", "closed"]}
    assert not (world.folder / "b.toml").read_text().count("backlog")
    again = world.boards.issue_groups.set("b", GroupIssues(id="backlog", label="Mes issues", assignee="octocat")).groups
    assert [(g.id, g.label, g.assignee, g.milestone) for g in again] == [
        ("backlog", "Mes issues", "octocat", ""),
        ("closed", "closed", "", ""),
    ]
    world.define("c", TWO)
    assert world.boards.get("c").board.issues == []
    kept = world.boards.issue_groups.set("b", GroupIssues(id="backlog", status="Todo")).groups[0]
    assert (kept.status, kept.criteria) == ("Todo", "ouvertes · assignées à vous (@me) · statut « Todo »")


def test_the_issue_groups_of_every_board_are_read_at_once_in_the_lists_order_without_the_pull_groups(world):
    for id in ("a", "b", "c"):
        grouped(world, id)
    world.define("d", TWO)  # none: it is not said
    world.boards.issue_groups.remove("a", "backlog")
    world.boards.issue_groups.set("a", GroupIssues(id="prs", kind="pulls"))
    world.groups = (("", ("c",)),)
    with world.ledger.metered() as took:
        assert list(world.boards.issue_groups.on_every_board().items()) == [
            ("c", ["backlog", "closed"]),
            ("a", ["closed"]),
            ("b", ["backlog", "closed"]),
        ]
    assert took.statements == 1


def test_an_unreadable_board_still_serves_its_issue_groups_in_the_ledgers_order(world):
    grouped(world)
    world.outdate("b", OLD)
    view = world.boards.get("b").board
    assert view.problem
    assert [(g.id, g.state, g.criteria) for g in view.issues] == [
        ("backlog", "open", "ouvertes · assignées à vous (@me) · milestone « v5 »"),
        ("closed", "closed", "fermées"),
    ]
    assert world.boards.issue_groups.on_every_board() == {"b": ["backlog", "closed"]}


def test_a_group_out_of_its_rules_or_on_no_board_is_refused_and_one_removed_is_gone(world):
    grouped(world)
    assert kind_of(lambda: world.boards.issue_groups.set("b", GroupIssues(id="b", assignee="pas un login"))) == (Kind.INVALID, "ASSIGNEE")
    assert kind_of(lambda: world.boards.issue_groups.set("zz", BACKLOG)) == (Kind.NOT_FOUND, "UNKNOWN")
    assert [g.id for g in world.boards.issue_groups.remove("b", "backlog").groups] == ["closed"]
    assert kind_of(lambda: world.boards.issue_groups.remove("b", "backlog")) == (Kind.NOT_FOUND, "GROUP")
    assert world.boards.issue_groups.source("b").group.id == "closed"
    world.boards.edit("b", TWO.replace("Deux", "Deux bis"))
    assert [g.id for g in world.boards.get("b").board.issues] == ["closed"]


def test_an_issue_group_is_refused_when_the_board_lacks_it_or_has_no_repository(world):
    grouped(world)
    world.define("none", TWO)
    assert kind_of(lambda: world.boards.issue_groups.source("b", "nope")) == (Kind.INVALID, "GROUP")
    with pytest.raises(DomainError) as e:
        world.boards.issue_groups.source("none")
    assert e.value.code == "GROUP" and "il n'en a aucun : réglez-les dans sa configuration" in e.value.why
    assert kind_of(lambda: world.boards.issue_groups.source("zz")) == (Kind.NOT_FOUND, "UNKNOWN")
    bare = Boards(world.store._ledger, world.assignments, None)
    assert kind_of(lambda: bare.issue_groups.source("b")) == (Kind.NOT_FOUND, "NO_REPOSITORY")


def test_wire_reads_an_issue_group_on_the_instances_product(world, tmp_path):
    inst = Instance(folder=tmp_path, id="i", name="Inst", version="0.1.0", product="acme/inst")
    boards = wire(adopting("b"), Settings(home=None, runtime=tmp_path / "r", instance=inst), world.assignments, history=history)
    (tmp_path / "boards").mkdir()
    (tmp_path / "boards" / "b.toml").write_text(TWO)
    boards.sync()
    boards.issue_groups.set("b", BACKLOG)
    assert boards.issue_groups.source("b").repository == "acme/inst"
    bare = wire(open_ledger(":memory:"), Settings(home=None, runtime=tmp_path / "r"), world.assignments, history=history)
    assert kind_of(lambda: bare.issue_groups.source("b")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_the_steward_is_told_the_boards_issue_groups_and_not_how_to_arm_a_card(world):
    grouped(world)
    world.boards.tell("b", "Quoi de neuf ?")
    first = world.sessions.get("steward-b").messages[0].body
    assert "- `backlog` À cadrer : ouvertes · assignées à vous (@me) · milestone « v5 »" in first
    assert "debussy card arm" not in first


def test_a_boards_capacity_is_set_in_the_ledger_shown_by_the_board_and_zero_lifts_it(world):
    world.define("b", TWO)
    assert world.boards.get("b").board.capacity == 0 and world.boards.pace.capacity("b") == 0
    assert world.boards.pace.set_capacity("b", SetCapacity(value=3)).capacity == 3
    assert world.boards.pace.capacity("b") == 3
    assert world.boards.get("b").board.capacity == 3
    assert world.boards.edit("b", TWO.replace("Deux", "Deux bis")).capacity == 3
    assert not (world.folder / "b.toml").read_text().count("capacity")
    assert world.boards.pace.set_capacity("b", SetCapacity(value=0)).capacity == 0
    assert world.boards.pace.capacity("b") == 0


def test_a_capacity_out_of_its_rules_or_on_no_board_is_refused(world):
    world.define("b", TWO)
    for value in (-1, CAPACITY_MAX + 1):  # a request malformed is refused before the brick (the edges make it a 422)
        with pytest.raises(ValidationError):
            SetCapacity(value=value)
    assert kind_of(lambda: world.boards.pace.set_capacity("zz", SetCapacity(value=2))) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: world.boards.pace.capacity("zz")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert world.boards.pace.capacity("b") == 0


THREE = TWO.replace('[[states]]\nid = "done"', '[[states]]\nid = "doing"\nfrom = ["todo"]\n[[states]]\nid = "done"')


def test_a_states_capacity_counts_for_nothing_once_the_file_no_longer_declares_its_state(world):
    world.define("b", THREE)
    world.boards.pace.set_capacity("b", SetCapacity(value=1, state="todo"))
    world.boards.pace.set_capacity("b", SetCapacity(value=2, state="doing"))
    assert world.boards.pace.state_capacity("b") == {"todo": 1, "doing": 2}
    view = world.boards.edit("b", TWO)  # `doing` is gone: its row stays in the ledger and counts for nothing
    assert view.state_capacity == {"todo": 1}
    assert world.boards.pace.state_capacity("b") == {"todo": 1}
    assert world.boards.get("b").board.state_capacity == {"todo": 1}
    assert world.boards.edit("b", THREE).state_capacity == {"todo": 1, "doing": 2}


def test_an_unreadable_board_keeps_its_states_capacities(world):
    world.define("b", TWO)
    world.boards.pace.set_capacity("b", SetCapacity(value=1, state="todo"))
    world.outdate("b", OLD)  # its states are unknown: what the ledger keeps still holds, a broken file lifts no limit
    assert world.boards.pace.state_capacity("b") == {"todo": 1}
    assert world.boards.get("b").board.state_capacity == {"todo": 1}


def _hidden_for(world, caller=DIRECTOR):
    return {b.id: b.hidden for b in world.boards.list(caller=caller).boards if b.id == "b"}


def test_a_board_hidden_by_one_director_is_hidden_for_them_alone(world):
    world.define("b", TWO)
    alice, bob = director("alice"), director("bob")
    world.boards.hide("b", True, alice)
    assert _hidden_for(world, alice) == {"b": True}
    assert _hidden_for(world, bob) == {"b": False}
    assert _hidden_for(world) == {"b": False}


def test_a_hidden_board_is_shown_again_and_hiding_twice_keeps_its_first_time(world, tmp_path):
    world.define("b", TWO)
    alice = director("alice")
    world.boards.hide("b", True, alice)
    world.boards.hide("b", False, alice)
    assert _hidden_for(world, alice) == {"b": False}
    world.boards.hide("b", False, alice)
    assert _hidden_for(world, alice) == {"b": False}
    store = BoardStore(open_ledger(tmp_path / "h.sqlite", migrate=True))
    assert store.hidden("alice") == set()
    store.set_hidden("b", "alice", "2026-11-01T10:00:00Z")
    store.set_hidden("b", "alice", "2026-11-02T10:00:00Z")
    assert store.hidden("alice") == {"b"}
    assert [r[0] for r in store._db.execute("SELECT since FROM board_hidden")] == ["2026-11-01T10:00:00Z"]
    store.set_hidden("b", "alice", "")
    assert store.hidden("alice") == set()


def test_hiding_is_refused_to_the_anonymous_director_and_to_a_session_and_writes_nothing(world):
    world.define("b", TWO)
    assert kind_of(lambda: world.boards.hide("b", True, DIRECTOR)) == (Kind.REFUSED, "NO_LOGIN")
    assert kind_of(lambda: world.boards.hide("b", True, Caller("session", "s1"))) == (Kind.REFUSED, "NO_LOGIN")
    assert world.ledger.db.execute("SELECT COUNT(*) FROM board_hidden").fetchone()[0] == 0


def test_hiding_a_board_no_one_has_is_not_found(world):
    assert kind_of(lambda: world.boards.hide("zz", True, director("alice"))) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_ledger_before_the_hiding_gets_its_table(tmp_path):
    path = tmp_path / "d.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(board_brick.SCHEMA_V17)], migrate=True)
    assert not old.db.execute("SELECT 1 FROM sqlite_master WHERE name='board_hidden'").fetchall()
    del old
    ledger = open_ledger(path, migrate=True)
    assert ledger.version == len(MIGRATIONS)
    assert BoardStore(ledger).hidden("alice") == set()


def test_a_board_is_paused_and_resumed_without_touching_its_capacity_nor_its_states(world):
    world.define("b", TWO)
    assert world.boards.pace.paused("b") is False and world.boards.get("b").board.paused is False
    world.boards.pace.set_capacity("b", SetCapacity(value=3))
    done = world.boards.pace.set_pause("b", SetPause(paused=True))
    assert (done.board, done.state, done.paused) == ("b", "", True)
    assert world.boards.pace.paused("b") is True
    assert world.boards.get("b").board.paused and next(x for x in world.boards.list().boards if x.id == "b").paused
    assert (world.boards.pace.capacity("b"), world.boards.pace.state_pause("b")) == (3, {})
    world.boards.pace.set_capacity("b", SetCapacity(value=0))
    assert world.boards.pace.paused("b") is True
    assert world.boards.pace.set_pause("b", SetPause(paused=False)).paused is False
    assert world.boards.pace.paused("b") is False and world.boards.get("b").board.paused is False


def test_the_pause_of_a_state_is_apart_from_the_pause_of_the_board(world):
    world.define("b", TWO)
    state = world.boards.get("b").board.start
    world.boards.pace.set_pause("b", SetPause(state=state, paused=True))
    assert world.boards.pace.paused("b") is False and world.boards.pace.state_pause("b").keys() == {state}
    world.boards.pace.set_pause("b", SetPause(paused=True))
    world.boards.pace.set_pause("b", SetPause(paused=False))
    assert world.boards.pace.state_pause("b").keys() == {state}


def test_pausing_a_paused_board_keeps_its_first_time(tmp_path):
    store = BoardStore(open_ledger(tmp_path / "p.sqlite", migrate=True))
    assert store.board_paused("b") == ""
    store.set_board_pause("b", "2026-11-01T10:00:00Z")
    store.set_board_pause("b", "2026-11-02T10:00:00Z")
    assert store.board_paused("b") == "2026-11-01T10:00:00Z"
    store.set_board_pause("b", "")
    assert store.board_paused("b") == ""


def test_the_pause_of_a_board_no_one_has_is_refused(world):
    assert kind_of(lambda: world.boards.pace.set_pause("zz", SetPause(paused=True))) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: world.boards.pace.paused("zz")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_an_unreadable_board_still_says_it_is_paused(world):
    world.define("b", TWO)
    world.boards.pace.set_pause("b", SetPause(paused=True))
    world.outdate("b", OLD)
    view = world.boards.get("b").board
    assert view.problem and view.paused


def test_a_ledger_before_the_pause_gets_its_table_and_its_boards_run(tmp_path):
    path = tmp_path / "d.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(board_brick.SCHEMA_V9)], migrate=True)
    assert not old.db.execute("SELECT 1 FROM sqlite_master WHERE name='board_pause'").fetchall()
    del old
    ledger = open_ledger(path, migrate=True)
    assert ledger.version == len(MIGRATIONS)
    assert BoardStore(ledger).board_paused("any") == ""


def _ledger_before_the_repository_clones(path):
    """A real ledger as it was before `board_repository_clones`, with two boards: `a` has a path designated for its clone and an issue
    group, `b` has neither; and `board_clones` rows for boards that are no board's (a path is designated before the board exists)."""
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(board_brick.SCHEMA_V12)], migrate=True)
    assert old.version == MIGRATIONS.index(board_brick.SCHEMA_V12)
    for id in ("a", "b"):
        old.db.execute(
            "INSERT INTO boards (id, name, definition, created_at, updated_at, requester_kind) VALUES (?, ?, ?, 't', 't', 'director')",
            (id, id.upper(), TWO),
        )
    old.db.execute("INSERT INTO board_clones (board, path) VALUES ('a', '/srv/a'), ('later', '/srv/later')")
    old.db.execute("INSERT INTO board_issue_groups (board, id, label, state) VALUES ('a', 'ouvertes', 'Ouvertes', 'open')")
    old.db.commit()
    return old


def _rows(ledger, sql):
    return [tuple(r) for r in ledger.db.execute(sql).fetchall()]


def test_a_ledger_before_the_repository_clones_keeps_its_designated_paths_as_the_default_repositorys(world, tmp_path):
    path = tmp_path / "d.sqlite"
    _ledger_before_the_repository_clones(path)
    ledger = before_the_rekey(path)
    ledger.db.executescript(
        board_brick.SCHEMA_V21 + board_brick.SCHEMA_V22 + board_brick.SCHEMA_V23
    )  # the groups' kind and labels, and the lots' table and its columns, which migrations after the rekey add: Boards reads them
    assert ledger.version == MIGRATIONS.index(ids.SCHEMA_V2)
    assert _rows(ledger, "SELECT board, repository, path FROM board_repository_clones ORDER BY board") == [
        ("a", "", "/srv/a"),
        ("later", "", "/srv/later"),
    ]
    assert _rows(ledger, "SELECT board, path FROM board_clones ORDER BY board") == [
        ("a", "/srv/a"),
        ("later", "/srv/later"),
    ]
    boards = Boards(ledger, world.assignments, None, product="acme/produit", clones_at=tmp_path / "runtime" / "clones")
    a, b = boards.get("a"), boards.get("b")
    assert (a.clones[0].path, a.clones[0].designated) == ("/srv/a", True)
    assert (b.clones[0].path, b.clones[0].designated) == (str(tmp_path / "runtime" / "clones" / "b"), False)
    assert [g.id for g in a.board.issues] == ["ouvertes"]
    assert (boards.issue_groups.source("a").repository, boards.issue_groups.source("a").group.id) == ("acme/produit", "ouvertes")
    assert boards.designate("b", "").designated is False
    assert BoardStore(ledger).clone("later") == "/srv/later"  # designated before its board existed: still there for it


def test_opening_the_migrated_ledger_again_changes_nothing(tmp_path):
    path = tmp_path / "d.sqlite"
    _ledger_before_the_repository_clones(path)
    tables = "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    once = open_ledger(path, migrate=True)
    first = [(_rows(once, f"SELECT * FROM {t}")) for t in ("board_repository_clones", "board_clones", "board_issue_groups", "boards")]
    shape, version = _rows(once, tables), once.version
    del once
    twice = open_ledger(path, migrate=True)
    assert (twice.version, _rows(twice, tables)) == (version, shape)
    assert [
        (_rows(twice, f"SELECT * FROM {t}")) for t in ("board_repository_clones", "board_clones", "board_issue_groups", "boards")
    ] == first


def test_a_failing_repository_clones_migration_leaves_the_file_at_the_version_before(tmp_path):
    path = tmp_path / "d.sqlite"
    before = MIGRATIONS.index(board_brick.SCHEMA_V12)
    _ledger_before_the_repository_clones(path)
    broken = (*MIGRATIONS[:before], board_brick.SCHEMA_V12 + " BOGUS;")
    with pytest.raises(sqlite3.Error):
        Ledger(path, broken, migrate=True)
    after = Ledger(path, MIGRATIONS[:before], migrate=True)
    assert after.version == before
    assert not _rows(after, "SELECT 1 FROM sqlite_master WHERE name='board_repository_clones'")
    assert _rows(after, "SELECT board, path FROM board_clones ORDER BY board") == [("a", "/srv/a"), ("later", "/srv/later")]


GROUP_FIELDS = "SELECT board, id, label, state, assignee, milestone, status FROM board_issue_groups ORDER BY board, rowid"


def _ledger_before_the_groups_name_a_repository(path):
    """A real ledger as it was before `board_issue_groups.repository`: two boards, `a` with two groups (one with every filter) and `b`
    with one."""
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(board_brick.SCHEMA_V13)], migrate=True)
    assert old.version == MIGRATIONS.index(board_brick.SCHEMA_V13)
    for id in ("a", "b"):
        old.db.execute(
            "INSERT INTO boards (id, name, definition, created_at, updated_at, requester_kind) VALUES (?, ?, ?, 't', 't', 'director')",
            (id, id.upper(), TWO),
        )
    old.db.execute(
        "INSERT INTO board_issue_groups (board, id, label, state, assignee, milestone, status) VALUES"
        " ('a', 'tout', 'Tout filtré', 'closed', 'octocat', 'v5', 'In progress'), ('a', 'ouvertes', 'Ouvertes', 'open', '@me', '', ''),"
        " ('b', 'ouvertes', 'Ouvertes', 'all', '', '', '')"
    )
    old.db.commit()
    return old


def test_groups_of_a_ledger_before_they_name_a_repository_read_the_default_one_as_before(world, tmp_path):
    path = tmp_path / "d.sqlite"
    old = _ledger_before_the_groups_name_a_repository(path)
    before = [tuple(r) for r in old.db.execute(GROUP_FIELDS).fetchall()]
    del old
    ledger = before_the_rekey(path)
    ledger.db.executescript(
        board_brick.SCHEMA_V21
    )  # the groups' kind and labels, which a migration after the rekey adds: Boards reads them
    assert ledger.version == MIGRATIONS.index(ids.SCHEMA_V2)
    assert [tuple(r) for r in ledger.db.execute(GROUP_FIELDS).fetchall()] == before
    assert _rows(ledger, "SELECT board, id, repository FROM board_issue_groups ORDER BY board, rowid") == [
        ("a", "tout", ""),
        ("a", "ouvertes", ""),
        ("b", "ouvertes", ""),
    ]
    boards = Boards(ledger, world.assignments, None, product="acme/produit")
    full = boards.issue_groups.source("a", "tout")
    assert (full.repository, full.group.state, full.group.assignee, full.group.milestone, full.group.status) == (
        "acme/produit",
        "closed",
        "octocat",
        "v5",
        "In progress",
    )
    assert boards.issue_groups.source("b").repository == "acme/produit" and boards.issue_groups.source("a").group.id == "tout"


def test_opening_the_ledger_whose_groups_were_migrated_again_changes_nothing(tmp_path):
    path = tmp_path / "d.sqlite"
    _ledger_before_the_groups_name_a_repository(path)
    once = open_ledger(path, migrate=True)
    tables = ("board_issue_groups", "board_repository_clones", "boards")
    first = [_rows(once, f"SELECT * FROM {t}") for t in tables]
    shape, version = _rows(once, "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"), once.version
    del once
    twice = open_ledger(path, migrate=True)
    assert (twice.version, _rows(twice, "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")) == (version, shape)
    assert [_rows(twice, f"SELECT * FROM {t}") for t in tables] == first


def test_a_failing_group_repository_migration_leaves_the_file_at_the_version_before(tmp_path):
    path = tmp_path / "d.sqlite"
    before = MIGRATIONS.index(board_brick.SCHEMA_V13)
    _ledger_before_the_groups_name_a_repository(path)
    with pytest.raises(sqlite3.Error):
        Ledger(path, (*MIGRATIONS[:before], board_brick.SCHEMA_V13 + " BOGUS;"), migrate=True)
    after = Ledger(path, MIGRATIONS[:before], migrate=True)
    assert after.version == before
    assert [r[1] for r in after.db.execute("PRAGMA table_info(board_issue_groups)").fetchall()] == [
        "board", "id", "label", "state", "assignee", "milestone", "status",
    ]  # fmt: skip
    assert len(_rows(after, GROUP_FIELDS)) == 3


def test_a_board_without_a_type_takes_no_card_and_its_steward_is_asked_for_one(world):
    world.define("nu", '[board]\nname = "Nu"\n[[states]]\nid = "todo"\n')
    assert kind_of(lambda: world.boards.cycles("nu").cards.type()) == (Kind.REFUSED, "NO_TYPE")
    told = world.boards.ask_type("nu", NewType(id=" analyse ", label="Analyse", brief="Une question."))
    assert (told.outcome, told.name) == ("started", "steward-nu")
    assert (
        "Le Directeur demande un type de carte pour ce board : `analyse` (« Analyse »)" in world.sessions.get("steward-nu").messages[0].body
    )
    world.define("b", TWO + '[[types]]\nid = "carte"\n')
    assert kind_of(lambda: world.boards.ask_type("b", NewType(id="carte"))) == (Kind.REFUSED, "EXISTS")
    assert kind_of(lambda: world.boards.ask_type("b", NewType(id="Deux mots"))) == (Kind.INVALID, "STATE")


def test_a_boards_rules_judge_a_cards_path_type_and_outcome(world):
    world.define(
        "b",
        '[board]\nname = "B"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nend = "success"\n'
        '[[types]]\nid = "carte"\n[[types]]\nid = "vite"\nlabel = "Vite"\nstates = ["done"]\n',
    )
    cards = world.boards.cycles("b").cards
    assert (cards.type("vite").states, cards.type("vite").birth, cards.type().birth) == (["done"], "done", "todo")
    assert cards.retypes(Facts("todo", type="carte")) == [
        RetypeView(
            type="vite",
            label="Vite",
            refused="une carte « Vite » ne passe pas par todo : depuis todo, une carte peut devenir aucun autre type",
        )
    ]
    assert cards.retype(Facts("done", type="carte"), "vite").id == "vite"
    assert (cards.outcome("done"), cards.outcome("todo")) == ("success", "")
    assert (
        cards.on_path(Facts("todo", type="carte")),
        cards.on_path(Facts("todo", type="vite")),
        cards.on_path(Facts("todo", type="x")),
    ) == (
        True,
        False,
        False,
    )


def test_files_go_to_the_steward_and_a_message_may_be_only_files(world):
    from debussy.session import Attachment

    world.define("b", TWO)
    told = world.boards.tell("b", "", files=[Attachment(name="n.txt", data=b"notes")])
    [view] = world.sessions.get(told.session).messages[-1].files
    assert view.kind == "text" and world.sessions.attachment(told.session, view.name).read_bytes() == b"notes"


FLOW = (
    '[board]\nname = "Flux"\n'
    '[[states]]\nid = "todo"\nlabel = "À faire"\n'
    '[[states]]\nid = "doing"\nfrom = ["todo", "review"]\n'
    '[[states]]\nid = "review"\nfrom = ["doing"]\nwhen = { artifact = "diff" }\n'
    '[[states]]\nid = "done"\nfrom = ["review"]\nend = "success"\n'
    '[[states]]\nid = "dropped"\nend = "failure"\n'
    '[[types]]\nid = "idea"\nstates = ["todo", "doing", "done"]\nfrom = { done = ["doing"] }\n'
    '[[types.artifacts]]\nid = "diff"\nlabel = "Le diff"\n'
    '[[types]]\nid = "fix"\n'
)


def test_a_checked_definition_is_a_graph_to_draw(world):
    w = world.boards.check(FLOW).workflow
    assert [(s.id, s.rank, s.line) for s in w.states] == [
        ("todo", 0, 3),
        ("doing", 1, 6),
        ("review", 2, 9),
        ("done", 3, 13),
        ("dropped", 4, 17),
    ]
    assert [(s.start, s.end, s.anywhere) for s in w.states] == [
        (True, "", True),
        (False, "", False),
        (False, "", False),
        (False, "success", False),
        (False, "failure", True),
    ]
    assert w.states[0].label == "À faire"
    assert w.states[3].types == ["idea", "fix"] and w.states[2].types == ["fix"]


def test_the_workflow_carries_each_state_s_typed_entry(world):
    w = world.boards.check(FLOW).workflow
    assert [(n.kind, n.label, n.hand, n.demandable) for n in w.states[2].entry] == [("artifact", "Le diff", "handler", [])]
    assert [s.entry for s in w.states if s.id != "review"] == [[], [], [], []]
    kids = FLOW.replace('from = ["review"]\nend = "success"', 'from = ["review"]\nwhen = { children = "ended" }\nend = "success"')
    assert [(n.kind, n.hand) for n in world.boards.check(kids).workflow.states[3].entry] == [("children", "children")]
    tested = FLOW.replace('when = { artifact = "diff" }', "when = { tested = true }")
    assert [(n.kind, n.label, n.hand) for n in world.boards.check(tested).workflow.states[2].entry] == [("tested", "", "handler")]


DECIDED = (
    '[board]\nname = "Verdicts"\n'
    '[[types]]\nid = "idea"\nlabel = "Idée"\n'
    '[[types.artifacts]]\nid = "framing"\nlabel = "Le cadrage"\n'
    '[[types.decisions]]\nid = "framing"\nlabel = "Verdict de cadrage"\non = ["framing"]\n'
    'options = [{ id = "go", label = "Go", green = true }]\n'
    '[[types]]\nid = "plain"\n'
    '[[states]]\nid = "framing"\n'
    '[[states]]\nid = "plan"\nfrom = ["framing"]\nwhen = { decision = "framing" }\n'
    '[[states]]\nid = "build"\nfrom = ["plan"]\nwhen = { decision = "framing" }\n'
)


def test_a_type_carries_the_verdicts_of_its_path_and_the_one_they_repeat(world):
    types = {t.id: t.verdicts for t in world.boards.check(DECIDED).workflow.types}
    assert [(v.state, v.decision, v.label, v.same_as) for v in types["idea"]] == [
        ("plan", "framing", "Verdict de cadrage", ""),
        ("build", "framing", "Verdict de cadrage", "plan"),
    ]
    assert types["plain"] == []


def test_the_workflow_carries_the_form_of_the_artifacts_an_entry_takes(world):
    text = FLOW.replace('id = "diff"\nlabel = "Le diff"', 'id = "diff"\nlabel = "Le diff"\nform = "link"')
    assert [n.form for n in world.boards.check(text).workflow.states[2].entry] == ["link"]
    assert [n.form for n in world.boards.check(FLOW).workflow.states[2].entry] == ["file"]


def test_the_workflow_carries_what_a_decision_offers_and_judges_and_the_ids_the_file_writes(world):
    (verdict,) = world.boards.check(DECIDED).workflow.states[1].entry
    assert (verdict.id, verdict.judges, [(o.label, o.green) for o in verdict.options]) == ("framing", ["Le cadrage"], [("Go", True)])


def test_the_edges_of_a_graph_name_the_types_that_take_them_and_the_ones_that_go_back(world):
    w = world.boards.check(FLOW).workflow
    edges = {(e.source, e.target): (e.types, e.back) for e in w.edges}
    assert edges[("todo", "doing")] == (["idea", "fix"], False)
    assert edges[("review", "doing")] == (["fix"], True)
    assert edges[("doing", "done")] == (["idea"], False)  # the type's own `from` replaces the board's
    assert edges[("review", "done")] == (["fix"], False)
    assert [(t.id, t.states) for t in w.types] == [
        ("idea", ["todo", "doing", "done"]),
        ("fix", ["todo", "doing", "review", "done", "dropped"]),
    ]


def test_a_board_without_types_has_edges_and_no_paths(world):
    w = world.boards.check(TWO).workflow
    assert [(e.source, e.target, e.types, e.back) for e in w.edges] == [("todo", "done", [], False)]
    assert w.types == [] and [s.rank for s in w.states] == [0, 1]


COLUMNS = (
    '[[columns]]\nid = "open"\nlabel = "Ouverture"\nstates = ["todo"]\n'
    '[[columns]]\nid = "work"\nlabel = "Travail"\nstates = ["doing", "review"]\n'
    '[[columns]]\nid = "end"\nlabel = "Fin"\nstates = ["done", "dropped"]\n'
)


def test_a_workflow_gives_each_state_its_column_the_big_step_it_is_part_of(world):
    w = world.boards.check(FLOW + COLUMNS).workflow
    assert [(s.id, s.stage) for s in w.states] == [
        ("todo", "open"),
        ("doing", "work"),
        ("review", "work"),
        ("done", "end"),
        ("dropped", "end"),
    ]
    assert not w.flat
    assert [(g.id, g.label, g.states) for g in w.stages] == [
        ("open", "Ouverture", ["todo"]),
        ("work", "Travail", ["doing", "review"]),
        ("end", "Fin", ["done", "dropped"]),
    ]


def test_the_edges_between_stages_are_one_per_pair_with_the_types_of_all_their_edges(world):
    w = world.boards.check(FLOW + COLUMNS).workflow
    assert sorted((e.source, e.target, sorted(e.types), e.back) for e in w.stage_edges) == [
        ("open", "work", ["fix", "idea"], False),
        ("work", "end", ["fix", "idea"], False),  # doing → done (idea), review → done (fix); review → doing stays in its stage
    ]


def test_an_edge_that_goes_back_between_stages_is_a_back_edge(world):
    text = (
        '[board]\nname = "R"\n[[states]]\nid = "a"\n[[states]]\nid = "b"\nfrom = ["a", "c"]\n[[states]]\nid = "c"\nfrom = ["b"]\n'
        '[[columns]]\nid = "one"\nstates = ["a", "b"]\n[[columns]]\nid = "two"\nstates = ["c"]\n'
    )
    assert sorted((e.source, e.target, e.back) for e in world.boards.check(text).workflow.stage_edges) == [
        ("one", "two", False),
        ("two", "one", True),
    ]


def test_a_board_without_columns_is_flat_a_stage_per_state_and_an_edge_per_from(world):
    w = world.boards.check(FLOW).workflow
    assert [(g.id, g.states) for g in w.stages] == [(s.id, [s.id]) for s in w.states]
    assert [(s.id, s.stage) for s in w.states] == [(s.id, s.id) for s in w.states]
    assert w.flat
    assert [(e.source, e.target, e.types, e.back) for e in w.stage_edges] == [(e.source, e.target, e.types, e.back) for e in w.edges]


def test_the_lines_of_states_skip_a_header_that_is_in_a_text(world):
    text = '[board]\nname = "I"\ndescription = """\n[[states]]\n"""\n[[states]]\nid = "a"\n'
    assert [s.line for s in world.boards.check(text).workflow.states] == [6]
    assert world.boards.check(text).places["states[0]"] == 6


def test_a_board_whose_columns_hold_one_state_each_is_flat_whatever_their_names(world):
    one = '[[columns]]\nid = "x"\nlabel = "X"\nstates = ["todo"]\n[[columns]]\nid = "y"\nstates = ["doing", "review"]\n'
    two = (
        one.replace('["doing", "review"]', '["doing"]')
        + '[[columns]]\nid = "z"\nstates = ["review"]\n[[columns]]\nid = "w"\nstates = ["done", "dropped"]\n'
    )
    assert not world.boards.check(FLOW + one + '[[columns]]\nid = "w"\nstates = ["done", "dropped"]\n').workflow.flat
    assert not world.boards.check(FLOW + two).workflow.flat
    solo = FLOW + "".join(f'[[columns]]\nid = "c-{s}"\nstates = ["{s}"]\n' for s in ("todo", "doing", "review", "done", "dropped"))
    assert world.boards.check(solo).workflow.flat


def _full(world, key, result):
    """The last run of the session `key` ends, its context at 80 % of 200 000 tokens, saying `result`."""
    run = world.sessions.get(key).runs[-1].id
    world.agent.usage(run, used=160_000, window=200_000)
    world.agent.finish(run, result=result)
    world.sessions.sweep()


def test_a_steward_past_its_threshold_is_relieved_its_handover_in_the_board_s_journal(world):
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nsteward = "ravel"\n'))
    first = world.boards.tell("b", "Bonjour.")
    _full(world, first.session, "Deux cartes attendent le Directeur.")
    second = world.boards.tell("b", "Et ensuite ?")

    talks = world.boards.steward_conversations("b")
    assert [(a.name, a.role, a.archived) for a in talks] == [("steward-b", "ravel", False), ("steward-b", "ravel", True)]
    assert world.boards.get("b").steward.id == second.session != first.session
    handover = [x for x in world.journal.page("board:b").lines if x.kind == "handover"]
    assert [(x.actor, x.text) for x in handover] == [
        (first.session, "steward-b, fin de son dernier run : Deux cartes attendent le Directeur.")
    ]
    prompt = world.agent.launches[-1][0].prompt
    assert (
        "Tu prends la relève de steward-b, dont le contexte s'est rempli. Il n'a pas écrit de passation. Fin de son dernier run :" in prompt
    )
    assert "Deux cartes attendent le Directeur." in prompt and prompt.endswith("Et ensuite ?")
    assert "relevée" in world.sessions.get(first.session).session.archived_reason


@pytest.mark.proves("661:C4")
def test_a_relief_skips_a_last_run_that_said_nothing(world):
    world.define("b", TWO)
    first = world.boards.tell("b", "Bonjour.")
    run = world.sessions.get(first.session).runs[-1].id
    world.agent.finish(run, result="La carte 3 attend.")
    world.sessions.sweep()
    world.boards.tell("b", "Encore.")
    _full(world, first.session, "")
    world.boards.tell("b", "Et ensuite ?")
    assert [x.text for x in world.journal.page("board:b").lines if x.kind == "handover"] == [
        "steward-b, fin de son dernier run : La carte 3 attend."
    ]


def test_below_its_threshold_the_steward_is_told_as_before(world):
    world.define("b", TWO)
    first = world.boards.tell("b", "Bonjour.")
    run = world.sessions.get(first.session).runs[-1].id
    world.agent.usage(run, used=100_000, window=200_000)
    world.agent.finish(run)
    world.sessions.sweep()
    assert world.boards.tell("b", "Et ensuite ?").session == first.session
    assert not [x for x in world.journal.page("board:b").lines if x.kind == "handover"]


def test_what_waited_on_a_full_steward_is_handed_to_its_relief_by_the_pass(world):
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nsteward = { agents = "board-steward", threshold = 50 }\n'))
    first = world.boards.tell("b", "Bonjour.")
    world.boards.tell("b", "Et la carte 3 ?")
    run = world.sessions.get(first.session).runs[-1].id
    world.agent.usage(run, used=110_000, window=200_000)  # 55 %: under the instance's 70, past its post's 50
    world.agent.finish(run, result="Fait.")
    world.debussy.sweep()
    world.leave()

    d = world.boards.get("b")
    assert d.steward.id != first.session and [a.archived for a in world.boards.steward_conversations("b")] == [False, True]
    assert world.agent.launches[-1][0].prompt.endswith("Et la carte 3 ?")
    assert [x.text for x in world.journal.page("board:b").lines if x.kind == "handover"] == ["steward-b, fin de son dernier run : Fait."]


def test_the_stewards_opening_message_does_not_ask_it_to_title_its_conversation(world):
    world.define("b", TWO)
    world.boards.tell("b", "Bonjour.")
    assert "debussy session annotate" not in world.sessions.get("steward-b").messages[0].body


def test_a_relief_keeps_the_title_the_steward_gave_its_conversation(world):
    world.define("b", TWO)
    first = world.boards.tell("b", "Bonjour.")
    world.sessions.annotate(first.session, "Les cartes bloquées", Caller("session", first.session))
    _full(world, first.session, "Fait.")
    second = world.boards.tell("b", "Et ensuite ?")
    assert second.session != first.session
    assert world.sessions.get(second.session).session.title == "Les cartes bloquées"
    assert world.boards.steward_conversations("b")[0].current.title == "Les cartes bloquées"


def test_a_relief_of_an_untitled_conversation_keeps_the_birth_title(world):
    world.define("b", TWO)
    first = world.boards.tell("b", "Bonjour.")
    _full(world, first.session, "Fait.")
    second = world.boards.tell("b", "Et ensuite ?")
    assert world.sessions.get(second.session).session.title == "Bonjour."


def test_a_steward_titles_its_own_conversation_and_not_another(world):
    world.define("b", TWO)
    one = world.boards.tell("b", "Un.")
    two = world.boards.tell("b", "Deux.", new=True)
    me = Caller("session", one.session)
    assert world.sessions.annotate(one.session, "Mon sujet", me).title == "Mon sujet"
    assert kind_of(lambda: world.sessions.annotate(two.session, "Pas le mien", me)) == (Kind.REFUSED, "NOT_YOURS")


def test_the_workflow_and_a_card_type_are_read_from_the_active_definition(world):
    world.define("auto", GATED)
    w = world.boards.workflow("auto")
    assert (
        w.board == "auto"
        and w.text.startswith("## Le board « Auto » (`auto`)")
        and "- `work` work, handler card-handler : framing → build" in w.text
    )
    g = world.boards.card_type("auto")
    assert (g.board, g.type) == ("auto", "work") and "## Le type de carte « work » (`work`)" in g.text and "Verdict de cadrage" in g.text
    assert world.boards.card_type("auto", "work") == g
    assert kind_of(lambda: world.boards.card_type("auto", "nope")) == (Kind.NOT_FOUND, "TYPE")
    assert kind_of(lambda: world.boards.workflow("z")) == (Kind.NOT_FOUND, "UNKNOWN")
    world.define("plain", TWO)
    assert kind_of(lambda: world.boards.card_type("plain")) == (Kind.NOT_FOUND, "TYPE")


SELF = TWO.replace('name = "Deux"', 'name = "Deux"\nself = true')


def mine(world, **page):
    """The boards listed, but the post boards the pass makes of its own: their place is the unnamed group's end."""
    return [b for b in world.boards.list(**page).boards if not b.post]


def ordered(world, **page):
    return [b.id for b in mine(world, **page)]


def test_without_groups_the_boards_are_listed_by_id_as_they_were(world):
    for id in ("c", "a", "b"):
        world.define(id, TWO)
    assert ordered(world) == ["a", "b", "c"]
    assert [(b.group, b.group_rank) for b in mine(world)] == [("", 0)] * 3


def test_the_groups_order_the_boards_the_unnamed_ones_come_last_by_id(world):
    for id in ("a", "b", "c", "d", "e"):
        world.define(id, TWO)
    world.groups = (("Famille", ("d", "b")), ("", ("e",)), ("Autre", ("ghost",)))  # a group of no board, a board unknown: left out
    listed = mine(world)
    assert [b.id for b in listed] == ["d", "b", "e", "a", "c"]
    assert [(b.group, b.group_rank) for b in listed] == [("Famille", 0), ("Famille", 0), ("", 1), ("", 3), ("", 3)]


def test_the_ungrouped_boards_are_one_group_after_the_named_ones(world):
    world.define("a", TWO)
    world.define("b", TWO)
    world.groups = (("X", ("b",)),)
    last = mine(world)[-1]
    assert (last.id, last.group, last.group_rank) == ("a", "", 1)  # after the groups the file names, whatever their number


def test_a_page_keeps_the_groups_order_and_a_query_narrows_it(world):
    for id, name in (("a", "Alpha"), ("b", "Beta"), ("c", "Alpha")):
        world.define(id, TWO.replace("Deux", name))
    world.groups = (("", ("c",)), ("", ("b",)))
    assert ordered(world) == ["c", "b", "a"]
    assert ordered(world, limit=2) == ["c", "b"] and ordered(world, limit=1, offset=2) == ["a"]
    listing = world.boards.list(query="Alpha", limit=1)
    assert [b.id for b in listing.boards] == ["c"] and listing.total == len(world.boards.list(query="Alpha").boards) > 1


def test_a_board_says_the_group_it_is_in_when_got(world):
    world.define("a", TWO)
    world.groups = (("Famille", ("a",)),)
    b = world.boards.get("a").board
    assert (b.group, b.group_rank, b.is_self) == ("Famille", 0, False)


def test_a_board_is_self_when_its_file_says_so(world):
    world.define("a", SELF)
    assert world.boards.get("a").board.is_self is True
    world.define("b", TWO)
    assert world.boards.get("b").board.is_self is False
    assert [b.is_self for b in mine(world)] == [True, False]


def test_the_instance_s_own_board_is_the_one_whose_file_says_self(world):
    assert world.boards.own() == ""
    world.define("b", TWO)
    assert world.boards.own() == ""
    world.define("a", SELF)
    assert world.boards.own() == "a"
    world.outdate("a", SELF + OLD[len(TWO) :])  # its active definition no longer reads
    assert world.boards.own() == ""


def test_self_must_be_true_or_false(world):
    assert kind_of(lambda: world.boards.check(TWO.replace('name = "Deux"', 'name = "Deux"\nself = "oui"')))[0] == Kind.INVALID


def test_a_second_self_board_is_refused_naming_both(world):
    world.define("a", SELF)
    world.define("b", TWO)
    with pytest.raises(DomainError) as e:
        world.boards.edit("b", SELF)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "SELF") and "a" in e.value.why and "b" in e.value.why
    assert world.boards.get("b").definition == TWO
    assert world.boards.edit("a", SELF.replace("Deux", "Un")).name == "Un"


def test_a_second_self_file_is_left_aside_by_the_pass_and_says_why(world):
    world.define("a", SELF)
    (world.folder / "b.toml").write_text(SELF)
    world.boards.sync()
    assert ordered(world) == ["a"]
    assert [u.id for u in world.boards.list().unloaded] == ["b"] and "a" in world.boards.list().unloaded[0].problem


def test_a_board_that_was_self_may_stop_being_so_for_another(world):
    world.define("a", SELF)
    world.boards.edit("a", TWO)
    assert world.boards.edit("a", SELF).is_self


def test_wire_reads_the_groups_of_the_instances_file_at_each_ask_and_none_while_it_does_not_read(world, tmp_path):
    inst = Instance(folder=tmp_path, id="i", name="Inst", version="0.1.0")
    boards = wire(adopting("a", "b"), Settings(home=None, runtime=tmp_path / "r", instance=inst), world.assignments, history=history)
    (tmp_path / "boards").mkdir()
    for id in ("a", "b"):
        (tmp_path / "boards" / f"{id}.toml").write_text(TWO)
    boards.sync()
    head = '[instance]\nid = "i"\nname = "Inst"\nversion = "0.1.0"\n'
    (tmp_path / "debussy.toml").write_text(head + '[[groups]]\nname = "G"\nboards = ["b"]\n')
    assert [(b.id, b.group) for b in boards.list().boards if b.id in "ab"] == [("b", "G"), ("a", "")]
    (tmp_path / "debussy.toml").write_text(head + "[[groups]]\nboards = 3\n")
    assert [(b.id, b.group) for b in boards.list().boards if b.id in "ab"] == [("a", ""), ("b", "")]


def test_a_boards_lines_are_read_with_their_role_and_the_boards_name(world):
    world.define("b", TWO)
    world.sessions.tell(Tell(name="bob", text="bonjour", start=Start(cwd=".")))
    bob = Caller("session", "id-0001")
    world.boards.note("b", "Un mot du Steward.", bob)
    world.boards.edit("b", TWO.replace("Deux", "Trois"))
    with world.ledger.lock, world.ledger.transaction():
        for kind, text in (("told", "Au Steward : pense à X."), ("handover", "Passation.")):
            Journal(world.ledger).write(Entry("board:b", "2026-11-08T11:00:00Z", bob, kind, text))
    page = world.journal.page("board:b")
    assert [(x.kind, x.role, x.weight, x.owner, x.owner_name) for x in page.lines] == [
        ("created", "opens", "fact", "board:b", "Trois"),
        ("note", "says", "fact", "board:b", "Trois"),
        ("defined", "edits", "fact", "board:b", "Trois"),
        ("told", "says", "fact", "board:b", "Trois"),
        ("handover", "hands", "fact", "board:b", "Trois"),
    ]
    note = page.lines[1]
    assert (note.actor, note.actor_name, note.text, note.parent, note.state) == ("id-0001", "bob", "Un mot du Steward.", "", "")


def test_a_boards_empty_definition_line_is_read_as_it_is(world):
    world.define("b", TWO)
    with world.ledger.lock, world.ledger.transaction():
        Journal(world.ledger).write(Entry("board:b", "2026-11-08T11:00:00Z", Caller("director", ""), "defined", ""))
    assert [(x.kind, x.text) for x in world.journal.page("board:b").lines][-1] == ("defined", "")


def test_a_board_is_read_at_its_own_scope_and_at_the_instances_and_never_at_a_cards(world):
    world.define("a", TWO)
    world.define("b", TWO)
    assert {x.owner for x in world.journal.page("board:a").lines} == {"board:a"}
    assert {"board:a", "board:b"} <= {x.owner for x in world.journal.page("*").lines}
    assert world.journal.page("board:a", state="todo").lines == []  # a board's lines are written at no state


def test_an_unknown_board_has_no_journal_and_its_definition_is_not_read_to_find_one(world):
    assert kind_of(lambda: world.journal.page("board:nope")) == (Kind.NOT_FOUND, "UNKNOWN")
    world.define("b", TWO)
    world.outdate("b", "[board\n")
    assert [x.kind for x in world.journal.page("board:b").lines] == ["created"]


def test_a_new_conversation_is_titled_by_the_first_non_empty_line_the_director_says(world):
    world.define("b", TWO)
    told = world.boards.tell("b", "\n\nLes cartes bloquées\nEt le détail.")
    assert world.sessions.get(told.session).session.title == "Les cartes bloquées"


def test_the_unreadable_file_s_preface_never_enters_the_birth_title(world):
    world.define("b", TWO)
    world.outdate("b", OLD + "")
    told = world.boards.tell("b", "Aide-moi à le réparer.")
    assert world.sessions.get(told.session).session.title == "Aide-moi à le réparer."


def test_files_without_text_keep_the_composed_title(world):
    from debussy.session import Attachment

    world.define("b", TWO)
    told = world.boards.tell("b", "", files=[Attachment(name="n.txt", data=b"notes")])
    assert world.sessions.get(told.session).session.title == "Steward du board Deux"


def test_the_founding_conversation_is_titled_by_the_brief(world):
    id = world.boards.create(NewBoard(name="Flux", brief="\nUn board de flux\nTrois états.")).board
    assert world.sessions.get(f"steward-{id}").session.title == "Un board de flux"


def test_a_new_board_and_a_new_type_take_files_that_go_to_the_steward_with_the_brief(world):
    from debussy.session import Attachment

    told = world.boards.create(NewBoard(name="Livraison", files=[Attachment(name="maquette.png", data=b"\x89PNG")]))
    [view] = world.sessions.get(f"steward-{told.board}").messages[-1].files
    assert world.sessions.attachment(f"steward-{told.board}", view.name).read_bytes() == b"\x89PNG"
    world.define("b", TWO)
    world.boards.ask_type("b", NewType(id="analyse", files=[Attachment(name="n.txt", data=b"notes")]))
    [view] = world.sessions.get("steward-b").messages[-1].files
    assert world.sessions.attachment("steward-b", view.name).read_bytes() == b"notes"


def test_an_incident_is_a_line_of_the_board_with_its_cause_and_card_read_as_flags(world):
    world.define("b", TWO)
    s = Caller("session", "s1")
    line = world.boards.incident("b", NewIncident(text="  La CI est tombée.\n", cause="env", card="12"), s)
    assert (line.kind, line.text, line.cause, line.card) == ("incident", "La CI est tombée.", "env", "12")
    world.boards.incident("b", NewIncident(text="Sans détail."), s)
    page = world.journal.page("board:b")
    first, second = page.lines[-2:]
    assert (first.role, first.note, first.about, first.text) == ("flags", "env", "card:12", "La CI est tombée.")
    assert (second.role, second.note, second.about) == ("flags", "", "")
    assert world.journal.digest("board:b", days=1).days[0].roles["flags"] == 2


def test_an_incident_is_refused_for_the_director_a_blank_text_a_bad_cause_or_card_or_an_unknown_board(world):
    world.define("b", TWO)
    s = Caller("session", "s1")
    n = len(world.journal.page("board:b").lines)
    assert kind_of(lambda: world.boards.incident("b", NewIncident(text="x"))) == (Kind.REFUSED, "NOT_AN_ACT")
    assert kind_of(lambda: world.boards.incident("b", NewIncident(text=" \n"), s)) == (Kind.INVALID, "TEXT")
    for cause in ("deux mots", "Env", "-x", "a" * 41):
        assert kind_of(lambda cause=cause: world.boards.incident("b", NewIncident(text="x", cause=cause), s)) == (Kind.INVALID, "CAUSE")
    for card in ("0", "-1", "abc", "1.5"):
        assert kind_of(lambda card=card: world.boards.incident("b", NewIncident(text="x", card=card), s)) == (Kind.INVALID, "CARD")
    assert kind_of(lambda: world.boards.incident("z", NewIncident(text="x"), s)) == (Kind.NOT_FOUND, "UNKNOWN")
    assert len(world.journal.page("board:b").lines) == n


@pytest.mark.proves("586:C2")
def test_the_board_detail_does_not_grow_with_the_steward_s_conversations(world):
    world.define("b", starter("b"))
    world.boards.tell("b", "un")
    one = len(world.boards.get("b").model_dump_json())
    for i in range(49):
        world.boards.tell("b", f"encore {i}", new=True)
    many = len(world.boards.get("b").model_dump_json())
    [newest, *_] = world.boards.steward_conversations("b")
    assert len(world.boards.steward_conversations("b")) == 50
    assert many - one < len(newest.model_dump_json())


def test_the_board_detail_tallies_the_open_conversations_and_those_awaiting_the_director(world):
    world.define("b", starter("b"))
    assert world.boards.get("b").tally.open == 0
    world.boards.tell("b", "un")
    world.boards.tell("b", "deux", new=True)
    world.sessions.archive("steward-b.2")
    d = world.boards.get("b")
    assert (d.tally.open, d.tally.yours) == (1, 0)
    world.agent.finish(world.sessions.get("steward-b").runs[-1].id, result="Je vous attends.")
    world.sessions.sweep()
    assert (world.boards.get("b").tally.open, world.boards.get("b").tally.yours) == (1, 1)


def test_an_archived_full_steward_with_a_message_waiting_gets_no_relief_and_answers_in_its_conversation(world):
    world.define("b", TWO)
    first = world.boards.tell("b", "Bonjour.")
    world.boards.tell("b", "Reviens.")  # waits behind the run in progress
    _full(world, first.session, "Fait.")  # at its threshold with the message held for its relief
    world.sessions.archive(first.session)  # before Board's pass saw it

    world.boards.sync()
    assert [c.key for c in world.boards.steward_conversations("b")] == ["assignment:1"]

    world.sessions.sweep()
    assert [c.key for c in world.boards.steward_conversations("b")] == ["assignment:1"]
    assert world.agent.launches[-1][0].prompt.endswith("Reviens.")


def _asked(world):
    """A board steward past its threshold with a message waiting, and the pass that asks it to leave; its session."""
    world.define("b", TWO)
    first = world.boards.tell("b", "Bonjour.")
    world.boards.tell("b", "Et la carte 3 ?")
    run = world.sessions.get(first.session).runs[-1].id
    world.agent.usage(run, used=160_000, window=200_000)
    world.agent.finish(run, result="Fait.")
    world.sessions.sweep()
    return first.session


def _handovers(world):
    return [x.text for x in world.journal.page("board:b").lines if x.kind == "handover"]


@pytest.mark.proves("661:C3")
def test_a_quota_cut_on_the_last_run_gives_one_last_run_and_one_line(world):
    first = _asked(world)
    world.boards.sync()
    world.sessions.sweep()
    run = world.sessions.get(first).runs[-1].id
    world.agent.rate_limits(run, RateWindowView(kind="seven_day", used=1.0, resets_at="2026-11-30T16:00:00Z", status="rejected"))
    world.agent.finish(run, result="You've hit your limit", rc=1, error=True)
    for _ in range(3):
        world.sessions.sweep()
        world.boards.sync()
    assert len(world.sessions.get(first).runs) == 2
    assert _handovers(world) == ["steward-b, fin de son dernier run : Fait."]


@pytest.mark.proves("661:C5")
@pytest.mark.parametrize("closed", ["before", "during", "after"])
def test_a_relief_waits_for_the_quota_to_reopen(world, closed):
    first = _asked(world)
    if closed == "before":
        world.held = "quota atteint"
    world.boards.sync()
    world.sessions.sweep()
    if closed == "during":
        world.held = "quota atteint"
    if closed != "before":
        world.agent.finish(world.sessions.get(first).runs[-1].id, result="Ma passation.")
    if closed == "after":
        world.held = "quota atteint"
    for _ in range(3):
        world.sessions.sweep()
        assert world.boards.sync().relieved == []
    assert _handovers(world) == [] and len(world.boards.steward_conversations("b")) == 1
    world.held = ""
    world.sessions.sweep()
    if closed == "before":
        world.agent.finish(world.sessions.get(first).runs[-1].id, result="Ma passation.")
        world.sessions.sweep()
    assert world.boards.sync().relieved == ["steward-b"]
    assert _handovers(world) == ["steward-b : Ma passation."]


def test_passes_under_a_pause_leave_no_line_on_the_trail_of_a_worn_steward(world):
    first = _asked(world)
    before = len(world.sessions.trail(first))
    world.paused = True
    for _ in range(3):
        world.boards.sync()
    assert len(world.sessions.trail(first)) == before
