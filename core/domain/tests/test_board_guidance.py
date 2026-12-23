"""The context a board carries (card 467, ADR 0121): its guide (`[board] guide`, a Markdown file of the instance) and, for each
member of its team, the instructions the board gives it (`[team.<agent>] instructions`). Read through `grammar.parse`, `Boards.check`
and `Boards.guidance`."""

import pytest

from conftest import write_agent
from debussy.board import grammar
from debussy.kernel.errors import DomainError

BASE = '[board]\nname = "Alpha"\n[[states]]\nid = "todo"\n'


def refused(text: str) -> str:
    with pytest.raises(DomainError) as e:
        grammar.parse(text)
    assert e.value.kind.name == "INVALID"
    return e.value.why


@pytest.mark.proves("467:C3")
def test_a_team_table_for_an_agent_outside_the_team_is_refused():
    text = BASE.replace('name = "Alpha"\n', 'name = "Alpha"\nrecruits = ["farrenc"]\n') + '[team.mozart]\ninstructions = "x"\n'
    why = refused(text)
    assert "team.mozart" in why and "équipe" in why


def test_a_board_check_refuses_a_team_table_outside_the_team(world):  # the refusal `board check` turns into exit 2 (INVALID)
    (world.folder.parent / "agents").mkdir()
    write_agent(world.folder.parent / "agents", "farrenc", "", 'name = "Farrenc"\n')
    text = BASE.replace('name = "Alpha"\n', 'name = "Alpha"\nrecruits = ["farrenc"]\n') + '[team.mozart]\ninstructions = "x"\n'
    with pytest.raises(DomainError) as e:
        world.boards.check(text)
    assert e.value.kind.name == "INVALID" and "team.mozart" in e.value.why


def staffed(extra: str = "", board: str = "") -> str:
    return BASE.replace('name = "Alpha"\n', f'name = "Alpha"\nrecruits = ["farrenc"]\n{board}') + extra


@pytest.mark.parametrize("key", ["owns", "brief", "instructions_for"])
def test_a_team_table_takes_instructions_and_no_other_key(key):
    why = refused(staffed(f'[team.farrenc]\ninstructions = "x"\n{key} = "y"\n'))
    assert f"team.farrenc.{key}" in why and "clé inconnue" in why
    grammar.parse(staffed('[team.farrenc]\ninstructions = "Du travail.\\nEn deux lignes."\n'))


@pytest.mark.parametrize("path", ["/etc/guide.md", "../guide.md", "guides/../../x.md", "guides/alpha.txt", "guides/", "~/guide.md"])
def test_a_guide_is_a_relative_markdown_path_inside_the_instance(path):
    assert "guide" in refused(staffed(board=f'guide = "{path}"\n'))
    assert grammar.parse(staffed(board='guide = "guides/alpha.md"\n')).guide == "guides/alpha.md"


@pytest.mark.parametrize("extra", ['guide = "guides/a.md"\n', None])
def test_a_post_s_board_takes_no_guide_nor_team(extra):
    text = '[board]\nname = "Poste"\nmodel = "poste"\n' + (extra or "") + ("" if extra else '[team.x]\ninstructions = "y"\n')
    with pytest.raises(DomainError) as e:
        grammar.parse(text)
    assert "poste" in e.value.why


def guide_at(world, text: str, path: str = "guides/alpha.md") -> None:
    (world.folder.parent / path).parent.mkdir(parents=True, exist_ok=True)
    (world.folder.parent / path).write_text(text, encoding="utf-8")


def test_a_board_check_refuses_a_guide_that_is_not_there(world):
    (world.folder.parent / "agents").mkdir()
    write_agent(world.folder.parent / "agents", "farrenc", "", 'name = "Farrenc"\n')
    text = staffed(board='guide = "guides/alpha.md"\n')
    with pytest.raises(DomainError) as e:
        world.boards.check(text)
    assert e.value.kind.name == "INVALID" and "guides/alpha.md" in e.value.why
    guide_at(world, "# Guide\n")
    assert world.boards.check(text).name == "Alpha"


TEAM = '[team.farrenc]\ninstructions = "Tu es l\'architecte de ce board."\n'


def test_guidance_is_the_guide_then_the_member_s_instructions(world):
    guide_at(world, "# Guide du board alpha (acme/a)\n")
    world.define("alpha", staffed(TEAM, 'guide = "guides/alpha.md"\n'))
    assert world.boards.guidance("alpha", "farrenc") == "# Guide du board alpha (acme/a)\n\nTu es l'architecte de ce board."
    assert world.boards.guidance("alpha", "mozart") == "# Guide du board alpha (acme/a)"


def test_guidance_of_a_board_with_neither_is_empty(world):
    world.define("alpha", BASE)
    assert world.boards.guidance("alpha", "farrenc") == ""
    assert world.boards.guidance("nowhere", "farrenc") == ""


def test_a_guide_that_cannot_be_read_at_launch_is_left_out_and_the_instructions_stay(world):
    world.define("alpha", staffed(TEAM, 'guide = "guides/alpha.md"\n'))  # defined while the guide was there…
    (world.folder.parent / "guides").mkdir()
    assert world.boards.guidance("alpha", "farrenc") == "Tu es l'architecte de ce board."  # …no longer is: the run goes on


@pytest.mark.proves("664:C3")
def test_the_meaning_of_a_lot_is_told_between_the_guide_and_the_members_instructions(world):
    meaning = '[lots]\nmeaning = "Une version."\n'
    guide_at(world, "# Guide\n")
    world.define("p", staffed(TEAM + meaning, board='guide = "guides/alpha.md"\n'))
    said = "## Ce qu'un lot veut dire sur ce board\n\nUne version."
    assert world.boards.guidance("p", "farrenc") == f"# Guide\n\n{said}\n\nTu es l'architecte de ce board."
    world.define("q", BASE + meaning)
    assert world.boards.guidance("q", "anyone") == said
