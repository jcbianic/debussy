import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import typer

from conftest import write_agent
from debussy.board import poste
from debussy.instance import Equipped, Reloaded
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.director import Directors
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import debussy_version, released
from debussy.kernel.settings import Settings
from debussy.runtime import Cycle, UpdateCheck
from debussy.session import Start, Tell
from debussy_cli import brand, checkout, common, instance, stack, wiring
from debussy_cli.checkout import said
from debussy_cli.instance import reloaded

# ---- tell


def test_tell_starts_a_session_and_prints_the_outcome(world, cli):
    r = cli("session", "tell", "--name", "alpha", "salut", "à", "tous", "--cwd", "/w")
    assert r.exit_code == 0 and r.output.strip() == "started alpha run 1"
    assert world.agent.launches[0][0].prompt == "salut à tous"  # the words are joined


def test_id_is_an_alias_of_name(cli, spawn):
    t = spawn()
    assert cli("session", "show", "--id", t.session[:6]).exit_code == 0


def test_a_session_that_serves_a_brick_above_is_refused_create_with_exit_3(world, cli):
    boss = world.sessions.tell(Tell(name="boss", text="x", start=Start(owner="ticket:12"))).session
    r = cli("session", "tell", "--name", "free", "--create", "x", env={"DEBUSSY_SESSION_ID": boss})
    assert r.exit_code == 3 and "FREE_SESSION" in r.output
    assert cli("session", "tell", "--name", "free", "--create", "x").exit_code == 0  # the Director creates as before


def test_tell_reads_a_prompt_file(world, tmp_path, cli):
    f = tmp_path / "p.md"
    f.write_text("depuis un fichier")
    assert cli("session", "tell", "--name", "a", "--create", "--prompt-file", str(f)).exit_code == 0
    assert world.agent.launches[0][0].prompt == "depuis un fichier"
    r = cli("session", "tell", "--name", "a", "--prompt-file", str(tmp_path / "none"))
    assert r.exit_code == 1 and "FILE" in r.output


def test_a_blank_text_is_refused_by_the_brick_and_a_file_that_is_not_text_is_invalid(tmp_path, cli):
    assert cli("session", "tell", "--name", "a", "--create", "   ").exit_code == 2
    f = tmp_path / "bin.md"
    f.write_bytes(b"\xff\xfe\x00")
    r = cli("session", "tell", "--name", "a", "--create", "--prompt-file", str(f))
    assert r.exit_code == 2 and str(f) in r.output


def test_tell_with_a_thread_and_a_role_and_list_shows_id_owner_role_and_thread(world, cli):
    args = ("session", "tell", "--name", "alpha", "x", "--thread", "fil-1", "--role", "checker", "--owner", "ticket:12")
    assert cli(*args).exit_code == 0
    out = cli("session", "list").output
    sid = world.sessions.get("alpha").session.id
    assert sid[:8] in out and "ticket:12" in out and "checker" in out and "fil-1" in out and "1/4 running" in out


def test_queued_outcome_exit_0(cli):
    cli("session", "tell", "--name", "a", "x", "--create")
    r = cli("session", "tell", "--name", "a", "y")
    assert r.exit_code == 0 and r.output.startswith("queued a")


def test_held_outcome_exit_0_with_its_reason(cli, spawn):
    for n in "abcd":  # the capacity is 4
        spawn(n)
    r = cli("session", "tell", "--name", "e", "x", "--create")
    assert r.exit_code == 0 and r.output.startswith("held e") and "en attente d'une place" in r.output


def test_tell_json(cli):
    out = json.loads(cli("session", "tell", "--name", "a", "x", "--create", "--json").output)
    assert out["outcome"] == "started" and out["name"] == "a"


# ---- exit codes


def test_exit_codes(world, cli):
    assert cli("session", "tell", "--name", "ghost", "x").exit_code == 1  # unknown, no start options
    assert cli("session", "show", "--name", "ghost").exit_code == 1
    cli("session", "tell", "--name", "alpha", "x", "--cwd", "/w")
    assert cli("session", "tell", "--name", "alpha", "x", "--cwd", "/w").exit_code == 3  # it exists
    world.paused = True
    assert cli("session", "tell", "--name", "alpha", "y").exit_code == 3  # refused by a hard barrier


def test_a_rejected_request_is_exit_2_not_a_traceback(cli):
    r = cli("session", "tell", "--name", "a", "--create")  # no text
    assert r.exit_code == 2 and "text" in r.output and "Traceback" not in r.output
    assert cli("session", "tell", "x").exit_code == 2  # no name, nothing to start it with
    assert cli("session", "stop").exit_code == 2
    assert cli("session", "archive").exit_code == 2
    assert cli("session", "tell", "--name", "a", "x", "--owner", "engine:x").exit_code == 2


def test_a_usage_error_is_exit_2(cli):
    assert cli("session", "list", "--limit", "-1").exit_code == 2
    assert cli("session", "nope").exit_code == 2


def test_an_error_prints_its_code_and_reason(cli):
    r = cli("session", "show", "--name", "ghost")
    assert r.exit_code == 1 and r.output.startswith("NOT_FOUND:")


# ---- show


def test_show_prints_owner_requester_role_thread_runs_and_messages(cli):
    cli("session", "tell", "--name", "alpha", "salut", "--create", "--thread", "fil-1")
    out = cli("session", "show", "--name", "alpha").output
    assert "owner director  requester director  role -  thread fil-1" in out and "run 1 starting" in out
    assert "[director] salut (delivered)" in out


def test_show_prints_the_result_and_every_run(world, cli, spawn):
    t = spawn()
    world.agent.finish(t.run, result="le résultat")
    world.sessions.sweep()
    out = cli("session", "show", "--name", "alpha", "--runs").output
    assert "--- result\nle résultat" in out and f"run 1 {t.run} done" in out


def test_show_prints_each_run_s_cost_by_model_estimated_ones_marked(world, cli, spawn):
    t = spawn()
    world.agent.served(t.run, "claude-opus-5-5", 0.6)
    world.agent.served(t.run, "claude-haiku-5-5", 0.1)
    world.agent.finish(t.run, cost=0.7)
    world.sessions.sweep()
    assert "claude-opus-5-5 $0.6 claude-haiku-5-5 $0.1" in cli("session", "show", "--name", "alpha", "--runs").output
    u = spawn("beta")
    world.agent.finish(u.run, cost=0.2)  # no `modelUsage`: the model asked for stands in
    world.sessions.sweep()
    assert "~sonnet $0.2" in cli("session", "show", "--name", "beta", "--runs").output


def test_costs_splits_what_an_owner_s_sessions_cost_by_model(world, cli, spawn):
    t = spawn("alpha", owner="ticket:1")
    world.agent.served(t.run, "claude-opus-5-5", 0.6)
    world.agent.finish(t.run, cost=0.6)
    world.sessions.sweep()
    out = cli("session", "costs", "--owner", "ticket:1").output
    assert "total $0.60" in out and "opus $0.60" in out and "claude-opus-5-5 $0.60" in out
    assert json.loads(cli("session", "costs", "--owner", "ticket:1", "--json").output)["models"][0]["family"] == "opus"
    assert cli("session", "costs").exit_code == 2


def test_show_steps_and_json(world, cli, spawn):
    t = spawn("a")
    world.agent.say(t.run, "je travaille")
    out = json.loads(cli("session", "show", "--name", "a", "--steps", "3", "--json").output)
    assert out["steps"][0]["text"] == "je travaille"
    assert "step say je travaille" in cli("session", "show", "--name", "a", "--steps", "3").output


def test_show_wait_returns_when_the_run_ended(world, cli, spawn):
    t = spawn("a")
    world.agent.finish(t.run, result="fini")
    out = cli("session", "show", "--name", "a", "--wait", "2").output
    assert "run 1 done" in out and "fini" in out


def test_show_without_a_name_is_the_declared_session(cli, spawn):
    t = spawn("alpha")
    assert "alpha" in cli("session", "show", env={"DEBUSSY_SESSION_ID": t.session}).output
    r = cli("session", "show")
    assert r.exit_code == 2 and "DEBUSSY_SESSION_ID" in r.output


# ---- list


def test_list_json_filters_and_limit(cli, spawn):
    spawn("a", thread="fil-1")
    spawn("b", thread="fil-2")
    spawn("c", thread="fil-2")

    def j(*a):
        return json.loads(cli("session", "list", "--json", *a).output)["sessions"]

    assert [s["name"] for s in j()] == ["c", "b", "a"]
    assert [s["name"] for s in j("--thread", "fil-2")] == ["c", "b"]
    assert [s["name"] for s in j("--limit", "1")] == ["c"]
    assert j("--thread", "autre") == []
    assert cli("session", "list", "--status", "sleeping").exit_code == 2


def test_list_all_includes_the_archived_and_filters_by_owner_and_role(cli, spawn):
    spawn("a")
    spawn("b", owner="ticket:7", role="builder")
    cli("session", "archive", "--name", "a", "--reason", "fin")
    assert [s["name"] for s in json.loads(cli("session", "list", "--json").output)["sessions"]] == ["b"]
    assert len(json.loads(cli("session", "list", "-a", "--json").output)["sessions"]) == 2
    assert "archived" in cli("session", "list", "--all").output
    for flag in (("--owner", "ticket:7"), ("--role", "builder")):
        assert [s["name"] for s in json.loads(cli("session", "list", "--json", *flag).output)["sessions"]] == ["b"]


# ---- stop


def test_stop_prints_the_run_it_interrupted_and_its_reason_is_shown(cli, spawn):
    t = spawn("a")
    r = cli("session", "stop", "--name", "a", "--reason", "fausse piste")
    assert r.exit_code == 0 and r.output.strip() == f"stopped a (run {t.run})"
    assert "stopped: fausse piste" in cli("session", "show", "--name", "a").output
    assert cli("session", "stop", "--name", "a", "--json").exit_code == 0


def test_archive_prints_the_session_and_its_reason_is_shown(world, cli, spawn):
    t = spawn("a")
    world.agent.finish(t.run)
    world.sessions.sweep()
    r = cli("session", "archive", "--name", "a", "--reason", "rangée")
    assert r.exit_code == 0 and r.output.strip() == f"archived a ({t.session})"
    assert "archived rangée" in cli("session", "show", "--name", t.session).output


