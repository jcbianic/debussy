"""A board's presets (ADR 0054): named sets of settings its file declares, applied at once to what the ledger keeps of its pace."""

import pytest
from pydantic import ValidationError

from debussy.board import ApplyPreset, SetCapacity, SetPause
from debussy.kernel.errors import DomainError, Kind

HEAD = '[board]\nname = "Allure"\n[[states]]\nid = "frame"\n[[states]]\nid = "build"\nfrom = ["frame"]\n[[states]]\nid = "done"\nfrom = ["build"]\nend = "success"\n'
PRESETS = (
    HEAD
    + '[[presets]]\nid = "framing"\nlabel = "Cadrage"\ncapacity = 0\n[presets.states]\nbuild = 1\n[presets.paused]\nstates = ["build"]\n'
    + '[[presets]]\nid = "building"\n[presets.states]\nbuild = 0\nframe = 2\n[presets.paused]\nstates = ["frame"]\n'
)


def refused(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def test_the_grammar_reads_presets_and_a_view_lists_them(world):
    board = world.define("b", PRESETS)
    assert [(p.id, p.label) for p in board.presets] == [("framing", "Cadrage"), ("building", "building")]
    assert (board.preset, board.modified) == ("", False)
    assert world.define("c", HEAD).presets == []


@pytest.mark.parametrize(
    ("extra", "why"),
    [
        ('[[presets]]\nid = "a"\n[[presets]]\nid = "a"\n', "deux fois"),
        ('[[presets]]\nid = "a"\n[presets.states]\nnope = 1\n', "n'est pas"),
        ('[[presets]]\nid = "a"\n[presets.paused]\nstates = ["done"]\n', "pas de pause"),  # an end state has no pause
        ('[[presets]]\nid = "a"\ncapacity = 100\n', "de 0 à 99"),
        ('[[presets]]\nid = "a"\n[presets.states]\nbuild = -1\n', "de 0 à 99"),
        ('[[presets]]\nid = "a"\nspeed = 1\n', "clé inconnue"),
    ],
)
def test_a_preset_out_of_its_rules_is_refused_when_the_definition_is_read(world, extra, why):
    with pytest.raises(DomainError) as e:
        world.boards.check(HEAD + extra)
    assert why in e.value.why


def test_applying_a_preset_is_complete_on_what_it_names_and_leaves_the_rest(world):
    world.define("b", PRESETS)
    world.boards.set_capacity("b", SetCapacity(value=5))
    world.boards.set_capacity("b", SetCapacity(value=3, state="frame"))
    world.boards.set_pause("b", SetPause(paused=True))
    world.boards.apply_preset("b", ApplyPreset(preset="framing"))
    assert world.boards.capacity("b") == 0  # named: 0 lifts it
    assert world.boards.state_capacity("b") == {"frame": 3, "build": 1}  # frame: not named, left
    assert world.boards.state_pause("b").keys() == {"build"}
    assert world.boards.paused("b") is True  # the board's pause is not the preset's
    board = world.boards.apply_preset("b", ApplyPreset(preset="building"))
    assert world.boards.state_capacity("b") == {"frame": 2}
    assert world.boards.state_pause("b").keys() == {"frame"}  # what the other paused is resumed
    assert (board.preset, board.modified) == ("building", False)
    assert world.boards.get("b").board.preset == "building"


def test_two_inverse_presets_undo_each_other(world):
    world.define("b", PRESETS)
    world.boards.apply_preset("b", ApplyPreset(preset="framing"))
    world.boards.apply_preset("b", ApplyPreset(preset="building"))
    world.boards.apply_preset("b", ApplyPreset(preset="framing"))
    assert world.boards.state_capacity("b") == {"build": 1, "frame": 2}
    assert world.boards.state_pause("b").keys() == {"build"}


def test_the_view_says_modified_once_a_setting_the_preset_names_moved(world):
    world.define("b", PRESETS)
    world.boards.apply_preset("b", ApplyPreset(preset="framing"))
    world.boards.set_capacity("b", SetCapacity(value=2, state="frame"))  # not named by it: still itself
    assert world.boards.get("b").board.modified is False
    world.boards.set_capacity("b", SetCapacity(value=4, state="build"))
    board = world.boards.get("b").board
    assert (board.preset, board.modified) == ("framing", True)
    assert next(x for x in world.boards.list().boards if x.id == "b").modified is True
    world.boards.apply_preset("b", ApplyPreset(preset="framing"))
    assert world.boards.get("b").board.modified is False
    world.boards.set_pause("b", SetPause(state="build", paused=False))
    assert world.boards.get("b").board.modified is True


def test_an_unknown_preset_or_board_is_refused_and_changes_nothing(world):
    world.define("b", PRESETS)
    world.boards.set_capacity("b", SetCapacity(value=5))
    assert refused(lambda: world.boards.apply_preset("b", ApplyPreset(preset="zz"))) == (Kind.NOT_FOUND, "PRESET")
    assert refused(lambda: world.boards.apply_preset("zz", ApplyPreset(preset="framing"))) == (Kind.NOT_FOUND, "UNKNOWN")
    assert (world.boards.capacity("b"), world.boards.get("b").board.preset) == (5, "")
    with pytest.raises(ValidationError):
        ApplyPreset(preset="")


def test_a_preset_the_file_no_longer_declares_is_no_longer_shown(world):
    world.define("b", PRESETS)
    world.boards.apply_preset("b", ApplyPreset(preset="framing"))
    board = world.define("b", HEAD)
    assert (board.presets, board.preset, board.modified) == ([], "", False)
