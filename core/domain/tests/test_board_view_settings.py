"""What a board's view says of the tables the configuration page shows in full (card 242): its `[[test]]` steps, its `[targets]` and its `[split]`. Pure."""

from debussy.board import grammar
from debussy.board.records import BoardEntry
from debussy.board.views import BoardView

FILE = """
[board]
name = "Réglages"

[[states]]
id = "build"

[[states]]
id = "landing"

[[states]]
id = "done"
end = "success"

[[types]]
id = "feature"

[[types]]
id = "bug"

[split]
parent = "feature"

[targets]
cost = { feature = 8, bug = 3 }
lead = { feature = "2d" }
stay = { landing = "15m" }

[[test]]
id = "lint"
run = "pnpm lint"
cwd = "core/console"

[[test]]
id = "e2e"
run = "pnpm e2e"
heavy = true
"""


def view(text=FILE):
    return BoardView.of(BoardEntry("b", "Réglages", text, "2026-11-30T10:00:00Z", "2026-11-30T10:00:00Z"), grammar.parse(text), {})


def test_the_view_lists_the_test_steps_in_the_files_order_with_the_heavy_ones_marked():
    assert [(s.id, s.argv, s.cwd, s.heavy) for s in view().tests] == [
        ("lint", ["pnpm", "lint"], "core/console", False),
        ("e2e", ["pnpm", "e2e"], "", True),
    ]


def test_the_view_lists_the_targets_by_measure_each_on_its_type_or_its_state_in_the_files_order():
    assert [(t.measure, t.on, t.value) for t in view().targets] == [
        ("cost", "feature", 8),
        ("cost", "bug", 3),
        ("lead", "feature", 2 * 86400),
        ("stay", "landing", 900),
    ]


def test_the_view_says_the_type_a_split_gives_and_a_board_without_targets_nor_split_says_none():
    assert view().split_parent == "feature"
    bare = view('[board]\nname = "Nu"\n\n[[states]]\nid = "a"\n')
    assert (bare.tests, bare.targets, bare.split_parent) == ([], [], "")