# ---- sweep, whoami, caller


def test_sweep_command(world, cli, spawn):
    t = spawn("a")
    world.agent.finish(t.run)
    assert cli("session", "sweep").output.strip() == "settled 1, delivered 0"
    assert json.loads(cli("session", "sweep", "--json").output) == {"settled": 0, "delivered": 0}


def test_the_caller_is_the_session_that_runs_it(world, cli, spawn):
    a = spawn("alpha")
    cli("session", "tell", "--name", "beta", "salut", "--create", env={"DEBUSSY_SESSION_ID": a.session})
    beta = world.sessions.get("beta")
    assert (beta.messages[0].sender, beta.session.owner, beta.session.requester) == (a.session,) * 3
    assert (beta.messages[0].sender_name, beta.session.owner_name) == ("alpha", "alpha")
    out = cli("session", "show", "--name", "beta").output
    assert "owner alpha  requester alpha" in out and "[alpha] salut" in out


def test_an_unknown_declared_session_is_refused_never_the_director(world):
    with pytest.raises(DomainError) as refused:
        common.caller_of(world.debussy, {"DEBUSSY_SESSION_ID": "ghost"})
    assert refused.value.code == "UNKNOWN_SESSION" and refused.value.kind is Kind.NOT_FOUND
    assert common.caller_of(world.debussy, {}).kind == "director"


def test_whoami(cli, spawn):
    t = spawn("alpha", thread="fil-1")
    out = cli("whoami", env={"DEBUSSY_SESSION_ID": t.session}).output
    assert f"session {t.session}" in out and "name alpha" in out and "owner director" in out and "thread fil-1" in out
    r = cli("whoami")
    assert r.exit_code == 2 and "NO_SESSION" in r.output  # none declared
    assert cli("whoami", env={"DEBUSSY_SESSION_ID": "ghost"}).exit_code == 1  # declared, not in the ledger


def test_help_lists_the_verbs(cli):
    assert "session" in cli("--help").output and "whoami" in cli("--help").output
    h = cli("session", "--help").output
    assert all(v in h for v in ("tell", "show", "list", "stop", "archive", "sweep"))
    assert cli("session", "tell", "-h").exit_code == 0


# ---- start


LOGIN = "directeur\nDirecteur\nun mot de passe\nun mot de passe\n"  # what a person types when asked for the first login


def test_start_creates_the_ledger_then_starts_everything_and_stops_cleanly(tmp_path, start_cmd, FakeStack):
    fake = FakeStack()
    r = start_cmd(fake)
    assert (
        r.exit_code == 0
        and "(created)" in r.output
        and "debussy is up" in r.output
        and "open      http://127.0.0.1:3150/login" in r.output
        and "3151" not in r.output.split("debussy is up")[1]  # one address: the console's, not the gateway's
    )
    assert (tmp_path / "runtime" / "debussy.sqlite").exists()
    assert [c[0] for c in fake.calls] == ["run", "up", "wait", "down"] and fake.calls[1][1] == ["gateway", "console"]
    assert r.output.rstrip().endswith("stopped")


def test_start_writes_the_commands_the_cli_has_before_it_launches_the_gateway(tmp_path, start_cmd, FakeStack):
    seen = []
    fake = FakeStack()
    up = fake.up

    def watching(services):
        seen.append((tmp_path / "runtime" / "cli-commands.json").is_file())
        return up(services)

    fake.up = watching
    assert start_cmd(fake).exit_code == 0
    known = json.loads((tmp_path / "runtime" / "cli-commands.json").read_text())
    assert seen == [True] and known["card show"][:1] == ["--id"] and "card" in known


def test_start_init_only_stops_after_the_ledger(start_cmd, FakeStack):
    fake = FakeStack()
    r = start_cmd(fake, "--init-only")
    assert r.exit_code == 0 and "ledger" in r.output and fake.calls == []
    assert "(up to date)" in start_cmd(fake, "--init-only").output


def test_start_refuses_a_ledger_whose_files_never_got_their_ids_and_says_the_way_through(tmp_path, start_cmd, FakeStack):
    import hashlib

    from debussy import build
    from debussy.schema import open_ledger

    path = tmp_path / "runtime" / "debussy.sqlite"
    ledger = open_ledger(path)
    ledger.db.execute("INSERT INTO ids (id, kind, at) VALUES ('k7m2qx', 'agent', '2026-11-01T00:00:00Z')")
    ledger.db.execute("INSERT INTO id_rekey (kind, old, new) VALUES ('agent', 'ravel', 'k7m2qx')")
    (tmp_path / "demo" / "agents").mkdir(parents=True)
    write_agent(tmp_path / "demo" / "agents", "ravel", persona='name = "Ravel"\n')
    ledger.db.close()
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    fake = FakeStack()
    r = start_cmd(fake, "--init-only")
    assert r.exit_code == 3 and "LEDGER_BEFORE_IDS" in r.output and build.IDS_FROM in r.output, r.output
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before
    assert (tmp_path / "demo" / "agents" / "ravel.toml").is_file() and not (tmp_path / "runtime" / "rekey.md").exists()
    assert fake.calls == []


def test_start_no_console_runs_the_gateway_alone_and_prepares_nothing(start_cmd, FakeStack):
    fake = FakeStack()
    r = start_cmd(fake, "--no-console")
    assert (
        fake.calls[0] == ("up", ["gateway"])
        and "gateway" not in r.output.split("debussy is up")[1]
        and "open      http://127.0.0.1:3151\n" in r.output
    )


def test_start_ports_override_the_environment(start_cmd, FakeStack):
    r = start_cmd(FakeStack(), "--gateway-port", "4000", "--console-port", "4001")
    assert "ports: gateway :4000 (option), console :4001 (option)" in r.output and "open      http://127.0.0.1:4001/login" in r.output


@pytest.mark.parametrize("port", ["abc", "0", "70000", "3151 "])
def test_a_port_the_environment_gives_that_is_no_port_is_exit_2_and_nothing_starts(verb, FakeStack, port):
    fake = FakeStack()
    r = verb(fake, "start", env={"DEBUSSY_GATEWAY_PORT": port})
    assert r.exit_code == 2 and f"PORT: port invalide : DEBUSSY_GATEWAY_PORT vaut « {port} »" in r.output and fake.calls == []


def test_an_empty_port_is_the_default_one(verb, FakeStack):
    r = verb(FakeStack(), "start", "--no-console", env={"DEBUSSY_GATEWAY_PORT": "", "DEBUSSY_CONSOLE_PORT": ""})
    assert r.exit_code == 0 and "ports: gateway :3151" in r.output


PRIVATE = "192.168.1.20"


def nothing_started(fake, tmp_path):
    """No service, no step, and not even the ledger: the refusal came before anything was launched."""
    return fake.calls == [] and not (tmp_path / "runtime" / "debussy.sqlite").exists()


@pytest.mark.parametrize(
    ("args", "why"),
    [
        (("--listen", "0.0.0.0"), "every interface"),
        (("--listen", "seat.local"), "not an IP address"),
        (("--listen", "8.8.8.8"), "not a private address"),
        (("--listen", PRIVATE, "--dev"), "--dev is refused off loopback"),
    ],
)
def test_start_refuses_a_listen_address_it_must_not_serve_on_and_says_why(tmp_path, start_cmd, FakeStack, args, why):
    fake = FakeStack()
    r = start_cmd(fake, *args)
    assert r.exit_code == 1 and "START: " in r.output and why in r.output and nothing_started(fake, tmp_path), r.output


def test_start_refuses_to_listen_off_loopback_without_an_active_login(tmp_path, start_cmd, FakeStack):
    Directors(tmp_path / "runtime").found("directeur", "Directeur", "un mot de passe")
    Directors(tmp_path / "runtime").revoke("directeur")  # a login exists, none is active
    fake = FakeStack()
    r = start_cmd(fake, "--listen", PRIVATE)
    assert r.exit_code == 1 and "no Director has an active login" in r.output and "debussy director invite" in r.output
    assert nothing_started(fake, tmp_path), r.output


def test_a_listen_address_the_environment_or_the_file_gives_is_judged_as_the_option_is(tmp_path, verb, FakeStack):
    fake = FakeStack()
    r = verb(fake, "start", env={"DEBUSSY_LISTEN_ADDRESS": "0.0.0.0"})
    assert r.exit_code == 1 and "(from environment)" in r.output and nothing_started(fake, tmp_path)


def test_start_serves_the_console_on_a_private_address_and_says_so(start_cmd, FakeStack):
    r = start_cmd(FakeStack(), "--listen", PRIVATE)
    assert r.exit_code == 0, r.output
    assert f"open      http://{PRIVATE}:3150/login" in r.output and f"listen {PRIVATE} (option)" in r.output


def test_a_restart_that_reads_an_address_it_must_not_serve_on_keeps_the_former_one(tmp_path, start_cmd, FakeStack):
    fake = FakeStack(waits=[asked_restart(tmp_path, ported(tmp_path, '[listen]\naddress = "0.0.0.0"\n')), lambda until: None])
    r = start_cmd(fake)
    assert r.exit_code == 0, r.output
    assert "RESTART: " in r.output and "every interface" in r.output and "http://0.0.0.0" not in r.output


def test_start_failure_is_exit_1_and_nothing_waits(start_cmd, FakeStack):
    fake = FakeStack(fail="gateway stopped at start (exit 1)")
    r = start_cmd(fake)
    assert r.exit_code == 1 and "START: gateway stopped at start" in r.output and ("wait",) not in fake.calls


def test_a_service_that_dies_stops_everything_with_exit_1(start_cmd, FakeStack):
    fake = FakeStack(died="console")
    r = start_cmd(fake)
    assert r.exit_code == 1 and "START: console stopped; everything is stopped" in r.output and fake.calls[-1] == ("down",)


def test_tell_creates_a_session_without_a_name_and_with_an_effort(world, cli):
    r = cli("session", "tell", "salut", "--create", "--effort", "low")
    assert r.exit_code == 0 and r.output.startswith("started session-")
    assert world.sessions.get(r.output.split()[1]).session.effort == "low"


def test_tell_with_an_unknown_effort_is_exit_2(cli):
    assert cli("session", "tell", "x", "--create", "--effort", "enormous").exit_code == 2


