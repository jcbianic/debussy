import json
import os
import subprocess
import sys

import pytest
from typer.testing import CliRunner

from debussy.instance import UpdateCheck, last_restart
from debussy.kernel.caller import Caller
from debussy.kernel.instance import debussy_version
from debussy.kernel.settings import Settings
from debussy.session import Start, Tell
from debussy_cli import app as debussy
from debussy_cli import common, stack, wiring
from debussy_cli.checkout import said

run = CliRunner()


def invoke(world, monkeypatch, *args, env=None):
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy)
    for k in ("DEBUSSY_SESSION_ID",):
        monkeypatch.delenv(k, raising=False)
    for k, v in (env or {}).items():
        monkeypatch.setenv(k, v)
    return run.invoke(debussy.app, list(args))


def session(world, *args):
    return invoke_with(world, ["session", *args])


def invoke_with(world, args, env=None):
    mp = pytest.MonkeyPatch()
    try:
        return invoke(world, mp, *args, env=env)
    finally:
        mp.undo()


def start(world, name="alpha", text="x", **kw):
    return world.sessions.tell(Tell(name=name, text=text, start=Start(**kw)))


# ---- tell


def test_tell_starts_a_session_and_prints_the_outcome(world, monkeypatch):
    r = invoke(world, monkeypatch, "session", "tell", "--name", "alpha", "salut", "à", "tous", "--cwd", "/w")
    assert r.exit_code == 0 and r.output.strip() == "started alpha run 1"
    assert world.agent.launches[0][0].prompt == "salut à tous"  # the words are joined


def test_id_is_an_alias_of_name(world, monkeypatch):
    t = start(world)
    assert invoke(world, monkeypatch, "session", "show", "--id", t.session[:6]).exit_code == 0


def test_tell_reads_a_prompt_file(world, monkeypatch, tmp_path):
    f = tmp_path / "p.md"
    f.write_text("depuis un fichier")
    assert invoke(world, monkeypatch, "session", "tell", "--name", "a", "--create", "--prompt-file", str(f)).exit_code == 0
    assert world.agent.launches[0][0].prompt == "depuis un fichier"
    r = invoke(world, monkeypatch, "session", "tell", "--name", "a", "--prompt-file", str(tmp_path / "none"))
    assert r.exit_code == 1 and "FILE" in r.output


def test_tell_with_a_thread_and_a_role_and_list_shows_id_owner_role_and_thread(world, monkeypatch):
    args = ("session", "tell", "--name", "alpha", "x", "--thread", "fil-1", "--role", "checker", "--owner", "ticket:12")
    assert invoke(world, monkeypatch, *args).exit_code == 0
    out = invoke(world, monkeypatch, "session", "list").output
    sid = world.sessions.get("alpha").session.id
    assert sid[:8] in out and "ticket:12" in out and "checker" in out and "fil-1" in out and "1/4 running" in out


def test_queued_outcome_exit_0(world, monkeypatch):
    invoke(world, monkeypatch, "session", "tell", "--name", "a", "x", "--create")
    r = invoke(world, monkeypatch, "session", "tell", "--name", "a", "y")
    assert r.exit_code == 0 and r.output.startswith("queued a")


def test_held_outcome_exit_0_with_its_reason(world, monkeypatch):
    world = type(world)(cap=1)
    start(world, "a")
    r = invoke(world, monkeypatch, "session", "tell", "--name", "b", "x", "--create")
    assert r.exit_code == 0 and r.output.startswith("held b") and "en attente d'une place" in r.output


def test_tell_json(world, monkeypatch):
    out = json.loads(invoke(world, monkeypatch, "session", "tell", "--name", "a", "x", "--create", "--json").output)
    assert out["outcome"] == "started" and out["name"] == "a"


# ---- exit codes


def test_exit_codes(world, monkeypatch):
    assert invoke(world, monkeypatch, "session", "tell", "--name", "ghost", "x").exit_code == 1  # unknown, no start options
    assert invoke(world, monkeypatch, "session", "show", "--name", "ghost").exit_code == 1
    invoke(world, monkeypatch, "session", "tell", "--name", "alpha", "x", "--cwd", "/w")
    assert invoke(world, monkeypatch, "session", "tell", "--name", "alpha", "x", "--cwd", "/w").exit_code == 3  # it exists
    world.paused = True
    assert invoke(world, monkeypatch, "session", "tell", "--name", "alpha", "y").exit_code == 3  # refused by a hard gate


def test_a_rejected_request_is_exit_2_not_a_traceback(world, monkeypatch):
    r = invoke(world, monkeypatch, "session", "tell", "--name", "a", "--create")  # no text
    assert r.exit_code == 2 and "text" in r.output and "Traceback" not in r.output
    assert invoke(world, monkeypatch, "session", "tell", "x").exit_code == 2  # no name, nothing to start it with
    assert invoke(world, monkeypatch, "session", "stop").exit_code == 2
    assert invoke(world, monkeypatch, "session", "archive").exit_code == 2
    assert invoke(world, monkeypatch, "session", "tell", "--name", "a", "x", "--owner", "engine:x").exit_code == 2


def test_a_usage_error_is_exit_2(world, monkeypatch):
    assert invoke(world, monkeypatch, "session", "list", "--limit", "-1").exit_code == 2
    assert invoke(world, monkeypatch, "session", "nope").exit_code == 2


def test_an_error_prints_its_code_and_reason(world, monkeypatch):
    r = invoke(world, monkeypatch, "session", "show", "--name", "ghost")
    assert r.exit_code == 1 and r.output.startswith("NOT_FOUND:")


# ---- show


def test_show_prints_owner_requester_role_thread_runs_and_messages(world, monkeypatch):
    invoke(world, monkeypatch, "session", "tell", "--name", "alpha", "salut", "--create", "--thread", "fil-1")
    out = invoke(world, monkeypatch, "session", "show", "--name", "alpha").output
    assert "owner director  requester director  role -  thread fil-1" in out and "run 1 starting" in out
    assert "[director] salut (delivered)" in out


def test_show_prints_the_result_and_every_run(world, monkeypatch):
    t = start(world)
    world.agent.finish(t.run, result="le résultat")
    world.sessions.sweep()
    out = invoke(world, monkeypatch, "session", "show", "--name", "alpha", "--runs").output
    assert "--- result\nle résultat" in out and f"run 1 {t.run} done" in out


def test_show_steps_and_json(world, monkeypatch):
    t = start(world, "a")
    world.agent.say(t.run, "je travaille")
    out = json.loads(invoke(world, monkeypatch, "session", "show", "--name", "a", "--steps", "3", "--json").output)
    assert out["steps"][0]["text"] == "je travaille"
    assert "step say je travaille" in invoke(world, monkeypatch, "session", "show", "--name", "a", "--steps", "3").output


def test_show_wait_returns_when_the_run_ended(world, monkeypatch):
    t = start(world, "a")
    world.agent.finish(t.run, result="fini")
    out = invoke(world, monkeypatch, "session", "show", "--name", "a", "--wait", "2").output
    assert "run 1 done" in out and "fini" in out


