"""The kind `board` of the library (ADR 0093, D5): a source offers `boards/<word>.toml`; `Boards.offered` lists them, `preview` builds the
screen of trust (written nowhere) and `pull` writes the file as shown, at an id emitted now, with its line `[[board]]`. Through the interface,
on a local repository that plays the source."""

import subprocess
import tomllib
from pathlib import Path

import pytest

from debussy import git
from debussy.agent.templates import Templates
from debussy.board import BoardFiles, Boards
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.library import Upstream, parse_source

FLOW = """# Un cycle éprouvé
[board]
name = "Flux"
steward = "ravel"

[[states]]
id = "todo"

[[states]]
id = "done"
from = ["todo"]
end = "success"

[[types]]
id = "carte"
handler = ["ravel", "archivist"]

[[test]]
id = "unit"
run = "make test"
heavy = true

[[routines]]
id = "daily"
every = "1d"
title = "Faire le point"
"""

NEEDY = FLOW.replace('name = "Flux"', 'name = "Besoin"').replace('["ravel", "archivist"]', '["ravel", "reviewer"]')
GHOST = FLOW.replace('name = "Flux"', 'name = "Fantôme"').replace('["ravel", "archivist"]', '["ghost"]')
BROKEN = '[board]\nname = "Cassé"\n'  # no state: the grammar refuses it
CRITIC = 'instructions = "Tu critiques."\n[persona]\nname = "Reviewer"\n'


def commit_all(root: Path) -> None:
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "boards"], check=True)


@pytest.fixture
def remote(tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "boards").mkdir(parents=True)
    for word, text in (("flux", FLOW), ("besoin", NEEDY), ("fantome", GHOST), ("casse", BROKEN)):
        (root / "boards" / f"{word}.toml").write_text(text)
    (root / "agents").mkdir()
    (root / "agents" / "reviewer.toml").write_text(CRITIC)
    commit_all(root)
    return root


@pytest.fixture
def lab(world, tmp_path, remote):
    """The world's boards over an upstream that plays `acme/boards` with the local repository; `ravel` is an agent of the instance."""
    instance = world.folder.parent
    (instance / "agents").mkdir(exist_ok=True)
    (instance / "agents" / "ravel.toml").write_text('[persona]\nname = "Ravel"\n')
    up = Upstream(instance / "library.toml", tmp_path / "rt", fetch=lambda url, here: git.clone(f"file://{remote}", here))
    world.registry.lenient = False  # a word nothing emitted is no agent
    world.registry.adopt(["ravel"], "agent")
    world.up = up
    world.assignments.templates = Templates(instance / "agents", world.registry, runtime=tmp_path / "rt", upstream=up)
    world.boards = Boards(
        world.ledger, world.assignments, BoardFiles(world.folder), cwd=str(instance), instance="Test", product="acme/produit",
        ids=world.registry, upstream=up,
    )  # fmt: skip
    world.lib = up.declare("board", check=lambda name: name, only="Director")  # the handle a test plugs and refreshes with
    world.lib.plug(parse_source("acme/boards"), DIRECTOR)
    return world


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def test_a_source_offers_its_boards_by_word_to_pull(lab):
    offered = lab.boards.offered()
    assert sorted(o.word for o in offered) == ["besoin", "casse", "fantome", "flux"]
    assert [(o.source, o.state, o.board, o.update) for o in offered if o.word == "flux"] == [("acme/boards", "to_pull", "", "")]


def test_the_preview_shows_the_grammar_the_posts_the_steps_and_the_routines_and_writes_nothing(lab):
    p = lab.boards.preview("flux", "acme/boards")
    assert (p.word, p.source, p.name) == ("flux", "acme/boards", "Flux")
    assert len(p.version) == 7
    assert p.states == ["todo", "done"] and p.types == ["carte"]
    assert {(a.agent, a.answer) for a in p.posts} == {("ravel", "instance"), ("archivist", "générique")}
    assert [(s.id, s.argv, s.heavy) for s in p.tests] == [("unit", ["make", "test"], True)]
    assert [(r.id, r.every) for r in p.routines] == [("daily", 1440)]
    assert p.text == FLOW
    assert not lab.folder.is_dir() or not any(lab.folder.glob("*.toml"))
    assert not (lab.folder.parent / "library.toml").read_text().count("[[board]]")