def test_show_prints_how_full_the_context_was_at_the_last_run_s_end(world, cli, spawn):
    t = spawn(cwd="/w")
    world.agent.usage(t.run, used=150_000, window=200_000)
    world.agent.finish(t.run)
    world.sessions.sweep()
    out = cli("session", "show", "--name", "alpha").output
    assert "context 150000/200000 (75%) warn" in out
    assert json.loads(cli("session", "show", "--name", "alpha", "--json").output)["session"]["context"]["share"] == 0.75


def test_show_says_unknown_when_the_window_of_the_model_is_not_known(world, cli, spawn):
    t = spawn(cwd="/w")
    world.agent.init(t.run, model="claude-foo-9")
    world.agent.usage(t.run, used=150_000)
    world.agent.finish(t.run)
    world.sessions.sweep()
    result = cli("session", "show", "--name", "alpha")
    assert result.exit_code == 0 and "context 150000/- unknown" in result.output


def test_trace_prints_where_it_works_what_it_changed_and_the_context(world, cli, spawn):
    t = spawn(cwd="/w")
    world.agent.init(t.run, mode="bypassPermissions", servers=(("github", "connected"),))
    world.agent.call(t.run, "Skill", "tdd", skill="tdd")
    world.agent.edit(t.run, "/w/a.py", "x\n", "y\nz\n")
    world.agent.usage(t.run, used=100_000, window=200_000)
    plain = cli("session", "show", "--name", "alpha").output
    assert "changes" not in plain and "context" not in plain
    out = cli("session", "trace", "--name", "alpha").output
    assert "cwd /w" in out and "run 1 Skill" in out and "/w/a.py" in out and "+2 -1" in out and "tdd" in out
    assert "connector github connected x0" in out and "access bypassPermissions  Skillx1" in out and "context 100000/200000 (50%) ok" in out
    as_json = json.loads(cli("session", "trace", "--name", "alpha", "--json").output)
    assert as_json["changes"][0]["path"] == "/w/a.py" and as_json["runs"][0]["steps"][0]["tool"]["name"] == "Skill"
    declared = cli("session", "trace", env={"DEBUSSY_SESSION_ID": t.session})
    assert declared.exit_code == 0 and "/w/a.py" in declared.output
    assert cli("session", "trace").exit_code == 2  # no session to speak of


def test_trail_prints_the_acts_as_text_or_json(world, cli, spawn):
    t = spawn(cwd="/w")
    world.sessions.stop("alpha", reason="assez")
    out = cli("session", "trail", "--name", "alpha")
    assert out.exit_code == 0
    lines = out.output.strip().splitlines()
    assert sorted(x.split()[2] for x in lines) == ["create", "stop", "tell"] and any(x.endswith("assez") and "director" in x for x in lines)
    assert any(f"run {t.run[:8]}" in x for x in lines)
    assert len(cli("session", "trail", "--name", "alpha", "--limit", "1").output.strip().splitlines()) == 1
    as_json = json.loads(cli("session", "trail", "--name", "alpha", "--json").output)
    assert {x["verb"] for x in as_json} == {"stop", "tell", "create"} and {x["actor"] for x in as_json} == {"director"}
    declared = cli("session", "trail", env={"DEBUSSY_SESSION_ID": t.session})
    assert declared.exit_code == 0 and "create" in declared.output
    assert cli("session", "trail").exit_code == 2  # no session to speak of
    assert cli("session", "trail", "--name", "ghost").exit_code == 1
    assert cli("session", "trail", "--name", "alpha", "--limit", "-1").exit_code == 2


def test_start_leaves_its_pid_while_up_and_removes_it_once_stopped(tmp_path, start_cmd, FakeStack):
    seen = []

    def watching(until):
        seen.append(stack.pidfile(stack.Site.of(wiring.settings())).is_file())

    assert start_cmd(FakeStack(waits=[watching])).exit_code == 0
    assert seen == [True] and not (tmp_path / "runtime" / "debussy.pid").exists()


def asked_restart(tmp_path, then=None):
    """A `wait` that asks a restart (as the console does), after `then` (an edit of the instance's folder), and sees it asked."""

    def wait(until):
        if then:
            then()
        Cycle(tmp_path / "runtime", clock=lambda: "now")._ask("restart")
        assert until()
        return stack.RESTART

    return wait


def test_a_restart_asked_stops_everything_reads_the_definition_again_and_starts_again(monkeypatch, tmp_path, start_cmd, FakeStack):
    def renamed():
        (tmp_path / "demo" / "debussy.toml").write_text('[instance]\nid = "demo2"\nname = "Démo II"\nversion = "0.1.0"\n')

    fake = FakeStack(waits=[asked_restart(tmp_path, renamed), lambda until: None])
    reads = []
    real = Settings.from_env

    def spy(cls, env=None, /, **kw):
        reads.append(env)
        return real(env, **kw)

    monkeypatch.setattr(Settings, "from_env", classmethod(spy))
    r = start_cmd(fake, "--gateway-port", "4000")
    assert r.exit_code == 0, r.output
    assert [c[0] for c in fake.calls] == ["run", "up", "wait", "down", "run", "up", "wait", "down"]
    assert (
        "restarting: the instance's definition is read again" in r.output
        and r.output.count("debussy is up") == 2
        and r.output.count("ports: gateway :4000 (") == 2
    )
    assert "(up to date)" in r.output
    done = Cycle(tmp_path / "runtime").phase()  # how it went, kept for the console
    assert (done.state, done.kind, done.asked_at) == ("done", "restart", "now") and done.done_at
    again = real(reads[-1])  # what the restart read: the new definition, its state where it was (a changed id does not move it)
    assert (again.instance.name, again.runtime) == ("Démo II", tmp_path / "runtime")  # type: ignore[union-attr]


def ported(tmp_path, ports="[ports]\ngateway = 3251\nconsole = 3250\n"):
    def write():
        (tmp_path / "demo" / "debussy.toml").write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n' + ports)

    return write


def test_start_says_where_each_port_comes_from(start_cmd, FakeStack):
    r = start_cmd(FakeStack(), "--console-port", "4001")
    assert "ports: gateway :3151 (default), console :4001 (option)" in r.output.splitlines()


def test_a_restart_listens_where_the_definition_now_says(tmp_path, start_cmd, FakeStack):
    fake = FakeStack(waits=[asked_restart(tmp_path, ported(tmp_path)), lambda until: None])
    r = start_cmd(fake)
    assert r.exit_code == 0, r.output
    assert r.output.count("open      http://127.0.0.1:3150/login") == 1 and r.output.count("ports: gateway :3151 (") >= 1
    assert r.output.count("open      http://127.0.0.1:3250/login") == 1 and r.output.count("ports: gateway :3251 (") >= 1
    assert "ports: gateway :3251 (debussy.toml), console :3250 (debussy.toml)" in r.output.splitlines()


def test_a_port_the_launch_fixed_holds_across_a_restart_the_other_follows_the_definition(tmp_path, start_cmd, FakeStack):
    fake = FakeStack(waits=[asked_restart(tmp_path, ported(tmp_path)), lambda until: None])
    r = start_cmd(fake, "--gateway-port", "4000")
    assert r.exit_code == 0, r.output
    assert r.output.count("open      http://127.0.0.1:3150/login") == 1 and r.output.count("ports: gateway :4000 (") >= 1
    assert r.output.count("open      http://127.0.0.1:3250/login") == 1 and r.output.count("ports: gateway :4000 (") >= 1
    assert "ports: gateway :4000 (option), console :3250 (debussy.toml)" in r.output.splitlines()


def test_a_port_the_launch_fixed_through_the_environment_holds_across_a_restart_too(tmp_path, verb, FakeStack):
    fake = FakeStack(waits=[asked_restart(tmp_path, ported(tmp_path)), lambda until: None])
    r = verb(fake, "start", env={"DEBUSSY_GATEWAY_PORT": "4000"})
    assert r.exit_code == 0, r.output
    assert r.output.count("open      http://127.0.0.1:3150/login") == 1 and r.output.count("ports: gateway :4000 (") >= 1
    assert "ports: gateway :4000 (environment), console :3250 (debussy.toml)" in r.output.splitlines()


@pytest.mark.parametrize(
    ("args", "named"),
    [(("--gateway-port", "0"), "--gateway-port"), (("--console-port", "70000"), "--console-port"), (("--gateway-port", "3150"), "3150")],
)
def test_a_port_an_option_gives_wrong_or_twice_is_exit_2_and_nothing_starts(start_cmd, FakeStack, args, named):
    fake = FakeStack()
    r = start_cmd(fake, *args)
    assert r.exit_code == 2 and "PORT" in r.output and named in r.output and fake.calls == []


def test_a_restart_with_a_definition_that_does_not_read_keeps_the_former_one(tmp_path, start_cmd, FakeStack):
    def broken():
        (tmp_path / "demo" / "debussy.toml").write_text("[instance]\n")

    fake = FakeStack(waits=[asked_restart(tmp_path, broken), lambda until: None])
    r = start_cmd(fake)
    assert r.exit_code == 0 and "RESTART: " in r.output and "restarting with the former definition" in r.output
    assert r.output.count("open      http://127.0.0.1:3150/login") == 2 and r.output.count("ports: gateway :3151 (") >= 2  # the same ports
    assert r.output.count("ports: gateway :3151 (default), console :3150 (default)") == 2
    done = Cycle(tmp_path / "runtime").phase()
    assert done.state == "failed" and "BAD_INSTANCE" in done.why and done.done_at


def test_a_restart_asked_of_a_start_that_is_gone_is_dropped_once_up(tmp_path, start_cmd, FakeStack):
    cycle = Cycle(tmp_path / "runtime", clock=lambda: "yesterday")
    cycle._ask("restart")
    assert cycle.phase().state == "asked"  # nobody runs: it stays asked
    assert start_cmd(FakeStack()).exit_code == 0 and cycle.phase().state == "nothing"