def test_show_without_a_name_is_the_declared_session(world, monkeypatch):
    t = start(world, "alpha")
    assert "alpha" in invoke(world, monkeypatch, "session", "show", env={"DEBUSSY_SESSION_ID": t.session}).output
    r = invoke(world, monkeypatch, "session", "show")
    assert r.exit_code == 2 and "DEBUSSY_SESSION_ID" in r.output


# ---- list


def test_list_json_filters_and_limit(world, monkeypatch):
    start(world, "a", thread="fil-1")
    start(world, "b", thread="fil-2")
    start(world, "c", thread="fil-2")

    def j(*a):
        return json.loads(invoke(world, monkeypatch, "session", "list", "--json", *a).output)["sessions"]

    assert [s["name"] for s in j()] == ["c", "b", "a"]
    assert [s["name"] for s in j("--thread", "fil-2")] == ["c", "b"]
    assert [s["name"] for s in j("--limit", "1")] == ["c"]
    assert j("--thread", "autre") == []
    assert invoke(world, monkeypatch, "session", "list", "--status", "sleeping").exit_code == 2


def test_list_all_includes_the_archived_and_filters_by_owner_and_role(world, monkeypatch):
    start(world, "a")
    start(world, "b", owner="ticket:7", role="builder")
    invoke(world, monkeypatch, "session", "archive", "--name", "a", "--reason", "fin")
    assert [s["name"] for s in json.loads(invoke(world, monkeypatch, "session", "list", "--json").output)["sessions"]] == ["b"]
    assert len(json.loads(invoke(world, monkeypatch, "session", "list", "-a", "--json").output)["sessions"]) == 2
    assert "archived" in invoke(world, monkeypatch, "session", "list", "--all").output
    for flag in (("--owner", "ticket:7"), ("--role", "builder")):
        assert [s["name"] for s in json.loads(invoke(world, monkeypatch, "session", "list", "--json", *flag).output)["sessions"]] == ["b"]


# ---- stop


def test_stop_interrupts_the_run_and_leaves_the_session_wakeable(world, monkeypatch):
    t = start(world, "a")
    r = invoke(world, monkeypatch, "session", "stop", "--name", "a", "--reason", "fausse piste")
    assert r.exit_code == 0 and r.output.strip() == f"stopped a (run {t.run})"
    assert "stopped: fausse piste" in invoke(world, monkeypatch, "session", "show", "--name", "a").output
    assert invoke(world, monkeypatch, "session", "tell", "--name", "a", "encore").output.startswith("resumed a")
    assert invoke(world, monkeypatch, "session", "stop", "--name", "a", "--json").exit_code == 0


def test_archive_frees_the_name_and_the_session_still_wakes(world, monkeypatch):
    t = start(world, "a")
    world.agent.finish(t.run)
    world.sessions.sweep()
    r = invoke(world, monkeypatch, "session", "archive", "--name", "a", "--reason", "rangée")
    assert r.exit_code == 0 and r.output.strip() == f"archived a ({t.session})"
    assert "archived rangée" in invoke(world, monkeypatch, "session", "show", "--name", t.session).output
    assert invoke(world, monkeypatch, "session", "tell", "--name", t.session, "encore").output.startswith("resumed a")


# ---- sweep, whoami, caller


def test_sweep_command(world, monkeypatch):
    t = start(world, "a")
    world.agent.finish(t.run)
    assert invoke(world, monkeypatch, "session", "sweep").output.strip() == "settled 1, delivered 0"
    assert json.loads(invoke(world, monkeypatch, "session", "sweep", "--json").output) == {"settled": 0, "delivered": 0}


def test_the_caller_is_the_session_that_runs_it(world, monkeypatch):
    a = start(world, "alpha")
    invoke(world, monkeypatch, "session", "tell", "--name", "beta", "salut", "--create", env={"DEBUSSY_SESSION_ID": a.session})
    beta = world.sessions.get("beta")
    assert (beta.messages[0].sender, beta.session.owner, beta.session.requester) == (a.session,) * 3
    assert (beta.messages[0].sender_name, beta.session.owner_name) == ("alpha", "alpha")
    out = invoke(world, monkeypatch, "session", "show", "--name", "beta").output
    assert "owner alpha  requester alpha" in out and "[alpha] salut" in out


def test_an_unknown_declared_session_falls_back_to_the_director(world):
    assert common.caller_of(world.debussy, {"DEBUSSY_SESSION_ID": "ghost"}).kind == "director"
    assert common.caller_of(world.debussy, {}).kind == "director"


def test_whoami(world, monkeypatch):
    t = start(world, "alpha", thread="fil-1")
    out = invoke(world, monkeypatch, "whoami", env={"DEBUSSY_SESSION_ID": t.session}).output
    assert f"session {t.session}" in out and "name alpha" in out and "owner director" in out and "thread fil-1" in out
    r = invoke(world, monkeypatch, "whoami")
    assert r.exit_code == 2 and "NO_SESSION" in r.output  # none declared
    assert invoke(world, monkeypatch, "whoami", env={"DEBUSSY_SESSION_ID": "ghost"}).exit_code == 1  # declared, not in the ledger


def test_help_lists_the_verbs():
    assert "session" in run.invoke(debussy.app, ["--help"]).output and "whoami" in run.invoke(debussy.app, ["--help"]).output
    h = run.invoke(debussy.app, ["session", "--help"]).output
    assert all(v in h for v in ("tell", "show", "list", "stop", "archive", "sweep"))
    assert run.invoke(debussy.app, ["session", "tell", "-h"]).exit_code == 0


# ---- start


class FakeStack:
    """`waits`: what each `wait` does before it returns, in turn (a function of `until`); by default it returns `died` at once."""

    def __init__(self, died=None, fail=None, waits=()):
        self.calls, self.died, self.fail, self.waits = [], died, fail, list(waits)

    def run(self, steps, logged=True):
        self.calls.append(("run" if logged else "run, to the terminal", [s.name for s in steps]))
        if self.fail and not logged:
            raise stack.StartError(self.fail)

    def up(self, services):
        self.calls.append(("up", [s.name for s in services]))
        if self.fail:
            raise stack.StartError(self.fail)

    def wait(self, until=lambda: False):
        self.calls.append(("wait",))
        if self.waits:
            return self.waits.pop(0)(until)
        return self.died

    def down(self):
        self.calls.append(("down",))


def start_cmd(monkeypatch, tmp_path, fake, *args, up=None):
    return verb(monkeypatch, tmp_path, fake, "start", *args, up=up)


