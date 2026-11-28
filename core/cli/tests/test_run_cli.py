"""`debussy run …` through typer, on the in-memory bricks and a fake executor: each verb calls `Queue` and prints its view."""

import json

from debussy.kernel.work import CONTEXT, Work
from debussy.session import Start, Tell


def test_a_command_run_here_prints_its_output_and_exits_with_its_return_code(world, cli):
    world.executor.answers["make"] = ("built\n", 0)
    r = cli("run", "--", "make")
    assert (r.exit_code, r.stdout) == (0, "built\n")
    world.executor.answers["false"] = ("no\n", 1)
    assert cli("run", "--", "false").exit_code == 1
    world.executor.answers["nope"] = ("not found\n", 127)
    assert cli("run", "--", "nope").exit_code == 127


def test_what_follows_the_dashes_is_the_command_even_when_it_is_a_verb_of_run(world, cli):
    world.executor.answers["list"] = ("it ran\n", 0)
    assert cli("run", "--", "list").stdout == "it ran\n"
    assert world.queue.list()[0].command == "list"


def test_the_command_keeps_its_options_and_the_job_is_the_callers(world, cli):
    cli("run", "--", "pnpm", "e2e", "--grep", "a b")
    job = world.queue.list()[0]
    assert (job.command, job.owner) == ("pnpm e2e --grep 'a b'", "director")  # none declared: the Director
    refused = cli("run", "--", "make", env={"DEBUSSY_SESSION_ID": "nobody"})  # an unknown session is refused, never the Director
    assert refused.exit_code == 1 and "UNKNOWN_SESSION" in refused.output and len(world.queue.list()) == 1


def test_detach_prints_the_id_and_leaves_the_job_in_line(world, cli):
    world.executor.stay = True
    assert cli("run", "--detach", "--", "sleep", "5").output.strip() == "1"
    assert cli("run", "--detach", "--timeout", "60", "--", "sleep", "5").output.strip() == "2"
    assert [(j.state, j.timeout_s) for j in world.queue.list()] == [("running", 1800), ("queued", 60)]


def test_detach_asks_the_queue_to_tell_the_owner_when_the_job_ends_and_waiting_does_not(world, cli):
    world.executor.stay = True
    cli("run", "--detach", "--", "a")
    world.executor.answers["b"] = ("", 0)
    cli("run", "--", "b")
    assert [r[0] for r in world.ledger.db.execute("SELECT detached FROM jobs ORDER BY id")] == [1, 0]


def test_a_lost_job_says_so_and_exits_1(world, cli):
    world.executor.stay = True

    def vanish(seconds):
        world.executor.vanish(1)

    world.queue._sleep = vanish  # the wait's sleep: the process goes while the CLI waits
    r = cli("run", "--", "x")
    assert r.exit_code == 1 and "lost" in r.output


def test_without_a_command_run_says_how_it_is_used(world, cli):
    r = cli("run")
    assert r.exit_code == 2 and "debussy run" in r.output


def test_list_says_when_the_queue_is_empty_and_prints_a_line_per_job(world, cli):
    assert cli("run", "list").output.strip() == "no job"
    assert json.loads(cli("run", "list", "--json").output) == []
    cli("run", "--", "pnpm", "e2e")
    line = cli("run", "list").output.strip()
    assert line.startswith("1  done     director  ") and line.endswith("  pnpm e2e")
    assert json.loads(cli("run", "list", "--json").output)[0]["command"] == "pnpm e2e"


def test_show_says_the_state_the_place_and_why_it_waits(world, cli):
    world.executor.stay = True
    cli("run", "--detach", "--", "a")
    cli("run", "--detach", "--", "b")
    lines = cli("run", "show", "--id", "2").output.splitlines()
    assert lines[0] == "job 2  queued"
    assert "place     1 in line: 1 job en cours sur 1 : en attente d'une place" in lines
    world.executor.finish(1, 5)
    world.queue.sweep()
    assert "return    5" in cli("run", "show", "--id", "1").output
    assert json.loads(cli("run", "show", "--id", "1", "--json").output)["returncode"] == 5
    assert cli("run", "show", "--id", "9").exit_code == 1


