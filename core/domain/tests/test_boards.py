"""`Boards` through its interface, on an in-memory ledger shared with `Sessions` and a folder of files: create, edit, get, list,
tell (its master), sync (the engine's pass over the files), and what the Card brick asks (first, admit)."""

import pytest

from debussy.board import MASTER_ROLE, BoardFiles, Boards, Facts, NewBoard, folder, wire
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import Instance
from debussy.kernel.settings import Settings
from debussy.schema import open_ledger

TWO = '[board]\nname = "Deux"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


# ---- create


def test_a_new_board_is_written_from_the_starter_and_registered(world):
    b = world.boards.create(NewBoard(id="livraison", name="Livraison"))
    assert (b.id, b.name, b.start, b.requester) == ("livraison", "Livraison", "todo", "director")
    assert [s.id for s in b.states] == ["todo", "doing", "done"] and [c.id for c in b.columns] == ["todo", "doing", "done"]
    text = (world.folder / "livraison.toml").read_text()
    assert 'name = "Livraison"' in text
    d = world.boards.get("livraison")
    assert d.definition == text and (d.file.status, d.file.text) == ("same", text) and d.master is None and d.sessions == []


def test_a_board_may_be_created_from_its_definition_and_its_name_is_the_definitions(world):
    b = world.boards.create(NewBoard(id="deux", name="ignoré", definition=TWO), Caller("session", "id-0001"))
    assert (b.name, b.requester, [s.sources for s in b.states]) == ("Deux", "session:id-0001", [None, ["todo"]])
    assert world.boards.create(NewBoard(id="trois")).name == "trois"  # no name: the id


def test_a_board_is_refused_when_its_id_or_definition_is_bad_or_it_exists(world):
    assert kind_of(lambda: world.boards.create(NewBoard(id="Mon Board"))) == (Kind.INVALID, "ID")
    assert kind_of(lambda: world.boards.create(NewBoard(id="b", definition="[board]\n"))) == (Kind.INVALID, "DEFINITION")
    world.boards.create(NewBoard(id="b"))
    assert kind_of(lambda: world.boards.create(NewBoard(id="b"))) == (Kind.INVALID, "EXISTS")
    (world.folder / "c.toml").write_text("# un fichier déjà là")
    assert kind_of(lambda: world.boards.create(NewBoard(id="c"))) == (Kind.INVALID, "EXISTS")
    assert (world.folder / "c.toml").read_text() == "# un fichier déjà là" and world.boards.list().total == 1


# ---- edit


def test_an_edit_replaces_the_definition_in_the_file_and_the_ledger(world):
    world.boards.create(NewBoard(id="b"))
    edited = world.boards.edit("b", TWO)
    assert edited.name == "Deux" and [s.id for s in edited.states] == ["todo", "done"]
    assert (world.folder / "b.toml").read_text() == TWO and world.boards.get("b").definition == TWO
    assert world.boards.edit("b", TWO).updated_at == edited.updated_at  # the same text again changes nothing


def test_a_mistaken_edit_is_refused_and_changes_nothing(world):
    world.boards.create(NewBoard(id="b", definition=TWO))
    assert kind_of(lambda: world.boards.edit("b", TWO.replace('from = ["todo"]', 'from = ["nowhere"]'))) == (Kind.INVALID, "DEFINITION")
    assert (world.folder / "b.toml").read_text() == TWO
    assert kind_of(lambda: world.boards.edit("z", TWO)) == (Kind.NOT_FOUND, "UNKNOWN")


# ---- get: the file beside the active definition


def test_a_file_edited_by_hand_is_shown_beside_the_active_definition_until_the_pass_adopts_it(world):
    world.boards.create(NewBoard(id="b", definition=TWO))
    f = world.folder / "b.toml"
    f.write_text(TWO.replace("Deux", "Deux bis"))
    d = world.boards.get("b")
    assert (d.board.name, d.file.status, d.file.problem) == ("Deux", "changed", "")
    assert world.boards.sync().adopted == ["b"] and world.boards.get("b").board.name == "Deux bis"
    f.write_text("[board]\nname = 'cassé'\n")
    d = world.boards.get("b")
    assert (d.board.name, d.file.status) == ("Deux bis", "invalid") and "au moins un état" in d.file.problem
    assert world.boards.sync().adopted == []  # the board stays on its last valid definition
    f.unlink()
    assert world.boards.get("b").file.status == "missing" and world.boards.get("b").board.name == "Deux bis"


def test_a_board_is_found_by_its_id_only(world):
    for key in ("x", "Self", ""):
        assert kind_of(lambda k=key: world.boards.get(k))[0] == Kind.NOT_FOUND


