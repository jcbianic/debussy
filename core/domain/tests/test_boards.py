"""`Boards` through its interface, on an in-memory ledger shared with `Sessions` and a folder of files: create, edit, get, file,
list, tell (its master), note (its journal), sync (the engine's pass over the files), and what the Card brick asks (rules, workdir,
issues: its issue groups read on GitHub)."""

import sqlite3
import subprocess
import threading

import pytest
from pydantic import ValidationError

from debussy import board as board_brick
from debussy.agent import Agent
from debussy.board import (
    AUTHOR_ROLE,
    CAPACITY_MAX,
    MASTER_ROLE,
    ORCHESTRATOR_ROLE,
    BoardFiles,
    BoardLimits,
    Boards,
    Facts,
    GroupIssues,
    Issue,
    IssueGroup,
    MoveView,
    NewBoard,
    NewType,
    Pull,
    RetypeView,
    SetCapacity,
    SetPause,
    Synced,
    clones,
    wire,
)
from debussy.board.github import Gh
from debussy.board.grammar import starter
from debussy.board.model import IssueProject
from debussy.board.prompts import INSTRUCTIONS, ORCHESTRATION
from debussy.board.rules import core_agent
from debussy.board.store import BoardStore
from debussy.card import commands_on_board
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import Instance
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import TITLE_MAX
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import Start, Tell

TWO = '[board]\nname = "Deux"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


# ---- create: an author session writes the file


def test_a_board_asked_for_makes_its_author_born_an_agent_of_the_board_working_in_the_instances_repository(world):
    told = world.boards.create(NewBoard(id="livraison", name="Livraison", brief="Trois états, la revue exige un diff."))
    assert (told.outcome, told.name) == ("started", "author-livraison")
    s = world.sessions.get("author-livraison").session
    author = world.assignments.get(s.owner).assignment
    assert (author.name, author.owner, author.role) == ("author-livraison", "board:livraison", AUTHOR_ROLE)
    assert (s.role, s.cwd, s.title) == (AUTHOR_ROLE, str(world.folder.parent), "Création du board Livraison")
    prompt = world.sessions.get("author-livraison").messages[0].body
    assert prompt.startswith("Tu crées le board `livraison` (« Livraison ») de l'instance Test : son fichier `boards/livraison.toml`")
    assert "Trois états, la revue exige un diff." in prompt and "debussy board check --file boards/livraison.toml" in prompt
    assert "git commit" in prompt and "[[states]]" in prompt
    assert "Les icônes : kanban, rocket, " in prompt and "Les couleurs : red, orange, " in prompt  # its look, to tell it apart
    assert not (world.folder / "livraison.toml").exists() and world.boards.list().boards == []  # nothing until the session writes it


def test_the_author_s_title_is_one_line_cut_to_the_title_s_limit_whatever_the_name(world):
    world.boards.create(NewBoard(id="long", name="Un nom\nsur deux lignes " + "x" * 200))
    title = world.sessions.get("author-long").session.title
    assert title.startswith("Création du board Un nom sur deux lignes x") and title.endswith("x…") and len(title) == TITLE_MAX


def test_a_board_being_created_is_pending_until_the_pass_registers_its_file(world):
    told = world.boards.create(NewBoard(id="flux"))
    pending = [(p.id, p.session, p.session_name, p.status) for p in world.boards.list().pending]
    assert pending == [("flux", told.session, "author-flux", "starting")]  # its session by its id, what a link follows, and its name
    world.define("flux", TWO)  # what the author session does
    listed = world.boards.list()
    assert [b.id for b in listed.boards if not b.model] == ["flux"] and listed.pending == []
    d = world.boards.get("flux")
    assert (d.board.requester, d.board.requester_name) == ("engine:sweep", "engine:sweep")
    assert [x.name for x in d.sessions] == ["author-flux"] and d.master is None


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


def test_the_id_limit_served_is_the_one_a_new_board_is_held_to(world):
    most = BoardLimits().id
    assert kind_of(lambda: world.boards.create(NewBoard(id="b" * (most + 1)))) == (Kind.INVALID, "ID")
    assert world.boards.create(NewBoard(id="b" * most)).outcome == "started"


def test_without_an_instance_no_board_is_created_or_edited(world):
    bare = Boards(open_ledger(":memory:"), world.sessions, world.assignments, None)
    assert kind_of(lambda: bare.create(NewBoard(id="b"))) == (Kind.NOT_FOUND, "NO_INSTANCE")
    assert bare.sync() == Synced() and bare.list().unloaded == []
    world.define("b", TWO)  # a board the ledger holds, read by Debussy running for no instance: no file beside it
    bare_on_the_ledger = Boards(world.store._ledger, world.sessions, world.assignments, None)
    assert bare_on_the_ledger.file("b").status == "missing" and bare_on_the_ledger.rules("b").cards.start == "todo"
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


# ---- file: the file beside the active definition, a read of its own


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
    assert world.boards.sync().adopted == []  # the board stays on its last valid definition
    f.unlink()
    assert world.boards.file("b").status == "missing" and world.boards.get("b").board.name == "Deux bis"


def test_a_board_is_found_by_its_id_only(world):
    for key in ("x", "Self", ""):
        for read in (world.boards.get, world.boards.rules, world.boards.file):
            assert kind_of(lambda k=key, r=read: r(k))[0] == Kind.NOT_FOUND


# ---- list and sync


def test_the_list_is_by_id_searched_and_paged(world):
    world.add_board("self", "todo", name="Auto-amélioration")
    world.add_board("garden", "todo", name="Garden")
    world.add_board("tulip", "todo", name="Tulip")
    assert [b.id for b in world.boards.list().boards if not b.model] == ["garden", "self", "tulip"]
    assert [b.id for b in world.boards.list(query="AUTO").boards] == [
        "poste-master-self",
        "self",
    ]  # the name too (and the post's board, named after it), whatever the case
    assert [b.id for b in world.boards.list(query="tul").boards] == ["poste-master-tulip", "tulip"]  # and the id
    page = world.boards.list(query="poste-master", limit=1, offset=1)  # the posts' boards are in the list
    assert [b.id for b in page.boards] == ["poste-master-self"] and page.total == 3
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
    assert (synced.registered, synced.adopted) == (["deux", "poste-instance", "poste-master-deux"], [])
    b = world.boards.get("deux").board
    assert (b.name, b.requester) == ("Deux", "engine:sweep")
    assert [u.id for u in world.boards.list().unloaded] == ["Mauvais Nom", "casse"]
    assert world.boards.sync().registered == []  # idempotent


def test_a_file_that_is_not_utf8_text_is_no_board_and_says_so_without_stopping_the_list_or_the_pass(world):
    world.define("b", TWO)
    (world.folder / "latin.toml").write_bytes(TWO.replace("Deux", "Deux é").encode("latin-1"))
    (world.folder / "deux.toml").write_text(TWO)
    listed = world.boards.list()
    assert [(u.id, u.problem.startswith("ce fichier n'est pas du texte UTF-8")) for u in listed.unloaded] == [
        ("deux", False),
        ("latin", True),
    ]
    assert world.boards.sync().registered == ["deux", "poste-master-deux"]
    (world.folder / "b.toml").write_bytes(b"\xff\xfe")
    file = world.boards.file("b")
    assert (file.status, file.text) == ("invalid", "") and file.problem.startswith("ce fichier n'est pas du texte UTF-8")
    assert world.boards.sync().adopted == [] and world.boards.get("b").board.name == "Deux"


def test_an_empty_folder_has_no_boards(world):
    assert world.boards.list().unloaded == [] and world.boards.sync().registered == ["poste-instance"]


# ---- what the Card brick asks: its board's rules, the active definition read once


def test_a_boards_rules_judge_by_the_definition_they_read_once(world):
    world.define("b", TWO)
    rules = world.boards.rules("b")
    world.boards.edit("b", TWO.replace('from = ["todo"]', "from = []"))  # `done` is entered from nowhere now
    rules.cards.admit(Facts("todo"), "done")  # asked for before the edit: they judge by what they read
    assert kind_of(lambda: world.boards.rules("b").cards.admit(Facts("todo"), "done")) == (Kind.REFUSED, "FROM")


def test_a_boards_rules_say_where_a_card_is_born_its_states_and_how_the_console_groups_them(world):
    world.define(
        "b",
        TWO.replace('id = "done"', 'id = "done"\nstart = true\nlabel = "Fait"')
        + '[[columns]]\nid = "all"\nlabel = "Tout"\nstates = ["todo", "done"]\n',
    )
    rules = world.boards.rules("b")
    assert rules.cards.start == "done"
    assert [(s.id, s.label, s.start, s.sources) for s in rules.cards.states] == [
        ("todo", "todo", False, None),
        ("done", "Fait", True, ["todo"]),
    ]
    assert [(c.id, c.label, c.states) for c in rules.columns] == [("all", "Tout", ["todo", "done"])]


