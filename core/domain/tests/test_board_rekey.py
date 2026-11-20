"""The boards' files under emitted ids (ADR 0076, PR 5b): `grammar.translated` rewrites the ids a file cites and nothing else, and `Boards.rekey`
renames each `boards/<old>.toml`, translates what the files cite, and designates the clone a board had at its old place."""

from debussy.board import grammar, poste

AGENTS = {"ravel": "k7m2qx", "satie": "p3d9ra"}
BOARDS = {"livraison": "b4n8vz", "poste-master-livraison": "c5q7wm"}

FILE = """# Le board de livraison : ravel le tient.
[board]
name = "Livraison"
steward = { ravel = 2, satie = 1 }  # ravel d'abord

[[types]]
id = "carte"
handler = { agents = ["ravel"], brief = "ravel et satie, sur livraison" }

[[states]]
id = "todo"
steward = "satie"
[[states]]
id = "doing"

[watch]
steward = ["ravel", "satie"]
stalled = "30m"
"""

POSTE = '[board]\nmodel = "poste"\nname = "Requêtes"\nfor = "steward:livraison"\n'


def test_a_file_cites_its_new_ids_and_its_comments_and_its_brief_stay():
    out = grammar.translated(FILE, BOARDS, AGENTS)
    assert out.count("k7m2qx") == 3 and out.count("p3d9ra") == 3
    assert "# Le board de livraison : ravel le tient." in out and "# ravel d'abord" in out
    assert 'brief = "ravel et satie, sur livraison"' in out and 'name = "Livraison"' in out


def test_a_file_that_still_says_the_former_keys_is_translated_all_the_same():
    former = FILE.replace("steward", "master").replace("handler", "orchestrator")  # read for a version (ADR 0073, 0074)
    assert former != FILE
    assert grammar.translated(former, BOARDS, AGENTS) == grammar.translated(FILE, BOARDS, AGENTS).replace("steward", "master").replace(
        "handler", "orchestrator"
    )


def test_the_board_a_post_s_board_is_for_is_translated():
    assert grammar.translated(POSTE, BOARDS, AGENTS) == POSTE.replace("steward:livraison", "steward:b4n8vz")
    assert (
        grammar.translated('[board]\nmodel = "poste"\nfor = "instance"\n', BOARDS, AGENTS) == '[board]\nmodel = "poste"\nfor = "instance"\n'
    )


def lines_outside_ids(text):
    return [line for line in text.splitlines() if not any(w in line for w in ("ravel", "satie", "k7m2qx", "p3d9ra"))]


def test_every_line_that_cites_no_id_is_the_same_before_and_after():
    assert lines_outside_ids(grammar.translated(FILE, BOARDS, AGENTS)) == lines_outside_ids(FILE)


def start(world, tmp_path):
    for name in ("ravel", "satie"):
        (world.folder.parent / "agents").mkdir(exist_ok=True)
        (world.folder.parent / "agents" / f"{name}.toml").write_text(f'[persona]\nname = "{name.title()}"\n')
    world.folder.mkdir(parents=True, exist_ok=True)
    (world.folder / "livraison.toml").write_text(FILE)
    (world.folder / "poste-master-livraison.toml").write_text(POSTE)
    world.registry.adopt(list(BOARDS.values()), "board")
    world.registry.adopt(list(AGENTS.values()), "agent")
    world.assignments.rekey(AGENTS)


def test_the_step_renames_the_files_translates_them_and_the_boards_come_up(world, tmp_path):
    start(world, tmp_path)
    assert sorted(world.boards.rekey(BOARDS, AGENTS)) == ["b4n8vz", "c5q7wm"]
    assert {p.name for p in world.folder.glob("*.toml")} >= {"b4n8vz.toml", "c5q7wm.toml"} and not (
        world.folder / "livraison.toml"
    ).exists()
    assert (world.folder / "b4n8vz.toml").read_text() == grammar.translated(FILE, BOARDS, AGENTS)
    assert world.boards.get("b4n8vz").board.name == "Livraison" and world.boards.addressee("c5q7wm") == ("steward", "b4n8vz")


def test_the_step_twice_changes_nothing(world, tmp_path):
    start(world, tmp_path)
    world.boards.rekey(BOARDS, AGENTS)
    files = {p.name: p.read_text() for p in world.folder.glob("*.toml")}
    assert world.boards.rekey(BOARDS, AGENTS) == []
    assert {p.name: p.read_text() for p in world.folder.glob("*.toml")} == files