def test_instance_restart_asks_the_start_that_runs(world, monkeypatch, tmp_path, spawn, verb, FakeStack):
    assert verb(FakeStack(), "instance", "restart").exit_code == 1  # nothing runs
    env = {"DEBUSSY_INSTANCE": str(tmp_path / "demo"), "DEBUSSY_RUNTIME": str(tmp_path / "runtime")}
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy_for(Settings.from_env(env)))
    r = verb(FakeStack(), "instance", "restart", up=4242)
    assert r.exit_code == 0 and "restart asked at" in r.output and Cycle(tmp_path / "runtime").phase().state == "asked"
    other = spawn(name="other")
    monkeypatch.setenv("DEBUSSY_SESSION_ID", other.session)
    r = verb(FakeStack(), "instance", "restart", up=4242)
    assert r.exit_code == 3 and "NOT_YOURS" in r.output


def test_instance_rename_writes_the_name_and_keeps_the_id(world, monkeypatch, tmp_path, verb, FakeStack):
    env = {"DEBUSSY_INSTANCE": str(tmp_path / "demo"), "DEBUSSY_RUNTIME": str(tmp_path / "runtime")}
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy_for(Settings.from_env(env)))
    r = verb(FakeStack(), "instance", "rename", "Conservatoire")
    assert r.exit_code == 0 and "instance demo is now named" in r.output and "Conservatoire" in r.output
    assert 'name = "Conservatoire"' in (tmp_path / "demo" / "debussy.toml").read_text()
    same = verb(FakeStack(), "instance", "rename", "Démo")  # `verb` writes the definition afresh each time: its name is Démo
    assert same.exit_code == 3 and "SAME_NAME" in same.output


def test_instance_reload_says_what_needs_no_restart_and_what_does(world, monkeypatch, tmp_path, verb, FakeStack):
    env = {"DEBUSSY_INSTANCE": str(tmp_path / "demo"), "DEBUSSY_RUNTIME": str(tmp_path / "runtime")}
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy_for(Settings.from_env(env)))
    r = verb(FakeStack(), "instance", "reload")
    assert r.exit_code == 0 and "boards: registered" in r.output and "restart: not needed" in r.output
    assert '"restart"' in verb(FakeStack(), "instance", "reload", "--json").output
    waits = Reloaded.model_validate(
        {
            "restart": [{"field": "name", "running": "Démo", "defined": "Conservatoire"}],
            "agents": [{"id": "a", "state": "invalid", "why": "x"}],
        }
    )
    done = Reloaded.model_validate({"applied": [{"field": "icon", "running": None, "defined": "a.svg"}]})
    assert "applied from debussy.toml: icon - -> a.svg" in reloaded(done)
    assert "agent a: invalid (x)" in reloaded(waits) and "restart needed for debussy.toml: name Démo -> Conservatoire" in reloaded(waits)
    assert "does not read (BAD)" in reloaded(Reloaded(problem="BAD"))


def test_a_second_start_is_refused_and_touches_nothing(tmp_path, start_cmd, FakeStack):
    fake = FakeStack()
    r = start_cmd(fake, up=4242)
    assert r.exit_code == 1 and "already up (pid 4242)" in r.output and fake.calls == []
    assert not (tmp_path / "runtime" / "debussy.sqlite").exists()


# ---- stop, update, test


def test_stop_stops_the_running_start(monkeypatch, verb, FakeStack):
    monkeypatch.setattr(stack, "stop", lambda s: 4242)
    r = verb(FakeStack(), "stop")
    assert r.exit_code == 0 and r.output.strip() == "stopped (pid 4242)"


def test_stop_with_nothing_up_says_so_and_exits_0(monkeypatch, verb, FakeStack):
    monkeypatch.setattr(stack, "stop", lambda s: None)
    r = verb(FakeStack(), "stop")
    assert r.exit_code == 0 and r.output.strip() == "debussy is not running"


def test_stop_that_times_out_is_exit_1(monkeypatch, verb, FakeStack):
    def stuck(s):
        raise stack.StartError("debussy (pid 4242) did not stop within 30 s")

    monkeypatch.setattr(stack, "stop", stuck)
    r = verb(FakeStack(), "stop")
    assert r.exit_code == 1 and "STOP: debussy (pid 4242) did not stop" in r.output


@pytest.mark.parametrize("args", [("update",), ("update", "apply"), ("update", "apply", "--version", "0.2.0")])
def test_update_from_a_checkout_is_refused_and_runs_nothing(verb, FakeStack, args):
    fake = FakeStack()
    r = verb(fake, *args)
    assert r.exit_code == 3 and "FROM_CHECKOUT" in r.output and fake.calls == []


# `debussy test`'s steps, their precedence, the queue and its failures: cli/tests/test_checkout.py


def test_the_help_lists_the_verbs_of_no_brick(cli):
    out = cli("--help").output
    assert all(v in out for v in ("start", "stop", "update", "test", "session", "whoami"))


def test_sigterm_stops_start_as_ctrl_c_does_and_its_handler_is_put_back(start_cmd, FakeStack):
    import signal

    seen = []

    def terminated(until):
        try:
            signal.raise_signal(signal.SIGTERM)  # what `debussy stop` sends
        except KeyboardInterrupt:  # what the real Stack.wait catches on Ctrl-C
            seen.append("as ctrl-c")

    before = signal.getsignal(signal.SIGTERM)
    fake = FakeStack(waits=[terminated])
    r = start_cmd(fake)
    assert r.exit_code == 0 and seen == ["as ctrl-c"] and fake.calls[-1] == ("down",)
    assert signal.getsignal(signal.SIGTERM) is before


# ---- tree


def family(world, spawn):
    """lead -> impl-a (→ rev), impl-b; impl-a answers lead; the Director tells rev; impl-b has a sister message pending."""
    lead = spawn("lead", "pilote", role="dispatcher", title="Pilote")
    c = Caller("session", lead.session)
    a = world.sessions.tell(Tell(name="impl-a", text="brief A\nligne 2", start=Start(title="Partie A", role="writer", cwd="/w")), c)
    b = world.sessions.tell(Tell(name="impl-b", text="brief B", start=Start(title="Partie B", role="writer", cwd="/w")), c)
    world.sessions.tell(Tell(name="rev", text="relis", start=Start(role="checker", cwd="/w")), Caller("session", a.session))
    world.sessions.tell(Tell(name="lead", text="A prête"), Caller("session", a.session))
    world.sessions.tell(Tell(name="impl-a", text="de la soeur"), Caller("session", b.session))
    world.sessions.tell(Tell(name="rev", text="du Directeur"))
    world.agent.finish(a.run, result="résultat de A", cost=0.5)
    world.sessions.sweep()
    return lead, a, b


def test_tell_with_a_title_and_a_role(world, cli):
    r = cli("session", "tell", "--name", "a", "--create", "--title", "Le titre", "--role", "muse", "x")
    assert r.exit_code == 0
    s = world.sessions.get("a").session
    assert (s.title, s.role) == ("Le titre", "muse")
    assert cli("session", "tell", "--name", "a", "--role", "muse", "y").exit_code == 3  # at creation only: it exists
    assert cli("session", "tell", "--name", "b", "--create", "--title", "x" * 121, "y").exit_code == 2


def test_three_runs_of_a_session_show_what_each_cost_and_the_tree_what_they_cost_together(world, cli, spawn):
    for cost in (0.23, 0.27, 0.30):  # Claude Code reports 0.23, 0.50, 0.80 over the session: each run is told for what it added
        t = spawn() if cost == 0.23 else world.sessions.tell(Tell(name="alpha", text="encore"), DIRECTOR)
        world.agent.finish(t.run, cost=cost)
        world.sessions.sweep()
    shown = cli("session", "show", "--name", "alpha", "--runs").output
    assert all(f"${c}" in shown or f"${c:.2f}" in shown for c in (0.23, 0.27, 0.3))
    assert "$0.80" in cli("session", "tree", "--name", "alpha").output
    assert world.sessions.get("alpha").session.cost_usd == pytest.approx(0.80)


def test_tree_prints_a_line_per_session_with_guides_and_a_summary(world, cli, spawn):
    family(world, spawn)
    r = cli("session", "tree", "--name", "rev")  # any session of the family gives the whole tree
    assert r.exit_code == 0
    lines = r.output.splitlines()
    assert lines[0].startswith("lead ") and "dispatcher" in lines[0] and "« Pilote »" in lines[0] and "1 run" in lines[0]
    assert lines[1].startswith("├─ impl-a") and "« Partie A »" in lines[1] and "↓1 ↑2" in lines[1] and "$0.50" in lines[1]
    assert lines[2].startswith("│  └─ rev") and "checker" in lines[2] and "↓1 ↑0" in lines[2]
    assert lines[3].startswith("└─ impl-b") and "↓1 ↑0" in lines[3]
    assert lines[4] == "-- 4 sessions, 5 runs, $0.50, 4 running"
    assert "$0.50 (tree $0.50)" in lines[1] and "$0.00 (tree $0.50)" in lines[0]  # alone, then with what is below


def test_tree_links_prints_each_link_then_what_is_outside(world, cli, spawn):
    family(world, spawn)
    out = cli("session", "tree", "--name", "lead", "--links").output
    assert "-- link " in out and "-- outside any link" in out
    links, outside = out.split("-- outside any link")
    assert "-- link lead ⇄ impl-a  ↓1 ↑2, 1 result" in links and "-- link impl-a ⇄ rev  ↓1 ↑0" in links
    assert "lead (run 1) → impl-a (run 1)\n    brief A\n    ligne 2\n" in links
    assert "lead (run 1) → impl-b (run 1)\n    brief B" in links
    assert "impl-a (run 1) → lead  pending\n    A prête" in links  # told while lead's run is live: not read yet
    assert "result impl-a (run 1)\n    résultat de A" in links
    assert "impl-b (run 1) → impl-a (run 2)\n    de la soeur" in outside
    assert "director → rev  pending\n    du Directeur" in outside


def test_tree_json_is_the_tree(world, cli, spawn):
    lead, a, _ = family(world, spawn)
    t = json.loads(cli("session", "tree", "--name", "impl-a", "--json").output)
    assert (
        t["root"] == lead.session and t["focus"] == a.session and [s["name"] for s in t["sessions"]] == ["lead", "impl-a", "rev", "impl-b"]
    )


def test_tree_without_a_name_is_the_declared_session(world, cli, spawn):
    lead, _, _ = family(world, spawn)
    r = cli("session", "tree", env={"DEBUSSY_SESSION_ID": lead.session})
    assert r.exit_code == 0 and r.output.startswith("lead ")
    assert cli("session", "tree").exit_code == 2  # no session to speak of
    assert cli("session", "tree", "--name", "ghost").exit_code == 1