def test_output_prints_what_a_job_wrote_from_an_offset(world, cli):
    world.executor.answers["say"] = ("hello\n", 0)
    cli("run", "--", "say")
    assert cli("run", "output", "--id", "1").stdout == "hello\n"
    assert cli("run", "output", "--id", "1", "--offset", "3").stdout == "lo\n"


def test_wait_prints_the_job_and_exits_with_its_return_code_or_124_while_it_runs(world, cli):
    world.executor.stay = True
    cli("run", "--detach", "--", "a")
    assert cli("run", "wait", "--id", "1", "--timeout", "0").exit_code == 124
    world.executor.finish(1, 4)
    r = cli("run", "wait", "--id", "1")
    assert r.exit_code == 4 and "job 1  done" in r.output


def test_cancel_stops_a_job_and_a_cancelled_one_cannot_be_cancelled_again(world, cli):
    world.executor.stay = True
    cli("run", "--detach", "--", "a")
    cli("run", "--detach", "--", "b")
    r = cli("run", "cancel", "--id", "2")
    assert r.exit_code == 0 and r.output.splitlines()[0] == "job 2  cancelled"
    r = cli("run", "cancel", "--id", "1")
    assert r.exit_code == 0 and world.executor.stopped == [world.queue.get(1).pid]
    assert cli("run", "cancel", "--id", "1").exit_code == 3
    assert cli("run", "cancel", "--id", "9").exit_code == 1


def test_a_group_that_will_not_stop_is_refused_in_words(world, cli):
    world.executor.stay = True
    world.executor.stubborn = True
    cli("run", "--detach", "--", "a")
    r = cli("run", "cancel", "--id", "1")
    assert r.exit_code == 3 and "SURVIVORS" in r.output


def test_a_command_run_here_that_is_cancelled_or_expires_says_so_and_exits_130_or_124(world, cli):
    world.executor.stay = True
    world.queue._sleep = lambda s: world.queue.cancel(1)  # while the CLI waits, someone cancels
    r = cli("run", "--", "x")
    assert (r.exit_code, "cancelled" in r.output) == (130, True)
    world.executor.stay = True
    world.at = "2026-11-11T10:00:00Z"
    world.queue._sleep = lambda s: setattr(world, "at", "2026-11-11T11:00:00Z")
    r = cli("run", "--timeout", "60", "--", "y")
    assert (r.exit_code, "past its timeout" in r.output) == (124, True)


def test_a_command_run_here_that_the_queue_killed_for_memory_says_so_and_exits_137(world, cli):
    world.executor.stay = True
    world.queue._sleep = lambda s: world.executor.finish(
        1, 137, peak_mib=5400, stopped_by="memory"
    )  # while the CLI waits, the queue kills it
    r = cli("run", "--", "x")
    assert r.exit_code == 137
    assert (
        "job 1: killed by the queue, memory 5.3 GiB over its 4 GiB limit; make the test lighter (the limit is the Director's)" in r.output
    )


def test_show_says_the_peak_the_limit_and_the_cause(world, cli):
    world.executor.stay = True
    cli("run", "--detach", "--", "a")
    cli("run", "--detach", "--", "b")
    assert "memory" not in cli("run", "show", "--id", "2").output  # a job that waits has weighed nothing
    assert "memory    peak —, limit 4 GiB" in cli("run", "show", "--id", "1").output
    world.executor.finish(1, 0, peak_mib=1434)
    world.queue.sweep()
    shown = cli("run", "show", "--id", "1").output
    assert "memory    peak 1.4 GiB, limit 4 GiB" in shown and "stopped" not in shown
    world.executor.finish(2, 137, peak_mib=4300, stopped_by="memory")
    world.queue.sweep()
    killed = cli("run", "show", "--id", "2").output
    assert "memory    peak 4.2 GiB, limit 4 GiB" in killed and "stopped   by the queue: memory" in killed


def test_show_says_no_limit_for_a_job_born_without_one(world, cli):
    world.ledger.db.execute(
        "INSERT INTO jobs (owner, command, cwd, state, requested_at, started_at, timeout_s, peak_mib)"
        " VALUES ('director', 'x', '/w', 'done', '2026-11-11T10:00:00Z', '2026-11-11T10:00:01Z', 1, 700)"
    )
    assert "memory    peak 700 MiB, no limit" in cli("run", "show", "--id", "1").output