def test_a_post_that_a_source_offers_is_to_pull_and_one_nobody_knows_is_unknown(lab):
    needy = lab.boards.preview("besoin", "acme/boards")
    assert [(a.agent, a.answer, a.source) for a in needy.posts if a.agent == "reviewer"] == [("reviewer", "à tirer", "acme/boards")]
    ghost = lab.boards.preview("fantome", "acme/boards")
    assert [(a.agent, a.answer) for a in ghost.posts if a.agent == "ghost"] == [("ghost", "inconnu")]


def test_a_board_the_grammar_refuses_is_refused_with_its_definition_code(lab):
    assert refusal(lambda: lab.boards.preview("casse", "acme/boards")) == (Kind.INVALID, "DEFINITION")
    assert refusal(lambda: lab.boards.pull("casse", DIRECTOR, "acme/boards")) == (Kind.INVALID, "DEFINITION")


def test_an_unplugged_source_and_an_unoffered_word_are_not_found(lab):
    assert refusal(lambda: lab.boards.preview("flux", "acme/other")) == (Kind.NOT_FOUND, "NO_SOURCE")
    assert refusal(lambda: lab.boards.preview("nope", "acme/boards")) == (Kind.NOT_FOUND, "NO_BOARD")


def test_a_pull_writes_the_file_byte_for_byte_at_an_emitted_id_with_the_whole_commit_in_its_line(lab):
    shown = lab.boards.preview("flux", "acme/boards")
    made = lab.boards.pull("flux", DIRECTOR, "acme/boards", shown.version)
    assert (made.word, made.state, made.source) == ("flux", "pulled", "acme/boards")
    assert (lab.folder / f"{made.board}.toml").read_bytes() == (lab.lib.copy("acme/boards") / "boards" / "flux.toml").read_bytes()
    assert lab.registry.known(made.board, "board")
    (line,) = tomllib.loads((lab.folder.parent / "library.toml").read_text())["board"]
    assert (line["name"], line["source"], line["path"]) == (made.board, "acme/boards", "boards/flux.toml")
    assert len(line["version"]) == 40 and line["version"].startswith(shown.version)
    assert [(o.word, o.state, o.board) for o in lab.boards.offered() if o.word == "flux"] == [("flux", "pulled", made.board)]


def test_a_pull_is_refused_to_a_session_twice_and_when_the_source_moved(lab, remote):
    assert refusal(lambda: lab.boards.pull("flux", Caller("session", "s1"), "acme/boards")) == (Kind.REFUSED, "DIRECTOR")
    shown = lab.boards.preview("flux", "acme/boards")
    (remote / "boards" / "flux.toml").write_text(FLOW + "\n# autre\n")
    commit_all(remote)
    lab.lib.refresh("acme/boards", DIRECTOR)
    assert refusal(lambda: lab.boards.pull("flux", DIRECTOR, "acme/boards", shown.version)) == (Kind.REFUSED, "MOVED")
    assert not any(lab.folder.glob("*.toml"))
    lab.boards.pull("flux", DIRECTOR, "acme/boards", lab.boards.preview("flux", "acme/boards").version)
    assert refusal(lambda: lab.boards.pull("flux", DIRECTOR, "acme/boards")) == (Kind.REFUSED, "EXISTS")


def test_a_board_with_a_post_to_pull_or_unknown_is_refused_and_nothing_is_written(lab):
    assert refusal(lambda: lab.boards.pull("besoin", DIRECTOR, "acme/boards")) == (Kind.REFUSED, "MISSING_AGENT")
    assert refusal(lambda: lab.boards.pull("fantome", DIRECTOR, "acme/boards")) == (Kind.REFUSED, "MISSING_AGENT")
    assert not any(lab.folder.glob("*.toml"))


def test_update_is_filled_only_when_the_boards_file_changed_in_its_source(lab, remote):
    lab.boards.pull("flux", DIRECTOR, "acme/boards")
    (remote / "boards" / "other.toml").write_text(FLOW)
    commit_all(remote)
    lab.lib.refresh("acme/boards", DIRECTOR)
    assert [o.update for o in lab.boards.offered() if o.word == "flux"] == [""]  # another file moved, not this one
    (remote / "boards" / "flux.toml").write_text(FLOW + "\n# changé\n")
    commit_all(remote)
    lab.lib.refresh("acme/boards", DIRECTOR)
    assert [o.update for o in lab.boards.offered() if o.word == "flux"] != [""]