def test_a_board_says_where_a_card_is_born_and_which_state_it_may_enter(world):
    world.define("b", TWO)
    assert world.boards.rules("b").cards.start == "todo"
    world.boards.rules("b").cards.admit(Facts("todo"), "done")
    assert kind_of(lambda: world.boards.rules("b").cards.admit(Facts("done"), "nowhere")) == (Kind.INVALID, "STATE")
    assert kind_of(lambda: world.boards.rules("z")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_the_moves_a_card_is_offered_are_what_its_board_admits(world):
    world.define("b", TWO + '[[states]]\nid = "late"\nlabel = "En retard"\nfrom = ["done"]\n')
    assert world.boards.rules("b").cards.moves(Facts("todo")) == [
        MoveView(state="done", label="done"),
        MoveView(state="late", label="En retard", refused="on n'entre dans late que depuis done, pas depuis todo"),
    ]


GATED = """
[board]
name = "Auto"
[[types]]
id = "work"
orchestrator = "card-orchestrator"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.decisions]]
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
[agents.card-orchestrator]
model = "sonnet"
instructions = "Fais avancer la carte."
"""


def test_a_board_shows_its_end_states_and_how_it_weighs_its_cards_activity(world):
    b = world.define("fin", '[board]\nname = "F"\n[[states]]\nid = "a"\n[[states]]\nid = "z"\nend = "success"\n[activity]\nlate = 30\n')
    assert [(s.id, s.end) for s in b.states] == [("a", ""), ("z", "success")]
    assert (b.activity.first, b.activity.late) == ("awaits", 30)
    assert (world.define("b", TWO).activity.first, world.boards.get("b").board.activity.late) == ("awaits", 0)


def test_a_board_says_which_states_show_their_cards_folded_by_default(world):
    b = world.define("fin", '[board]\nname = "F"\n[[states]]\nid = "a"\n[[states]]\nid = "z"\nend = "success"\nfold = true\n')
    assert [(s.id, s.end, s.fold) for s in b.states] == [("a", "", False), ("z", "success", True)]
    on = world.cards.on_board("fin")
    assert [(s.state, s.fold) for c in on.columns for s in c.states] == [("a", False), ("z", True)]


def test_a_boards_rules_carry_its_end_states(world):
    # How the board weighs its cards' activity (`[activity]`) is judged by `rules.cards.doing`: `test_board_activity.py`.
    world.define(
        "fin", '[board]\nname = "F"\n[[states]]\nid = "a"\n[[states]]\nid = "z"\nend = "success"\n[activity]\nfirst = "failed"\nlate = 30\n'
    )
    rules = world.boards.rules("fin")
    assert [(s.id, s.end) for s in rules.cards.states] == [("a", ""), ("z", "success")]  # the card cycle's


def test_a_board_shows_its_conditions_its_decisions_and_its_orchestrator(world):
    b = world.define("auto", GATED)
    assert [(s.id, s.when) for s in b.states] == [("framing", ""), ("build", "une décision verte « Verdict de cadrage »")]
    [t] = b.types
    [x] = t.decisions
    assert (x.id, x.label, x.on, x.by, [(o.id, o.label, o.green, o.note) for o in x.options]) == (
        "framing",
        "Verdict de cadrage",
        ["framing"],
        "director",
        [("go", "Go", True, False), ("revise", "Réviser", False, True)],
    )
    assert t.orchestrator is not None and [(a.agent, a.weight, a.share) for a in t.orchestrator.agents] == [(ORCHESTRATOR_ROLE, 1, 100)]
    plain = world.define("b", TWO).types
    assert plain == []  # no type declared: none, the board takes no card (ADR 0030)


def test_a_board_judges_a_cards_artifacts_and_decisions(world):
    world.define("auto", GATED)
    cards = world.boards.rules("auto").cards
    assert cards.artifact(Facts(), "framing").label == "Le cadrage"
    assert kind_of(lambda: cards.artifact(Facts(), "demo")) == (Kind.INVALID, "ARTIFACT")
    assert cards.type().id == "work" and cards.type("work").label == "work"
    assert kind_of(lambda: cards.type("bug")) == (Kind.INVALID, "TYPE")
    framed = Facts("framing", {"framing": 2})
    assert [x.id for x in cards.awaited(framed)] == ["framing"]
    ok = cards.allow(framed, "framing", "go", "", director=True)
    assert (ok.decision, ok.label, ok.option, ok.option_label, ok.green) == ("framing", "Verdict de cadrage", "go", "Go", True)
    assert kind_of(lambda: cards.allow(framed, "framing", "go", "", director=False)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    cards.admit(Facts("framing", {"framing": 2}, {"framing": ("go", 3)}), "build")


def test_a_cards_type_is_its_own_the_boards_first_for_none_or_off_once_the_board_no_longer_declares_it(world):
    world.define("b", TWO + '[[types]]\nid = "idea"\n[[types]]\nid = "fix"\nlabel = "Correction"\n')
    cards = world.boards.rules("b").cards
    assert [cards.type_of(Facts(type=t)).id for t in ("fix", "", "gone")] == ["fix", "idea", ""]  # gone: off its type
    assert cards.type_of(Facts(type="fix")).label == "Correction"


def test_a_cards_orchestrator_works_in_the_boards_clone_once_it_is_there(world):
    world.define("auto", GATED)
    o = world.boards.rules("auto").cards.orchestration()
    assert o is not None and (o.role, o.default, o.over) == (
        ORCHESTRATOR_ROLE,
        Agent(ORCHESTRATOR_ROLE, instructions=ORCHESTRATION, function="orchestrator"),
        Agent(ORCHESTRATOR_ROLE, instructions="Fais avancer la carte.", model="sonnet"),
    )
    assert o.brief.startswith("## Le board « Auto » (`auto`)") and "debussy board show --id auto --workflow" in o.brief
    assert "--card-type work" in o.brief
    assert world.boards.workdir("auto") == str(world.folder.parent)  # the instance's repository, until its clone is there
    world.remote("acme/produit")
    where = world.boards.clone("auto").path
    assert world.boards.workdir("auto") == where
    assert world.define("b", TWO) and world.boards.rules("b").cards.orchestration() is None
    assert kind_of(lambda: world.boards.workdir("z")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_board_still_being_created_says_so_to_a_card(world):
    world.boards.create(NewBoard(id="flux"))
    with pytest.raises(DomainError) as e:
        world.boards.rules("flux")
    assert e.value.kind == Kind.NOT_FOUND and "encore en création (agent author-flux)" in e.value.why
    world.define("flux", TWO)  # its author session wrote it
    assert world.boards.rules("flux").cards.start == "todo"


# ---- its master


def test_the_first_message_to_the_master_makes_it_born_an_agent_of_the_board_its_session_briefed(world):
    world.define("b", TWO + '[agents.board-master]\nmodel = "opus"\ninstructions = "Veille."\n')
    told = world.boards.tell("b", "Où en est-on ?")
    assert (told.outcome, told.name) == ("started", "master-b")
    s = world.sessions.get("master-b")
    master = world.assignments.get(s.session.owner).assignment
    assert (master.name, master.owner, master.role, master.current.id) == ("master-b", "board:b", MASTER_ROLE, s.session.id)
    assert (s.session.role, s.session.model, s.session.title) == (MASTER_ROLE, "opus", "Master du board Deux")
    prompt = s.messages[0].body
    assert prompt.startswith("## Le board « Deux » (`b`)") and prompt.endswith("---\n\nOù en est-on ?")
    args = world.agent.launches[-1][0].args
    assert args[args.index("--append-system-prompt") + 1] == "Veille."  # what it is: its role
    assert commands_on_board("b") in prompt  # its cards, in the Card brick's words, handed to the board by the composition root
    d = world.boards.get("b")
    assert d.master is not None and d.master.name == "master-b" and [x.name for x in d.sessions] == ["master-b"]


def test_the_master_is_of_the_role_the_board_names_completed_by_the_instance_then_the_board(world):
    roles = world.folder.parent / "agents"
    roles.mkdir()
    (roles / "chef.toml").write_text(
        'model = "haiku"\nfunction = "board-master"\ninstructions = "Tu diriges."\n[persona]\nname = "Ravel"\n'
    )
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nmaster = "chef"\n') + '[agents.chef]\ninstructions = "Tu veilles."\n')
    world.boards.tell("b", "Où en est-on ?")
    s = world.sessions.get("master-b").session
    args = world.agent.launches[-1][0].args
    assert (s.role, s.model) == ("chef", "haiku") and args[
        args.index("--append-system-prompt") + 1
    ] == "Tu t'appelles Ravel.\n\nTu veilles."
    assert world.boards.get("b").master.id == s.id and world.boards.tell("b", "Et ensuite ?").session == s.id


def test_each_conversation_of_the_master_draws_its_agent_from_the_boards_post(world):
    agents = '[agents.ravel]\nfunction = "board-master"\n[agents.messiaen]\nfunction = "board-master"\n'
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nmaster = { ravel = 2, messiaen = 1 }\n') + agents)
    world.chance = lambda ids, weights: "messiaen"
    world.boards.tell("b", "Bonjour.")
    world.chance = lambda ids, weights: "ravel"
    world.boards.tell("b", "Et ensuite ?")  # the same conversation: its agent stays
    world.boards.tell("b", "Un autre sujet.", new=True)
    assert [(a.name, a.role) for a in world.assignments.list(owner="board:b").assignments] == [
        ("master-b.2", "ravel"),
        ("master-b", "messiaen"),
    ]
    assert [(a.agent, a.weight, a.share) for a in world.boards.get("b").board.master.agents] == [("ravel", 2, 67), ("messiaen", 1, 33)]


def test_an_agent_holds_its_posts_on_every_board_that_reads_with_its_weight_and_share(world):
    agents = '[agents.ravel]\nfunction = "board-master"\n[agents.messiaen]\nfunction = "board-master"\n'
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nmaster = { ravel = 2, messiaen = 1 }\n') + agents)
    world.define("c", TWO.replace('name = "Deux"\n', 'name = "Trois"\nmaster = "ravel"\n') + agents)
    held = [(p.agent, p.scope, p.scope_name, p.post, p.function, p.weight, p.share) for p in world.boards.posts()]
    assert held == [
        ("ravel", "board:b", "Deux", "Board Master", "board-master", 2, 67),
        ("messiaen", "board:b", "Deux", "Board Master", "board-master", 1, 33),
        ("ravel", "board:c", "Trois", "Board Master", "board-master", 1, 100),
    ]
    assert world.assignments.agent("ravel").posts == [p for p in world.boards.posts() if p.agent == "ravel"]  # what its page shows
    assert [p.on_duty for p in world.boards.posts()] == [False, False, False]  # no relief yet


def test_the_agent_of_a_masters_relief_not_archived_is_on_duty_at_its_post(world):
    agents = '[agents.ravel]\nfunction = "board-master"\n[agents.messiaen]\nfunction = "board-master"\n'
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nmaster = { ravel = 2, messiaen = 1 }\n') + agents)
    world.chance = lambda ids, weights: "messiaen"
    world.boards.tell("b", "Bonjour.")
    assert [(p.agent, p.on_duty) for p in world.boards.posts()] == [("ravel", False), ("messiaen", True)]
    held = world.assignments.agents().posts[0].agents
    assert [(h.id, h.on_duty) for h in held] == [("ravel", False), ("messiaen", True)]  # what the Organisation shows
    assert [p.scope for p in world.assignments.agent("messiaen").posts] == ["board:b"]


def test_a_role_the_board_declares_reads_by_the_agent_bricks_grammar_or_the_board_does_not_check(world):
    with pytest.raises(DomainError) as e:
        world.boards.check(TWO + '[agents.chef]\nmodele = "opus"\n')
    assert e.value.code == "DEFINITION" and e.value.why.startswith("agents.chef.modele : clé inconnue")
    assert core_agent("chef") is None and core_agent(MASTER_ROLE) == Agent(MASTER_ROLE, instructions=INSTRUCTIONS, function="board-master")


def test_a_board_naming_a_role_declared_nowhere_does_not_check_until_the_instance_declares_it(world):
    text = TWO.replace('name = "Deux"\n', 'name = "Deux"\nmaster = "chef"\n')
    with pytest.raises(DomainError) as e:
        world.boards.check(text)
    assert e.value.why.startswith("board.master : l'agent 'chef' n'est déclaré ni par le board")
    (world.folder.parent / "agents").mkdir()
    (world.folder.parent / "agents" / "chef.toml").write_text('model = "opus"\n')
    with pytest.raises(DomainError) as e:
        world.boards.check(text)  # declared, but of no function: it holds no post
    assert e.value.why.startswith("board.master : l'agent 'chef' n'est pas de la fonction board-master (la sienne : aucune)")
    (world.folder.parent / "agents" / "chef.toml").write_text('model = "opus"\nfunction = "board-master"\n')
    assert world.boards.check(text).name == "Deux"


def test_the_master_s_title_fits_the_title_s_limit_with_the_longest_board_name(world):
    world.define("b", TWO.replace('"Deux"', '"' + "n" * 120 + '"'))
    world.boards.tell("b", "Où en est-on ?")
    title = world.sessions.get("master-b").session.title
    assert title.startswith("Master du board nnn") and len(title) == TITLE_MAX


def test_a_message_naming_an_archived_conversation_wakes_it(world):
    world.define("b", starter("b"))
    world.boards.tell("b", "un")
    world.sessions.archive("master-b")
    told = world.boards.tell("b", "deux", conversation="master-b")
    assert told.name == "master-b" and told.outcome in ("queued", "resumed")
    assert [m.body for m in world.sessions.get("master-b").messages][-1] == "deux"
    assert len(world.assignments.owned("board:b").sessions) == 1 and world.assignments.list(owner="board:b", archived=None).total == 1


def test_a_new_conversation_is_another_agent_and_a_message_goes_to_the_newest_not_archived(world):
    world.define("b", starter("b"))
    world.boards.tell("b", "un")
    second = world.boards.tell("b", "deux", new=True)
    assert (second.outcome, second.name) == ("started", "master-b.2")
    d = world.boards.get("b")
    assert [c.name for c in d.conversations] == ["master-b.2", "master-b"] and d.master is not None and d.master.name == "master-b.2"
    assert world.boards.tell("b", "trois").name == "master-b.2"
    assert world.boards.tell("b", "quatre", conversation="master-b").name == "master-b"
    assert world.assignments.get("master-b.2").assignment.role == world.assignments.get("master-b").assignment.role


def test_an_archived_conversation_leaves_the_default_and_with_none_left_a_message_makes_one_born(world):
    world.define("b", starter("b"))
    world.boards.tell("b", "un")
    world.boards.tell("b", "deux", new=True)
    world.sessions.archive("master-b.2")
    d = world.boards.get("b")
    assert (
        [(c.name, c.archived) for c in d.conversations] == [("master-b.2", True), ("master-b", False)]
        and d.master is not None
        and d.master.name == "master-b"
    )
    assert world.boards.tell("b", "trois").name == "master-b"
    world.sessions.archive("master-b")
    assert world.boards.get("b").master is None
    born = world.boards.tell("b", "quatre")
    assert (born.outcome, born.name) == ("started", "master-b")  # its name freed by archiving
    assert [c.archived for c in world.boards.get("b").conversations] == [False, True, True]


def test_a_conversation_the_board_does_not_have_is_not_found(world):
    world.define("b", starter("b"))
    assert kind_of(lambda: world.boards.tell("b", "x", conversation="master-z")) == (Kind.NOT_FOUND, "CONVERSATION")


def test_a_blank_message_to_the_master_is_refused_even_when_the_board_adds_its_own_words(world):
    assert kind_of(lambda: world.boards.tell("b", "")) == (Kind.INVALID, "TEXT")
    assert kind_of(lambda: world.boards.tell("b", "  \n ")) == (Kind.INVALID, "TEXT")
    assert world.assignments.owned("board:b").assignments == []


def test_a_master_is_told_only_for_a_board(world):
    assert kind_of(lambda: world.boards.tell("z", "x")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_two_messages_in_a_row_start_one_master_and_the_second_is_queued(world):
    world.define("b", starter("b"))
    first, second = world.boards.tell("b", "un"), world.boards.tell("b", "deux")
    assert (first.outcome, second.outcome, second.name) == ("started", "queued", "master-b")
    assert len(world.assignments.owned("board:b").sessions) == 1 and world.assignments.list(owner="board:b", archived=None).total == 1
    assert world.sessions.get("master-b").messages[-1].body == "deux"


def test_a_session_named_like_the_master_but_not_the_boards_does_not_block_it(world):
    world.define("b", starter("b"))
    squatter = world.sessions.tell(Tell(name="master-b", text="x", start=Start()))
    told = world.boards.tell("b", "Bonjour")
    assert told.outcome == "started" and told.name != "master-b"  # the brick named it: the name was taken
    d = world.boards.get("b")
    assert d.master is not None and d.master.name == told.name and world.assignments.get(d.master.owner).assignment.owner == "board:b"
    assert [m.body for m in world.sessions.get("master-b").messages] == ["x"]  # the squatter was not told
    assert world.sessions.get(squatter.session).session.owner == "director"


# ---- a board whose active definition no longer reads (Debussy's grammar changed since it was adopted)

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
    ]  # the others are listed too
    file = world.boards.file("b")
    assert (file.status, file.problem, file.text) == ("same", d.board.problem, OLD)  # the file is it: the problem is the file's
    assert world.boards.sync() == Synced() and world.boards.get("c").board.problem == ""


def test_a_card_is_refused_on_a_board_that_no_longer_reads_until_its_file_is_repaired(world):
    world.define("b", TWO)
    world.outdate("b", OLD)
    for ask in (lambda: world.boards.rules("b"), lambda: world.boards.clone("b")):
        assert kind_of(ask) == (Kind.REFUSED, "UNREADABLE")
    with pytest.raises(DomainError) as e:
        world.boards.rules("b")
    assert e.value.why.startswith("le board b ne se lit plus (decisions : ") and "boards/b.toml" in e.value.why and "master" in e.value.why
    (world.folder / "b.toml").write_text(TWO.replace("Deux", "Deux réparé"))  # the Director, or its master, repairs the file
    assert world.boards.file("b").status == "changed" and world.boards.sync().adopted == ["b"]
    assert world.boards.get("b").board.problem == "" and world.boards.rules("b").cards.start == "todo"
    world.outdate("b", OLD)
    assert world.boards.edit("b", TWO).states and world.boards.get("b").board.problem == ""  # an edit repairs it too
    assert world.boards.rules("b").cards.start == "todo"


def test_the_master_of_a_board_that_no_longer_reads_is_started_to_repair_it_and_told_why_until_it_reads(world):
    world.define("b", TWO + '[agents.board-master]\nmodel = "opus"\n')
    world.outdate("b", OLD + '[agents.board-master]\nmodel = "opus"\n')
    problem = world.boards.get("b").board.problem
    told = world.boards.tell("b", "Aide-moi à le réparer.")
    assert (told.outcome, told.name) == ("started", "master-b")
    s = world.sessions.get("master-b")
    assert (world.assignments.get(s.session.owner).assignment.owner, s.session.role, s.session.title) == (
        "board:b",
        MASTER_ROLE,
        "Master du board Deux",
    )
    assert s.session.model == "sonnet"  # Debussy's default: its file's model no longer reads either
    first = s.messages[0].body
    assert f"Le board `b` ne se lit plus : sa définition active ne suit plus la grammaire de Debussy ({problem})" in first
    assert "## La grammaire d'un board (TOML)" in first and "debussy board check --file boards/b.toml" in first and "git commit" in first
    assert first.endswith("---\n\nAide-moi à le réparer.")
    world.boards.tell("b", "Et maintenant ?")
    again = world.sessions.get("master-b").messages[-1].body
    assert again.startswith("Le board `b` ne se lit plus") and "## La grammaire" not in again and again.endswith("---\n\nEt maintenant ?")
    world.boards.edit("b", TWO)
    world.boards.tell("b", "Merci.")
    assert world.sessions.get("master-b").messages[-1].body == "Merci."  # it reads again: the message alone


# ---- its journal


def journal(world, id):
    return [(x.actor, x.actor_name, x.kind, x.text) for x in world.boards.get(id).journal]


def test_a_boards_journal_begins_with_the_pass_that_registered_it(world):
    world.define("b", TWO)
    [line] = world.boards.get("b").journal
    assert (line.actor, line.actor_name, line.kind, line.text, line.id > 0) == ("engine:sweep", "engine:sweep", "created", "Deux", True)


def test_each_definition_adopted_is_a_line_signed_by_who_adopted_it_with_the_states_it_gained_and_lost(world):
    world.define("b", starter("b"))
    world.boards.edit("b", TWO, Caller("director"))
    world.boards.edit("b", TWO)  # the same text again: nothing adopted, no line
    assert kind_of(lambda: world.boards.edit("b", "[board]\n")) == (Kind.INVALID, "DEFINITION")  # a mistake: no line either
    (world.folder / "b.toml").write_text(TWO.replace('"Deux"', '"Deux bis"'))  # by hand: the pass adopts it
    world.boards.sync()
    assert journal(world, "b")[1:] == [
        ("director", "director", "defined", "-doing"),
        ("engine:sweep", "engine:sweep", "defined", ""),  # its states stayed: its name changed
    ]
    world.boards.edit("b", starter("b").replace('id = "done"', 'id = "shipped"').replace('"done"', '"shipped"'))
    assert journal(world, "b")[-1][2:] == ("defined", "+doing +shipped -done")


def test_what_is_told_to_the_master_is_a_line_of_the_journal_signed_by_who_told_it(world):
    world.define("b", TWO)
    world.boards.tell("b", "Où en est-on ?")  # it starts the master: the line keeps the message, not the brief before it
    world.boards.tell("b", "Et la revue ?", Caller("session", "s1"))
    assert journal(world, "b")[1:] == [("director", "director", "told", "Où en est-on ?"), ("s1", "s1", "told", "Et la revue ?")]


def test_a_note_is_a_line_in_the_words_of_who_writes_it_and_the_master_is_shown_by_its_name(world):
    world.define("b", TWO)
    world.boards.tell("b", "Veille.")
    master = world.sessions.get("master-b").session.id
    line = world.boards.note("b", "  Deux cartes attendent la revue.\n", Caller("session", master))
    assert (line.actor, line.actor_name, line.kind, line.text) == (master, "master-b", "note", "Deux cartes attendent la revue.")
    world.boards.note("b", "Vu.")
    world.boards.note("b", "D'ailleurs.", Caller("session", "s9"))  # a session the board does not own: shown by its id
    assert journal(world, "b")[-3:] == [
        (master, "master-b", "note", "Deux cartes attendent la revue."),
        ("director", "director", "note", "Vu."),
        ("s9", "s9", "note", "D'ailleurs."),
    ]
    assert [x.id for x in world.boards.get("b").journal] == sorted(x.id for x in world.boards.get("b").journal)


def test_a_card_type_asked_of_the_master_is_a_short_line_of_the_journal_not_the_whole_prompt(world):
    world.define("b", TWO)
    world.boards.ask_type("b", NewType(id="analyse", brief="Des analyses, en trois temps."))
    assert journal(world, "b")[-1] == ("director", "director", "told", "un type de carte « analyse » à écrire dans le board")
    assert "analyse" in world.sessions.get("master-b").messages[-1].body  # the master was told the whole of it


def test_an_empty_note_or_a_note_to_no_board_is_refused_and_writes_nothing(world):
    world.define("b", TWO)
    assert kind_of(lambda: world.boards.note("b", " \n")) == (Kind.INVALID, "TEXT")
    assert kind_of(lambda: world.boards.note("z", "x")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: world.boards.tell("z", "x")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert [x.kind for x in world.boards.get("b").journal] == ["created"]


def test_the_master_is_told_how_to_write_the_boards_journal(world):
    world.define("b", TWO)
    world.boards.tell("b", "Veille.")
    assert 'note-le à son journal : `debussy board note --id b "…"`' in world.sessions.get("master-b").messages[0].body


def test_the_migration_that_brings_the_journal_gives_each_board_its_first_line(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(board_brick.SCHEMA_V5)])
    old.db.execute(
        "INSERT INTO boards (id, name, definition, created_at, updated_at, requester_kind, requester_ref) "
        "VALUES ('b', 'Deux', ?, '2026-11-01T10:00:00Z', 't', 'engine', 'sweep')",
        (TWO,),
    )
    del old
    [line] = BoardStore(open_ledger(path)).journal("b")
    assert (line.at, line.actor, line.kind, line.text) == ("2026-11-01T10:00:00Z", Caller("engine", "sweep"), "created", "Deux")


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
    boards = Boards(
        world.store._ledger, world.sessions, world.assignments, files, cwd=str(world.folder.parent), instance="Test", clock=world.clock
    )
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
    boards.create(NewBoard(id="z"))
    boards.list()
    boards.get("a")
    boards.rules("a")
    boards.capacity("a")
    boards.file("a")
    boards.workdir("a")
    boards.set_capacity("a", SetCapacity(value=2))
    boards.group("a", GroupIssues(id="backlog"))
    boards.issues("a", "backlog")
    boards.ungroup("a", "backlog")
    boards.designate("a", "/srv/a")
    boards.edit("a", TWO + "# édité\n")
    boards.note("a", "Un mot.")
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
                assert world.boards.list(query="poste-master").total == 3
                world.boards.get("abc"[i % 3])
                world.boards.rules("abc"[i % 3])
            except Exception as e:
                errors.append(repr(e))

    def writing():
        start.wait()
        for i in range(rounds):
            try:
                world.boards.set_capacity("a", SetCapacity(value=i % 4))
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
    boards = Boards(world.store._ledger, world.sessions, world.assignments, files, product="acme/p", clock=world.clock)
    world.define("b", TWO)
    files.reads = 0
    assert [r.repository for r in boards.get("b").board.repositories] == ["acme/p"]
    rules = boards.rules("b")
    assert rules.cards.start == "todo" and [m.state for m in rules.cards.moves(Facts("todo"))] == ["done"]
    rules.cards.admit(Facts("todo"), "done")
    assert files.reads == 0  # what the console polls, and what a card asks, comes from the ledger alone
    assert boards.file("b").status == "same" and files.reads == 1  # the file is a read of its own


# ---- wiring


def test_wire_reads_the_instances_boards_folder_and_works_in_its_repository(world, tmp_path):
    inst = Instance(folder=tmp_path, id="i", name="Inst", version="0.1.0", product="acme/inst")
    boards = wire(
        open_ledger(":memory:"),
        Settings(home=None, runtime=tmp_path / "r", instance=inst),
        world.sessions,
        world.assignments,
        cards=commands_on_board,
    )
    (tmp_path / "boards").mkdir()
    (tmp_path / "boards" / "b.toml").write_text(TWO)
    assert boards.sync().registered == ["b", "poste-instance", "poste-master-b"] and boards.file("b").path == str(
        tmp_path / "boards" / "b.toml"
    )
    b = boards.get("b")
    assert [r.repository for r in b.board.repositories] == ["acme/inst"] and b.clones[0].path == str(tmp_path / "r" / "clones" / "b")
    told = boards.create(NewBoard(id="c"))
    assert world.sessions.get(told.name).session.cwd == str(tmp_path)
    assert "de l'instance Inst" in world.sessions.get(told.name).messages[0].body


def test_wire_without_an_instance_has_no_folder(world, tmp_path):
    bare = wire(
        open_ledger(":memory:"),
        Settings(home=tmp_path, runtime=tmp_path / "runtime"),
        world.sessions,
        world.assignments,
        cards=commands_on_board,
    )
    assert kind_of(lambda: bare.create(NewBoard(id="b"))) == (Kind.NOT_FOUND, "NO_INSTANCE")


# ---- its repository and its clone


def test_a_board_shows_the_look_its_file_declares_or_the_default_one(world):
    b = world.define("b", TWO.replace('name = "Deux"', 'name = "Deux"\nicon = "rocket"\ncolor = "teal"'))
    assert (b.icon, b.color) == ("rocket", "teal")
    assert (world.boards.list().boards[0].icon, world.boards.get("b").board.color) == ("rocket", "teal")
    b = world.define("c", TWO)
    assert (b.icon, b.color) == ("kanban", "")


def shown(b):
    return [(r.id, r.repository, r.role, r.default) for r in b.repositories]


def test_a_board_without_a_repository_reads_as_before(world):
    b = world.define("b", TWO)
    assert shown(b) == [("product", "acme/produit", "", True)] and b.migration == ""  # the Product, its file names none
    assert [r.product for r in b.repositories] == [True]
    declared = world.define("p", TWO + '[[repositories]]\nid = "product"\nrepository = "acme/autre"\ndefault = true\n')
    assert [r.product for r in declared.repositories] == [False]  # an id says nothing: only a file that names none gets the Product
    bare = Boards(world.store._ledger, world.sessions, world.assignments, None)  # no instance, no Product
    assert shown(bare.get("b").board) == []


def test_the_board_view_lists_its_repositories_and_says_when_one_is_to_migrate(world):
    two = (
        TWO
        + '[[repositories]]\nid = "app"\nrepository = "acme/app"\nrole = "l\'app"\ndefault = true\n'
        + '[[repositories]]\nid = "api"\nrepository = "acme/api"\n'
    )
    b = world.define("c", two)
    assert shown(b) == [("app", "acme/app", "l'app", True), ("api", "acme/api", "", False)] and b.migration == ""
    legacy = world.define("d", TWO.replace('name = "Deux"', 'name = "Deux"\nrepository = "acme/site"'))
    assert shown(legacy) == [("site", "acme/site", "", True)]
    assert legacy.migration == '[[repositories]]\nid = "site"\nrepository = "acme/site"\ndefault = true\n'
    assert world.boards.check(TWO.replace('name = "Deux"', 'name = "Deux"\nrepository = "acme/site"')).migration == legacy.migration


@pytest.mark.parametrize("empty", ['""', '"   "'])
def test_an_empty_former_repository_key_reads_as_a_board_on_the_product(world, empty):
    text = TWO.replace('name = "Deux"', f'name = "Deux"\nrepository = {empty}')
    b = world.define("e", text)
    assert shown(b) == [("product", "acme/produit", "", True)] and b.migration == ""
    assert world.boards.check(text).migration == ""
    body = world.sessions.get(world.boards.tell("e", "bonjour").name).messages[0].body
    assert "à migrer" not in body


def test_a_definition_stored_in_the_former_form_reads_as_before_and_is_flagged(world):
    plain = TWO + '[[types]]\nid = "card"\nlabel = "Carte"\n'
    before = world.define("old", plain)
    legacy = plain.replace('name = "Deux"', 'name = "Deux"\nrepository = "acme/site"')
    world.outdate("old", legacy)  # what a ledger from before the lot holds: the former form, never read by this grammar's pass
    restarted = Boards(world.store._ledger, world.sessions, world.assignments, world.folder, product="acme/produit", clock=world.clock)
    after = restarted.get("old").board
    for field in ("states", "columns", "types", "start"):
        assert getattr(after, field) == getattr(before, field)
    assert shown(after) == [("site", "acme/site", "", True)]
    assert after.migration == '[[repositories]]\nid = "site"\nrepository = "acme/site"\ndefault = true\n'
    assert restarted.rules("old").cards.start == "todo"


def test_a_legacy_board_is_told_the_text_to_write(world):
    world.define("d", TWO.replace('name = "Deux"', 'name = "Deux"\nrepository = "acme/site"'))
    told = world.boards.tell("d", "bonjour")
    body = world.sessions.get(told.name).messages[0].body
    assert "[[repositories]]" in body and 'repository = "acme/site"' in body and "à migrer" in body
    world.define("e", TWO)
    assert "à migrer" not in world.sessions.get(world.boards.tell("e", "bonjour").name).messages[0].body


def test_a_board_asked_for_with_its_repository_and_its_clone(world, tmp_path):
    world.boards.create(NewBoard(id="site", repository="acme/site", clone=str(tmp_path / "site")))
    assert "écris un `[[repositories]]` à `default = true`" in world.sessions.get("author-site").messages[0].body
    assert 'repository = "acme/site"' in world.sessions.get("author-site").messages[0].body
    world.define("site", TWO.replace('name = "Deux"', 'name = "Deux"\nrepository = "acme/site"'))
    c = world.boards.get("site").clones[0]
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
    c = world.boards.get("b").clones[0]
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
    world.define("c", TWO)  # no repository declared: the Product, alone
    assert [(c.repository, c.path) for c in world.boards.get("c").clones] == [("product", str(runtime / "c"))]


def test_a_connected_repository_is_cloned_beside_the_default_one(world):
    world.remote("acme/app")
    world.remote("acme/api")
    world.define("b", APP_API)
    runtime = world.folder.parent / "runtime" / "clones"
    api = world.boards.clone("b", repository="api")
    assert (api.repository, api.path, api.present) == ("api", str(runtime / "b+api"), True) and (runtime / "b+api" / ".git").is_dir()
    assert not (runtime / "b").exists()  # the default repository's clone is its own, made apart
    app = world.boards.clone("b")
    assert (app.repository, app.path, app.present) == ("app", str(runtime / "b"), True)
    assert world.boards.clone("b", repository="app") == app  # the default one, by its id
    assert world.boards.clone("b", repository="api") == api  # already there: nothing to do


def test_a_repository_the_board_does_not_have_is_refused(world):
    world.define("b", APP_API)
    assert kind_of(lambda: world.boards.clone("b", repository="web")) == (Kind.INVALID, "REPOSITORY")
    assert kind_of(lambda: world.boards.designate("b", "/x", repository="web")) == (Kind.INVALID, "REPOSITORY")


def groups_of(world, board):
    return {g.id: g for g in world.boards.get(board).board.issues}


def test_a_group_of_a_connected_repository_reads_the_issues_of_that_repository(world):
    world.define("b", APP_API)
    world.on_github["acme/api"] = [Issue(3, "Une route", "https://github.com/acme/api/issues/3")]
    world.boards.group("b", GroupIssues(id="front", assignee=""))
    shown = world.boards.group("b", GroupIssues(id="back", assignee="", repository="api"))
    assert [(g.id, g.repository, g.connected) for g in shown.groups] == [("front", "app", False), ("back", "api", True)]
    listing = world.boards.issues("b", "back")
    assert (listing.repository, listing.group.repository, [i.ref for i in listing.issues]) == ("acme/api", "api", ["acme/api#3"])
    assert world.github_asked[-1][0] == "acme/api" and world.boards.issues("b", "front").repository == "acme/app"
    assert world.boards.issues("b").group.id == "front"  # a group with no repository: the first, on the default one


def test_a_group_names_the_default_repository_as_a_role_not_as_an_id(world):
    world.define("b", APP_API)
    world.boards.group("b", GroupIssues(id="g", repository="app"))  # the default's id: kept as '' (the default one)
    assert BoardStore(world.store._ledger).groups("b")[0].repository == ""
    renamed = APP_API.replace('id = "app"', 'id = "site"').replace('"acme/app"', '"acme/other"')
    world.define("b", renamed)  # the default one renamed and changed: the group follows it
    listing = world.boards.issues("b", "g")
    assert (listing.repository, listing.group.repository) == ("acme/other", "site")


def test_a_group_for_a_repository_the_board_does_not_have_is_refused(world):
    world.define("b", APP_API)
    assert kind_of(lambda: world.boards.group("b", GroupIssues(id="g", repository="web"))) == (Kind.INVALID, "REPOSITORY")
    assert kind_of(lambda: world.boards.group("b", GroupIssues(id="g", repository="Deux mots"))) == (Kind.INVALID, "REPOSITORY")
    assert not BoardStore(world.store._ledger).groups("b")


def test_a_group_whose_repository_left_the_file_is_refused_not_read_elsewhere(world):
    world.define("b", APP_API)
    world.boards.group("b", GroupIssues(id="back", repository="api"))
    world.define("b", TWO + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n')
    world.github_asked.clear()
    with pytest.raises(DomainError) as e:
        world.boards.issues("b", "back")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "REPOSITORY") and "le dépôt api n'est plus dans le board" in e.value.why
    assert world.github_asked == []
    assert world.boards.get("b").board.issues[0].repository == "api"  # the console still shows it, to be set again or removed


def test_a_group_set_again_takes_its_new_repository_and_keeps_its_place(world):
    world.define("b", APP_API)
    world.boards.group("b", GroupIssues(id="one"))
    world.boards.group("b", GroupIssues(id="two"))
    again = world.boards.group("b", GroupIssues(id="one", repository="api"))
    assert [(g.id, g.repository) for g in again.groups] == [("one", "api"), ("two", "app")]


def test_the_repositories_of_a_board_with_their_clones(world, tmp_path, monkeypatch):
    monkeypatch.setattr(clones, "origin", lambda path: pytest.fail("reading the repositories asks no origin"))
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
    ]  # the default one first, whatever its place in the file
    world.boards.clone("b", repository="api")
    world.boards.designate("b", str(tmp_path / "mine"))
    got = world.boards.repositories("b")
    assert [(r.id, r.path, r.present) for r in got] == [("app", str(tmp_path / "mine"), False), ("api", str(runtime / "b+api"), True)]


def test_the_repositories_of_a_board_that_names_none_are_the_product_or_nothing(world):
    world.define("b", TWO)
    assert [(r.id, r.repository, r.default) for r in world.boards.repositories("b")] == [("product", "acme/produit", True)]
    bare = Boards(world.store._ledger, world.sessions, world.assignments, None)  # no instance, no Product
    assert bare.repositories("b") == []
    assert kind_of(lambda: world.boards.repositories("zz")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_the_repositories_of_a_board_that_does_not_read_or_takes_a_model_are_none(world):
    world.define("b", APP_API)
    world.outdate("b", OLD)
    assert world.boards.repositories("b") == []  # what the card asks waits for its file to be repaired
    assert world.boards.repositories("poste-instance") == []  # a post's board has no repository (ADR 0051)


def test_a_failed_git_clone_of_a_connected_repository_is_refused(world):
    world.define("b", APP_API)  # acme/api is nowhere
    assert kind_of(lambda: world.boards.clone("b", repository="api")) == (Kind.REFUSED, "CLONE")


def test_a_folder_made_by_debussy_for_another_repository_is_refused_not_used(world):
    world.remote("acme/app")
    world.define("b", APP_API)
    app = world.boards.clone("b")
    subprocess.run(["git", "-C", app.path, "remote", "set-url", "origin", "https://github.com/acme/autre.git"], check=True)
    why = kind_of(lambda: world.boards.clone("b"))
    assert why == (Kind.REFUSED, "CLONE")
    with pytest.raises(DomainError) as e:
        world.boards.clone("b")
    assert "acme/autre" in e.value.why and "acme/app" in e.value.why and app.path in e.value.why
    world.define(
        "c", TWO.replace('name = "Deux"', 'name = "Deux"\nrepository = "acme/app"')
    )  # the same repository, another way of writing it
    ok = world.boards.clone("c")
    subprocess.run(["git", "-C", ok.path, "remote", "set-url", "origin", "git@github.com:Acme/App"], check=True)
    assert world.boards.clone("c").present  # ssh, no `.git`, another case: the same repository


def test_the_origin_is_not_asked_of_a_path_designated_nor_when_the_board_is_read(world, tmp_path, monkeypatch):
    asked = []
    origin = clones.origin

    def counted(path):
        asked.append(path)
        return origin(path)

    monkeypatch.setattr(clones, "origin", counted)
    world.remote("acme/app")
    world.define("b", APP_API)
    mine = tmp_path / "mine"
    subprocess.run(["git", "clone", "-q", str(world.remotes / "acme" / "app"), str(mine)], check=True)
    subprocess.run(["git", "-C", str(mine), "remote", "set-url", "origin", "https://github.com/someone/fork.git"], check=True)
    world.boards.designate("b", str(mine))
    assert world.boards.clone("b").present  # a human's clone, a fork: accepted
    assert asked == []  # a path designated is not asked
    api = world.folder.parent / "runtime" / "clones" / "b+api"  # a folder Debussy made, a clone of another repository
    api.mkdir(parents=True)
    subprocess.run(["git", "-C", str(api), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(api), "remote", "add", "origin", "https://github.com/acme/autre.git"], check=True)
    assert clones.origin(api) == "acme/autre"
    asked.clear()
    assert clones_of(world, "b")["api"].present and world.boards.workdir("b") == str(mine)  # reading says nothing of it
    assert asked == []
    assert kind_of(lambda: world.boards.clone("b", repository="api")) == (Kind.REFUSED, "CLONE")  # cloning does
    assert asked == [api]


@pytest.mark.parametrize(
    ("url", "named"),
    [
        ("https://github.com/acme/app.git", "acme/app"),
        ("https://github.com/acme/app", "acme/app"),
        ("https://user:tok@github.com/acme/app.git", "acme/app"),
        ("git@github.com:acme/app.git", "acme/app"),
        ("ssh://git@github.com/acme/app.git", "acme/app"),
        ("https://github.com/acme/app/", "acme/app"),
        ("https://github.com/acme/app.v2.git", "acme/app.v2"),
        ("/srv/remotes/acme/app", ""),
        ("https://gitlab.com/acme/app.git", ""),
        ("", ""),
    ],
)
def test_the_repository_an_origin_names_is_read_from_its_url(tmp_path, url, named):
    git = ["git", "-C", str(tmp_path)]
    subprocess.run([*git, "init", "-q"], check=True)
    if url:
        subprocess.run([*git, "remote", "add", "origin", url], check=True)
    assert clones.origin(tmp_path) == named


def test_the_origin_of_a_folder_that_is_no_clone_is_nothing(tmp_path):
    assert clones.origin(tmp_path / "absent") == ""


def test_the_origin_of_a_local_path_is_not_a_refusal(world):
    world.remote("acme/app")
    world.define("b", APP_API)
    world.boards.clone("b")
    assert world.boards.clone("b").present  # the test's remote is a path: not a GitHub address, nothing to compare


def test_designating_a_path_for_a_repository_leaves_the_default_one_alone(world, tmp_path):
    world.define("b", APP_API)
    world.boards.designate("b", str(tmp_path / "app"))
    api = world.boards.designate("b", str(tmp_path / "api"), repository="api")
    assert (api.repository, api.path, api.designated) == ("api", str(tmp_path / "api"), True)
    got = clones_of(world, "b")
    assert (got["app"].path, got["app"].designated) == (str(tmp_path / "app"), True)
    assert (got["api"].path, got["api"].designated) == (str(tmp_path / "api"), True)
    world.boards.designate("b", "", repository="api")  # undone for it alone
    got = clones_of(world, "b")
    assert (got["app"].designated, got["api"].designated) == (True, False)
    assert world.boards.designate("b", "", repository="app").designated is False  # by its id, the default's
    assert not clones_of(world, "b")["app"].designated


def test_a_path_designated_belongs_to_the_default_repository_whatever_the_file_calls_it(world, tmp_path):
    world.define("b", APP_API)
    world.boards.designate("b", str(tmp_path / "x"))
    renamed = APP_API.replace('id = "app"', 'id = "site"').replace('"acme/app"', '"acme/other"')
    world.define("b", renamed)  # another id, another repository, still the default one
    assert clones_of(world, "b")["site"].path == str(tmp_path / "x")


def test_workdir_stays_the_default_repositorys_clone(world):
    world.remote("acme/app")
    world.remote("acme/api")
    world.define("b", APP_API)
    inst = str(world.folder.parent)
    assert world.boards.workdir("b") == inst  # no clone yet: the instance's repository
    world.boards.clone("b", repository="api")
    assert world.boards.workdir("b") == inst  # a connected clone is not where the cards' sessions work
    app = world.boards.clone("b")
    assert world.boards.workdir("b") == app.path == str(world.folder.parent / "runtime" / "clones" / "b")


def test_a_clone_is_refused_when_git_fails_and_not_found_without_a_repository_or_a_place(world, tmp_path):
    world.define("b", TWO)
    assert kind_of(lambda: world.boards.clone("b")) == (Kind.REFUSED, "CLONE")  # acme/produit is nowhere
    assert not world.boards.get("b").clones[0].present
    bare = Boards(world.store._ledger, world.sessions, world.assignments, None)
    assert kind_of(lambda: bare.clone("b")) == (Kind.NOT_FOUND, "NO_REPOSITORY")  # no instance, no Product
    product_only = Boards(world.store._ledger, world.sessions, world.assignments, None, product="acme/produit")
    assert kind_of(lambda: product_only.clone("b")) == (Kind.NOT_FOUND, "NO_INSTANCE")  # nowhere to make it
    assert product_only.get("b").clones[0].path == ""
    bare.designate("b", str(tmp_path / "b"))
    assert bare.get("b").clones[0].path == str(tmp_path / "b")


def test_a_boards_clone_is_made_from_github_by_default_and_a_git_that_cannot_run_is_refused(world, monkeypatch, tmp_path):
    world.define("b", TWO)
    boards = Boards(world.store._ledger, world.sessions, world.assignments, None, product="acme/produit", clones_at=tmp_path / "clones")
    monkeypatch.setenv("PATH", "")  # no git to run
    with pytest.raises(DomainError) as e:
        boards.clone("b")
    assert e.value.code == "CLONE" and "git clone https://github.com/acme/produit.git" in e.value.why


# ---- issues: its issue groups, read on GitHub (played by the world, `gh` by a script)

BACKLOG = GroupIssues(id="backlog", label="À cadrer", milestone="v5")  # open issues assigned to @me, by default
CLOSED = GroupIssues(id="closed", state="closed", assignee="")


def grouped(world, id="b", text=TWO):
    """The board `id`, its groups set as the Director would from its configuration: `backlog` then `closed`."""
    world.define(id, text)
    world.boards.group(id, BACKLOG)
    return world.boards.group(id, CLOSED)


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
    assert [g.id for g in world.boards.list().boards[0].issues] == ["backlog", "closed"]
    assert not (world.folder / "b.toml").read_text().count("backlog")  # no part of its file: the machine's
    again = world.boards.group("b", GroupIssues(id="backlog", label="Mes issues", assignee="octocat")).groups
    assert [(g.id, g.label, g.assignee, g.milestone) for g in again] == [
        ("backlog", "Mes issues", "octocat", ""),
        ("closed", "closed", "", ""),
    ]
    assert world.define("c", TWO).issues == []
    kept = world.boards.group("b", GroupIssues(id="backlog", status="Todo")).groups[0]
    assert (kept.status, kept.criteria) == ("Todo", "ouvertes · assignées à vous (@me) · statut « Todo »")


def test_a_group_out_of_its_rules_or_on_no_board_is_refused_and_one_removed_is_gone(world):
    grouped(world)
    assert kind_of(lambda: world.boards.group("b", GroupIssues(id="b", assignee="pas un login"))) == (Kind.INVALID, "ASSIGNEE")
    assert kind_of(lambda: world.boards.group("zz", BACKLOG)) == (Kind.NOT_FOUND, "UNKNOWN")
    assert [g.id for g in world.boards.ungroup("b", "backlog").groups] == ["closed"]
    assert kind_of(lambda: world.boards.ungroup("b", "backlog")) == (Kind.NOT_FOUND, "GROUP")
    assert world.boards.issues("b").group.id == "closed"  # the first left is the default
    world.boards.edit("b", TWO.replace("Deux", "Deux bis"))
    assert [g.id for g in world.boards.get("b").board.issues] == ["closed"]  # an edited definition leaves its groups


def test_a_groups_issues_are_read_on_github_in_the_boards_repository(world):
    grouped(world)
    world.on_github["acme/produit"] = [
        Issue(
            12,
            "Le tableau",
            "https://github.com/acme/produit/issues/12",
            "Une page.",
            "open",
            ("octocat",),
            "v5",
            ("ui",),
            "2026-11-01T10:00:00Z",
            (IssueProject("Roadmap", "In progress"),),
        ),
        Issue(7, "Une autre", projects=(IssueProject("Roadmap", "Todo"), IssueProject("Autre", "Todo"), IssueProject("Hors"))),
    ]
    found = world.boards.issues("b")  # its first group, by default
    assert (found.board, found.repository, found.group.id) == ("b", "acme/produit", "backlog")
    assert world.github_asked[-1][1].milestone == "v5" and world.lock_free()
    first, second = found.issues
    assert found.statuses == ["In progress", "Todo"]  # each once, in the order met
    assert [(p.project, p.status) for p in first.projects] == [("Roadmap", "In progress")]
    assert (first.ref, first.number, first.title, first.body, first.assignees, first.milestone, first.labels) == (
        "acme/produit#12",
        12,
        "Le tableau",
        "Une page.",
        ["octocat"],
        "v5",
        ["ui"],
    )
    assert (second.ref, second.url, second.state) == ("acme/produit#7", "", "open")
    assert world.boards.issues("b", "closed").group.state == "closed"
    grouped(world, "own", TWO.replace('name = "Deux"', 'name = "Deux"\nrepository = "acme/autre"'))
    assert world.boards.issues("own").repository == "acme/autre" and world.github_asked[-1][0] == "acme/autre"


def test_issues_are_refused_for_a_group_the_board_lacks_without_a_repository_or_when_github_refuses(world):
    grouped(world)
    world.define("none", TWO)
    assert kind_of(lambda: world.boards.issues("b", "nope")) == (Kind.INVALID, "GROUP")
    with pytest.raises(DomainError) as e:
        world.boards.issues("none")
    assert e.value.code == "GROUP" and "il n'en a aucun : réglez-les dans sa configuration" in e.value.why
    assert kind_of(lambda: world.boards.issues("zz")) == (Kind.NOT_FOUND, "UNKNOWN")
    bare = Boards(world.store._ledger, world.sessions, world.assignments, None, github=world._github)
    assert kind_of(lambda: bare.issues("b")) == (Kind.NOT_FOUND, "NO_REPOSITORY")  # no instance, no Product
    world.github_down = "gh auth login"
    assert kind_of(lambda: world.boards.issues("b")) == (Kind.REFUSED, "GITHUB")


def fake_gh(tmp_path, said="[]", code=0, err=""):
    """A `gh` that writes the arguments it was given, one a line, says `said` (and `err` on its errors) and exits `code`."""
    (tmp_path / "said").write_text(said)
    (tmp_path / "err").write_text(err)
    gh = tmp_path / "gh"
    gh.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{tmp_path}/args"\ncat "{tmp_path}/said"\ncat "{tmp_path}/err" >&2\nexit {code}\n')
    gh.chmod(0o755)
    return str(gh)


def test_gh_is_asked_for_a_groups_issues_and_what_it_says_is_read(tmp_path):
    said = (
        '[{"number": 12, "title": " Le tableau ", "body": "Une page.", "url": "https://github.com/acme/app/issues/12", "state": "OPEN",'
        ' "assignees": [{"login": "octocat"}, {"name": "sans login"}], "milestone": {"title": "v5"}, "labels": [{"name": "ui"}],'
        ' "updatedAt": "2026-11-01T10:00:00Z",'
        ' "projectItems": [{"status": {"name": "In progress"}, "title": "Roadmap"}, {"status": null, "title": "Autre"}, "odd"]},'
        ' {"number": 3, "milestone": null, "labels": "odd"}, {"title": "sans numéro"}]'
    )
    gh = Gh(fake_gh(tmp_path, said))
    first, second = gh.issues("acme/app", IssueGroup("b", "b", "all", "@me", "v5"))
    assert first == Issue(
        12,
        "Le tableau",
        "https://github.com/acme/app/issues/12",
        "Une page.",
        "open",
        ("octocat",),
        "v5",
        ("ui",),
        "2026-11-01T10:00:00Z",
        (IssueProject("Roadmap", "In progress"), IssueProject("Autre")),
    )
    assert second == Issue(3, "")
    args = (tmp_path / "args").read_text().splitlines()
    assert args[:8] == ["issue", "list", "--repo", "acme/app", "--state", "all", "--limit", "100"]
    assert (
        args[-4:] == ["--assignee", "@me", "--milestone", "v5"]
        and "number,title,body,url,state,assignees,milestone,labels,updatedAt,projectItems" in args
    )
    gh.issues("acme/app", IssueGroup("b", "b"))
    assert "--assignee" not in (tmp_path / "args").read_text() and Gh(fake_gh(tmp_path, "")).issues("a/b", IssueGroup("b", "b")) == ()


def test_a_gh_that_fails_is_refused_with_what_it_said_and_one_that_cannot_run_is_not_found(tmp_path):
    group = IssueGroup("b", "b")
    with pytest.raises(DomainError) as e:
        Gh(fake_gh(tmp_path, code=1, err="To get started with GitHub CLI, please run:  gh auth login\n")).issues("acme/app", group)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "GITHUB")
    assert e.value.why == "gh issue list --repo acme/app : To get started with GitHub CLI, please run:  gh auth login"
    with pytest.raises(DomainError) as e:
        Gh(fake_gh(tmp_path, said="", code=4)).issues("acme/app", group)
    assert e.value.why.endswith(": code 4")
    with pytest.raises(DomainError) as e:
        Gh(fake_gh(tmp_path, said="pas du json")).issues("acme/app", group)
    assert (e.value.kind, e.value.why) == (Kind.REFUSED, "gh issue list --repo acme/app : une réponse illisible")
    with pytest.raises(DomainError) as e:
        Gh(str(tmp_path / "nowhere")).issues("acme/app", group)
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "GITHUB")


def test_a_pull_request_of_github_is_told_from_any_other_address(world):
    assert world.boards.is_pull("https://github.com/acme/app/pull/12/files")
    assert not any(
        world.boards.is_pull(u)
        for u in ("https://github.com/acme/app/issues/12", "https://gitlab.com/a/b/pull/1", "http://github.com/a/b/pull/1")
    )


def test_gh_is_asked_for_the_state_of_a_pull_request_and_what_it_says_is_read(tmp_path):
    url = "https://github.com/acme/app/pull/12"
    gh = Gh(fake_gh(tmp_path, '{"state": "MERGED", "title": " Le tableau "}'))
    assert gh.pull(url) == Pull("merged", "Le tableau")
    assert (tmp_path / "args").read_text().splitlines() == ["pr", "view", url, "--json", "state,title"]
    assert Gh(fake_gh(tmp_path, '{"state": "CLOSED"}')).pull(url + "/files") == Pull("closed", "")
    assert Gh(fake_gh(tmp_path, '{"state": "OPEN", "title": "t"}')).pull(url) == Pull("open", "t")
    assert Gh(fake_gh(tmp_path, '{"state": "DRAFT"}')).pull(url) is None and Gh(fake_gh(tmp_path, "[]")).pull(url) is None


def test_gh_is_not_asked_about_an_address_that_is_not_a_pull_request_of_github(tmp_path):
    gh = Gh(fake_gh(tmp_path, '{"state": "OPEN"}'))
    for url in ["https://example.org/a/b/pull/1", "https://github.com/acme/app/issues/1", "http://github.com/a/b/pull/1", "-h"]:
        assert gh.pull(url) is None
    assert not (tmp_path / "args").exists()


def test_a_gh_that_fails_on_a_pull_request_is_refused_and_the_board_says_nothing_of_it(world, tmp_path):
    url = "https://github.com/acme/app/pull/12"
    with pytest.raises(DomainError) as e:
        Gh(fake_gh(tmp_path, said="pas du json")).pull(url)
    assert (e.value.kind, e.value.why) == (Kind.REFUSED, f"gh pr view {url} : une réponse illisible")
    with pytest.raises(DomainError):
        Gh(str(tmp_path / "nowhere")).pull(url)
    world.on_pulls[url] = Pull("open", "t")
    assert world.boards.pull(url) == Pull("open", "t")
    world.github_down = "gh auth login"
    assert world.boards.pull(url) is None  # a state GitHub cannot give is no error: a link without a state


def test_wire_reads_issues_with_the_gh_debussy_gh_names(world, tmp_path):
    inst = Instance(folder=tmp_path, id="i", name="Inst", version="0.1.0", product="acme/inst")
    gh = fake_gh(tmp_path, '[{"number": 1, "title": "Un"}]')
    boards = wire(
        open_ledger(":memory:"),
        Settings(home=None, runtime=tmp_path / "r", instance=inst, env={"DEBUSSY_GH": gh}),
        world.sessions,
        world.assignments,
        cards=commands_on_board,
    )
    (tmp_path / "boards").mkdir()
    (tmp_path / "boards" / "b.toml").write_text(TWO)
    boards.sync()
    boards.group("b", BACKLOG)
    assert [i.ref for i in boards.issues("b").issues] == ["acme/inst#1"]
    bare = wire(
        open_ledger(":memory:"),
        Settings(home=None, runtime=tmp_path / "r", env={"DEBUSSY_GH": gh}),
        world.sessions,
        world.assignments,
        cards=commands_on_board,
    )
    assert kind_of(lambda: bare.issues("b")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_the_master_is_told_the_boards_issue_groups_and_how_to_arm_a_card(world):
    grouped(world)
    world.boards.tell("b", "Quoi de neuf ?")
    first = world.sessions.get("master-b").messages[0].body
    assert "- `backlog` À cadrer : ouvertes · assignées à vous (@me) · milestone « v5 »" in first
    assert "debussy card arm --board b --group <groupe> --issue N" in first


# ---- capacity: how many cards work at once, a setting of the machine kept by the ledger


def test_a_boards_capacity_is_set_in_the_ledger_shown_by_the_board_and_zero_lifts_it(world):
    world.define("b", TWO)
    assert world.boards.get("b").board.capacity == 0 and world.boards.capacity("b") == 0  # no limit by default
    assert world.boards.set_capacity("b", SetCapacity(value=3)).capacity == 3
    assert world.boards.capacity("b") == 3
    assert world.boards.get("b").board.capacity == 3 and world.boards.list().boards[0].capacity == 3
    assert world.boards.edit("b", TWO.replace("Deux", "Deux bis")).capacity == 3  # an edited definition leaves it
    assert not (world.folder / "b.toml").read_text().count("capacity")  # no part of its file: the machine's
    assert world.boards.set_capacity("b", SetCapacity(value=0)).capacity == 0
    assert world.boards.capacity("b") == 0


def test_a_capacity_out_of_its_rules_or_on_no_board_is_refused(world):
    world.define("b", TWO)
    for value in (-1, CAPACITY_MAX + 1):  # a request malformed is refused before the brick (the edges make it a 422)
        with pytest.raises(ValidationError):
            SetCapacity(value=value)
    assert kind_of(lambda: world.boards.set_capacity("zz", SetCapacity(value=2))) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: world.boards.capacity("zz")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert world.boards.capacity("b") == 0


# ---- pause: the board holds back what is new (ADR 0048), a flag of the machine kept beside its capacity


def test_a_board_is_paused_and_resumed_without_touching_its_capacity_nor_its_states(world):
    world.define("b", TWO)
    assert world.boards.paused("b") is False and world.boards.get("b").board.paused is False  # running by default
    world.boards.set_capacity("b", SetCapacity(value=3))
    done = world.boards.set_pause("b", SetPause(paused=True))
    assert (done.board, done.state, done.paused) == ("b", "", True)
    assert world.boards.paused("b") is True
    assert world.boards.get("b").board.paused and world.boards.list().boards[0].paused
    assert (world.boards.capacity("b"), world.boards.state_pause("b")) == (3, {})
    world.boards.set_capacity("b", SetCapacity(value=0))  # lifting the limit is not lifting the pause
    assert world.boards.paused("b") is True
    assert world.boards.set_pause("b", SetPause(paused=False)).paused is False
    assert world.boards.paused("b") is False and world.boards.get("b").board.paused is False


def test_the_pause_of_a_state_is_apart_from_the_pause_of_the_board(world):
    world.define("b", TWO)
    state = world.boards.get("b").board.start
    world.boards.set_pause("b", SetPause(state=state, paused=True))
    assert world.boards.paused("b") is False and world.boards.state_pause("b").keys() == {state}
    world.boards.set_pause("b", SetPause(paused=True))
    world.boards.set_pause("b", SetPause(paused=False))
    assert world.boards.state_pause("b").keys() == {state}  # the state is still paused


def test_pausing_a_paused_board_keeps_its_first_time(tmp_path):
    store = BoardStore(open_ledger(tmp_path / "p.sqlite"))
    assert store.board_paused("b") == ""
    store.set_board_pause("b", "2026-11-01T10:00:00Z")
    store.set_board_pause("b", "2026-11-02T10:00:00Z")
    assert store.board_paused("b") == "2026-11-01T10:00:00Z"
    store.set_board_pause("b", "")
    assert store.board_paused("b") == ""


def test_the_pause_of_a_board_no_one_has_is_refused(world):
    assert kind_of(lambda: world.boards.set_pause("zz", SetPause(paused=True))) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: world.boards.paused("zz")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_an_unreadable_board_still_says_it_is_paused(world):
    world.define("b", TWO)
    world.boards.set_pause("b", SetPause(paused=True))
    world.outdate("b", OLD)
    view = world.boards.get("b").board
    assert view.problem and view.paused


def test_a_ledger_before_the_pause_gets_its_table_and_its_boards_run(tmp_path):
    path = tmp_path / "d.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(board_brick.SCHEMA_V9)])
    assert not old.db.execute("SELECT 1 FROM sqlite_master WHERE name='board_pause'").fetchall()
    del old
    ledger = open_ledger(path)
    assert ledger.version == len(MIGRATIONS)
    assert BoardStore(ledger).board_paused("any") == ""


def _ledger_before_the_repository_clones(path):
    """A real ledger as it was before `board_repository_clones`, with two boards: `a` has a path designated for its clone and an issue
    group, `b` has neither; and `board_clones` rows for boards that are no board's (a path is designated before the board exists)."""
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(board_brick.SCHEMA_V12)])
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
    ledger = open_ledger(path)
    assert ledger.version == len(MIGRATIONS)
    assert _rows(ledger, "SELECT board, repository, path FROM board_repository_clones ORDER BY board") == [
        ("a", "", "/srv/a"),
        ("later", "", "/srv/later"),
    ]
    assert _rows(ledger, "SELECT board, path FROM board_clones ORDER BY board") == [
        ("a", "/srv/a"),
        ("later", "/srv/later"),
    ]  # left as it was
    world.remote("acme/produit")
    asked = []

    def github(repo, group):
        asked.append((repo, group.id))
        return ()

    boards = Boards(
        ledger,
        world.sessions,
        world.assignments,
        None,
        product="acme/produit",
        clones_at=tmp_path / "runtime" / "clones",
        remote=lambda repo: str(world.remotes / repo),
        github=github,
    )
    a, b = boards.get("a"), boards.get("b")
    assert (a.clones[0].path, a.clones[0].designated) == ("/srv/a", True)
    assert (b.clones[0].path, b.clones[0].designated) == (str(tmp_path / "runtime" / "clones" / "b"), False)
    assert [g.id for g in a.board.issues] == ["ouvertes"]
    assert boards.issues("a").repository == "acme/produit" and asked == [("acme/produit", "ouvertes")]
    assert boards.designate("b", "").designated is False
    cloned = boards.clone("b")  # made where it was going to be, the default repository's folder
    assert cloned.present and (tmp_path / "runtime" / "clones" / "b" / ".git").is_dir()
    assert BoardStore(ledger).clone("later") == "/srv/later"  # designated before its board existed: still there for it