def verb(monkeypatch, tmp_path, fake, *args, up=None):
    """A verb of no brick, on a checkout in `tmp_path` and an instance in `tmp_path/demo` (its state in `tmp_path/runtime`), a FakeStack,
    and `up` the pid of a running `debussy start` (None: nothing up)."""
    demo = tmp_path / "demo"
    demo.mkdir(exist_ok=True)
    (demo / "debussy.toml").write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n')
    env = {"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_INSTANCE": str(demo), "DEBUSSY_RUNTIME": str(tmp_path / "runtime")}
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env(env))
    monkeypatch.setattr(wiring, "stack", lambda s: fake)
    monkeypatch.setattr(stack, "running", lambda s: up)
    return run.invoke(debussy.app, list(args))


def test_start_creates_the_ledger_then_starts_everything_and_stops_cleanly(monkeypatch, tmp_path):
    fake = FakeStack()
    r = start_cmd(monkeypatch, tmp_path, fake)
    assert (
        r.exit_code == 0
        and "(created)" in r.output
        and "debussy is up: gateway http://127.0.0.1:3151, console http://127.0.0.1:3150" in r.output
    )
    assert (tmp_path / "runtime" / "debussy.sqlite").exists()
    assert [c[0] for c in fake.calls] == ["run", "up", "wait", "down"] and fake.calls[1][1] == ["gateway", "console"]
    assert r.output.rstrip().endswith("stopped")


def test_start_makes_the_director_s_key_before_the_gateway_and_prints_the_console_s_link_that_gives_it(monkeypatch, tmp_path):
    fake = FakeStack()
    r = start_cmd(monkeypatch, tmp_path, fake)
    key = (tmp_path / "runtime" / "director.key").read_text().strip()
    assert key and f"the console asks the Director's key for a day: http://127.0.0.1:3150/login#{key}" in r.output
    alone = start_cmd(monkeypatch, tmp_path, FakeStack(), "--no-console").output  # no console, no link: where the key is
    assert "login#" not in alone and f"the gateway asks the Director's key: {tmp_path / 'runtime' / 'director.key'}" in alone


def test_once_the_director_s_login_is_set_start_prints_the_console_s_door_without_the_key(monkeypatch, tmp_path):
    Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "runtime")}).director.set_login("jc", "un mot de passe")
    out = start_cmd(monkeypatch, tmp_path, FakeStack()).output
    assert "the console asks the Director's login for a day: http://127.0.0.1:3150/login\n" in out and "login#" not in out
    assert "director.key" not in start_cmd(monkeypatch, tmp_path, FakeStack(), "--no-console").output


def director_cmd(monkeypatch, tmp_path, *args, tty=True, input=None):
    env = {"DEBUSSY_RUNTIME": str(tmp_path / "runtime")}
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env(env))
    monkeypatch.setattr(wiring, "interactive", lambda: tty)
    return run.invoke(debussy.app, ["director", *args], input=input)


def test_the_director_sets_their_login_on_a_terminal_the_password_asked_twice_hidden(monkeypatch, tmp_path):
    r = director_cmd(monkeypatch, tmp_path, "password", "--name", "jc", input="un mot de passe\nun mot de passe\n")
    assert r.exit_code == 0 and "the Director's login is set: jc" in r.output and "un mot de passe" not in r.output
    login = Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "runtime")}).director.login()
    assert login is not None and login.opens("jc", "un mot de passe")


def test_the_director_s_password_is_never_passed_without_a_terminal(monkeypatch, tmp_path):
    r = director_cmd(monkeypatch, tmp_path, "password", "--name", "jc", tty=False, input="un mot de passe\nun mot de passe\n")
    assert r.exit_code == 3 and "NOT_A_TERMINAL" in r.output
    assert Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "runtime")}).director.login() is None


def test_a_password_too_short_is_refused(monkeypatch, tmp_path):
    r = director_cmd(monkeypatch, tmp_path, "password", "--name", "jc", input="court\ncourt\n")
    assert r.exit_code == 2 and "LOGIN" in r.output


def test_start_init_only_stops_after_the_ledger(monkeypatch, tmp_path):
    fake = FakeStack()
    r = start_cmd(monkeypatch, tmp_path, fake, "--init-only")
    assert r.exit_code == 0 and "ledger" in r.output and fake.calls == []
    assert "(up to date)" in start_cmd(monkeypatch, tmp_path, fake, "--init-only").output


def test_start_no_console_runs_the_gateway_alone_and_prepares_nothing(monkeypatch, tmp_path):
    fake = FakeStack()
    r = start_cmd(monkeypatch, tmp_path, fake, "--no-console")
    assert fake.calls[0] == ("up", ["gateway"]) and "console http" not in r.output


def test_start_ports_override_the_environment(monkeypatch, tmp_path):
    r = start_cmd(monkeypatch, tmp_path, FakeStack(), "--gateway-port", "4000", "--console-port", "4001")
    assert "gateway http://127.0.0.1:4000, console http://127.0.0.1:4001" in r.output


def test_start_failure_is_exit_1_and_nothing_waits(monkeypatch, tmp_path):
    fake = FakeStack(fail="gateway stopped at start (exit 1)")
    r = start_cmd(monkeypatch, tmp_path, fake)
    assert r.exit_code == 1 and "START: gateway stopped at start" in r.output and ("wait",) not in fake.calls


def test_a_service_that_dies_stops_everything_with_exit_1(monkeypatch, tmp_path):
    fake = FakeStack(died="console")
    r = start_cmd(monkeypatch, tmp_path, fake)
    assert r.exit_code == 1 and "START: console stopped; everything is stopped" in r.output and fake.calls[-1] == ("down",)


def test_tell_creates_a_session_without_a_name_and_with_an_effort(world, monkeypatch):
    r = invoke(world, monkeypatch, "session", "tell", "salut", "--create", "--effort", "low")
    assert r.exit_code == 0 and r.output.startswith("started session-")
    assert world.sessions.get(r.output.split()[1]).session.effort == "low"


def test_tell_with_an_unknown_effort_is_exit_2(world, monkeypatch):
    assert invoke(world, monkeypatch, "session", "tell", "x", "--create", "--effort", "enormous").exit_code == 2


def test_trace_prints_where_it_works_what_it_changed_and_the_context(world, monkeypatch):
    t = start(world, cwd="/w")
    world.agent.init(t.run, mode="bypassPermissions", servers=(("github", "connected"),))
    world.agent.call(t.run, "Skill", "tdd", skill="tdd")
    world.agent.edit(t.run, "/w/a.py", "x\n", "y\nz\n")
    world.agent.usage(t.run, used=100_000, window=200_000)
    plain = invoke(world, monkeypatch, "session", "show", "--name", "alpha").output
    assert "changes" not in plain and "context" not in plain
    out = invoke(world, monkeypatch, "session", "trace", "--name", "alpha").output
    assert "workspace - - /w" in out and "run 1 Skill" in out and "/w/a.py" in out and "+2 -1" in out and "tdd" in out
    assert "connector github connected x0" in out and "access bypassPermissions  Skillx1" in out and "context 100000/200000 (50%)" in out
    as_json = json.loads(invoke(world, monkeypatch, "session", "trace", "--name", "alpha", "--json").output)
    assert as_json["changes"][0]["path"] == "/w/a.py" and as_json["runs"][0]["tools"][0]["name"] == "Skill"
    declared = invoke(world, monkeypatch, "session", "trace", env={"DEBUSSY_SESSION_ID": t.session})
    assert declared.exit_code == 0 and "/w/a.py" in declared.output
    assert invoke(world, monkeypatch, "session", "trace").exit_code == 2  # no session to speak of


