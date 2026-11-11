"""`debussy run …` through typer, on the in-memory bricks: each verb calls `Queue` and prints its view."""

import json


def test_list_says_when_the_queue_is_empty(world, cli):
    r = cli("run", "list")
    assert (r.exit_code, r.output.strip()) == (0, "no job")
    assert json.loads(cli("run", "list", "--json").output) == []


def test_list_prints_a_line_per_job_and_as_json(world, cli):
    world.ledger.db.execute(
        "INSERT INTO jobs (owner, command, cwd, state, requested_at, timeout_s) VALUES ('director', 'pnpm e2e', '/w', 'queued', '2026-11-11T10:00:00Z', 1800)"
    )
    r = cli("run", "list")
    assert r.exit_code == 0
    assert r.output.strip() == "1  queued   director  2026-11-11T10:00:00Z  pnpm e2e"
    assert json.loads(cli("run", "list", "--json").output)[0]["command"] == "pnpm e2e"