def test_opening_the_migrated_ledger_again_changes_nothing(tmp_path):
    path = tmp_path / "d.sqlite"
    _ledger_before_the_repository_clones(path)
    tables = "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    once = open_ledger(path)
    first = [(_rows(once, f"SELECT * FROM {t}")) for t in ("board_repository_clones", "board_clones", "board_issue_groups", "boards")]
    shape, version = _rows(once, tables), once.version
    del once
    twice = open_ledger(path)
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
        Ledger(path, broken)
    after = Ledger(path, MIGRATIONS[:before])
    assert after.version == before
    assert not _rows(after, "SELECT 1 FROM sqlite_master WHERE name='board_repository_clones'")
    assert _rows(after, "SELECT board, path FROM board_clones ORDER BY board") == [("a", "/srv/a"), ("later", "/srv/later")]


GROUP_FIELDS = "SELECT board, id, label, state, assignee, milestone, status FROM board_issue_groups ORDER BY board, rowid"


def _ledger_before_the_groups_name_a_repository(path):
    """A real ledger as it was before `board_issue_groups.repository`: two boards, `a` with two groups (one with every filter) and `b`
    with one."""
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(board_brick.SCHEMA_V13)])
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
    ledger = open_ledger(path)
    assert ledger.version == len(MIGRATIONS)
    assert [tuple(r) for r in ledger.db.execute(GROUP_FIELDS).fetchall()] == before  # every filter intact
    assert _rows(ledger, "SELECT board, id, repository FROM board_issue_groups ORDER BY board, rowid") == [
        ("a", "tout", ""),
        ("a", "ouvertes", ""),
        ("b", "ouvertes", ""),
    ]
    asked = []

    def github(repo, group):
        asked.append((repo, group))
        return ()

    boards = Boards(ledger, world.sessions, world.assignments, None, product="acme/produit", github=github)
    full = boards.issues("a", "tout")
    assert (full.repository, full.group.state, full.group.assignee, full.group.milestone, full.group.status) == (
        "acme/produit",
        "closed",
        "octocat",
        "v5",
        "In progress",
    )
    assert asked[0][0] == "acme/produit" and asked[0][1].milestone == "v5"
    assert boards.issues("b").repository == "acme/produit" and boards.issues("a").group.id == "tout"  # the first is the default group


