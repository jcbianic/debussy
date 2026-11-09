"""`Boards` through its interface, on an in-memory ledger shared with `Sessions` and a folder of files: create, edit, get, list,
tell (its master), sync (the engine's pass over the files), and what the Card brick asks (first, admit, moves, artifact, allow,
awaited, orchestration)."""

import pytest

from debussy.board import AUTHOR_ROLE, MASTER_ROLE, BoardFiles, Boards, Facts, MoveView, NewBoard, Synced, wire
from debussy.board.model import starter
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import Instance
from debussy.kernel.settings import Settings
from debussy.schema import open_ledger
from debussy.session import Start, Tell

TWO = '[board]\nname = "Deux"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


# ---- create: an author session writes the file


def test_a_board_asked_for_starts_its_author_session_in_the_instances_repository(world):
    told = world.boards.create(NewBoard(id="livraison", name="Livraison", brief="Trois états, la revue exige un diff."))
    assert (told.outcome, told.name) == ("started", "author-livraison")
    s = world.sessions.get("author-livraison").session
    assert (s.owner, s.role, s.cwd, s.title) == ("board:livraison", AUTHOR_ROLE, str(world.folder.parent), "Création du board Livraison")
    prompt = world.sessions.get("author-livraison").messages[0].body
    assert prompt.startswith("Tu crées le board `livraison` (« Livraison ») de l'instance Test : son fichier `boards/livraison.toml`")
    assert "Trois états, la revue exige un diff." in prompt and "debussy board check --file boards/livraison.toml" in prompt
    assert "git commit" in prompt and "[[states]]" in prompt
    assert not (world.folder / "livraison.toml").exists() and world.boards.list().boards == []  # nothing until the session writes it


def test_a_board_being_created_is_pending_until_the_pass_registers_its_file(world):
    world.boards.create(NewBoard(id="flux"))
    assert [(p.id, p.session, p.status) for p in world.boards.list().pending] == [("flux", "author-flux", "starting")]
    world.define("flux", TWO)  # what the author session does
    listed = world.boards.list()
    assert [b.id for b in listed.boards] == ["flux"] and listed.pending == []
    d = world.boards.get("flux")
    assert d.board.requester == "engine:sweep" and [x.name for x in d.sessions] == ["author-flux"] and d.master is None


def test_a_board_is_refused_when_its_id_is_bad_it_exists_or_is_being_created(world):
    assert kind_of(lambda: world.boards.create(NewBoard(id="Mon Board"))) == (Kind.INVALID, "ID")
    world.define("b", TWO)
    assert kind_of(lambda: world.boards.create(NewBoard(id="b"))) == (Kind.REFUSED, "EXISTS")
    world.folder.joinpath("c.toml").write_text("# un fichier déjà là")
    assert kind_of(lambda: world.boards.create(NewBoard(id="c"))) == (Kind.REFUSED, "EXISTS")
    world.boards.create(NewBoard(id="d"))
    assert kind_of(lambda: world.boards.create(NewBoard(id="d"))) == (Kind.REFUSED, "CREATING")
    world.sessions.archive("author-d")  # given up: it may be asked again
    assert world.boards.create(NewBoard(id="d")).outcome == "started"


def test_without_an_instance_no_board_is_created_or_edited(world):
    bare = Boards(open_ledger(":memory:"), world.sessions, None)
    assert kind_of(lambda: bare.create(NewBoard(id="b"))) == (Kind.NOT_FOUND, "NO_INSTANCE")
    assert bare.sync() == Synced() and bare.list().unloaded == []
    world.define("b", TWO)  # a board the ledger holds, read by Debussy running for no instance: no file beside it
    bare_on_the_ledger = Boards(world.store._ledger, world.sessions, None)
    assert bare_on_the_ledger.get("b").file.status == "missing" and bare_on_the_ledger.first("b") == "todo"
    assert kind_of(lambda: bare_on_the_ledger.edit("b", TWO)) == (Kind.NOT_FOUND, "NO_INSTANCE")


def test_a_definition_is_checked_without_a_board(world):
    c = world.boards.check(TWO)
    assert (c.name, c.start, c.states) == ("Deux", "todo", ["todo", "done"])
    assert kind_of(lambda: world.boards.check("[board]\n")) == (Kind.INVALID, "DEFINITION")


# ---- edit


def test_an_edit_replaces_the_definition_in_the_file_and_the_ledger(world):
    world.define("b", starter("b"))
    edited = world.boards.edit("b", TWO)
    assert edited.name == "Deux" and [s.id for s in edited.states] == ["todo", "done"]
    assert (world.folder / "b.toml").read_text() == TWO and world.boards.get("b").definition == TWO
    assert world.boards.edit("b", TWO).updated_at == edited.updated_at  # the same text again changes nothing


