"""The scene of the instance's waiting screen (ADR 0114; curtain.py, behind `Keeper.curtain`): a small language of layers, each line checked
whole and rewritten, a file of the instance's folder read at each ask."""

import json
import re
from pathlib import Path

import pytest

from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE
from debussy.kernel.instance import read as definition
from debussy.kernel.settings import Settings

HERE = Path(__file__).parent
LAKE = HERE.parents[1] / "console" / "app" / "assets" / "brand" / "clair-de-lune.svg.txt"
HOSTILE = json.loads((HERE / "curtain" / "reasons.json").read_text())
LAYER = (
    '<svg class="curtain__layer" viewBox="0 0 4 4" style="--sk-x:0;--sk-y:0;--sk-w:4;--sk-h:4" aria-hidden="true">'
    '<path class="curtain__ink" d="M0 0h4v1h-4z"/></svg>\n'
)
TOML = '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n'


@pytest.fixture
def scene(world, tmp_path):
    """What the instance's waiting screen is given for a file's content: `scene(text)` writes it in a folder and asks `Keeper.curtain`."""
    folder = tmp_path / "demo"
    folder.mkdir()

    def ask(content: str | bytes, toml: str = TOML + 'curtain = "curtain.svg"\n'):
        (folder / FILE).write_text(toml)
        (folder / "curtain.svg").write_bytes(content if isinstance(content, bytes) else content.encode())
        return world.keeper(Settings(home=None, runtime=tmp_path / "state", instance=definition(folder))).curtain()

    return ask


@pytest.fixture
def refused(scene):
    def ask(text: str | bytes) -> str:
        with pytest.raises(DomainError) as e:
            scene(text)
        assert e.value.kind is Kind.INVALID and e.value.code == "BAD_CURTAIN"
        return e.value.why

    return ask


def test_the_lake_reads_as_a_scene_and_is_rewritten_as_it_is(scene):
    view = scene(LAKE.read_text())
    assert view.scene == LAKE.read_text()  # the same format in JS and in Python
    assert view.layers == 26 and view.bytes == len(LAKE.read_bytes())


def test_a_blank_line_is_ignored_and_a_scene_is_rewritten_from_what_was_read(scene):
    assert scene("\n" + LAYER + "\n").scene == LAYER


@pytest.mark.parametrize("name", sorted(HOSTILE))
def test_a_hostile_file_is_refused_whole_and_the_reason_names_the_fault(name, refused):
    why = refused((HERE / "curtain" / name).read_text())
    assert HOSTILE[name] in why, why
    assert "ligne" in why


def test_the_reason_gives_the_line(refused):
    assert refused(LAYER + LAYER + "<script>x</script>\n").startswith("ligne 3 : <script> n'est pas un calque")