def test_opening_the_ledger_whose_groups_were_migrated_again_changes_nothing(tmp_path):
    path = tmp_path / "d.sqlite"
    _ledger_before_the_groups_name_a_repository(path)
    once = open_ledger(path)
    tables = ("board_issue_groups", "board_repository_clones", "boards")
    first = [_rows(once, f"SELECT * FROM {t}") for t in tables]
    shape, version = _rows(once, "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"), once.version
    del once
    twice = open_ledger(path)
    assert (twice.version, _rows(twice, "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")) == (version, shape)
    assert [_rows(twice, f"SELECT * FROM {t}") for t in tables] == first


def test_a_failing_group_repository_migration_leaves_the_file_at_the_version_before(tmp_path):
    path = tmp_path / "d.sqlite"
    before = MIGRATIONS.index(board_brick.SCHEMA_V13)
    _ledger_before_the_groups_name_a_repository(path)
    with pytest.raises(sqlite3.Error):
        Ledger(path, (*MIGRATIONS[:before], board_brick.SCHEMA_V13 + " BOGUS;"))
    after = Ledger(path, MIGRATIONS[:before])
    assert after.version == before
    assert [r[1] for r in after.db.execute("PRAGMA table_info(board_issue_groups)").fetchall()] == [
        "board", "id", "label", "state", "assignee", "milestone", "status",
    ]  # fmt: skip
    assert len(_rows(after, GROUP_FIELDS)) == 3


