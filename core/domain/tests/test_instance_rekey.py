"""The step that gives the boards and the agents their emitted ids, past the ledger (ADR 0076, PR 5b; `Keeper.rekey`): on a test instance, the files
are renamed and translated with their comments as they were, `debussy.toml` too, the sessions that keep an old id are archived (not the card
handlers'), the runtime's folders follow, `rekey.md` says what it did and what it did not touch, and a second pass changes nothing."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.instance import rekey
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings

BOARDS = {"livraison": "b4n8vz", "poste-master-livraison": "c5q7wm"}
AGENTS = {"ravel": "k7m2qx", "satie": "p3d9ra", "archivist": "w2x4yz", "ghost": "r8s6tq"}

TOML = """# L'instance de démonstration.
[instance]
id = "demo"
name = "Démo"
version = "0.1.0"
steward = { ravel = 2, satie = 1 }  # ravel d'abord

[priority]
boards = ["livraison", "poste-master-livraison"]

[[groups]]
name = "Livrer"
boards = ["livraison"]  # livraison

[archive]
agent = "satie"
after = "7d"
"""

BOARD = """# livraison : ravel le tient.
[board]
name = "Livraison"
steward = { ravel = 2 }  # ravel
[[types]]
id = "carte"
handler = { agents = "satie", brief = "ravel, sur livraison" }
[[states]]
id = "todo"
"""

POSTE = '[board]\nmodel = "poste"\nname = "Requêtes"\nfor = "steward:livraison"\n'


@pytest.fixture
def instance_(world, tmp_path):
    here = world.folder.parent
    world.registry.lenient = False  # the files are those of an instance not migrated yet: words that nothing emitted
    (here / FILE).write_text(TOML)
    (here / "CLAUDE.md").write_text("Le board livraison est tenu par ravel.\nRien ici.\n")
    (here / "agents").mkdir()
    for name in ("ravel", "satie", "archivist"):
        (here / "agents" / f"{name}.toml").write_text(f'[persona]\nname = "{name}"\npersonality = "Parle à ravel."\n')
    (here / "agents" / "idle.toml").write_text('[persona]\nname = "idle"\n')
    world.folder.mkdir(parents=True, exist_ok=True)
    (world.folder / "livraison.toml").write_text(BOARD)
    (world.folder / "poste-master-livraison.toml").write_text(POSTE)
    state = tmp_path / "state"
    (state / "documents").mkdir(parents=True)
    (state / "documents" / "ravel.jsonl").write_text('{"at": "x"}\n')
    world.registry.adopt([*BOARDS.values()], "board")
    world.registry.adopt([*AGENTS.values()], "agent")
    world.ledger.db.executemany(
        "INSERT INTO id_rekey (kind, old, new) VALUES (?, ?, ?)",
        [("board", o, n) for o, n in BOARDS.items()] + [("agent", o, n) for o, n in AGENTS.items()],
    )
    return world.keeper(Settings(home=None, runtime=state, instance=read(here))), here, state


def talk(world, name, owner, thread):
    world.assignments.tell(AssignmentTell(name=name, text="bonjour", birth=Birth(role="ravel", owner=owner, thread=thread)))


def test_a_debussy_toml_that_still_says_the_former_key_is_translated_all_the_same():
    assert rekey.translated('[instance]\nmaster = "ravel"  # read for a version (ADR 0074)\n', BOARDS, AGENTS) == (
        '[instance]\nmaster = "k7m2qx"  # read for a version (ADR 0074)\n'
    )


def test_the_step_rewrites_the_files_and_keeps_their_comments(world, instance_):
    keeper, here, _state = instance_
    done = keeper.rekey()
    assert (done.boards, done.agents, done.restart) == (2, 4, True)  # ravel, satie, archivist and idle (an id emitted)
    assert {p.stem for p in (here / "agents").glob("*.toml")} >= {"k7m2qx", "p3d9ra", "w2x4yz"}
    assert (here / "agents" / "w2x4yz.toml").read_text().startswith('template = "archivist"\n[persona]')
    board = (world.folder / "b4n8vz.toml").read_text()
    assert board == BOARD.replace("ravel = 2", "k7m2qx = 2").replace('agents = "satie"', 'agents = "p3d9ra"')
    assert (world.folder / "c5q7wm.toml").read_text() == POSTE.replace("steward:livraison", "steward:b4n8vz")
    assert (here / FILE).read_text() == (
        TOML.replace("ravel = 2, satie = 1", "k7m2qx = 2, p3d9ra = 1")
        .replace('["livraison", "poste-master-livraison"]', '["b4n8vz", "c5q7wm"]')
        .replace('boards = ["livraison"]', 'boards = ["b4n8vz"]')
        .replace('agent = "satie"', 'agent = "p3d9ra"')
    )
    assert (here / "CLAUDE.md").read_text() == "Le board livraison est tenu par ravel.\nRien ici.\n"  # free text is never rewritten


def test_the_brief_is_not_touched_and_the_report_says_where_an_old_id_is_still_written(world, instance_):
    keeper, _here, state = instance_
    keeper.rekey()
    assert 'brief = "ravel, sur livraison"' in (world.folder / "b4n8vz.toml").read_text()
    report = (state / "rekey.md").read_text()
    assert "- `livraison` → `b4n8vz`" in report and "- `ravel` → `k7m2qx`" in report and "- `ghost` → `r8s6tq`" in report
    assert "CLAUDE.md:1: livraison → b4n8vz" in report and "CLAUDE.md:1: ravel → k7m2qx" in report
    assert "boards/b4n8vz.toml:1: livraison → b4n8vz" in report and "boards/b4n8vz.toml:7: ravel → k7m2qx" in report
    assert "agents/k7m2qx.toml:3: ravel → k7m2qx" in report and "template = " not in report.split("## Mentions")[1]
    assert "documents/ravel.jsonl → documents/k7m2qx.jsonl" in report and (state / "documents" / "k7m2qx.jsonl").is_file()
    assert not (state / "documents" / "ravel.jsonl").exists()


def test_the_sessions_that_keep_an_old_id_are_archived_but_not_the_card_handlers(world, instance_):
    keeper, _, _ = instance_
    world.registry.lenient = True  # the sessions are born of agents the ledger knows by their old ids
    talk(world, "steward", "board:livraison", "steward")
    talk(world, "stage", "board:livraison", "stage:todo")
    talk(world, "talk", "director", "talk")
    talk(world, "handler", "card:1", "")
    world.registry.lenient = False
    done = keeper.rekey()
    assert done.archived == 3
    assert {a.name for a in world.assignments.list(archived=False).assignments} == {"handler"}


def test_the_step_runs_only_while_the_ledger_holds_the_correspondence_and_empties_it(world, instance_):
    keeper, here, state = instance_
    keeper.rekey()
    assert world.registry.rekeyed() == {}
    files = {p: p.read_text() for p in [*here.rglob("*.toml"), here / "CLAUDE.md", state / "rekey.md"]}
    again = keeper.rekey()
    assert (again.boards, again.agents, again.archived, again.restart) == (0, 0, 0, False)
    assert {p: p.read_text() for p in files} == files


def test_a_step_that_stopped_is_done_again_whole_and_changes_nothing_more(world, instance_):
    keeper, here, state = instance_
    keeper.rekey()
    world.ledger.db.executemany(  # the ledger still holds the correspondence: the step stopped before it emptied it
        "INSERT INTO id_rekey (kind, old, new) VALUES (?, ?, ?)",
        [("board", o, n) for o, n in BOARDS.items()] + [("agent", o, n) for o, n in AGENTS.items()],
    )
    files = {p: p.read_text() for p in [*here.rglob("*.toml"), *(state / "documents").glob("*")]}
    keeper.rekey()
    assert {p: p.read_text() for p in files} == files


def test_without_the_registry_there_is_nothing_to_do(world, tmp_path):
    here = world.folder.parent
    (here / FILE).write_text(TOML)
    bare = world.keeper(Settings(home=None, runtime=tmp_path / "state", instance=read(here))).rekey()
    assert bare.model_dump() == {"boards": 0, "agents": 0, "archived": 0, "folders": 0, "mentions": 0, "restart": False}


def test_the_texts_are_read_for_old_ids_as_words(tmp_path):
    (tmp_path / "CLAUDE.md").write_text("ravelin, sur-ravel, ravel.\n")
    assert rekey.mentions(tmp_path, {}, {"ravel": "k7m2qx"}) == ["CLAUDE.md:1: ravel → k7m2qx"]
    assert rekey.mentions(tmp_path, {}, {}) == []