def test_a_session_alone_is_a_tree_of_one(cli, spawn):
    spawn("solo")
    out = cli("session", "tree", "--name", "solo").output.splitlines()
    assert out[0].startswith("solo ") and "↓" not in out[0] and out[1] == "-- 1 session, 1 run, $0.00, 1 running"


# ---- annotate


def test_annotate_prints_and_changes_the_title(world, cli, spawn):
    spawn("alpha")
    r = cli("session", "annotate", "--name", "alpha", "--title", "Le nouveau titre")
    assert r.exit_code == 0 and r.output.strip() == "annotated alpha « Le nouveau titre »"
    assert world.sessions.get("alpha").session.title == "Le nouveau titre"
    assert json.loads(cli("session", "annotate", "--name", "alpha", "--title", "", "--json").output)["title"] == ""
    assert cli("session", "annotate", "--name", "alpha").exit_code == 2  # --title is needed
    assert cli("session", "annotate", "--name", "alpha", "--title", "x" * 121).exit_code == 2
    assert cli("session", "annotate", "--name", "ghost", "--title", "x").exit_code == 1


def test_annotate_without_a_name_is_the_declared_session_and_a_stranger_is_refused(world, cli, spawn):
    a, b = spawn("alpha"), spawn("beta")
    r = cli("session", "annotate", "--title", "moi", env={"DEBUSSY_SESSION_ID": a.session})
    assert r.exit_code == 0 and world.sessions.get("alpha").session.title == "moi"
    r = cli("session", "annotate", "--name", "beta", "--title", "intrus", env={"DEBUSSY_SESSION_ID": a.session})
    assert r.exit_code == 3 and "NOT_YOURS" in r.output and world.sessions.get("beta").session.title == ""
    assert b.name == "beta"
    assert cli("session", "annotate", "--title", "x").exit_code == 2  # no session to speak of


def test_annotate_by_the_session_after_the_director_exits_3(world, cli, spawn):
    a = spawn("alpha")
    assert cli("session", "annotate", "--name", "alpha", "--title", "Le mien").exit_code == 0  # the Director
    r = cli("session", "annotate", "--title", "pris", env={"DEBUSSY_SESSION_ID": a.session})
    assert r.exit_code == 3 and "DIRECTOR_TITLE" in r.output and world.sessions.get("alpha").session.title == "Le mien"


def test_list_pages_searches_and_says_how_many_there_are(cli, spawn):
    for n in ("a", "b", "c", "d"):
        spawn(name=n, cwd=f"/work/{n}")
    out = cli("session", "list", "--limit", "2", "--offset", "1").output
    assert "c " in out and "b " in out and " a " not in out and "showing 2 of 4" in out
    assert "d " in cli("session", "list", "--query", "/work/d").output
    assert json.loads(cli("session", "list", "--limit", "1", "--json").output)["total"] == 4
    assert cli("session", "list", "--status", "ongoing").exit_code == 0
    assert cli("session", "list", "--offset", "-1").exit_code == 2


# ---- instance


def test_instance_show_without_an_instance_says_debussy_runs_bare(monkeypatch, tmp_path, cli):
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"DEBUSSY_HOME": str(tmp_path)}, cwd=tmp_path))
    r = cli("instance", "show")
    assert r.exit_code == 0 and f"debussy {debussy_version()}" in r.output and "instance - (none" in r.output
    assert f"state {tmp_path / 'runtime'}" in r.output


def test_instance_show_gives_the_definition_and_its_json(monkeypatch, tmp_path, cli):
    (tmp_path / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\nicon = "logo.svg"\n')
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"XDG_STATE_HOME": "/st"}, cwd=tmp_path))
    r = cli("instance", "show")
    assert r.exit_code == 0 and "instance acme (Acme) 0.1.0" in r.output and "icon logo.svg" in r.output
    assert "language fr" in r.output  # the console's, as the definition says it (fr when it says none)
    assert "state /st/debussy/acme" in r.output and "shortcuts - (the console's own)" in r.output
    j = json.loads(cli("instance", "show", "--json").output)
    assert j["debussy"] == debussy_version() and j["instance"]["id"] == "acme"
    with (tmp_path / "debussy.toml").open("a") as f:
        f.write('[shortcuts]\npalette = ["meta+k", "?"]\ngo.account = false\n')
    assert "shortcuts palette=meta+k|?, go.account=none" in cli("instance", "show").output
    with (tmp_path / "debussy.toml").open("a") as f:
        f.write('search = "cmd+k"\n')
    r = cli("instance", "show")
    assert (
        r.exit_code == 0 and "shortcuts unreadable (debussy.toml : shortcuts.search" in r.output and "the console keeps its own" in r.output
    )


@pytest.mark.proves("331:C7")
def test_instance_show_names_the_debussy_sources_that_disagree_with_the_cli(monkeypatch, tmp_path, cli):
    (tmp_path / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    git = 'git = "https://github.com/jcbianic/debussy.git"'
    (tmp_path / "pyproject.toml").write_text(
        f'[tool.uv.sources]\ndebussy-cli = {{ {git}, tag = "v0.2.0-nightly.17" }}\ndebussy-extra = {{ {git}, tag = "v0.2.0-nightly.15" }}\n'
    )
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"XDG_STATE_HOME": "/st"}, cwd=tmp_path))
    assert "discordant debussy-extra" in cli("instance", "show").output


@pytest.mark.proves("343:C7")
def test_instance_show_says_the_repository_s_position_as_the_console_reads_it(monkeypatch, tmp_path, cli):
    bare, folder, other = tmp_path / "bare.git", tmp_path / "demo", tmp_path / "other"

    def git(at, *args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-C", str(at), *args],
            check=True,
            capture_output=True,
        )

    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    subprocess.run(["git", "clone", "-q", str(bare), str(other)], check=True, capture_output=True)
    (other / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    git(other, "add", ".")
    git(other, "commit", "-qm", "first")
    git(other, "push", "-q", "origin", "HEAD:main")
    subprocess.run(["git", "clone", "-q", str(bare), str(folder)], check=True, capture_output=True)
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"XDG_STATE_HOME": "/st"}, cwd=folder))
    assert re.search(r"^repository [0-9a-f]{7} \(main → origin/main\): up to date$", cli("instance", "show").output, re.M)
    git(other, "commit", "-q", "--allow-empty", "-m", "second")
    git(other, "push", "-q", "origin", "HEAD:main")
    git(folder, "fetch", "-q")
    git(folder, "commit", "-q", "--allow-empty", "-m", "mine")
    (folder / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "B"\nversion = "0.1.0"\n')
    found = re.search(r"^repository .*$", cli("instance", "show").output, re.M)
    assert found
    line = found[0]
    assert line.endswith("(main → origin/main): 1 to pull, 1 not pushed, 1 modified")
    seen = wiring.debussy(wiring.settings()).instance.repository()  # the console's reading: the same figures
    assert (seen.behind, seen.ahead, seen.modified) == (1, 1, 1)
    assert "repository" not in json.loads(cli("instance", "show", "--json").output)  # --json stays About: it starts no git


def test_instance_show_says_where_the_repository_is_not_followed(monkeypatch, tmp_path, cli):
    (tmp_path / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"XDG_STATE_HOME": "/st"}, cwd=tmp_path))
    assert "repository - (not a git repository)" in cli("instance", "show").output
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x"], check=True
    )
    assert re.search(r"repository [0-9a-f]{7} \(main\): no upstream", cli("instance", "show").output)
    subprocess.run(["git", "-C", str(tmp_path), "checkout", "-q", "--detach"], check=True)
    assert re.search(r"repository - \(detached HEAD at [0-9a-f]{7}\)", cli("instance", "show").output)


def test_instance_show_says_nothing_to_migrate(monkeypatch, tmp_path, cli):
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"XDG_STATE_HOME": "/st"}, cwd=tmp_path))
    (tmp_path / "debussy.toml").write_text(
        '[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\nsteward = "debussy"\n[priority]\nposts = ["board-steward", "handler"]\n'
    )
    assert "to migrate" not in cli("instance", "show").output
    assert "former" not in json.loads(cli("instance", "show", "--json").output)["instance"]


def test_instance_show_says_why_a_declared_extension_is_not_loaded(monkeypatch, tmp_path, cli):
    (tmp_path / "debussy.toml").write_text(
        '[extensions.echo]\n[extensions.quiet]\nenabled = false\n[instance]\nid = "acme"\nname = "A"\nversion = "0.1.0"\n'
    )
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"XDG_STATE_HOME": "/st"}, cwd=tmp_path))
    r = cli("instance", "show")
    assert r.exit_code == 0 and "extension echo absent (aucun paquet installé n'expose le point d'entrée 'echo'" in r.output
    assert "extension quiet off\n" in r.output
    assert {e["name"]: e["state"] for e in json.loads(cli("instance", "show", "--json").output)["extensions"]} == {
        "echo": "absent",
        "quiet": "off",
    }


def test_instance_show_says_which_commit_runs_from_a_checkout(monkeypatch, tmp_path, cli):
    src = tmp_path / "src"
    git = ["git", "-C", str(src), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(src)], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "one"], check=True)
    head = subprocess.run([*git, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"DEBUSSY_HOME": str(src)}, cwd=tmp_path))
    assert f"debussy {debussy_version()} (commit {head})" in cli("instance", "show").output
    j = json.loads(cli("instance", "show", "--json").output)
    assert (j["checkout"], j["commit"]) == (str(src), head)


def test_instance_dev_is_an_unknown_command(monkeypatch, tmp_path, cli):
    (tmp_path / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"XDG_STATE_HOME": "/st"}, cwd=tmp_path))
    assert cli("instance", "dev").exit_code == 2
    shown = cli("instance", "show")
    assert "instance acme (Acme) 0.1.0\n" in shown.output and "dev" not in json.loads(cli("instance", "show", "--json").output)


def test_a_bad_definition_is_exit_2(monkeypatch, tmp_path, cli):
    (tmp_path / "debussy.toml").write_text("[instance]\nid = 'Bad Id'\n")
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({}, cwd=tmp_path))
    r = cli("instance", "show")
    assert r.exit_code == 2 and "BAD_INSTANCE" in r.output