def test_a_board_without_a_type_takes_no_card_and_its_master_is_asked_for_one(world):
    world.define("nu", '[board]\nname = "Nu"\n[[states]]\nid = "todo"\n')
    assert kind_of(lambda: world.boards.rules("nu").cards.type()) == (Kind.REFUSED, "NO_TYPE")
    told = world.boards.ask_type("nu", NewType(id=" analyse ", label="Analyse", brief="Une question."))
    assert (told.outcome, told.name) == ("started", "master-nu")
    assert (
        "Le Directeur demande un type de carte pour ce board : `analyse` (« Analyse »)" in world.sessions.get("master-nu").messages[0].body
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
    cards = world.boards.rules("b").cards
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


def test_files_go_to_the_master_and_a_message_may_be_only_files(world):
    from debussy.session import Attachment

    world.define("b", TWO)
    told = world.boards.tell("b", "", files=[Attachment(name="n.txt", data=b"notes")])
    [view] = world.sessions.get(told.session).messages[-1].files
    assert view.kind == "text" and world.sessions.attachment(told.session, view.name).read_bytes() == b"notes"


# ---- the workflow of a definition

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
    assert w.states[2].needs == ["un artefact « Le diff »"] and w.states[0].label == "À faire"
    assert w.states[3].types == ["idea", "fix"] and w.states[2].types == ["fix"]  # `idea` does not go through review


def test_the_edges_of_a_graph_name_the_types_that_take_them_and_the_ones_that_go_back(world):
    w = world.boards.check(FLOW).workflow
    edges = {(e.source, e.target): (e.types, e.back) for e in w.edges}
    assert edges[("todo", "doing")] == (["idea", "fix"], False)
    assert edges[("review", "doing")] == (["fix"], True)  # back: review is declared after doing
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
        ("open", "work", ["fix", "idea"], False),  # todo → doing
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
    assert w.flat  # a stage per state: nothing to group
    assert [(e.source, e.target, e.types, e.back) for e in w.stage_edges] == [(e.source, e.target, e.types, e.back) for e in w.edges]


def test_the_lines_of_states_are_not_claimed_when_the_text_has_a_header_that_is_not_one(world):
    text = '[board]\nname = "I"\ndescription = """\n[[states]]\n"""\n[[states]]\nid = "a"\n'
    assert [s.line for s in world.boards.check(text).workflow.states] == [0]


def test_a_board_whose_columns_hold_one_state_each_is_flat_whatever_their_names(world):
    one = '[[columns]]\nid = "x"\nlabel = "X"\nstates = ["todo"]\n[[columns]]\nid = "y"\nstates = ["doing", "review"]\n'
    two = (
        one.replace('["doing", "review"]', '["doing"]')
        + '[[columns]]\nid = "z"\nstates = ["review"]\n[[columns]]\nid = "w"\nstates = ["done", "dropped"]\n'
    )
    assert not world.boards.check(FLOW + one + '[[columns]]\nid = "w"\nstates = ["done", "dropped"]\n').workflow.flat
    assert not world.boards.check(FLOW + two).workflow.flat  # "w" holds two
    solo = FLOW + "".join(f'[[columns]]\nid = "c-{s}"\nstates = ["{s}"]\n' for s in ("todo", "doing", "review", "done", "dropped"))
    assert world.boards.check(solo).workflow.flat


# ---- the master's relief (ADR 0042, D5): at its threshold, its post passes the hand


def _full(world, key, result):
    """The last run of the session `key` ends, its context at 80 % of 200 000 tokens, saying `result`."""
    run = world.sessions.get(key).runs[-1].id
    world.agent.usage(run, used=160_000, window=200_000)
    world.agent.finish(run, result=result)
    world.sessions.sweep()


def test_a_master_past_its_threshold_is_relieved_its_handover_in_the_board_s_journal_its_agent_drawn_again(world):
    agents = '[agents.ravel]\nfunction = "board-master"\n[agents.messiaen]\nfunction = "board-master"\n'
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nmaster = { ravel = 1, messiaen = 1 }\n') + agents)
    world.chance = lambda ids, weights: "ravel"
    first = world.boards.tell("b", "Bonjour.")
    _full(world, first.session, "Deux cartes attendent le Directeur.")
    world.chance = lambda ids, weights: "messiaen"
    second = world.boards.tell("b", "Et ensuite ?")

    talks = world.boards.get("b").conversations
    assert [(a.name, a.role, a.archived) for a in talks] == [("master-b", "messiaen", False), ("master-b", "ravel", True)]
    assert world.boards.get("b").master.id == second.session != first.session
    handover = [x for x in world.boards.get("b").journal if x.kind == "handover"]
    assert [(x.actor, x.text) for x in handover] == [(first.session, "master-b : Deux cartes attendent le Directeur.")]
    prompt = world.agent.launches[-1][0].prompt
    assert "Deux cartes attendent le Directeur." in prompt and prompt.endswith("Et ensuite ?")
    assert "relevée" in world.sessions.get(first.session).session.archived_reason


def test_below_its_threshold_the_master_is_told_as_before(world):
    world.define("b", TWO)
    first = world.boards.tell("b", "Bonjour.")
    run = world.sessions.get(first.session).runs[-1].id
    world.agent.usage(run, used=100_000, window=200_000)
    world.agent.finish(run)
    world.sessions.sweep()
    assert world.boards.tell("b", "Et ensuite ?").session == first.session
    assert not [x for x in world.boards.get("b").journal if x.kind == "handover"]


def test_what_waited_on_a_full_master_is_handed_to_its_relief_by_the_pass(world):
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nmaster = { agents = "board-master", threshold = 50 }\n'))
    first = world.boards.tell("b", "Bonjour.")
    world.boards.tell("b", "Et la carte 3 ?")  # queued while it runs
    run = world.sessions.get(first.session).runs[-1].id
    world.agent.usage(run, used=110_000, window=200_000)  # 55 %: under the instance's 70, past its post's 50
    world.agent.finish(run, result="Fait.")
    world.debussy.sweep()

    d = world.boards.get("b")
    assert d.master.id != first.session and [a.archived for a in d.conversations] == [False, True]
    assert world.agent.launches[-1][0].prompt.endswith("Et la carte 3 ?")
    assert [x.text for x in d.journal if x.kind == "handover"] == ["master-b : Fait."]


def test_the_masters_brief_asks_it_to_title_its_conversation(world):
    world.define("b", TWO)
    world.boards.tell("b", "Bonjour.")
    brief = world.sessions.get("master-b").messages[0].body
    assert 'debussy session annotate --title "' in brief and "retitre" in brief.lower()


def test_a_relief_keeps_the_title_the_master_gave_its_conversation(world):
    world.define("b", TWO)
    first = world.boards.tell("b", "Bonjour.")
    world.sessions.annotate(first.session, "Les cartes bloquées", Caller("session", first.session))
    _full(world, first.session, "Fait.")
    second = world.boards.tell("b", "Et ensuite ?")
    assert second.session != first.session
    assert world.sessions.get(second.session).session.title == "Les cartes bloquées"
    assert world.boards.get("b").conversations[0].current.title == "Les cartes bloquées"


def test_a_relief_of_an_untitled_conversation_keeps_the_default_title(world):
    world.define("b", TWO)
    first = world.boards.tell("b", "Bonjour.")
    _full(world, first.session, "Fait.")
    second = world.boards.tell("b", "Et ensuite ?")
    assert world.sessions.get(second.session).session.title == "Master du board Deux"


def test_a_master_titles_its_own_conversation_and_not_another(world):
    world.define("b", TWO)
    one = world.boards.tell("b", "Un.")
    two = world.boards.tell("b", "Deux.", new=True)
    me = Caller("session", one.session)
    assert world.sessions.annotate(one.session, "Mon sujet", me).title == "Mon sujet"
    assert kind_of(lambda: world.sessions.annotate(two.session, "Pas le mien", me)) == (Kind.REFUSED, "NOT_YOURS")


def test_the_workflow_and_a_card_type_are_read_from_the_active_definition(world):
    world.define("auto", GATED)
    w = world.boards.workflow("auto")
    assert w.board == "auto" and w.text.startswith("## Le board « Auto » (`auto`)") and "- `work` work : framing → build" in w.text
    g = world.boards.card_type("auto")
    assert (g.board, g.type) == ("auto", "work") and "## Le type de carte « work » (`work`)" in g.text and "Verdict de cadrage" in g.text
    assert world.boards.card_type("auto", "work") == g
    assert kind_of(lambda: world.boards.card_type("auto", "nope")) == (Kind.NOT_FOUND, "TYPE")
    assert kind_of(lambda: world.boards.workflow("z")) == (Kind.NOT_FOUND, "UNKNOWN")
    world.define("plain", TWO)
    assert kind_of(lambda: world.boards.card_type("plain")) == (Kind.NOT_FOUND, "TYPE")  # TWO declares no card type


# ---- groups and the self board (card 38)

SELF = TWO.replace('name = "Deux"', 'name = "Deux"\nself = true')


def mine(world, **page):
    """The boards listed, but the post boards the pass makes of its own (`poste-…`): their place is the unnamed group's end."""
    return [b for b in world.boards.list(**page).boards if not b.id.startswith("poste-")]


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
    assert world.define("a", SELF).is_self is True
    assert world.define("b", TWO).is_self is False
    assert [b.is_self for b in mine(world)] == [True, False]


def test_self_must_be_true_or_false(world):
    assert kind_of(lambda: world.boards.check(TWO.replace('name = "Deux"', 'name = "Deux"\nself = "oui"')))[0] == Kind.INVALID


def test_a_second_self_board_is_refused_naming_both(world):
    world.define("a", SELF)
    world.define("b", TWO)
    with pytest.raises(DomainError) as e:
        world.boards.edit("b", SELF)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "SELF") and "a" in e.value.why and "b" in e.value.why
    assert world.boards.get("b").definition == TWO
    assert world.boards.edit("a", SELF.replace("Deux", "Un")).name == "Un"  # the self board edits itself freely


