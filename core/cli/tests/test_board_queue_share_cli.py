"""`debussy board queue-share` through typer, on the in-memory bricks: no option reads, `--value` sets (0 lifts it), the Director's alone."""

import json

from debussy.session import Start, Tell


def test_the_share_is_read_set_lifted_and_said_as_json(world, cli):
    world.add_board("alpha", "todo", "shipped")
    assert cli("board", "queue-share", "--id", "alpha").output.strip() == "queue share alpha: none (only the instance's cap)"
    assert cli("board", "queue-share", "--id", "alpha", "--value", "2").output.strip() == "queue share alpha: 2 job(s) at once"
    assert world.boards.queue_share("alpha") == 2
    assert json.loads(cli("board", "queue-share", "--id", "alpha", "--json").output) == {"board": "alpha", "share": 2}
    assert (
        cli("board", "queue-share", "--id", "alpha", "--value", "0").output.strip() == "queue share alpha: none (only the instance's cap)"
    )


def test_refusals_have_their_exit_codes(world, cli):
    world.add_board("alpha", "todo", "shipped")
    assert cli("board", "queue-share", "--id", "nope").exit_code == 1
    assert cli("board", "queue-share", "--id", "alpha", "--value", "100").exit_code == 2
    t = world.sessions.tell(Tell(name="orch", text="x", start=Start()))
    env = {"DEBUSSY_SESSION_ID": t.session}
    r = cli("board", "queue-share", "--id", "alpha", "--value", "1", env=env)
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output
    assert cli("board", "queue-share", "--id", "alpha", env=env).exit_code == 0  # reading is open
    assert world.boards.queue_share("alpha") == 0