def test_start_leaves_its_pid_while_up_and_removes_it_once_stopped(monkeypatch, tmp_path):
    seen = []

    class Watching(FakeStack):
        def wait(self, until=lambda: False):
            seen.append(stack.pidfile(stack.Site.of(wiring.settings())).is_file())
            return super().wait(until)

    assert start_cmd(monkeypatch, tmp_path, Watching()).exit_code == 0
    assert seen == [True] and not (tmp_path / "runtime" / "debussy.pid").exists()


def asked_restart(tmp_path, then=None):
    """A `wait` that asks a restart (as the console does), after `then` (an edit of the instance's folder), and sees it asked."""

    def wait(until):
        if then:
            then()
        (tmp_path / "runtime" / "RESTART").write_text("now")
        assert until()
        return stack.RESTART

    return wait


def test_a_restart_asked_stops_everything_reads_the_definition_again_and_starts_again(monkeypatch, tmp_path):
    def renamed():
        (tmp_path / "demo" / "debussy.toml").write_text('[instance]\nid = "demo2"\nname = "Démo II"\nversion = "0.1.0"\n')

    fake = FakeStack(waits=[asked_restart(tmp_path, renamed), lambda until: None])
    reads = []
    real = Settings.from_env

    def spy(cls, env=None, /, **kw):
        reads.append(env)
        return real(env, **kw)

    monkeypatch.setattr(Settings, "from_env", classmethod(spy))
    r = start_cmd(monkeypatch, tmp_path, fake, "--gateway-port", "4000")
    assert r.exit_code == 0, r.output
    assert [c[0] for c in fake.calls] == ["run", "up", "wait", "down", "run", "up", "wait", "down"]
    assert (
        "restarting: the instance's definition is read again" in r.output
        and r.output.count("debussy is up: gateway http://127.0.0.1:4000") == 2
    )
    assert "(up to date)" in r.output and not (tmp_path / "runtime" / "RESTART").exists()
    done = last_restart(tmp_path / "runtime")  # how it went, kept for the console
    assert done is not None and (done.kind, done.asked_at, done.ok) == ("restart", "now", True) and done.done_at
    again = real(reads[-1])  # what the restart read: the new definition, its state where it was (a changed id does not move it)
    assert (again.instance.name, again.runtime) == ("Démo II", tmp_path / "runtime")  # type: ignore[union-attr]


def test_a_restart_with_a_definition_that_does_not_read_keeps_the_former_one(monkeypatch, tmp_path):
    def broken():
        (tmp_path / "demo" / "debussy.toml").write_text("[instance]\n")

    fake = FakeStack(waits=[asked_restart(tmp_path, broken), lambda until: None])
    r = start_cmd(monkeypatch, tmp_path, fake)
    assert r.exit_code == 0 and "RESTART: " in r.output and "restarting with the former definition" in r.output
    assert r.output.count("debussy is up") == 2
    done = last_restart(tmp_path / "runtime")
    assert done is not None and done.ok is False and "BAD_INSTANCE" in done.why and done.done_at


def test_a_restart_asked_of_a_start_that_is_gone_is_dropped_once_up(monkeypatch, tmp_path):
    (tmp_path / "runtime").mkdir()
    (tmp_path / "runtime" / "RESTART").write_text("yesterday")
    assert start_cmd(monkeypatch, tmp_path, FakeStack()).exit_code == 0 and not (tmp_path / "runtime" / "RESTART").exists()


def test_instance_restart_asks_the_start_that_runs(world, monkeypatch, tmp_path):
    assert verb(monkeypatch, tmp_path, FakeStack(), "instance", "restart").exit_code == 1  # nothing runs
    env = {"DEBUSSY_INSTANCE": str(tmp_path / "demo"), "DEBUSSY_RUNTIME": str(tmp_path / "runtime")}
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy_for(Settings.from_env(env)))
    r = verb(monkeypatch, tmp_path, FakeStack(), "instance", "restart", up=4242)
    assert r.exit_code == 0 and "restart asked at" in r.output and (tmp_path / "runtime" / "RESTART").is_file()
    other = start(world, name="other")
    monkeypatch.setenv("DEBUSSY_SESSION_ID", other.session)
    r = verb(monkeypatch, tmp_path, FakeStack(), "instance", "restart", up=4242)
    assert r.exit_code == 3 and "NOT_YOURS" in r.output


def test_a_second_start_is_refused_and_touches_nothing(monkeypatch, tmp_path):
    fake = FakeStack()
    r = start_cmd(monkeypatch, tmp_path, fake, up=4242)
    assert r.exit_code == 1 and "already up (pid 4242)" in r.output and fake.calls == []
    assert not (tmp_path / "runtime" / "debussy.sqlite").exists()


# ---- stop, update, test


def test_stop_stops_the_running_start(monkeypatch, tmp_path):
    monkeypatch.setattr(stack, "stop", lambda s: 4242)
    r = verb(monkeypatch, tmp_path, FakeStack(), "stop")
    assert r.exit_code == 0 and r.output.strip() == "stopped (pid 4242)"


def test_stop_with_nothing_up_says_so_and_exits_0(monkeypatch, tmp_path):
    monkeypatch.setattr(stack, "stop", lambda s: None)
    r = verb(monkeypatch, tmp_path, FakeStack(), "stop")
    assert r.exit_code == 0 and r.output.strip() == "debussy is not running"


def test_stop_that_times_out_is_exit_1(monkeypatch, tmp_path):
    def stuck(s):
        raise stack.StartError("debussy (pid 4242) did not stop within 30 s")

    monkeypatch.setattr(stack, "stop", stuck)
    r = verb(monkeypatch, tmp_path, FakeStack(), "stop")
    assert r.exit_code == 1 and "STOP: debussy (pid 4242) did not stop" in r.output


def test_update_pulls_syncs_installs_and_builds_on_the_terminal(monkeypatch, tmp_path):
    fake = FakeStack()
    r = verb(monkeypatch, tmp_path, fake, "update")
    assert r.exit_code == 0 and fake.calls == [("run, to the terminal", ["pull", "sync", "install", "build"])]
    assert "`debussy start` applies the ledger's migrations" in r.output