def test_a_scene_too_heavy_or_with_too_many_layers_is_refused(scene, refused):
    heavy = LAYER.replace('d="M0 0h4v1h-4z"', 'd="' + "M0 0h4 " * (513 * 1024 // 7) + '"')
    assert re.fullmatch(r"51[3-5] Kio : 512 Kio au plus", refused(heavy))
    assert refused(LAYER * 33) == "33 calques : 32 au plus"
    assert scene(LAYER * 32).layers == 32


def test_the_scene_is_ascii_and_a_carriage_return_is_not_a_line_end(refused):
    assert "ASCII" in refused(LAYER.replace("curtain__ink", "curtain__ïnk"))
    refused(LAYER.replace("\n", "\r\n"))


def test_motions_combine_as_the_lake_does(scene, refused):
    frame = LAYER.replace('curtain__layer"', 'curtain__layer curtain__layer--frame curtain__layer--fade"')
    frame = frame.replace("--sk-h:4", "--sk-h:4;--sk-period:2.8s;--sk-at:0.7s")
    assert scene(frame).scene == frame
    refused(frame.replace("--fade", "--rise"))  # frame takes no other entry than fade


def test_a_layer_may_be_marked_life_with_any_motion_once(scene, refused):
    still = LAYER.replace('curtain__layer"', 'curtain__layer curtain__layer--life"')
    assert scene(still).scene == still
    bob = LAYER.replace('curtain__layer"', 'curtain__layer curtain__layer--bob curtain__layer--life"')
    assert scene(bob).scene == bob
    refused(still.replace('--life"', '--life curtain__layer--life"'))  # life twice


def test_the_declared_line_is_read_from_the_instance_table(scene):
    assert scene(LAYER, TOML).file is None
    assert scene(LAYER).file == "curtain.svg"
    assert scene(LAYER, '[tools]\ncurtain = "x"\n' + TOML).file is None


def test_a_file_too_big_is_refused_by_its_size_before_it_is_read(refused):
    assert re.fullmatch(
        r"\d+ Kio : 512 Kio au plus", refused(b"\xff" * (600 * 1024))
    )  # unreadable as text: only its size can be the reason


@pytest.fixture
def demo(tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML + 'curtain = "curtain.svg"\n')
    return folder


def keeper(world, folder, tmp_path):
    return world.keeper(Settings(home=None, runtime=tmp_path / "state", instance=definition(folder)))


def test_the_keeper_serves_the_scene_read_again_at_each_ask(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    (demo / "curtain.svg").write_text(LAYER)
    view = k.curtain()
    assert (view.file, view.scene, view.layers, view.bytes) == ("curtain.svg", LAYER, 1, len(LAYER))
    (demo / "curtain.svg").write_text(LAYER * 2)
    assert k.curtain().layers == 2  # no restart
    (demo / "curtain.svg").write_text("<script/>\n")
    with pytest.raises(DomainError) as e:
        k.curtain()
    assert e.value.code == "BAD_CURTAIN"


def test_without_a_line_or_without_an_instance_the_scene_is_none_the_lake(world, demo, tmp_path):
    (demo / FILE).write_text(TOML)
    view = keeper(world, demo, tmp_path).curtain()
    assert (view.file, view.scene, view.layers, view.bytes) == (None, None, 0, 0)
    bare = world.keeper(Settings(home=None, runtime=tmp_path / "state", instance=None))
    assert bare.curtain().scene is None


@pytest.mark.parametrize("path", ["../curtain.svg", "/etc/passwd", "missing.svg", "sub"])
def test_a_file_outside_the_folder_absent_or_unreadable_is_refused_like_a_bad_content(world, demo, tmp_path, path):
    (demo / "sub").mkdir()
    (tmp_path / "curtain.svg").write_text(LAYER)
    (demo / FILE).write_text(TOML + f'curtain = "{path}"\n')
    with pytest.raises(DomainError) as e:
        keeper(world, demo, tmp_path).curtain()
    assert e.value.kind is Kind.INVALID and e.value.code == "BAD_CURTAIN"


def test_changing_the_curtain_line_asks_for_no_restart(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    (demo / FILE).write_text(TOML + 'curtain = "other.svg"\n')
    state = k.state()
    assert state.changes == [] and state.changed is False


def test_the_ceiling_counts_the_scene_as_served_with_its_line_end(refused):
    layer = LAYER.rstrip("\n")
    pad = 512 * 1024 - len(layer.replace('d="M0 0h4v1h-4z"', 'd=""'))
    exact = layer.replace('d="M0 0h4v1h-4z"', 'd="' + "0" * pad + '"')  # 524 288 bytes with no final line end
    assert len(exact.encode()) == 512 * 1024
    assert "512 Kio au plus" in refused(exact)


@pytest.mark.parametrize("toml", ['instance = "x"\n', '[[instance]]\nid = "a"\n'])
def test_an_instance_section_that_is_no_table_is_the_lake_instead_of_a_crash(world, demo, tmp_path, toml):
    """`Keeper.curtain` reads debussy.toml at each ask: a botched edit between two asks must give the lake, not a 500."""
    k = keeper(world, demo, tmp_path)
    (demo / FILE).write_text(toml)
    assert k.curtain().scene is None
