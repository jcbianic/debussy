"""The context a board carries (card 467, ADR 0121): its guide (`[board] guide`, a Markdown file of the instance) and, for each
member of its team, the instructions the board gives it (`[team.<agent>] instructions`). Read through `grammar.parse`, `Boards.check`
and `Boards.guidance`."""

import pytest

from debussy.board import grammar
from debussy.kernel.errors import DomainError

BASE = '[board]\nname = "Alpha"\n[[states]]\nid = "todo"\n'


def refused(text: str) -> str:
    with pytest.raises(DomainError) as e:
        grammar.parse(text)
    assert e.value.kind.name == "INVALID"
    return e.value.why


def test_a_team_table_for_an_agent_outside_the_team_is_refused():  # 467:C3
    text = BASE.replace('name = "Alpha"\n', 'name = "Alpha"\nrecruits = ["farrenc"]\n') + '[team.mozart]\ninstructions = "x"\n'
    why = refused(text)
    assert "team.mozart" in why and "équipe" in why


def staffed(extra: str = "", board: str = "") -> str:
    return BASE.replace('name = "Alpha"\n', f'name = "Alpha"\nrecruits = ["farrenc"]\n{board}') + extra


@pytest.mark.parametrize("key", ["owns", "brief", "instructions_for"])
def test_a_team_table_takes_instructions_and_no_other_key(key):
    why = refused(staffed(f'[team.farrenc]\ninstructions = "x"\n{key} = "y"\n'))
    assert f"team.farrenc.{key}" in why and "clé inconnue" in why
    grammar.parse(staffed('[team.farrenc]\ninstructions = "Du travail.\\nEn deux lignes."\n'))  # the key it takes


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
