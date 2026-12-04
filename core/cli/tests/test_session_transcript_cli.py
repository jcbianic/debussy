"""`debussy session transcript` through typer, on the in-memory bricks: what a session's runs said and did, every text printed whole
as it is, one run with `--run`, the `Verbatim` view with `--json`; a missing stream is said, refusals are exit codes."""

import json

import pytest

from debussy.session import Start, Tell

LONG = 'ligne un\nligne « deux » \\ "trois"\n' + "é" * 4000


def _session(world):
    t = world.sessions.tell(Tell(name="alpha", text="premier mot", start=Start(cwd="/w")))
    world.agent.say(t.run, "je regarde")
    world.agent.write(t.run, "/w/big.py", LONG, output="sortie\n" + "o" * 3000)
    world.agent.finish(t.run, result="tout est fait", cost=0.1)
    world.sessions.sweep()
    t2 = world.sessions.tell(Tell(name="alpha", text="second mot"))
    world.agent.call(t2.run, "Read", "/w/second.py", output="deuxième sortie")
    return t, t2


@pytest.mark.proves("341:C6")
def test_the_text_prints_every_value_as_it_is_so_that_grep_finds_it(world, cli):
    _session(world)
    r = cli("session", "transcript", "--name", "alpha")
    assert r.exit_code == 0
    for whole in (LONG, "sortie\n" + "o" * 3000, "premier mot", "je regarde", "tout est fait", "/w/second.py", "deuxième sortie"):
        assert whole in r.output
    assert r.output.index("run 1") < r.output.index("run 2")


def test_run_limits_the_output_to_that_run(world, cli):
    _session(world)
    only = cli("session", "transcript", "--name", "alpha", "--run", "2")
    assert only.exit_code == 0 and "deuxième sortie" in only.output and "tout est fait" not in only.output and LONG not in only.output


def test_json_is_the_verbatim_view(world, cli):
    _session(world)
    out = cli("session", "transcript", "--name", "alpha", "--json")
    assert json.loads(out.output) == json.loads(world.sessions.verbatim("alpha").model_dump_json())
    one = json.loads(cli("session", "transcript", "--name", "alpha", "--run", "1", "--json").output)
    assert [r["n"] for r in one["runs"]] == [1]


def test_a_stream_that_was_not_read_is_written(world, cli):
    t = world.sessions.tell(Tell(name="alpha", text="premier mot", start=Start(cwd="/w")))
    world.agent.call(t.run, "Read", "/w/a.py")
    world.agent.verbatim = lambda ref: None
    r = cli("session", "transcript", "--name", "alpha")
    assert r.exit_code == 0 and "stream missing" in r.output and "premier mot" in r.output


def test_exit_codes(world, cli):
    _session(world)
    assert cli("session", "transcript", "--name", "nope").exit_code == 1
    assert cli("session", "transcript", "--name", "alpha", "--run", "9").exit_code == 1
    assert cli("session", "transcript").exit_code == 2  # no session named, none declared
