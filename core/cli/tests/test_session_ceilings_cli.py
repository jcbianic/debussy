"""`debussy session ceilings` through typer, on the in-memory bricks: no option reads, `--cap`, `--reset-cap`, `--budget`, `--period` and
`--no-budget` set; refusals are exit codes."""

import json

from debussy.session import Start, Tell


def test_ceilings_exit_codes(world, cli):
    shown = cli("session", "ceilings")
    assert shown.exit_code == 0 and shown.output.strip() == "cap 4 (default), from 1 to 99; no budget"
    set_ = cli("session", "ceilings", "--cap", "6")
    assert set_.exit_code == 0 and set_.output.strip() == "cap 6 (ledger), from 1 to 99; no budget"
    assert world.sessions.capacity().cap == 6
    assert cli("session", "ceilings", "--reset-cap").output.strip() == "cap 4 (default), from 1 to 99; no budget"
    low = cli("session", "ceilings", "--cap", "0")
    assert low.exit_code == 2 and "CAP" in low.output
    both = cli("session", "ceilings", "--cap", "3", "--reset-cap")
    assert both.exit_code == 2 and "CEILINGS" in both.output
    assert world.sessions.ceilings().cap_source == "default"  # neither wrote anything


def test_ceilings_json(cli):
    out = json.loads(cli("session", "ceilings", "--cap", "2", "--json").output)
    assert out == {
        "cap": 2,
        "cap_source": "ledger",
        "cap_min": 1,
        "cap_max": 99,
        "budget_usd": None,
        "period": "day",
        "spent": 0.0,
        "budget_min": 0.01,
        "runner": "",
        "set_by": "",
        "set_at": "2026-11-08T10:00:00Z",
    }


def test_inside_a_session_setting_a_ceiling_is_refused(world, cli):
    t = world.sessions.tell(Tell(name="orch", text="x", start=Start()))
    env = {"DEBUSSY_SESSION_ID": t.session}  # the caller is the session that runs it: the ceilings are the Director's
    r = cli("session", "ceilings", "--cap", "2", env=env)
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output
    assert cli("session", "ceilings", env=env).exit_code == 0  # reading is open
    assert world.sessions.ceilings().cap_source == "default"


def test_the_budget_is_set_read_and_lifted_with_its_exit_codes(world, cli):
    set_ = cli("session", "ceilings", "--budget", "10", "--period", "week")
    assert set_.exit_code == 0 and set_.output.strip() == "cap 4 (default), from 1 to 99; budget $0.00 of $10.00 over week"
    assert (world.sessions.ceilings().budget_usd, world.sessions.ceilings().period) == (10, "week")
    assert cli("session", "ceilings", "--budget", "5").output.strip().endswith("budget $0.00 of $5.00 over day")  # a day when none is said
    assert cli("session", "ceilings").output.strip().endswith("over day")
    assert cli("session", "ceilings", "--no-budget").output.strip().endswith("; no budget")
    assert world.sessions.ceilings().budget_usd is None
    assert cli("session", "ceilings", "--budget", "0").exit_code == 2
    assert cli("session", "ceilings", "--budget", "5", "--period", "year").exit_code == 2
    assert cli("session", "ceilings", "--budget", "5", "--no-budget").exit_code == 2
    assert cli("session", "ceilings", "--period", "week").exit_code == 2  # a period belongs to an amount
    assert world.sessions.ceilings().budget_usd is None  # none of those wrote anything


def test_the_list_says_the_budget_and_that_it_holds(world, cli):
    assert "budget" not in cli("session", "list").output
    t = world.sessions.tell(Tell(name="a", text="x", start=Start(cwd="/w")))
    world.agent.finish(t.run, cost=2.0)
    world.sessions.sweep()
    cli("session", "ceilings", "--budget", "10")
    assert cli("session", "list").output.strip().endswith("budget $2.00/$10.00 (day)")
    cli("session", "ceilings", "--budget", "2")
    assert cli("session", "list").output.strip().endswith("budget $2.00/$2.00 (day) HELD")


def test_inside_a_session_setting_a_budget_is_refused(world, cli):
    t = world.sessions.tell(Tell(name="orch", text="x", start=Start()))
    r = cli("session", "ceilings", "--budget", "5", env={"DEBUSSY_SESSION_ID": t.session})
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output
    assert world.sessions.ceilings().budget_usd is None


def test_ceilings_at_a_runner_are_read_and_refused_to_the_anonymous_director(world, cli):
    runner = world.runners.join("jc", "laptop").id
    shown = cli("session", "ceilings", "--runner", runner)
    assert shown.exit_code == 0 and shown.output.strip() == "cap 4 (default), from 1 to 99; no budget"
    refused = cli("session", "ceilings", "--runner", runner, "--cap", "2")
    assert refused.exit_code == 3 and "DIRECTOR_ONLY" in refused.output  # its Director's alone: the CLI's caller is the anonymous one
    assert world.sessions.ceilings(runner).cap_source == "default"