def test_a_second_self_file_is_left_aside_by_the_pass_and_says_why(world):
    world.define("a", SELF)
    (world.folder / "b.toml").write_text(SELF)
    world.boards.sync()  # the pass leaves it unregistered
    assert ordered(world) == ["a"]
    assert [u.id for u in world.boards.list().unloaded] == ["b"] and "a" in world.boards.list().unloaded[0].problem


def test_a_board_that_was_self_may_stop_being_so_for_another(world):
    world.define("a", SELF)
    world.boards.edit("a", TWO)
    assert world.boards.edit("a", SELF).is_self


def test_wire_reads_the_groups_of_the_instances_file_at_each_ask_and_none_while_it_does_not_read(world, tmp_path):
    inst = Instance(folder=tmp_path, id="i", name="Inst", version="0.1.0")
    boards = wire(
        open_ledger(":memory:"),
        Settings(home=None, runtime=tmp_path / "r", instance=inst),
        world.sessions,
        world.assignments,
        cards=commands_on_board,
    )
    (tmp_path / "boards").mkdir()
    for id in ("a", "b"):
        (tmp_path / "boards" / f"{id}.toml").write_text(TWO)
    boards.sync()
    head = '[instance]\nid = "i"\nname = "Inst"\nversion = "0.1.0"\n'
    (tmp_path / "debussy.toml").write_text(head + '[[groups]]\nname = "G"\nboards = ["b"]\n')
    assert [(b.id, b.group) for b in boards.list().boards if b.id in "ab"] == [("b", "G"), ("a", "")]  # no restart
    (tmp_path / "debussy.toml").write_text(head + "[[groups]]\nboards = 3\n")
    assert [(b.id, b.group) for b in boards.list().boards if b.id in "ab"] == [("a", ""), ("b", "")]