# ---- update check, apply


def test_update_check_says_how_far_behind_debussy_is(world, cli):
    assert "nothing published yet" in cli("update", "check").output
    world.published[:] = ["0.0.0"]
    assert "up to date (latest 0.0.0)" in cli("update", "check").output
    world.published[:] = ["0.0.0", "0.2.0", "0.1.0"]
    r = cli("update", "check")
    assert r.exit_code == 0 and r.output.splitlines()[:2] == ["debussy 0.0.0", "2 versions behind: 0.1.0, 0.2.0 (latest 0.2.0)"]
    j = json.loads(cli("update", "check", "--json").output)
    assert j["behind"] == ["0.1.0", "0.2.0"] and j["up_to_date"] is False


def test_update_check_on_the_nightly_channel_says_so():
    c = UpdateCheck(by="tag", channel="nightly", running="0.2.0-nightly.1", latest="0.2.0", behind=["0.2.0"], source="u", checked_at="t")
    assert said(c).splitlines()[:2] == ["debussy 0.2.0-nightly.1 (channel nightly)", "1 version behind: 0.2.0 (latest 0.2.0)"]


def test_update_check_with_debussy_s_repository_unreachable_is_exit_1(world, cli):
    world.upstream_down = True
    r = cli("update", "check")
    assert r.exit_code == 1 and "UPSTREAM" in r.output


def test_installed_start_lays_the_console_out_in_the_state_then_builds_it(monkeypatch, tmp_path, installed_verb, FakeStack):
    src = tmp_path / "wheel"
    (src / "app").mkdir(parents=True)
    (src / "package.json").write_text("{}")
    monkeypatch.setattr(stack, "SHIPPED", src)
    fake = FakeStack()
    r = installed_verb(fake, "start")
    assert r.exit_code == 0 and f"laid out in {tmp_path / 'state' / 'console'}" in r.output
    assert fake.calls[0] == ("run", ["install", "build"]) and (tmp_path / "state" / "console" / "package.json").is_file()


def test_start_puts_back_the_build_of_its_sources_set_aside_and_builds_nothing(monkeypatch, tmp_path, installed_verb, FakeStack):
    src = tmp_path / "wheel"
    (src / "app").mkdir(parents=True)
    monkeypatch.setattr(stack, "SHIPPED", src)
    installed_verb(FakeStack(), "start")  # lays the sources out
    c = tmp_path / "state" / "console"
    kept = c / stack.ASIDE / stack.sources_key(c)  # a build of these sources, set aside when another one served
    (kept / "server").mkdir(parents=True)
    (kept / "server" / "index.mjs").write_text("")
    (kept / stack.MARKER).write_text(stack.sources_key(c))
    fake = FakeStack()
    r = installed_verb(fake, "start")
    assert r.exit_code == 0 and "set aside serves again" in r.output and (c / ".output" / "server" / "index.mjs").is_file()
    assert "build" not in fake.calls[0][1]


def test_installed_start_refuses_dev_and_update_apply_refuses_without_a_pin(installed_verb, FakeStack):
    r = installed_verb(FakeStack(), "start", "--dev")
    assert r.exit_code == 1 and "--dev runs the console from Debussy's checkout" in r.output
    fake = FakeStack()
    r = installed_verb(fake, "update", "apply")
    assert r.exit_code == 3 and "NO_PIN" in r.output and fake.calls == []  # its instance pins no tag: nothing to move, nothing run


PINNED = '[tool.uv.sources]\ndebussy-cli = {{ git = "https://example.org/d.git", tag = "v{tag}", subdirectory = "core/cli" }}\n'


def pinned_on(world, monkeypatch, tmp_path, tag="0.0.0"):
    """The installed instance `tmp_path/acme` pinning `tag`, its runtime the world's, whose upstream publishes 0.1.0."""
    (tmp_path / "acme").mkdir(exist_ok=True)
    (tmp_path / "acme" / "pyproject.toml").write_text(PINNED.format(tag=tag))
    world.published = ["0.1.0"]
    monkeypatch.setattr(wiring, "debussy", lambda s=None: world.debussy_for(s or wiring.settings()))
    shipped = tmp_path / "wheel"  # the console's sources the installed package carries
    (shipped / "app").mkdir(parents=True, exist_ok=True)
    (shipped / "package.json").write_text("{}")
    monkeypatch.setattr(stack, "SHIPPED", shipped)
    return tmp_path / "acme" / "pyproject.toml"


def test_update_apply_on_an_installed_debussy_in_a_folder_with_no_draft_moves_its_pin_in_place_then_syncs(
    world, monkeypatch, tmp_path, installed_verb, FakeStack
):
    monkeypatch.setattr(checkout, "locked", lambda folder: None)  # `uv lock` is the network's
    pin = pinned_on(world, monkeypatch, tmp_path)
    fake = FakeStack()
    r = installed_verb(fake, "update", "apply")
    assert r.exit_code == 0, r.output
    assert "no pull request" in r.output and pin.read_text() == PINNED.format(
        tag="0.1.0"
    )  # the folder is in no repository: nothing to publish
    assert fake.calls == [("run, to the terminal", ["sync"])]  # no checkout to pull; the new code builds its own console at start


def test_an_installed_update_whose_sync_fails_exits_1_and_says_the_way_out(world, monkeypatch, tmp_path, installed_verb, FakeStack):
    monkeypatch.setattr(checkout, "locked", lambda folder: None)
    pinned_on(world, monkeypatch, tmp_path)
    fake = FakeStack(fail="sync failed (exit 1)")
    r = installed_verb(fake, "update", "apply")
    assert r.exit_code == 1 and "pins it again" in r.output and fake.calls == [("run, to the terminal", ["sync"])]


def installed_update(tmp_path, target="0.1.0"):
    """A `wait` that asks an update of the installed Debussy (its state in `tmp_path/state`) and sees it asked."""

    def wait(until):
        Cycle(tmp_path / "state", clock=lambda: "now")._ask("update", target)
        assert until()
        return stack.RESTART

    return wait


def test_an_installed_debussy_that_runs_follows_the_pin_a_merge_moved_syncs_and_runs_the_new_code(
    world, monkeypatch, tmp_path, installed_verb, FakeStack
):
    pin = pinned_on(world, monkeypatch, tmp_path)
    pin.write_text(PINNED.format(tag="0.1.0"))  # what the merge of « Pin Debussy 0.1.0 » and the alignment left in the root
    monkeypatch.setattr(wiring, "reexec", lambda: (_ for _ in ()).throw(Reexec()))
    fake = FakeStack(waits=[installed_update(tmp_path)])
    r = installed_verb(fake, "start")
    assert isinstance(r.exception, Reexec), r.output
    # the packages synced, then the next console built beside the one that serves, while Debussy runs
    assert [c[1] for c in fake.calls if c[0] == "run, to the terminal"] == [["sync"], ["install", "build"]]
    assert fake.calls[-1] == ("down",) and pin.read_text() == PINNED.format(tag="0.1.0")
    assert "update ready: to 0.1.0, " in r.output


def test_an_installed_update_that_fails_while_debussy_runs_stops_nothing_and_says_the_way_out(
    world, monkeypatch, tmp_path, installed_verb, FakeStack
):
    pin = pinned_on(world, monkeypatch, tmp_path)
    pin.write_text(PINNED.format(tag="0.1.0"))
    monkeypatch.setattr(wiring, "reexec", lambda: pytest.fail("no new code to run"))
    fake = FakeStack(waits=[installed_update(tmp_path), lambda until: None])

    syncs = []

    def run(steps, logged=True):
        if not logged:
            syncs.append([s.name for s in steps])
            raise stack.StartError("sync failed (exit 1)")

    fake.run = run
    r = installed_verb(fake, "start")
    assert r.exit_code == 0, r.output
    assert "Debussy keeps running as it was" in r.output and "pins it again" in r.output and pin.read_text() == PINNED.format(tag="0.1.0")
    assert syncs == [["sync"]]  # nothing is written back: the pin is the merge's
    done = Cycle(tmp_path / "state").phase()
    assert (done.state, done.why) == ("failed", "sync failed (exit 1)")


# ---- creating an instance: `debussy instance init`, and `debussy start` where there is none


def test_instance_init_writes_the_definition_and_the_pin(tmp_path, bare):
    r = bare("instance", "init", "--name", "Acme", "--product", "acme/shop", "--folder", "acme")
    folder = tmp_path / "work" / "acme"
    # made: the first login is founded by `debussy start`, not here
    assert r.exit_code == 0 and "no Director has a login" not in r.output, r.output
    assert (
        f"instance acme (Acme) created in {folder}: debussy.toml, pyproject.toml, .gitignore, library.toml; product acme/shop" in r.output
    )
    assert "debussy board create" not in r.output  # the console guides the first board now (ADR 0117)
    assert f'tag = "v{released(debussy_version())}"' in (folder / "pyproject.toml").read_text() and not (folder / ".git").exists()


@pytest.mark.proves("421:C1")
def test_init_asks_three_questions_and_one_confirmation_and_its_last_line_gives_the_console(tmp_path, bare):
    r = bare("instance", "init", "--dev", tty=True, input="Acme\nacme/shop\nfr\ny\n" + LOGIN)
    asked = [
        q
        for q in ("Name of the instance", "Product, the repository", "Language of the console", "Plug jcbianic/debussy-templates")
        if q in r.output
    ]
    assert len(asked) == 4 and r.output.count("[Y/n]") == 1, r.output  # the three questions, and the one confirmation
    assert bare.equipped == [tmp_path / "work"]
    last = r.output.strip().splitlines()[-1]
    assert "http://127.0.0.1:3150" in last and "debussy instance setup" in last


@pytest.mark.proves("421:C1")
def test_init_ends_on_the_console_even_when_the_login_is_left_to_set(tmp_path, bare):
    r = bare("instance", "init", "--name", "Acme", "--product", "acme/shop", "--folder", "acme")
    assert r.exit_code == 1 and "no Director has a login" in r.output
    assert r.output.strip().splitlines()[-1].startswith("next:") and "http://127.0.0.1:3150" in r.output.splitlines()[-1]