def test_ceilings_are_read_set_and_handed_back_with_their_exit_codes(world, cli):
    assert (
        cli("run", "ceilings").output.strip()
        == "cap 1 (default), from 1 to 8; timeout 30m (default); hold at bad (default); memory 4 GiB a job (default)"
    )
    set_ = cli("run", "ceilings", "--cap", "2", "--timeout", "45m", "--hold-at", "warn")
    assert set_.exit_code == 0
    assert set_.output.strip() == "cap 2 (ledger), from 1 to 8; timeout 45m (ledger); hold at warn (ledger); memory 4 GiB a job (default)"
    assert world.queue.ceilings().cap == 2
    assert cli("run", "ceilings", "--timeout", "30s").exit_code == 2  # under a minute
    assert cli("run", "ceilings", "--cap", "9").exit_code == 2
    assert cli("run", "ceilings", "--hold-at", "hot").exit_code == 2
    assert cli("run", "ceilings", "--timeout", "soon").exit_code == 2
    both = cli("run", "ceilings", "--cap", "3", "--reset", "cap")
    assert both.exit_code == 2 and "CEILINGS" in both.output
    assert world.queue.ceilings().cap == 2  # none of those wrote anything
    back = cli("run", "ceilings", "--reset", "cap", "--reset", "timeout", "--reset", "hold_at", "--reset", "mem")
    assert back.output.strip() == "cap 1 (default), from 1 to 8; timeout 30m (default); hold at bad (default); memory 4 GiB a job (default)"


def test_the_memory_ceiling_is_set_in_sizes_zero_is_no_limit_and_handed_back(world, cli):
    assert cli("run", "ceilings", "--mem", "8G").output.strip().endswith("memory 8 GiB a job (ledger)")
    assert world.queue.ceilings().mem_mib == 8192
    assert cli("run", "ceilings", "--mem", "512M").output.strip().endswith("memory 512 MiB a job (ledger)")
    assert cli("run", "ceilings", "--mem", "0").output.strip().endswith("memory no limit (ledger)")
    assert world.queue.ceilings().mem_mib == 0
    back = cli("run", "ceilings", "--reset", "mem")
    assert back.output.strip().endswith("memory 4 GiB a job (default)")
    for bad in ("32M", "2T", "lots"):
        r = cli("run", "ceilings", "--mem", bad)
        assert r.exit_code == 2, bad
    assert "MEM" in cli("run", "ceilings", "--mem", "32M").output and "64" in cli("run", "ceilings", "--mem", "32M").output
    assert world.queue.ceilings().mem_source == "default"  # the refusals wrote nothing


def test_ceilings_as_json(world, cli):
    out = json.loads(cli("run", "ceilings", "--cap", "3", "--json").output)
    assert (out["cap"], out["cap_source"], out["timeout_s"], out["hold_at"], out["cap_max"]) == (3, "ledger", 1800, "bad", 8)


def test_inside_a_session_setting_a_ceiling_is_refused_and_reading_is_open(world, cli):
    t = world.sessions.tell(Tell(name="orch", text="x", start=Start()))
    env = {"DEBUSSY_SESSION_ID": t.session}
    r = cli("run", "ceilings", "--cap", "2", env=env)
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output
    assert cli("run", "ceilings", "--mem", "8G", env=env).exit_code == 3
    assert cli("run", "ceilings", env=env).exit_code == 0
    assert world.queue.ceilings().cap_source == "default"


def test_a_command_run_here_takes_the_timeout_of_the_ceilings_unless_it_asks_for_its_own(world, cli):
    world.executor.stay = True
    cli("run", "ceilings", "--timeout", "10m")
    cli("run", "--detach", "--", "a")
    cli("run", "--detach", "--timeout", "90", "--", "b")
    assert [j.timeout_s for j in world.queue.list()] == [600, 90]