def test_update_steps_never_rewrite_a_lockfile_and_build_for_the_gateway(monkeypatch, tmp_path):
    from debussy.kernel.settings import Settings
    from debussy_cli import checkout

    s = stack.Site.of(Settings.from_env({"DEBUSSY_HOME": str(tmp_path)}))
    monkeypatch.setattr(sys, "prefix", str(tmp_path / "core" / ".venv"))  # Debussy runs from its checkout's environment
    pull, sync, install, build = checkout.update_steps(s)
    assert pull.argv == ("git", "pull", "--ff-only") and pull.cwd == tmp_path
    assert sync.argv == ("uv", "sync", "--locked") and sync.cwd == tmp_path / "core"
    assert "--frozen-lockfile" in install.argv and build.env == {"CONSOLE_CORE_URL": s.gateway_url}


def test_test_runs_every_check_in_order_on_the_terminal(monkeypatch, tmp_path):
    (tmp_path / "core" / "console" / "node_modules").mkdir(parents=True)
    fake = FakeStack()
    r = verb(monkeypatch, tmp_path, fake, "test")
    names = ["ruff", "format", "imports", "mypy", "pytest", "lint", "test", "typecheck", "e2e"]
    assert r.exit_code == 0 and fake.calls == [("run, to the terminal", names)] and "all 9 checks passed" in r.output


def test_test_installs_the_console_first_when_it_was_never_installed(monkeypatch, tmp_path):
    fake = FakeStack()
    verb(monkeypatch, tmp_path, fake, "test")
    assert fake.calls[0][1][0] == "install"


def test_a_failing_check_is_exit_1_and_named(monkeypatch, tmp_path):
    r = verb(monkeypatch, tmp_path, FakeStack(fail="mypy failed (exit 1)"), "test")
    assert r.exit_code == 1 and "TEST: mypy failed (exit 1)" in r.output


def test_the_help_lists_the_verbs_of_no_brick():
    out = run.invoke(debussy.app, ["--help"]).output
    assert all(v in out for v in ("start", "stop", "update", "test", "session", "whoami"))


def test_sigterm_stops_start_as_ctrl_c_does_and_its_handler_is_put_back(monkeypatch, tmp_path):
    import signal

    seen = []

    class Terminated(FakeStack):
        def wait(self, until=lambda: False):
            try:
                signal.raise_signal(signal.SIGTERM)  # what `debussy stop` sends
            except KeyboardInterrupt:  # what the real Stack.wait catches on Ctrl-C
                seen.append("as ctrl-c")
            return super().wait(until)

    before = signal.getsignal(signal.SIGTERM)
    fake = Terminated()
    r = start_cmd(monkeypatch, tmp_path, fake)
    assert r.exit_code == 0 and seen == ["as ctrl-c"] and fake.calls[-1] == ("down",)
    assert signal.getsignal(signal.SIGTERM) is before


# ---- tree


def family(world):
    """lead -> impl-a (→ rev), impl-b; impl-a answers lead; the Director tells rev; impl-b has a sister message pending."""
    lead = start(world, "lead", "pilote", role="dispatcher", title="Pilote")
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


def test_tell_with_a_title_and_a_role(world, monkeypatch):
    r = invoke(world, monkeypatch, "session", "tell", "--name", "a", "--create", "--title", "Le titre", "--role", "muse", "x")
    assert r.exit_code == 0
    s = world.sessions.get("a").session
    assert (s.title, s.role) == ("Le titre", "muse")
    assert invoke(world, monkeypatch, "session", "tell", "--name", "a", "--role", "muse", "y").exit_code == 3  # at creation only: it exists
    assert invoke(world, monkeypatch, "session", "tell", "--name", "b", "--create", "--title", "x" * 121, "y").exit_code == 2


def test_tree_prints_a_line_per_session_with_guides_and_a_summary(world, monkeypatch):
    family(world)
    r = invoke(world, monkeypatch, "session", "tree", "--name", "rev")  # any session of the family gives the whole tree
    assert r.exit_code == 0
    lines = r.output.splitlines()
    assert lines[0].startswith("lead ") and "dispatcher" in lines[0] and "« Pilote »" in lines[0] and "1 run" in lines[0]
    assert lines[1].startswith("├─ impl-a") and "« Partie A »" in lines[1] and "↓1 ↑2" in lines[1] and "$0.50" in lines[1]
    assert lines[2].startswith("│  └─ rev") and "checker" in lines[2] and "↓1 ↑0" in lines[2]
    assert lines[3].startswith("└─ impl-b") and "↓1 ↑0" in lines[3]
    assert lines[4] == "-- 4 sessions, 5 runs, $0.50, 4 running"


def test_tree_links_prints_each_link_word_for_word_then_what_is_outside(world, monkeypatch):
    family(world)
    out = invoke(world, monkeypatch, "session", "tree", "--name", "lead", "--links").output
    assert "-- link " in out and "-- outside any link" in out
    links, outside = out.split("-- outside any link")
    assert "-- link lead ⇄ impl-a  ↓1 ↑2, 1 result" in links and "-- link impl-a ⇄ rev  ↓1 ↑0" in links
    assert "lead (run 1) → impl-a (run 1)\n    brief A\n    ligne 2\n" in links
    assert "lead (run 1) → impl-b (run 1)\n    brief B" in links
    assert "impl-a (run 1) → lead  pending\n    A prête" in links  # told while lead's run is live: not read yet
    assert "result impl-a (run 1)\n    résultat de A" in links
    assert "La sous-session impl-a a fini son run 1 : done." in links  # its end, told to lead by the pass: in their link
    assert "impl-b (run 1) → impl-a (run 2)\n    de la soeur" in outside
    assert "director → rev  pending\n    du Directeur" in outside
    assert "de la soeur" not in links and "du Directeur" not in links
    assert (
        out.index("brief A") < out.index("A prête") < out.index("résultat de A") < out.index("relis") < out.index("brief B")
    )  # link by link


def test_tree_json_is_the_tree(world, monkeypatch):
    lead, a, _ = family(world)
    t = json.loads(invoke(world, monkeypatch, "session", "tree", "--name", "impl-a", "--json").output)
    assert (
        t["root"] == lead.session and t["focus"] == a.session and [s["name"] for s in t["sessions"]] == ["lead", "impl-a", "rev", "impl-b"]
    )


def test_tree_without_a_name_is_the_declared_session(world, monkeypatch):
    lead, _, _ = family(world)
    r = invoke(world, monkeypatch, "session", "tree", env={"DEBUSSY_SESSION_ID": lead.session})
    assert r.exit_code == 0 and r.output.startswith("lead ")
    assert invoke(world, monkeypatch, "session", "tree").exit_code == 2  # no session to speak of
    assert invoke(world, monkeypatch, "session", "tree", "--name", "ghost").exit_code == 1


def test_a_session_alone_is_a_tree_of_one(world, monkeypatch):
    start(world, "solo")
    out = invoke(world, monkeypatch, "session", "tree", "--name", "solo").output.splitlines()
    assert out[0].startswith("solo ") and "↓" not in out[0] and out[1] == "-- 1 session, 1 run, $0.00, 1 running"


# ---- annotate