# ---- list and sync


def test_the_list_is_by_id_searched_and_paged(world):
    world.boards.create(NewBoard(id="self", name="Auto-amélioration"))
    world.boards.create(NewBoard(id="inklyne", name="Inklyne"))
    world.boards.create(NewBoard(id="tempo", name="Tempo"))
    assert [b.id for b in world.boards.list().boards] == ["inklyne", "self", "tempo"]
    assert [b.id for b in world.boards.list(query="AUTO").boards] == ["self"]  # the name too, whatever the case
    assert [b.id for b in world.boards.list(query="tem").boards] == ["tempo"]  # and the id
    page = world.boards.list(limit=1, offset=1)
    assert [b.id for b in page.boards] == ["self"] and page.total == 3
    assert kind_of(lambda: world.boards.list(offset=-1)) == (Kind.INVALID, "PAGE")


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
    assert (synced.registered, synced.adopted) == (["deux"], [])
    b = world.boards.get("deux").board
    assert (b.name, b.requester) == ("Deux", "engine:sweep")
    assert [u.id for u in world.boards.list().unloaded] == ["Mauvais Nom", "casse"]
    assert world.boards.sync().registered == []  # idempotent


def test_an_empty_folder_has_no_boards(world):
    assert world.boards.list().unloaded == [] and world.boards.sync().registered == []


# ---- what the Card brick asks


def test_a_board_says_where_a_card_is_born_and_which_state_it_may_enter(world):
    world.boards.create(NewBoard(id="b", definition=TWO))
    assert world.boards.first("b") == "todo"
    world.boards.admit("b", Facts(state="todo"), "done")
    assert kind_of(lambda: world.boards.admit("b", Facts(state="done"), "nowhere")) == (Kind.INVALID, "STATE")
    assert kind_of(lambda: world.boards.first("z")) == (Kind.NOT_FOUND, "UNKNOWN")


# ---- its master


def test_the_first_message_to_the_master_starts_it_owned_by_the_board_and_briefed(world):
    world.boards.create(NewBoard(id="b", definition=TWO + '[master]\nmodel = "opus"\ninstructions = "Veille."\n'))
    told = world.boards.tell("b", "Où en est-on ?")
    assert (told.outcome, told.name) == ("started", "master-b")
    s = world.sessions.get("master-b")
    assert (s.session.owner, s.session.role, s.session.model, s.session.title) == ("board:b", MASTER_ROLE, "opus", "Master du board Deux")
    prompt = s.messages[0].body
    assert prompt.startswith("Veille.") and "## Le board « Deux » (`b`)" in prompt and prompt.endswith("---\n\nOù en est-on ?")
    d = world.boards.get("b")
    assert d.master is not None and d.master.name == "master-b" and [x.name for x in d.sessions] == ["master-b"]


def test_the_next_messages_go_to_the_same_master_even_archived(world):
    world.boards.create(NewBoard(id="b"))
    world.boards.tell("b", "un")
    world.sessions.archive("master-b")
    told = world.boards.tell("b", "deux")
    assert told.name == "master-b" and told.outcome in ("queued", "resumed")
    assert [m.body for m in world.sessions.get("master-b").messages][-1] == "deux"
    assert world.sessions.list(owner="board:b", archived=None).total == 1


def test_a_master_is_told_only_for_a_board(world):
    assert kind_of(lambda: world.boards.tell("z", "x")) == (Kind.NOT_FOUND, "UNKNOWN")


# ---- wiring


def test_the_folder_is_named_or_the_instances_or_the_runtimes(tmp_path):
    bare = Settings(home=tmp_path, runtime=tmp_path / "runtime")
    assert folder(bare) == tmp_path / "runtime" / "boards"
    inst = Instance(folder=tmp_path / "inst", id="i", name="I", version="0.1.0")
    assert folder(Settings(home=None, runtime=tmp_path / "r", instance=inst)) == tmp_path / "inst" / "boards"
    assert folder(Settings(home=None, runtime=tmp_path / "r", env={"DEBUSSY_BOARDS": str(tmp_path / "b")})) == tmp_path / "b"


def test_wire_puts_the_master_in_the_instances_folder(world, tmp_path):
    inst = Instance(folder=tmp_path, id="i", name="I", version="0.1.0")
    boards = wire(open_ledger(":memory:"), Settings(home=None, runtime=tmp_path / "r", instance=inst), world.sessions)
    assert isinstance(boards, Boards) and boards.list().total == 0
    assert BoardFiles(tmp_path / "boards").ids() == []
