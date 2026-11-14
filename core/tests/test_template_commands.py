"""The agent templates of the package carry what the core no longer tells at a birth (ADR 0032, D7 bis; ADR 0017, A12): the commands of
the bricks above Agent, which Agent's own tests may not name. Read from the package's files, not through a brick."""

import re
import tomllib
from pathlib import Path

import debussy.agent

TEMPLATES = Path(debussy.agent.__file__).parent / "templates"


def commands(id: str) -> set[str]:
    t = tomllib.loads((TEMPLATES / f"{id}.toml").read_text())
    text = t["instructions"] + t.get("brief", "")
    return {" ".join(m.group(1).split()[:2]) for m in re.finditer(r"`debussy ((?:[a-z]+ ?){1,2})", text)}


def test_the_card_orchestrator_template_carries_how_to_move_a_card_and_how_to_test():
    assert commands("card-orchestrator") >= {
        *(f"card {w}" for w in ("show", "artifact", "decide", "write", "state", "progress")),
        *("test", "run"),
    }


def test_the_board_master_template_carries_the_board_the_cards_and_the_title_of_its_conversation():
    assert commands("board-master") >= {
        *(f"card {w}" for w in ("list", "show", "state", "type", "write", "issues", "arm")),
        *("board show", "board note", "session annotate"),
    }


def test_the_lane_orchestrator_template_carries_how_to_read_and_move_a_lane():
    assert commands("lane-orchestrator") >= {"lane show", "lane state", "card show"}


def test_the_task_master_template_carries_how_to_relaunch_a_stalled_card():
    assert commands("task-master") >= {"card show", "card relaunch"}


def test_the_archivist_template_carries_how_to_file_a_finished_card():
    assert commands("archivist") >= {"card show", "card timeline", "card recap", "card prune", "card archive"}


def test_an_agent_with_no_file_has_the_function_its_template_gives_and_a_file_has_its_own(world):
    """What a post checks an agent against: with no file, the package's template (the core declares no agent: ADR 0042, D1 bis)."""
    functions = world.assignments.functions()
    assert functions["card-orchestrator"] == "orchestrator" and functions["board-master"] == "board-master"
    assert functions["lane-orchestrator"] == "lane-master" and functions["task-master"] == "task-master" and functions["board-author"] == ""
    (world.folder.parent / "agents").mkdir(parents=True, exist_ok=True)
    (world.folder.parent / "agents" / "card-orchestrator.toml").write_text('function = "board-master"\n')
    assert world.assignments.functions()["card-orchestrator"] == "board-master"