def test_annotate_prints_and_changes_the_title(world, monkeypatch):
    start(world, "alpha")
    r = invoke(world, monkeypatch, "session", "annotate", "--name", "alpha", "--title", "Le nouveau titre")
    assert r.exit_code == 0 and r.output.strip() == "annotated alpha « Le nouveau titre »"
    assert world.sessions.get("alpha").session.title == "Le nouveau titre"
    assert json.loads(invoke(world, monkeypatch, "session", "annotate", "--name", "alpha", "--title", "", "--json").output)["title"] == ""
    assert invoke(world, monkeypatch, "session", "annotate", "--name", "alpha").exit_code == 2  # --title is needed
    assert invoke(world, monkeypatch, "session", "annotate", "--name", "alpha", "--title", "x" * 121).exit_code == 2
    assert invoke(world, monkeypatch, "session", "annotate", "--name", "ghost", "--title", "x").exit_code == 1


def test_annotate_without_a_name_is_the_declared_session_and_a_stranger_is_refused(world, monkeypatch):
    a, b = start(world, "alpha"), start(world, "beta")
    r = invoke(world, monkeypatch, "session", "annotate", "--title", "moi", env={"DEBUSSY_SESSION_ID": a.session})
    assert r.exit_code == 0 and world.sessions.get("alpha").session.title == "moi"
    r = invoke(world, monkeypatch, "session", "annotate", "--name", "beta", "--title", "intrus", env={"DEBUSSY_SESSION_ID": a.session})
    assert r.exit_code == 3 and "NOT_YOURS" in r.output and world.sessions.get("beta").session.title == ""
    assert b.name == "beta"
    assert invoke(world, monkeypatch, "session", "annotate", "--title", "x").exit_code == 2  # no session to speak of


def test_list_pages_searches_and_says_how_many_there_are(world, monkeypatch):
    for n in ("a", "b", "c", "d"):
        start(world, name=n, cwd=f"/work/{n}")
    out = invoke(world, monkeypatch, "session", "list", "--limit", "2", "--offset", "1").output
    assert "c " in out and "b " in out and " a " not in out and "showing 2 of 4" in out
    assert "d " in invoke(world, monkeypatch, "session", "list", "--query", "/work/d").output
    assert json.loads(invoke(world, monkeypatch, "session", "list", "--limit", "1", "--json").output)["total"] == 4
    assert invoke(world, monkeypatch, "session", "list", "--status", "ongoing").exit_code == 0
    assert invoke(world, monkeypatch, "session", "list", "--offset", "-1").exit_code == 2


# ---- instance


def test_instance_show_without_an_instance_says_debussy_runs_bare(world, monkeypatch, tmp_path):
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"DEBUSSY_HOME": str(tmp_path)}, cwd=tmp_path))
    r = invoke(world, monkeypatch, "instance", "show")
    assert r.exit_code == 0 and f"debussy {debussy_version()}" in r.output and "instance - (none" in r.output
    assert f"state {tmp_path / 'runtime'}" in r.output


def test_instance_show_gives_the_definition_and_its_json(world, monkeypatch, tmp_path):
    (tmp_path / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\nicon = "logo.svg"\n')
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"XDG_STATE_HOME": "/st"}, cwd=tmp_path))
    r = invoke(world, monkeypatch, "instance", "show")
    assert r.exit_code == 0 and "instance acme (Acme) 0.1.0" in r.output and "icon logo.svg" in r.output
    assert "state /st/debussy/acme" in r.output
    j = json.loads(invoke(world, monkeypatch, "instance", "show", "--json").output)
    assert j["debussy"] == debussy_version() and j["instance"]["id"] == "acme"


def test_instance_show_says_which_commit_runs_from_a_checkout(world, monkeypatch, tmp_path):
    src = tmp_path / "src"
    git = ["git", "-C", str(src), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(src)], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "one"], check=True)
    head = subprocess.run([*git, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"DEBUSSY_HOME": str(src)}, cwd=tmp_path))
    assert f"debussy {debussy_version()} (commit {head})" in invoke(world, monkeypatch, "instance", "show").output
    j = json.loads(invoke(world, monkeypatch, "instance", "show", "--json").output)
    assert (j["checkout"], j["commit"]) == (str(src), head)


def test_a_bad_definition_is_exit_2(world, monkeypatch, tmp_path):
    (tmp_path / "debussy.toml").write_text("[instance]\nid = 'Bad Id'\n")
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({}, cwd=tmp_path))
    r = invoke(world, monkeypatch, "instance", "show")
    assert r.exit_code == 2 and "BAD_INSTANCE" in r.output


# ---- update check, apply


def test_update_check_says_how_far_behind_debussy_is(world, monkeypatch):
    assert "nothing published yet" in invoke(world, monkeypatch, "update", "check").output
    world.published[:] = ["0.0.0"]
    assert "up to date (latest 0.0.0)" in invoke(world, monkeypatch, "update", "check").output
    world.published[:] = ["0.0.0", "0.2.0", "0.1.0"]
    r = invoke(world, monkeypatch, "update", "check")
    assert r.exit_code == 0 and r.output.splitlines()[:2] == ["debussy 0.0.0", "2 versions behind: 0.1.0, 0.2.0 (latest 0.2.0)"]
    j = json.loads(invoke(world, monkeypatch, "update", "check", "--json").output)
    assert j["behind"] == ["0.1.0", "0.2.0"] and j["up_to_date"] is False


def test_update_check_of_a_dev_instance_speaks_of_the_checkout_s_commits():
    c = UpdateCheck(by="commit", running="h0", latest="b2", behind=["a1", "b2"], source="origin/v5", checked_at="t")
    assert said(c).splitlines() == ["debussy h0 (checkout, dev)", "2 commits behind: a1, b2 (latest b2)", "source origin/v5"]
    assert said(c.model_copy(update={"behind": ["b2"]})).splitlines()[1] == "1 commit behind: b2 (latest b2)"


def test_update_check_with_debussy_s_repository_unreachable_is_exit_1(world, monkeypatch):
    world.upstream_down = True
    r = invoke(world, monkeypatch, "update", "check")
    assert r.exit_code == 1 and "UPSTREAM" in r.output


def test_update_apply_is_what_update_alone_does(monkeypatch, tmp_path):
    fake = FakeStack()
    assert verb(monkeypatch, tmp_path, fake, "update", "apply").exit_code == 0
    assert fake.calls == [("run, to the terminal", ["pull", "sync", "install", "build"])]