def test_a_mistaken_edit_is_refused_and_changes_nothing(world):
    world.define("b", TWO)
    assert kind_of(lambda: world.boards.edit("b", TWO.replace('from = ["todo"]', 'from = ["nowhere"]'))) == (Kind.INVALID, "DEFINITION")
    assert (world.folder / "b.toml").read_text() == TWO
    assert kind_of(lambda: world.boards.edit("z", TWO)) == (Kind.NOT_FOUND, "UNKNOWN")


# ---- get: the file beside the active definition


def test_a_file_edited_by_hand_is_shown_beside_the_active_definition_until_the_pass_adopts_it(world):
    world.define("b", TWO)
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
    world.add_board("self", "todo", name="Auto-amélioration")
    world.add_board("inklyne", "todo", name="Inklyne")
    world.add_board("tempo", "todo", name="Tempo")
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
    world.define("b", TWO)
    assert world.boards.first("b") == "todo"
    world.boards.admit("b", Facts("todo"), "done")
    assert kind_of(lambda: world.boards.admit("b", Facts("done"), "nowhere")) == (Kind.INVALID, "STATE")
    assert kind_of(lambda: world.boards.first("z")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_the_moves_a_card_is_offered_are_what_its_board_admits(world):
    world.define("b", TWO + '[[states]]\nid = "late"\nlabel = "En retard"\nfrom = ["done"]\n')
    assert world.boards.moves("b", Facts("todo")) == [
        MoveView(state="done", label="done"),
        MoveView(state="late", label="En retard", refused="on n'entre dans late que depuis done, pas depuis todo"),
    ]
    assert kind_of(lambda: world.boards.moves("z", Facts("todo"))) == (Kind.NOT_FOUND, "UNKNOWN")


GATED = """
[board]
name = "Auto"
[[artifacts]]
id = "framing"
label = "Le cadrage"
[[decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
by = "director"
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]
[[states]]
id = "framing"
[[states]]
id = "build"
when = { decision = "framing" }
[orchestrator]
model = "sonnet"
instructions = "Fais avancer la carte."
"""


def test_a_board_shows_its_conditions_its_decisions_and_its_orchestrator(world):
    b = world.define("auto", GATED)
    assert [(s.id, s.when) for s in b.states] == [("framing", ""), ("build", "une décision verte « Verdict de cadrage »")]
    [x] = b.decisions
    assert (x.id, x.label, x.on, x.by, [(o.id, o.label, o.green, o.note) for o in x.options]) == (
        "framing",
        "Verdict de cadrage",
        ["framing"],
        "director",
        [("go", "Go", True, False), ("revise", "Réviser", False, True)],
    )
    assert b.orchestrator is not None and (b.orchestrator.model, b.orchestrator.instructions) == ("sonnet", "Fais avancer la carte.")
    assert world.define("b", TWO).orchestrator is None


def test_a_board_judges_a_cards_artifacts_and_decisions(world):
    world.define("auto", GATED)
    assert world.boards.artifact("auto", "framing").label == "Le cadrage"
    assert kind_of(lambda: world.boards.artifact("auto", "demo")) == (Kind.INVALID, "ARTIFACT")
    framed = Facts("framing", {"framing": 2})
    assert [x.id for x in world.boards.awaited("auto", framed)] == ["framing"]
    ok = world.boards.allow("auto", framed, "framing", "go", "", director=True)
    assert (ok.decision, ok.label, ok.option, ok.option_label, ok.green) == ("framing", "Verdict de cadrage", "go", "Go", True)
    assert kind_of(lambda: world.boards.allow("auto", framed, "framing", "go", "", director=False)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    world.boards.admit("auto", Facts("framing", {"framing": 2}, {"framing": ("go", 3)}), "build")


def test_a_cards_orchestrator_works_in_the_boards_clone_once_it_is_there(world):
    world.define("auto", GATED)
    o = world.boards.orchestration("auto")
    assert o is not None and (o.model, o.cwd) == ("sonnet", str(world.folder.parent)) and o.brief.startswith("Fais avancer la carte.")
    world.remote("acme/produit")
    where = world.boards.clone("auto").path
    assert world.boards.orchestration("auto").cwd == where
    assert world.define("b", TWO) and world.boards.orchestration("b") is None


def test_a_board_still_being_created_says_so_to_a_card(world):
    world.boards.create(NewBoard(id="flux"))
    with pytest.raises(DomainError) as e:
        world.boards.first("flux")
    assert e.value.kind == Kind.NOT_FOUND and "encore en création (session author-flux)" in e.value.why
    world.define("flux", TWO)  # its author session wrote it
    assert world.boards.first("flux") == "todo"


# ---- its master


def test_the_first_message_to_the_master_starts_it_owned_by_the_board_and_briefed(world):
    world.define("b", TWO + '[master]\nmodel = "opus"\ninstructions = "Veille."\n')
    told = world.boards.tell("b", "Où en est-on ?")
    assert (told.outcome, told.name) == ("started", "master-b")
    s = world.sessions.get("master-b")
    assert (s.session.owner, s.session.role, s.session.model, s.session.title) == ("board:b", MASTER_ROLE, "opus", "Master du board Deux")
    prompt = s.messages[0].body
    assert prompt.startswith("Veille.") and "## Le board « Deux » (`b`)" in prompt and prompt.endswith("---\n\nOù en est-on ?")
    d = world.boards.get("b")
    assert d.master is not None and d.master.name == "master-b" and [x.name for x in d.sessions] == ["master-b"]


def test_the_next_messages_go_to_the_same_master_even_archived(world):
    world.define("b", starter("b"))
    world.boards.tell("b", "un")
    world.sessions.archive("master-b")
    told = world.boards.tell("b", "deux")
    assert told.name == "master-b" and told.outcome in ("queued", "resumed")
    assert [m.body for m in world.sessions.get("master-b").messages][-1] == "deux"
    assert world.sessions.list(owner="board:b", archived=None).total == 1


def test_a_master_is_told_only_for_a_board(world):
    assert kind_of(lambda: world.boards.tell("z", "x")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_master_started_by_another_message_meanwhile_is_told_not_started_twice(world, monkeypatch):
    world.define("b", starter("b"))
    owned, asked, first = world.boards._owned, [False], []

    def late(id):  # another message to the board starts its master between this one's lookup and its start
        found = owned(id)
        if not asked[0]:
            asked[0] = True
            first.append(world.boards.tell("b", "un"))
        return found

    monkeypatch.setattr(world.boards, "_owned", late)
    told = world.boards.tell("b", "deux")
    assert (first[0].outcome, told.outcome, told.name) == ("started", "queued", "master-b")
    assert world.sessions.list(owner="board:b", archived=None).total == 1
    assert world.sessions.get("master-b").messages[-1].body == "deux"


def test_a_session_named_like_the_master_but_not_the_boards_is_not_told(world):
    world.define("b", starter("b"))
    world.sessions.tell(Tell(name="master-b", text="x", start=Start()))
    assert kind_of(lambda: world.boards.tell("b", "x")) == (Kind.REFUSED, "EXISTS")


# ---- the ledger's lock guards its connection, nothing else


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
    boards = Boards(world.store._ledger, world.sessions, files, cwd=str(world.folder.parent), instance="Test", clock=world.clock)
    launch, launched = world.agent.launch, []

    def watched(x):
        launched.append(world.lock_free())
        return launch(x)

    world.agent.launch = watched
    boards.create(NewBoard(id="a"))
    world.folder.mkdir()
    world.folder.joinpath("b.toml").write_text(TWO)
    boards.list()
    boards.sync()
    boards.get("b")
    boards.edit("b", starter("b"))
    boards.tell("b", "x")
    assert {verb for verb, _ in files.used} == {"read", "write", "ids"} and all(free for _, free in files.used)
    assert launched == [True, True]


# ---- wiring


def test_wire_reads_the_instances_boards_folder_and_works_in_its_repository(world, tmp_path):
    inst = Instance(folder=tmp_path, id="i", name="Inst", version="0.1.0", product="acme/inst")
    boards = wire(open_ledger(":memory:"), Settings(home=None, runtime=tmp_path / "r", instance=inst), world.sessions)
    (tmp_path / "boards").mkdir()
    (tmp_path / "boards" / "b.toml").write_text(TWO)
    assert boards.sync().registered == ["b"] and boards.get("b").file.path == str(tmp_path / "boards" / "b.toml")
    b = boards.get("b")
    assert b.board.repository == "acme/inst" and b.clone.path == str(tmp_path / "r" / "clones" / "b")
    told = boards.create(NewBoard(id="c"))
    assert world.sessions.get(told.name).session.cwd == str(tmp_path)
    assert "de l'instance Inst" in world.sessions.get(told.name).messages[0].body


def test_wire_without_an_instance_has_no_folder(world, tmp_path):
    bare = wire(open_ledger(":memory:"), Settings(home=tmp_path, runtime=tmp_path / "runtime"), world.sessions)
    assert kind_of(lambda: bare.create(NewBoard(id="b"))) == (Kind.NOT_FOUND, "NO_INSTANCE")


# ---- its repository and its clone


def test_a_boards_repository_is_the_instances_product_unless_its_file_names_one(world):
    b = world.define("b", TWO)
    assert (b.repository, b.product) == ("acme/produit", True)
    b = world.define("c", TWO.replace('name = "Deux"', 'name = "Deux"\nrepository = "acme/site"'))
    assert (b.repository, b.product) == ("acme/site", False)
    bare = Boards(world.store._ledger, world.sessions, None)  # no instance, no Product
    assert (bare.get("b").board.repository, bare.get("b").board.product) == ("", False)


def test_a_board_asked_for_with_its_repository_and_its_clone(world, tmp_path):
    world.boards.create(NewBoard(id="site", repository="acme/site", clone=str(tmp_path / "site")))
    assert 'écris `repository = "acme/site"` dans `[board]`' in world.sessions.get("author-site").messages[0].body
    world.define("site", TWO.replace('name = "Deux"', 'name = "Deux"\nrepository = "acme/site"'))
    c = world.boards.get("site").clone
    assert (c.path, c.designated, c.present) == (str(tmp_path / "site"), True, False)  # designated before the board existed
    world.boards.create(NewBoard(id="flux", repository="acme/produit"))  # the Product: nothing to write
    assert "Son dépôt est le Product de l'instance" in world.sessions.get("author-flux").messages[0].body


def test_a_board_asked_for_with_a_bad_repository_or_a_relative_clone_is_refused(world):
    assert kind_of(lambda: world.boards.create(NewBoard(id="b", repository="acme"))) == (Kind.INVALID, "REPOSITORY")
    assert kind_of(lambda: world.boards.create(NewBoard(id="b", clone="clones/b"))) == (Kind.INVALID, "PATH")
    assert world.sessions.list().total == 0


def test_without_a_path_designated_debussy_clones_the_repository_in_the_instances_runtime(world):
    world.remote("acme/produit")
    world.define("b", TWO)
    runtime = world.folder.parent / "runtime" / "clones" / "b"
    c = world.boards.get("b").clone
    assert (c.path, c.designated, c.present) == (str(runtime), False, False)
    c = world.boards.clone("b")
    assert c.present and (runtime / ".git").is_dir()
    assert world.boards.clone("b") == c  # already there: nothing to do


def test_a_path_designated_is_where_the_clone_is_made_and_undesignated_it_is_debussys_again(world, tmp_path):
    world.remote("acme/produit")
    world.define("b", TWO)
    c = world.boards.designate("b", str(tmp_path / "ailleurs" / "b"))
    assert (c.path, c.designated, c.present) == (str(tmp_path / "ailleurs" / "b"), True, False)
    assert world.boards.clone("b").present and (tmp_path / "ailleurs" / "b" / ".git").is_dir()
    assert not world.boards.designate("b", "~/b").path.startswith("~")  # the home, spelled out
    c = world.boards.designate("b", "")
    assert (c.designated, c.path) == (False, str(world.folder.parent / "runtime" / "clones" / "b"))
    assert kind_of(lambda: world.boards.designate("b", "relatif")) == (Kind.INVALID, "PATH")
    assert kind_of(lambda: world.boards.designate("z", "/x")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_clone_is_refused_when_git_fails_and_not_found_without_a_repository_or_a_place(world, tmp_path):
    world.define("b", TWO)
    assert kind_of(lambda: world.boards.clone("b")) == (Kind.REFUSED, "CLONE")  # acme/produit is nowhere
    assert not world.boards.get("b").clone.present
    bare = Boards(world.store._ledger, world.sessions, None)
    assert kind_of(lambda: bare.clone("b")) == (Kind.NOT_FOUND, "NO_REPOSITORY")  # no instance, no Product
    product_only = Boards(world.store._ledger, world.sessions, None, product="acme/produit")
    assert kind_of(lambda: product_only.clone("b")) == (Kind.NOT_FOUND, "NO_INSTANCE")  # nowhere to make it
    assert product_only.get("b").clone.path == ""
    bare.designate("b", str(tmp_path / "b"))
    assert bare.get("b").clone.path == str(tmp_path / "b")


def test_a_boards_clone_is_made_from_github_by_default_and_a_git_that_cannot_run_is_refused(world, monkeypatch, tmp_path):
    world.define("b", TWO)
    boards = Boards(world.store._ledger, world.sessions, None, product="acme/produit", clones_at=tmp_path / "clones")
    monkeypatch.setenv("PATH", "")  # no git to run
    with pytest.raises(DomainError) as e:
        boards.clone("b")
    assert e.value.code == "CLONE" and "git clone https://github.com/acme/produit.git" in e.value.why
