"""`debussy board delete` through typer, on the in-memory bricks: it says what goes with the board and refuses without `--yes` (exit 2, nothing
removed); with it, the board goes with its cards; the Director's alone."""

import json
from pathlib import Path

from conftest import git
from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR
from debussy.session import Start, Tell


def test_without_yes_it_says_what_would_go_and_removes_nothing(world, cli):
    world.add_board("alpha", "todo", "shipped")
    world.cards.create(NewCard(title="Une carte", board="alpha"), DIRECTOR)
    r = cli("board", "delete", "--id", "alpha")
    assert r.exit_code == 2 and "1 carte" in r.output and "--yes" in r.output
    assert world.boards.get("alpha").board.id == "alpha" and world.cards.held("alpha") == 1


def test_with_yes_the_board_goes_with_its_cards_and_it_is_said_in_words_or_json(world, cli):
    world.add_board("alpha", "todo", "shipped")
    world.add_board("beta", "todo", "shipped")
    world.cards.create(NewCard(title="Une carte", board="alpha"), DIRECTOR)
    world.cards.create(NewCard(title="Une autre", board="alpha"), DIRECTOR)
    assert cli("board", "delete", "--id", "alpha", "--yes").output.strip() == "deleted board alpha: 2 card(s)"
    assert world.cards.held("alpha") == 0 and cli("board", "show", "--id", "alpha").exit_code == 1
    assert json.loads(cli("board", "delete", "--id", "beta", "--yes", "--json").output) == {
        "board": "beta",
        "name": "beta",
        "cards": 0,
        "kept": [],
    }


def test_a_work_folder_kept_for_work_not_pushed_is_named_in_the_output(world, cli, tmp_path):
    world.add_board("alpha", "todo", "shipped")
    card = world.cards.create(NewCard(title="Une carte", board="alpha"), DIRECTOR).id
    place = world.with_servers(tmp_path / "sites").open(str(card), ["api"])
    assert place is not None
    work = Path(place.works[0])
    (work / "a.py").write_text("one\n")
    git(work, "init", "-q", "-b", "main"), git(work, "add", "."), git(work, "commit", "-qm", "work")
    out = cli("board", "delete", "--id", "alpha", "--yes").output.strip().splitlines()
    assert out == ["deleted board alpha: 1 card(s)", f"kept, work not pushed: {work}"]


def test_refusals_have_their_exit_codes(world, cli):
    world.add_board("alpha", "todo", "shipped")
    assert cli("board", "delete", "--yes").exit_code == 2  # no --id
    assert cli("board", "delete", "--id", "nope", "--yes").exit_code == 1
    t = world.sessions.tell(Tell(name="orch", text="x", start=Start()))
    r = cli("board", "delete", "--id", "alpha", "--yes", env={"DEBUSSY_SESSION_ID": t.session})
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output
    assert world.boards.get("alpha").board.id == "alpha"