def test_the_job_is_queued_with_the_environment_of_the_command_that_asked(world, cli, monkeypatch):
    world.executor.stay = True
    cli("run", "--detach", "--", "x", env={"A_SESSION_VARIABLE": "kept"})
    assert world.executor.envs[1]["A_SESSION_VARIABLE"] == "kept"
    assert "PATH" in world.executor.envs[1]


def test_under_a_job_a_command_runs_in_line_with_its_output_and_exact_code_and_is_not_queued(world, cli, capfd):
    env = {"DEBUSSY_JOB_ID": "7"}
    r = cli("run", "--", "sh", "-c", "echo inline; exit 3", env=env)
    assert (r.exit_code, capfd.readouterr().out) == (3, "inline\n")  # the command writes to the terminal itself
    assert cli("run", "--", "no-such-command-here", env=env).exit_code == 127
    assert world.queue.list() == []  # nothing waited for a place: the job that runs it holds the only one


def test_under_a_job_a_command_run_in_line_carries_no_context_of_the_instance(world, cli, capfd):
    """ADR 0075: the `debussy run` a job runs came through the gateway, with the instance's context; the command it runs has none."""
    env = {"DEBUSSY_JOB_ID": "7", **dict.fromkeys(CONTEXT, "/the/instance")}
    r = cli("run", "--", "sh", "-c", 'echo "${DEBUSSY_RUNTIME:-none} ${DEBUSSY_INSTANCE:-none} ${PATH%%:*}"', env=env)
    assert (r.exit_code, capfd.readouterr().out.split()) == (0, ["none", "none", str(Work.of(world.debussy.settings).bin)])


def test_under_a_job_there_is_no_detaching_and_the_timeout_still_stops_the_command(world, cli):
    env = {"DEBUSSY_JOB_ID": "7"}
    r = cli("run", "--detach", "--", "true", env=env)
    assert r.exit_code == 2 and "en ligne" in r.output  # refused in words: nothing to detach from
    assert cli("run", "--timeout", "1", "--", "sleep", "30", env=env).exit_code == 124
    assert world.queue.list() == []


def test_inside_a_session_only_its_own_jobs_are_cancelled(world, cli):
    world.executor.stay = True
    mine = world.sessions.tell(Tell(name="mine", text="x", start=Start())).session
    other = world.sessions.tell(Tell(name="other", text="x", start=Start())).session
    cli("run", "--detach", "--", "a", env={"DEBUSSY_SESSION_ID": mine})
    r = cli("run", "cancel", "--id", "1", env={"DEBUSSY_SESSION_ID": other})
    assert r.exit_code == 3 and "NOT_YOURS" in r.output
    assert cli("run", "cancel", "--id", "1", env={"DEBUSSY_SESSION_ID": mine}).exit_code == 0


def test_the_help_of_run_says_to_send_heavy_commands_through_it_and_to_detach_a_long_one(world, cli):
    out = " ".join(cli("run", "--help").output.split())
    assert "Heavy commands" in out and "go through the line" in out and "--detach" in out and "debussy run wait --id N" in out
    assert "not a boundary" in out


def test_a_command_run_under_the_pause_says_so_once_waits_and_gives_its_code_after_resume(world, cli):
    from debussy.kernel.caller import DIRECTOR

    world.executor.answers["true"] = ("", 0)
    world.queue.pause(DIRECTOR)
    slept = []

    def sleep(seconds):
        slept.append(seconds)
        if len(slept) == 3:
            world.queue.resume(DIRECTOR)

    world.queue._sleep = sleep
    r = cli("run", "--", "true")
    assert r.exit_code == 0 and len(slept) >= 3
    assert r.output.count("the queue is paused by the Director") == 1
    assert "debussy run wait --id 1" in r.output


def test_detach_under_the_pause_says_nothing_of_it(world, cli):
    from debussy.kernel.caller import DIRECTOR

    world.queue.pause(DIRECTOR)
    r = cli("run", "--detach", "--", "true")
    assert r.output.strip() == "1"


def test_ceilings_say_since_when_the_line_is_paused(world, cli):
    from debussy.kernel.caller import DIRECTOR

    assert "paused" not in cli("run", "ceilings").output
    at = world.queue.pause(DIRECTOR).paused_at
    assert cli("run", "ceilings").output.strip().endswith(f"; paused since {at}")
