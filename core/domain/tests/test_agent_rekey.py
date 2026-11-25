"""The agents' files under emitted ids (ADR 0076, PR 5b): `Assignments.rekey` renames `agents/<old>.toml` to the id the ledger's migration drew,
says where a file comes from when its old id is a template's word, gives an id to a file the ledger never cited (an agent never played), and
leaves what has no file to the ledger alone (H8). Doing it twice changes nothing."""

from debussy.ids import is_issued


def folder(world):
    path = world.folder.parent / "agents"
    path.mkdir(exist_ok=True)
    return path


def test_a_file_is_renamed_to_its_new_id_and_keeps_its_text(world):
    (folder(world) / "ravel.toml").write_text('# mon agent\n[persona]\nname = "Ravel"  # note\n')
    assert world.assignments.rekey({"ravel": "k7m2qx", "ghost": "p3d9ra"}) == {"ravel": "k7m2qx"}
    assert not (folder(world) / "ravel.toml").exists() and not (folder(world) / "p3d9ra.toml").exists()
    assert (folder(world) / "k7m2qx.toml").read_text() == '# mon agent\n[persona]\nname = "Ravel"  # note\n'


def test_a_file_of_a_templates_word_says_where_it_comes_from(world):
    (folder(world) / "archivist.toml").write_text('[persona]\nname = "RH"\n')
    (folder(world) / "other.toml").write_text('template = "archivist"\n[persona]\nname = "Autre"\n')
    world.assignments.rekey({"archivist": "k7m2qx", "other": "p3d9ra"})
    assert (folder(world) / "k7m2qx.toml").read_text() == 'template = "archivist"\n[persona]\nname = "RH"\n'
    assert (folder(world) / "p3d9ra.toml").read_text() == 'template = "archivist"\n[persona]\nname = "Autre"\n'  # not said twice


def test_a_file_the_ledger_never_cited_is_given_an_emitted_id(world):
    (folder(world) / "idle.toml").write_text('[persona]\nname = "Idle"\n')
    (folder(world) / "k7m2qx.toml").write_text('[persona]\nname = "Emitted"\n')
    world.registry.adopt(["k7m2qx"], "agent")
    world.registry.lenient = False  # `idle` is a word that nothing emitted, as in a ledger that never cited it
    moved = world.assignments.rekey({})
    assert list(moved) == ["idle"] and is_issued(moved["idle"]) and world.registry.known(moved["idle"], "agent")
    assert sorted(f.stem for f in folder(world).glob("*.toml")) == sorted([moved["idle"], "k7m2qx"])


def test_rekeying_twice_changes_nothing(world):
    (folder(world) / "archivist.toml").write_text('[persona]\nname = "RH"\n')
    (folder(world) / "idle.toml").write_text('[persona]\nname = "Idle"\n')
    first = world.assignments.rekey({"archivist": "k7m2qx"})
    files = {f.name: f.read_text() for f in folder(world).glob("*.toml")}
    assert world.assignments.rekey({"archivist": "k7m2qx"}) == {}
    assert {f.name: f.read_text() for f in folder(world).glob("*.toml")} == files and "k7m2qx" in first.values()


def test_without_an_instance_there_is_nothing_to_rekey(world, tmp_path):
    from debussy import agent as agent_brick
    from debussy.kernel.settings import Settings

    assert agent_brick.wire(world.ledger, Settings(home=None, runtime=tmp_path), world.sessions).rekey({"a": "b"}) == {}