def installed_verb(monkeypatch, tmp_path, fake, *args):
    """A verb of no brick on an installed Debussy: no checkout, an instance in `tmp_path/acme`, its state in `tmp_path/state`."""
    folder = tmp_path / "acme"
    folder.mkdir(exist_ok=True)
    (folder / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    from debussy.kernel import settings as kernel_settings

    monkeypatch.setattr(kernel_settings, "checkout", lambda start=None: None)
    env = {"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "state")}
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env(env))
    monkeypatch.setattr(wiring, "stack", lambda s: fake)
    monkeypatch.setattr(stack, "running", lambda s: None)
    return run.invoke(debussy.app, list(args))


def test_installed_start_lays_the_console_out_in_the_state_then_builds_it(monkeypatch, tmp_path):
    src = tmp_path / "wheel"
    (src / "app").mkdir(parents=True)
    (src / "package.json").write_text("{}")
    monkeypatch.setattr(stack, "SHIPPED", src)
    fake = FakeStack()
    r = installed_verb(monkeypatch, tmp_path, fake, "start")
    assert r.exit_code == 0 and f"laid out in {tmp_path / 'state' / 'console'}" in r.output
    assert fake.calls[0] == ("run", ["install", "build"]) and (tmp_path / "state" / "console" / "package.json").is_file()


def test_installed_start_refuses_dev_and_update_apply_refuses_without_a_checkout(monkeypatch, tmp_path):
    r = installed_verb(monkeypatch, tmp_path, FakeStack(), "start", "--dev")
    assert r.exit_code == 1 and "--dev runs the console from Debussy's checkout" in r.output
    r = installed_verb(monkeypatch, tmp_path, FakeStack(), "update", "apply")
    assert r.exit_code == 1 and "installed, not checked out" in r.output
    assert installed_verb(monkeypatch, tmp_path, FakeStack(), "test").exit_code == 1


# ---- creating an instance: `debussy instance init`, and `debussy start` where there is none


def bare(monkeypatch, tmp_path, *args, tty=False, input=None, here=None):
    """A verb run in `here` (default: an empty `tmp_path/work`) where no instance is defined, Debussy's checkout in `tmp_path/home`,
    the state under `tmp_path/state`; `tty`: a person answers (`input`)."""
    home, here = tmp_path / "home", here or tmp_path / "work"
    home.mkdir(exist_ok=True)
    here.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(here)
    env = {"DEBUSSY_HOME": str(home), "XDG_STATE_HOME": str(tmp_path / "state"), "DEBUSSY_UPSTREAM": "https://example.org/d.git"}
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env(env))
    monkeypatch.setattr(wiring, "interactive", lambda: tty)
    monkeypatch.setattr(wiring, "stack", lambda s: FakeStack())
    monkeypatch.setattr(stack, "running", lambda s: None)
    return run.invoke(debussy.app, list(args), input=input)


def test_instance_init_writes_the_definition_the_pin_and_a_repository(monkeypatch, tmp_path):
    r = bare(monkeypatch, tmp_path, "instance", "init", "--name", "Acme", "--product", "acme/shop", "--folder", "acme")
    folder = tmp_path / "work" / "acme"
    assert r.exit_code == 0, r.output
    assert f"instance acme (Acme) created in {folder}: debussy.toml, pyproject.toml, .git; product acme/shop" in r.output
    assert f'tag = "v{debussy_version()}"' in (folder / "pyproject.toml").read_text() and (folder / ".git").is_dir()


def test_instance_init_asks_on_a_terminal_and_is_invalid_without_one(monkeypatch, tmp_path):
    assert bare(monkeypatch, tmp_path, "instance", "init", "--name", "Démo").exit_code == 2  # no Product, nobody to ask
    r = bare(monkeypatch, tmp_path, "instance", "init", tty=True, input="\nacme/app\n\n")
    assert r.exit_code == 0 and "instance work (work) created" in r.output  # the folder's name, by default


def test_instance_init_is_refused_in_debussy_s_checkout(monkeypatch, tmp_path):
    r = bare(monkeypatch, tmp_path, "instance", "init", "--name", "x", "--product", "a/b", here=tmp_path / "home" / "core")
    assert r.exit_code == 2 and "IN_CHECKOUT" in r.output and not (tmp_path / "home" / "core" / "debussy.toml").exists()


def test_start_without_an_instance_and_nobody_to_ask_does_not_start(monkeypatch, tmp_path):
    r = bare(monkeypatch, tmp_path, "start")
    assert r.exit_code == 1 and "no instance in" in r.output and "debussy instance init" in r.output
    assert not (tmp_path / "work" / "debussy.toml").exists()


def test_start_without_an_instance_offers_one_then_starts_for_it(monkeypatch, tmp_path):
    r = bare(monkeypatch, tmp_path, "start", tty=True, input="y\nDémo\nacme/app\n\n")
    assert r.exit_code == 0, r.output
    assert "Create one here?" in r.output and "instance demo (Démo) created" in r.output and "debussy is up" in r.output
    assert (tmp_path / "state" / "debussy" / "demo" / "debussy.sqlite").exists()  # its ledger, out of its folder


def test_a_person_answers_only_on_a_terminal(monkeypatch):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False, raising=False)
    assert wiring.interactive() is False


def test_start_offers_no_instance_in_debussy_s_checkout_and_takes_a_no(monkeypatch, tmp_path):
    r = bare(monkeypatch, tmp_path, "start", tty=True, here=tmp_path / "home")
    assert r.exit_code == 1 and "Debussy's checkout holds none" in r.output
    r = bare(monkeypatch, tmp_path, "start", tty=True, input="n\n")
    assert r.exit_code == 1 and not (tmp_path / "work" / "debussy.toml").exists()


def test_start_says_first_which_debussy_runs_and_for_which_instance(monkeypatch, tmp_path):
    r = start_cmd(monkeypatch, tmp_path, FakeStack())
    assert (
        r.exit_code == 0 and r.output.splitlines()[0] == f"debussy {debussy_version()} (checkout {tmp_path}) for demo ({tmp_path / 'demo'})"
    )


def test_in_a_folder_that_holds_files_start_asks_with_no_as_the_default_and_says_so(monkeypatch, tmp_path):
    work = tmp_path / "work"
    (work / "notes").mkdir(parents=True)
    (work / "a.txt").write_text("x")
    r = bare(monkeypatch, tmp_path, "start", tty=True, input="\n")
    assert r.exit_code == 1 and "which holds 2 entries already. Create one here anyway? [y/N]" in r.output
    assert not (work / "debussy.toml").exists()


