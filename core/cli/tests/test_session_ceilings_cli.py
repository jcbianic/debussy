"""`debussy session ceilings` through typer, on the in-memory bricks: no option reads, `--cap` and `--reset-cap` set; refusals are exit codes."""

import json

from debussy.session import Start, Tell


def test_ceilings_exit_codes(world, cli):
    shown = cli("session", "ceilings")
    assert shown.exit_code == 0 and shown.output.strip() == "cap 4 (default), from 1 to 99"
    set_ = cli("session", "ceilings", "--cap", "6")
    assert set_.exit_code == 0 and set_.output.strip() == "cap 6 (ledger), from 1 to 99"
    assert world.sessions.capacity().cap == 6
    assert cli("session", "ceilings", "--reset-cap").output.strip() == "cap 4 (default), from 1 to 99"
    low = cli("session", "ceilings", "--cap", "0")
    assert low.exit_code == 2 and "CAP" in low.output
    both = cli("session", "ceilings", "--cap", "3", "--reset-cap")
    assert both.exit_code == 2 and "CEILINGS" in both.output
    assert world.sessions.ceilings().cap_source == "default"  # neither wrote anything


def test_ceilings_json(cli):
    out = json.loads(cli("session", "ceilings", "--cap", "2", "--json").output)
    assert out == {"cap": 2, "cap_source": "ledger", "cap_min": 1, "cap_max": 99}


def test_inside_a_session_setting_a_ceiling_is_refused(world, cli):
    t = world.sessions.tell(Tell(name="orch", text="x", start=Start()))
    env = {"DEBUSSY_SESSION_ID": t.session}  # the caller is the session that runs it: the ceilings are the Director's
    r = cli("session", "ceilings", "--cap", "2", env=env)
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output
    assert cli("session", "ceilings", env=env).exit_code == 0  # reading is open
    assert world.sessions.ceilings().cap_source == "default"