def test_a_board_that_had_no_clone_designated_keeps_the_one_at_its_old_place(world, tmp_path):
    start(world, tmp_path)
    clones = world.folder.parent / "runtime" / "clones"
    (clones / "livraison").mkdir(parents=True)
    (clones / "livraison+docs").mkdir()
    world.boards.rekey(BOARDS, AGENTS)
    [clone] = [c for c in world.boards.repositories("b4n8vz") if c.default]
    assert (clone.path, clone.present) == (str(clones / "livraison"), True)
    assert world.boards.get("b4n8vz").clones[0].designated and not (clones / "b4n8vz").exists()  # designated, nothing moved


def test_a_clone_already_designated_is_kept(world, tmp_path):
    start(world, tmp_path)
    world.boards.rekey(BOARDS, AGENTS)
    world.boards.designate("b4n8vz", str(tmp_path / "ailleurs"))
    (world.folder.parent / "runtime" / "clones" / "livraison").mkdir(parents=True)
    world.boards.rekey(BOARDS, AGENTS)
    assert world.boards.repositories("b4n8vz")[0].path == str(tmp_path / "ailleurs")


# ---- a post's board that predates `for`: the migration writes it

OLD_POSTE = '[board]\nmodel = "poste"\nname = "Requêtes"  # ses demandes\n'


def test_the_for_an_old_composed_id_said_is_written_with_the_new_ids():
    assert poste.composed_for("poste-instance", BOARDS) == "instance"
    assert poste.composed_for("poste-master-livraison", BOARDS) == "steward:b4n8vz"
    assert poste.composed_for("poste-master-disparu", BOARDS) == "steward:disparu"  # its board is gone: cited as it was
    assert poste.composed_for("livraison", BOARDS) is None and poste.composed_for("poste-master-", BOARDS) is None


def start_old(world, tmp_path):
    start(world, tmp_path)
    (world.folder / "poste-master-livraison.toml").write_text(OLD_POSTE)
    (world.folder / "poste-instance.toml").write_text(OLD_POSTE)
    (world.folder / "poste-master-disparu.toml").write_text(OLD_POSTE)
    boards = {**BOARDS, "poste-instance": "d6r2ty", "poste-master-disparu": "e7s3uv"}
    world.registry.adopt(["d6r2ty", "e7s3uv"], "board")
    return boards


def test_the_step_gives_an_old_post_s_board_its_for_and_no_second_one_is_made(world, tmp_path):
    boards = start_old(world, tmp_path)
    world.boards.rekey(boards, AGENTS)
    assert 'model = "poste"\nfor = "steward:b4n8vz"\n' in (world.folder / "c5q7wm.toml").read_text()  # after the model line
    assert [world.boards.addressee(i) for i in ("c5q7wm", "d6r2ty", "e7s3uv")] == [
        ("steward", "b4n8vz"),
        ("instance", ""),
        ("steward", "disparu"),
    ]
    before = {p.name for p in world.folder.glob("*.toml")}
    world.boards.sync()
    assert {
        p.name for p in world.folder.glob("*.toml")
    } - before == set()  # the requests of the instance and of livraison have their board already
    assert "# ses demandes" in (world.folder / "c5q7wm.toml").read_text()  # nothing else of the file was touched


def test_the_step_on_old_posts_twice_changes_nothing(world, tmp_path):
    boards = start_old(world, tmp_path)
    world.boards.rekey(boards, AGENTS)
    files = {p.name: p.read_text() for p in world.folder.glob("*.toml")}
    assert world.boards.rekey(boards, AGENTS) == []
    assert {p.name: p.read_text() for p in world.folder.glob("*.toml")} == files


def test_the_agents_its_recruits_list_are_translated_with_the_comment_beside_them():
    text = FILE.replace(
        "steward = { ravel = 2, satie = 1 }  # ravel d'abord\n",
        'steward = "ravel"\nrecruits = ["satie", "ravel"]  # l\'équipe : satie, ravel\n',
    )
    out = grammar.translated(text, BOARDS, AGENTS)
    assert 'recruits = ["p3d9ra", "k7m2qx"]  # l\'équipe : satie, ravel\n' in out and 'steward = "k7m2qx"\n' in out
    assert grammar.translated('[board]\nname = "N"\nrecruits = []\n', BOARDS, AGENTS) == '[board]\nname = "N"\nrecruits = []\n'