@pytest.mark.proves("421:C2")
def test_a_no_to_the_library_plugs_nothing_and_still_goes_to_the_end(tmp_path, bare):
    r = bare("instance", "init", "--no-library", "--name", "Acme", "--product", "acme/shop", "--folder", "acme")
    folder = tmp_path / "work" / "acme"
    assert (folder / "debussy.toml").is_file() and not (folder / "library.toml").exists() and bare.equipped == []
    r = bare("instance", "init", "--dev", tty=True, input="Acme\nacme/shop\nfr\nn\n" + LOGIN, here=tmp_path / "other")
    assert r.exit_code == 0 and not (tmp_path / "other" / "library.toml").exists() and bare.equipped == []


def test_a_library_that_does_not_answer_says_what_is_left_and_the_init_goes_on(tmp_path, bare):
    bare.equips = Equipped(done=["source"], left="agent", why="hors ligne")
    r = bare("instance", "init", "--name", "Acme", "--product", "acme/shop", "--folder", "acme")
    assert "equip: agent left (hors ligne)" in r.output and "debussy instance setup --equip" in r.output
    assert (tmp_path / "work" / "acme" / "library.toml").is_file()


def test_a_new_instance_lists_no_file_it_refuses_as_a_board(tmp_path, bare):
    """A new instance ships no board: a file of `init`'s would carry an id no registry emitted (ADR 0076), refused at every list."""
    bare("instance", "init", "--name", "Acme", "--product", "acme/shop", "--folder", "acme")
    r = bare("board", "list", here=tmp_path / "work" / "acme")
    assert r.exit_code == 0 and "not a board" not in r.output and "0 of 0 board(s)" in r.output, r.output


def test_instance_init_takes_the_console_s_language_fr_by_default_and_refuses_another(tmp_path, bare):
    bare("instance", "init", "--name", "Acme", "--product", "acme/shop", "--folder", "fr")
    bare("instance", "init", "--name", "Acme", "--product", "acme/shop", "--folder", "en", "--language", "en")
    assert 'language = "fr"' in (tmp_path / "work" / "fr" / "debussy.toml").read_text()
    assert 'language = "en"' in (tmp_path / "work" / "en" / "debussy.toml").read_text()
    r = bare("instance", "init", "--name", "Acme", "--product", "acme/shop", "--folder", "de", "--language", "de")
    assert r.exit_code == 2 and not (tmp_path / "work" / "de" / "debussy.toml").exists()


def test_debussy_init_is_short_for_instance_init(tmp_path, bare):
    r = bare("init", "--name", "Acme", "--product", "acme/shop", "--folder", "acme")
    assert r.exit_code == 0 and "instance acme (Acme) created" in r.output and (tmp_path / "work" / "acme" / "pyproject.toml").is_file()


def test_instance_init_asks_on_a_terminal_and_is_invalid_without_one(bare):
    assert bare("instance", "init", "--name", "Démo").exit_code == 2  # no Product, nobody to ask
    r = bare("instance", "init", tty=True, input="\nacme/app\n\n\n\n")
    assert r.exit_code == 0 and "instance work (work) created" in r.output and "Login" not in r.output  # the folder's name, by default


def test_instance_init_is_refused_in_debussy_s_checkout(tmp_path, bare):
    r = bare("instance", "init", "--name", "x", "--product", "a/b", here=tmp_path / "home" / "core")
    assert r.exit_code == 2 and "IN_CHECKOUT" in r.output and not (tmp_path / "home" / "core" / "debussy.toml").exists()


def test_start_without_an_instance_and_nobody_to_ask_does_not_start(tmp_path, bare):
    r = bare("start")
    assert r.exit_code == 1 and "no instance in" in r.output and "debussy instance init" in r.output
    assert not (tmp_path / "work" / "debussy.toml").exists()


def test_start_without_an_instance_offers_one_then_starts_for_it(tmp_path, bare):
    r = bare("start", tty=True, input="y\nDémo\nacme/app\n\n\n\n")
    assert r.exit_code == 0, r.output
    assert "Create one here?" in r.output and "instance demo (Démo) created" in r.output and "debussy is up" in r.output
    assert (tmp_path / "state" / "debussy" / "demo" / "debussy.sqlite").exists()  # its ledger, out of its folder


def test_start_opens_on_the_brand(monkeypatch, bare, start_cmd, FakeStack):
    monkeypatch.setattr(brand, "banner", lambda: typer.echo("THE MOON"))
    assert bare("start").output.startswith("THE MOON\n")  # the drawing itself, and when it shows, are brand's (test_brand.py)


def test_an_installed_debussy_says_its_version_alone_in_the_block(monkeypatch, tmp_path, installed_verb, FakeStack):
    (tmp_path / "wheel" / "app").mkdir(parents=True)
    (tmp_path / "wheel" / "package.json").write_text("{}")
    monkeypatch.setattr(stack, "SHIPPED", tmp_path / "wheel")
    r = installed_verb(FakeStack(), "start")
    block = r.output.split("debussy is up")[1]
    assert r.exit_code == 0 and f"version   debussy {debussy_version()}\n" in block and "dev" not in block and "checkout" not in block


def test_start_says_no_local_path_unless_asked(tmp_path, start_cmd, FakeStack):
    quiet = start_cmd(FakeStack()).output
    assert str(tmp_path) not in quiet.split("debussy is up")[0] and "ledger v" in quiet
    said = start_cmd(FakeStack(), "--verbose").output.splitlines()[0]
    assert f"(checkout {tmp_path})" in said and f"for demo ({tmp_path / 'demo'})" in said


def test_start_refuses_while_claude_is_out_of_the_shell_s_reach(verb, FakeStack):
    fake = FakeStack()
    r = verb(fake, "start", env={"DEBUSSY_CLAUDE": "no-such-claude-anywhere"})
    assert r.exit_code == 1 and "Claude Code (no-such-claude-anywhere) is not found" in r.output and "DEBUSSY_CLAUDE" in r.output
    assert fake.calls == []  # nothing started


def _no_login(tmp_path, verb, fake, *args, env=None, **kw):
    """`debussy start` on a runtime with no login: where it is, and what it said."""
    other = tmp_path / "other"
    return other, verb(fake, "start", *args, env={"DEBUSSY_RUNTIME": str(other), **(env or {})}, **kw)


@pytest.mark.proves("413:C1")
def test_a_local_hub_with_no_login_starts_without_a_terminal_and_prints_the_link_with_its_key(tmp_path, verb, FakeStack):
    other, r = _no_login(tmp_path, verb, FakeStack())
    assert r.exit_code == 0, r.output
    key = (other / "director.key").read_text().strip()
    assert f"open      http://127.0.0.1:3150/login#{key}\n" in r.output
    assert not (other / "directors.json").exists() or Settings.from_env({"DEBUSSY_RUNTIME": str(other)}).directors.logins() == []


@pytest.mark.proves("413:C2")
def test_on_a_terminal_a_local_hub_asks_no_login(monkeypatch, tmp_path, verb, FakeStack):
    monkeypatch.setattr(wiring, "interactive", lambda: True)
    _, r = _no_login(tmp_path, verb, FakeStack(), input="")
    assert r.exit_code == 0, r.output
    assert "Login" not in r.output and "login#" in r.output


@pytest.mark.proves("413:C9")
@pytest.mark.parametrize(
    "extra", [{"env": {"DEBUSSY_LISTEN_ADDRESS": PRIVATE}}, {"toml": f'[runners]\nlisten = "{PRIVATE}"\n'}], ids=["console", "runners"]
)
def test_an_exposed_hub_or_a_runners_door_still_asks_the_first_login_on_a_terminal(monkeypatch, tmp_path, verb, FakeStack, extra):
    fake = FakeStack()
    other, r = _no_login(tmp_path, verb, fake, **extra)
    assert r.exit_code == 1 and "no Director has a login" in r.output and fake.calls == []  # no terminal
    monkeypatch.setattr(wiring, "interactive", lambda: True)
    r = verb(
        fake,
        "start",
        env={"DEBUSSY_RUNTIME": str(other), **extra.get("env", {})},
        toml=extra.get("toml", ""),
        input="jc\nJc\nun bon mot de passe\nun bon mot de passe\n",
    )
    assert "the login jc is set" in r.output and "login#" not in r.output


def test_with_no_console_the_first_login_is_asked_on_a_terminal(monkeypatch, tmp_path, verb, FakeStack):
    fake = FakeStack()
    other, r = _no_login(tmp_path, verb, fake, "--no-console")
    assert r.exit_code == 1 and "no Director has a login" in r.output and fake.calls == []
    monkeypatch.setattr(wiring, "interactive", lambda: True)
    r = verb(fake, "start", "--no-console", env={"DEBUSSY_RUNTIME": str(other)}, input="jc\nJc\nun bon mot de passe\nun bon mot de passe\n")
    assert r.exit_code == 0 and "the login jc is set" in r.output


def test_once_a_login_exists_the_link_carries_no_key(start_cmd, FakeStack):
    r = start_cmd(FakeStack())
    assert "open      http://127.0.0.1:3150/login\n" in r.output and "login#" not in r.output


def test_a_terminal_that_gives_three_logins_that_do_not_read_does_not_start(monkeypatch, tmp_path, verb, FakeStack):
    monkeypatch.setattr(wiring, "interactive", lambda: True)
    fake = FakeStack()
    r = verb(fake, "start", "--no-console", env={"DEBUSSY_RUNTIME": str(tmp_path / "other")}, input="jc\nJc\ncourt\ncourt\n" * 3)
    assert r.exit_code == 1 and "no valid login set" in r.output and fake.calls == []


def test_a_person_answers_only_on_a_terminal(monkeypatch):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False, raising=False)
    assert wiring.interactive() is False


def test_start_offers_no_instance_in_debussy_s_checkout_and_takes_a_no(tmp_path, bare):
    r = bare("start", tty=True, here=tmp_path / "home")
    assert r.exit_code == 1 and "Debussy's checkout holds none" in r.output
    r = bare("start", tty=True, input="n\n")
    assert r.exit_code == 1 and not (tmp_path / "work" / "debussy.toml").exists()


def test_start_says_first_which_debussy_runs_and_for_which_instance(tmp_path, start_cmd, FakeStack):
    r = start_cmd(FakeStack())
    assert r.exit_code == 0 and r.output.splitlines()[0] == f"debussy {debussy_version()} (dev) for demo"


