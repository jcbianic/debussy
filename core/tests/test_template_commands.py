"""The agent templates of the package carry what the core no longer tells at a birth (ADR 0032, D7 bis; ADR 0017, A12): the commands of
the bricks above Agent, which Agent's own tests may not name. Read from the package's files, not through a brick."""

import re
import tomllib
from pathlib import Path

import debussy.agent

TEMPLATES = Path(debussy.agent.__file__).parent / "templates"


def commands(id: str) -> set[str]:
    text = tomllib.loads((TEMPLATES / f"{id}.toml").read_text())["instructions"]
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