def test_a_git_repository_is_made_only_in_a_new_or_empty_folder_unless_a_person_says_yes(monkeypatch, tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (work / "a.txt").write_text("x")
    args = ("instance", "init", "--name", "Démo", "--product", "acme/app")
    r = bare(monkeypatch, tmp_path, *args)  # nobody to ask: no repository in a folder that holds files
    assert r.exit_code == 0 and ".git" not in r.output and not (work / ".git").exists()
    (work / "debussy.toml").unlink()
    r = bare(monkeypatch, tmp_path, *args, tty=True, input="\nn\n")  # not a dev instance, then no repository
    assert "holds files already: make it a git repository? [y/N]" in r.output and not (work / ".git").exists()
    (work / "debussy.toml").unlink()
    r = bare(monkeypatch, tmp_path, *args, tty=True, input="\ny\n")
    assert r.exit_code == 0 and (work / ".git").is_dir()


def test_a_dev_instance_runs_debussy_from_the_checkout_on_a_yes_or_with_dev(monkeypatch, tmp_path):
    r = bare(monkeypatch, tmp_path, "instance", "init", "--name", "Dev", "--product", "jcbianic/debussy", "--dev")
    pin = (tmp_path / "work" / "pyproject.toml").read_text()
    assert r.exit_code == 0 and f'path = "{tmp_path / "home" / "core" / "cli"}", editable = true' in pin and "tag =" not in pin
    assert "dev = true" in (tmp_path / "work" / "debussy.toml").read_text()  # marked: its updates are the checkout's commits
    shown = bare(monkeypatch, tmp_path, "instance", "show")
    assert "instance dev (Dev) 0.1.0 dev" in shown.output
    r = bare(monkeypatch, tmp_path, "instance", "init", "--folder", "other", tty=True, input="Other\nacme/app\ny\n")
    assert (
        "Run Debussy from this checkout" in r.output and "editable = true" in (tmp_path / "work" / "other" / "pyproject.toml").read_text()
    )
    r = bare(monkeypatch, tmp_path, "instance", "init", "--folder", "third", tty=True, input="Third\nacme/app\n\n")  # no: the tag
    assert f'tag = "v{debussy_version()}"' in (tmp_path / "work" / "third" / "pyproject.toml").read_text()


def test_an_installed_debussy_has_no_checkout_to_pin(monkeypatch, tmp_path):
    from debussy.kernel import settings as kernel_settings

    monkeypatch.setattr(kernel_settings, "checkout", lambda start=None: None)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path / "state")}))
    monkeypatch.setattr(wiring, "interactive", lambda: False)
    r = run.invoke(debussy.app, ["instance", "init", "--name", "Dev", "--product", "a/b", "--dev"])
    assert r.exit_code == 1 and "NO_CHECKOUT" in r.output and not (tmp_path / "debussy.toml").exists()


# ---- update apply on a Debussy that runs: asked of the `debussy start` that runs, which pulls, syncs and runs the new code


def asked_update(tmp_path):
    """A `wait` that asks an update (as the console or `debussy update apply` does) and sees it asked."""

    def wait(until):
        (tmp_path / "runtime" / "UPDATE").write_text("now")
        assert until()
        return stack.RESTART

    return wait


class Reexec(Exception):
    """What the tests' `wiring.reexec` raises instead of replacing the process."""


def test_an_update_pulls_syncs_and_builds_the_console_aside_while_up_then_switches_and_runs_the_new_code(monkeypatch, tmp_path):
    def reexec():
        raise Reexec

    monkeypatch.setattr(wiring, "reexec", reexec)
    switched = []
    monkeypatch.setattr(stack, "switch_console", lambda s: switched.append(s.console_dir))
    fake = FakeStack(waits=[asked_update(tmp_path)])
    r = start_cmd(monkeypatch, tmp_path, fake)
    assert isinstance(r.exception, Reexec), r.output
    # everything that takes time runs while Debussy is up; then it stops, the console built aside takes over, the new code runs
    assert [c[0] for c in fake.calls] == ["run", "up", "wait", "run, to the terminal", "run, to the terminal", "down"]
    assert (fake.calls[3][1], fake.calls[4][1]) == (["pull", "sync"], ["install", "build"])
    assert switched == [tmp_path / "core" / "console"]
    assert "the console built aside while Debussy runs" in r.output
    assert not (tmp_path / "runtime" / "UPDATE").exists()  # taken: the new code does not take it again
    going = last_restart(tmp_path / "runtime")  # the new code settles it once up
    assert going is not None and (going.kind, going.asked_at, going.ok, going.done_at) == ("update", "now", None, None)


def test_an_update_that_fails_stops_nothing_and_debussy_keeps_running(monkeypatch, tmp_path):
    monkeypatch.setattr(wiring, "reexec", lambda: pytest.fail("no new code to run"))
    monkeypatch.setattr(stack, "switch_console", lambda s: pytest.fail("nothing to switch to"))
    fake = FakeStack(waits=[asked_update(tmp_path), lambda until: None])
    runs = []

    def run(steps, logged=True):
        runs.append([s.name for s in steps])
        if not logged:
            raise stack.StartError("pull failed (exit 1)")

    fake.run = run  # type: ignore[method-assign]
    r = start_cmd(monkeypatch, tmp_path, fake)
    assert r.exit_code == 0, r.output
    assert "UPDATE: pull failed (exit 1); Debussy keeps running as it was" in r.output
    assert r.output.count("debussy is up") == 1  # never stopped: it waited again, until Ctrl-C
    assert ["pull", "sync"] in runs and not (tmp_path / "runtime" / "UPDATE").exists()
    done = last_restart(tmp_path / "runtime")
    assert (
        done is not None and (done.kind, done.ok, done.why) == ("update", False, "pull failed (exit 1)") and done.done_at
    )  # over: nothing restarts


def test_in_dev_mode_an_update_builds_no_console_aside(monkeypatch, tmp_path):
    monkeypatch.setattr(wiring, "reexec", lambda: (_ for _ in ()).throw(Reexec()))
    monkeypatch.setattr(stack, "switch_console", lambda s: None)
    fake = FakeStack(waits=[asked_update(tmp_path)])
    r = start_cmd(monkeypatch, tmp_path, fake, "--dev")
    assert isinstance(r.exception, Reexec), r.output
    assert [c[1] for c in fake.calls if c[0] == "run, to the terminal"] == [["pull", "sync"]]  # nuxt dev serves the sources


def test_update_apply_while_debussy_runs_asks_the_start_that_runs(world, monkeypatch, tmp_path):
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy_for(wiring.settings()))
    fake = FakeStack()
    r = verb(monkeypatch, tmp_path, fake, "update", "apply", up=4242)
    assert r.exit_code == 0, r.output
    assert "the debussy start that runs (pid 4242) pulls, syncs and restarts on the new code" in r.output
    assert (tmp_path / "runtime" / "UPDATE").is_file() and fake.calls == []  # nothing run here


def test_update_sync_goes_to_the_project_whose_environment_runs_debussy(monkeypatch, tmp_path):
    from debussy_cli import checkout

    s = stack.Site.of(Settings.from_env({"DEBUSSY_HOME": str(tmp_path)}))
    monkeypatch.setattr(sys, "prefix", str(tmp_path / "core" / ".venv"))
    assert checkout.sync_step(s).argv == ("uv", "sync", "--locked") and checkout.sync_step(s).cwd == tmp_path / "core"
    monkeypatch.setattr(sys, "prefix", str(tmp_path / "debussy-dev" / ".venv"))  # a dev instance's own environment
    assert checkout.sync_step(s).argv == ("uv", "sync") and checkout.sync_step(s).cwd == tmp_path / "debussy-dev"


def test_reexec_runs_the_same_command_again_in_this_process(monkeypatch):
    seen = []
    monkeypatch.setattr(os, "execv", lambda path, argv: seen.append((path, argv)))
    wiring.reexec()
    assert seen == [(sys.executable, sys.orig_argv)]