def test_in_a_folder_that_holds_files_start_asks_with_no_as_the_default_and_says_so(tmp_path, bare):
    work = tmp_path / "work"
    (work / "notes").mkdir(parents=True)
    (work / "a.txt").write_text("x")
    r = bare("start", tty=True, input="\n")
    assert r.exit_code == 1 and "which holds 2 entries already. Create one here anyway? [y/N]" in r.output
    assert not (work / "debussy.toml").exists()


def test_init_dev_pins_the_checkout_by_path_and_writes_nothing_in_the_ledger(tmp_path, cli, bare):
    r = bare("instance", "init", "--name", "Dev", "--product", "jcbianic/debussy", "--dev", tty=True, input="\n\n")
    pin = (tmp_path / "work" / "pyproject.toml").read_text()
    assert f'path = "{tmp_path / "home" / "core" / "cli"}", editable = true' in pin and "tag =" not in pin
    assert "dev = true" not in (tmp_path / "work" / "debussy.toml").read_text()
    assert not (tmp_path / "state" / "debussy" / "dev" / "debussy.sqlite").exists()  # nothing is said to a ledger
    r = bare("instance", "init", "--folder", "other", tty=True, input="Other\nacme/app\n\ny\n\n")
    assert "Pin this checkout" in r.output and "editable = true" in (tmp_path / "work" / "other" / "pyproject.toml").read_text()
    r = bare("instance", "init", "--folder", "third", tty=True, input="Third\nacme/app\n\n\n\n")  # no: the tag
    assert f'tag = "v{released(debussy_version())}"' in (tmp_path / "work" / "third" / "pyproject.toml").read_text()


def test_an_installed_debussy_has_no_checkout_to_pin(monkeypatch, tmp_path, cli):
    from debussy.kernel import settings as kernel_settings

    monkeypatch.setattr(kernel_settings, "checkout", lambda start=None: None)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "state")}))
    monkeypatch.setattr(wiring, "interactive", lambda: False)
    r = cli("instance", "init", "--name", "Dev", "--product", "a/b", "--dev")
    assert r.exit_code == 1 and "NO_CHECKOUT" in r.output and not (tmp_path / "debussy.toml").exists()


# ---- update apply on a Debussy that runs: asked of the `debussy start` that runs, which pulls, syncs and runs the new code


class Reexec(Exception):
    """What the tests' `wiring.reexec` raises instead of replacing the process."""


def test_once_up_after_an_update_the_steward_is_asked_to_check_the_boards(world, monkeypatch, tmp_path, start_cmd, FakeStack):
    monkeypatch.setattr(wiring, "debussy", lambda s=None: world.debussy_for(s or wiring.settings()))
    cycle = Cycle(tmp_path / "runtime", clock=lambda: "now")
    cycle._ask("update")
    cycle.take()  # what the former code did before it ran this one
    r = start_cmd(FakeStack())
    assert r.exit_code == 0 and "the update is checked by session " in r.output, r.output
    assert [s.role for s in world.sessions.find(role="instance-steward")] == ["instance-steward"]
    assert "Debussy vient d'être mis à jour" in world.agent.launches[-1][0].prompt


def test_a_plain_start_or_a_restart_checks_nothing(world, monkeypatch, tmp_path, start_cmd, FakeStack):
    monkeypatch.setattr(wiring, "debussy", lambda s=None: pytest.fail("nothing to check"))
    assert "checked" not in start_cmd(FakeStack()).output


def test_a_check_that_cannot_start_never_stops_debussy(world, monkeypatch, tmp_path, start_cmd, FakeStack):
    class Bare:
        class instance:
            @staticmethod
            def verify():
                raise DomainError(Kind.NOT_FOUND, "NO_INSTANCE", "aucune instance")

    monkeypatch.setattr(wiring, "debussy", lambda s=None: Bare if s is None else world.debussy_for(s))
    cycle = Cycle(tmp_path / "runtime", clock=lambda: "now")
    cycle._ask("update")
    cycle.take()
    r = start_cmd(FakeStack())
    assert r.exit_code == 0 and "VERIFY: " in r.output and "debussy is up" in r.output


def test_reexec_runs_the_same_command_again_in_this_process(monkeypatch):
    seen = []
    monkeypatch.setattr(os, "execv", lambda path, argv: seen.append((path, argv)))
    wiring.reexec()
    assert seen == [(sys.executable, sys.orig_argv)]


def test_tell_attaches_files_and_a_missing_one_is_not_found(world, tmp_path, cli):
    f = tmp_path / "photo.png"
    f.write_bytes(b"\x89PNG")
    r = cli("session", "tell", "--name", "a", "--create", "--cwd", "/w", "regarde", "--file", str(f))
    assert r.exit_code == 0
    [m] = world.sessions.get("a").messages
    assert [x.label for x in m.files] == ["photo.png"] and "photo.png" in world.agent.launches[0][0].prompt
    assert cli("session", "tell", "--name", "a", "--file", str(tmp_path / "none.png")).exit_code == 1


LAYER = (
    '<svg class="curtain__layer" viewBox="0 0 4 4" style="--sk-x:0;--sk-y:0;--sk-w:4;--sk-h:4" aria-hidden="true">'
    '<path class="curtain__ink" d="M0 0h4v1h-4z"/></svg>\n'
)


def test_instance_curtain_accepts_a_scene_says_its_weight_and_refuses_with_the_reason(tmp_path, verb, FakeStack):
    said = verb(FakeStack(), "instance", "curtain")
    assert said.exit_code == 0 and "no curtain: the lake" in said.output
    declared = 'curtain = "curtain.svg"\n'
    (tmp_path / "demo").mkdir(exist_ok=True)
    (tmp_path / "demo" / "curtain.svg").write_text(LAYER * 2)
    r = verb(FakeStack(), "instance", "curtain", toml=declared)
    assert r.exit_code == 0 and "curtain.svg: 2 layers" in r.output and f"{len(LAYER) * 2} bytes" in r.output
    assert '"layers": 2' in verb(FakeStack(), "instance", "curtain", "--json", toml=declared).output
    (tmp_path / "demo" / "curtain.svg").write_text(LAYER + "<script>x</script>\n")
    bad = verb(FakeStack(), "instance", "curtain", toml=declared)
    assert bad.exit_code == 2 and "BAD_CURTAIN" in bad.output and "ligne 2 : <script> n'est pas un calque" in bad.output


def test_instance_orphans_says_each_reference_that_leads_nowhere_and_exits_0(world, monkeypatch, tmp_path, verb, FakeStack):
    env = {"DEBUSSY_INSTANCE": str(tmp_path / "demo"), "DEBUSSY_RUNTIME": str(tmp_path / "runtime")}
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy_for(Settings.from_env(env)))
    sound = verb(FakeStack(), "instance", "orphans")
    assert sound.exit_code == 0 and "no orphan reference" in sound.output
    world.define("zz9", poste.stub("Requêtes", "steward:meta"))
    r = verb(FakeStack(), "instance", "orphans")
    assert r.exit_code == 0 and 'boards/zz9.toml  for = "steward:meta"' in r.output and "no orphan" not in r.output
    listed = json.loads(verb(FakeStack(), "instance", "orphans", "--json").output)
    assert listed == [{"file": "boards/zz9.toml", "key": "for", "target": "steward:meta"}]


def test_setup_equip_asks_the_library_again_then_says_where_the_setup_stands(world, monkeypatch, tmp_path, verb, FakeStack):
    env = {"DEBUSSY_INSTANCE": str(tmp_path / "demo"), "DEBUSSY_RUNTIME": str(tmp_path / "runtime")}
    monkeypatch.setattr(wiring, "debussy", lambda s=None: world.debussy_for(Settings.from_env(env)))
    asked: list[Path] = []

    def equipped(s):
        asked.append(s.instance.folder)
        return Equipped(done=["source", "agent", "persona", "cast"], left="")

    monkeypatch.setattr(instance, "equipped", equipped)
    r = verb(FakeStack(), "instance", "setup", "--equip", toml='product = "acme/app"\n')
    assert r.exit_code == 0 and asked == [tmp_path / "demo"] and "equipped" in r.output and "[x] product" in r.output


def test_equipping_opens_the_registry_and_never_migrates_it_nor_inscribes_an_engine(world, monkeypatch, tmp_path):
    """Only `debussy start` migrates and says which Debussy is the ledger's engine (AGENTS.md, One ledger): `init_ledger` is never asked."""

    def boom(*_a, **_k):
        raise AssertionError("init_ledger: only `debussy start` migrates the ledger")

    monkeypatch.setattr("debussy.build.init_ledger", boom)
    monkeypatch.setattr(instance, "init_ledger", boom, raising=False)
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "debussy.toml").write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\nproduct = "acme/app"\n')
    s = Settings.from_env({"DEBUSSY_INSTANCE": str(tmp_path / "demo"), "DEBUSSY_RUNTIME": str(tmp_path / "runtime")})
    d = world.debussy_for(s)
    monkeypatch.setattr(d.instance, "equip", lambda caller: Equipped(done=["source"], left="agent", why="hors ligne"))
    monkeypatch.setattr(wiring, "debussy", lambda s=None: d)
    assert instance.equipped(s).left == "agent"


@pytest.mark.proves("421:C3")
def test_instance_setup_says_each_step_the_next_one_and_the_console_and_its_json_is_the_keeper_s(
    world, monkeypatch, tmp_path, verb, FakeStack
):
    toml = 'product = "acme/app"\n'
    env = {"DEBUSSY_INSTANCE": str(tmp_path / "demo"), "DEBUSSY_RUNTIME": str(tmp_path / "runtime")}
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy_for(Settings.from_env(env)))
    r = verb(FakeStack(), "instance", "setup", toml=toml)
    assert r.exit_code == 0
    lines = r.output.splitlines()
    assert lines[0] == "[x] product   acme/app" and lines[1].startswith("[ ] library")
    assert [line[4:].split()[0] for line in lines[:7]] == ["product", "library", "steward", "proposal", "board", "agents", "card"]
    assert "next library" in r.output and "http://127.0.0.1:3150" in r.output
    j = json.loads(verb(FakeStack(), "instance", "setup", "--json", toml=toml).output)
    assert j == world.debussy_for(Settings.from_env(env)).instance.setup().model_dump()
