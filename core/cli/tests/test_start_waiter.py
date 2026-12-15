"""`debussy start` waits light (ADR 0064, amended): once everything is up and nothing is asked, it becomes the waiter (`_wait.py`, the
standard library alone), which stops everything itself, or runs the start again when a request's file moves; that start adopts the
services and acts."""

import ast
import json
import os
import signal
import subprocess
import sys
import textwrap
import time
from pathlib import Path
from typing import Any

import pytest

from debussy.runtime import Cycle
from debussy_cli import _wait, stack


class Done(Exception):
    """What an injected exec raises: an exec does not return."""


@pytest.fixture
def signals():
    """`main` and `become` set the stops' handlers and mask of this process, and `main` writes the hand-over in its environment: all
    put back as they were."""
    handlers = {n: signal.getsignal(n) for n in _wait.STOPS}
    mask = signal.pthread_sigmask(signal.SIG_BLOCK, [])
    yield
    for n, h in handlers.items():
        signal.signal(n, h)
    signal.pthread_sigmask(signal.SIG_SETMASK, mask)
    os.environ.pop(_wait.ADOPT, None)


def sleeper(seconds: float = 60) -> subprocess.Popen[bytes]:
    """A service: a child of this process in its own process group, as `Stack.up` starts one."""
    return subprocess.Popen([sys.executable, "-c", f"import time; time.sleep({seconds})"], start_new_session=True)


def ended(proc: subprocess.Popen[bytes]) -> None:
    """Wait until `proc` has exited, without reaping it: its parent's poll still finds it."""
    os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOWAIT)


def gone(proc: subprocess.Popen[bytes]) -> bool:
    """Whether `proc` was stopped (and reaped, by the waiter or the stack: its status is theirs); a timeout if it still runs."""
    proc.wait(5)
    return True


def hand_over(tmp_path: Path, watch: list[Path], **pids: int) -> dict[str, Any]:
    (tmp_path / "debussy.pid").write_text("{}")
    files = [str(w) for w in watch]
    return {
        "pids": pids,
        "watch": files,
        "seen": _wait.look(files),
        "pidfile": str(tmp_path / "debussy.pid"),
        "said": {"": "stopped", **{n: f"START: {n} stopped" for n in pids}},
        "every": 0.01,
        "exe": "/the/python",
        "argv": ["/the/python", "debussy", "start"],
    }


def test_the_waiter_imports_the_standard_library_alone_and_not_typing():
    tree = ast.parse(Path(_wait.__file__).read_text())
    run_time = [n for n in tree.body if isinstance(n, ast.Import | ast.ImportFrom)]
    names = {a.name.split(".")[0] for n in run_time if isinstance(n, ast.Import) for a in n.names}
    names |= {n.module.split(".")[0] for n in run_time if isinstance(n, ast.ImportFrom) and n.module}
    assert names <= set(sys.stdlib_module_names) | {"__future__"} and "typing" not in names, names


def test_a_file_is_seen_by_where_it_stands_and_a_folder_or_nothing_as_none(tmp_path):
    f, d = tmp_path / "RESTART", tmp_path / "folder"
    d.mkdir()
    assert _wait.look([str(f), str(d)]) == [None, None]
    f.write_text("now")
    first = _wait.look([str(f)])
    assert first[0] is not None and _wait.look([str(f)]) == first
    f.write_text("later, longer")
    assert _wait.look([str(f)]) != first


def test_become_runs_the_waiter_by_its_path_with_the_start_to_run_again_and_holds_the_stops(signals):
    ran = []
    _wait.become({"pids": {"gateway": 1}}, run=lambda exe, argv: ran.append((exe, argv)))
    [(exe, argv)] = ran
    assert exe == sys.executable and argv[:4] == [sys.executable, "-I", "-S", _wait.__file__]
    assert json.loads(argv[4]) == {"pids": {"gateway": 1}, "version": _wait.HAND_OVER, "exe": sys.executable, "argv": sys.orig_argv}
    assert set(_wait.STOPS) <= signal.pthread_sigmask(signal.SIG_BLOCK, [])


def test_the_hand_over_is_taken_out_of_the_environment(monkeypatch):
    monkeypatch.setenv(_wait.ADOPT, '{"pids": {"gateway": 7}}')
    assert stack.adopted() == {"pids": {"gateway": 7}} and _wait.ADOPT not in os.environ
    assert stack.adopted() is None


def test_the_waiting_handed_back_sees_the_files_as_they_stand_now(tmp_path, monkeypatch):
    became: list[dict[str, Any]] = []
    monkeypatch.setattr(stack, "become", became.append)
    asked = tmp_path / "RESTART"
    asked.write_text("now")
    stack.hand_back({"pids": {"gateway": 7}, "watch": [str(asked)], "seen": [None]})
    assert became == [{"pids": {"gateway": 7}, "watch": [str(asked)], "seen": _wait.look([str(asked)])}]


@pytest.mark.slow  # a real service, stopped by a signal
def test_the_waiter_runs_the_start_again_when_a_watched_file_moves_and_never_for_one_that_stands(tmp_path, signals):
    standing, asked = tmp_path / "PUBLISH", tmp_path / "RESTART"
    standing.write_text("")  # a request the start could not take: it does not wake the waiter
    gateway = sleeper()
    cfg = hand_over(tmp_path, [standing, asked], gateway=gateway.pid)
    turns, ran = [], []

    def sleep(s):
        turns.append(s)
        if len(turns) == 3:
            asked.write_text("now")

    def run(exe, argv):
        ran.append((exe, argv, json.loads(os.environ[_wait.ADOPT]), signal.pthread_sigmask(signal.SIG_BLOCK, [])))
        raise Done

    try:
        with pytest.raises(Done):
            _wait.main(cfg, run=run, sleep=sleep)
        [(exe, argv, adopt, mask)] = ran
        assert (exe, argv, adopt) == ("/the/python", ["/the/python", "debussy", "start"], cfg) and len(turns) == 3
        assert set(_wait.STOPS) <= mask  # held until the start that adopts the services waits on them
        assert gateway.poll() is None and (tmp_path / "debussy.pid").exists()  # nothing is stopped
    finally:
        gateway.kill()
        gateway.wait()


@pytest.mark.slow  # a real service, stopped by a signal
def test_a_stop_stops_every_service_removes_the_pid_file_and_says_stopped(tmp_path, signals, capsys):
    gateway, console = sleeper(), sleeper()
    cfg = hand_over(tmp_path, [tmp_path / "RESTART"], gateway=gateway.pid, console=console.pid)

    def sleep(s):
        os.kill(os.getpid(), signal.SIGTERM)  # `debussy stop`
        time.sleep(1)  # never slept: the stop cuts it short

    assert _wait.main(cfg, sleep=sleep) == 0
    assert gone(gateway) and gone(console)
    assert not (tmp_path / "debussy.pid").exists() and capsys.readouterr().out == "stopped\n"


@pytest.mark.slow  # a real service, stopped by a signal
def test_a_service_that_ends_stops_the_others_and_exits_1_saying_what_the_start_says(tmp_path, signals, capsys):
    gateway, console = sleeper(0), sleeper()
    ended(gateway)
    cfg = hand_over(tmp_path, [tmp_path / "RESTART"], gateway=gateway.pid, console=console.pid)
    assert _wait.main(cfg, sleep=lambda s: None) == 1
    assert gone(console) and not (tmp_path / "debussy.pid").exists()
    assert capsys.readouterr().err == "START: gateway stopped\n"
    gateway.wait()


@pytest.mark.slow  # a real service, stopped by a signal
def test_a_start_that_cannot_run_again_stops_everything_and_says_why(tmp_path, signals, capsys):
    gateway = sleeper()
    cfg = hand_over(tmp_path, [tmp_path / "RESTART"], gateway=gateway.pid)
    (tmp_path / "RESTART").write_text("now")

    def run(exe, argv):
        raise FileNotFoundError(2, "No such file or directory")

    assert _wait.main(cfg, run=run) == 1
    assert gone(gateway) and "could not run again" in capsys.readouterr().err


@pytest.mark.slow  # a real service, stopped by a signal
def test_wait_hands_the_waiting_over_once_nothing_is_to_be_done(tmp_path):
    gateway = sleeper()
    handed = []

    def to_the_waiter(cfg):
        handed.append(cfg)
        raise Done

    st = stack.Stack(tmp_path / "logs", hand_over=to_the_waiter)
    st.adopt({"pids": {"gateway": gateway.pid}})
    restart, publish = tmp_path / "RESTART", tmp_path / "PUBLISH"
    publish.write_text("")
    asked: list[int] = []

    def until() -> bool:
        asked.append(1)
        return False

    site = stack.Site(None, tmp_path, layers=(tmp_path / "layer",), layer_names=("x",))
    watch = stack.Watch((restart, publish), site, lambda died: f"said {died}".strip())
    with pytest.raises(Done):
        st.wait(until=until, watch=watch)
    [cfg] = handed
    assert asked == [1] and cfg["pids"] == {"gateway": gateway.pid} and cfg["watch"] == [str(restart), str(publish)]
    assert cfg["seen"] == [None, _wait.look([str(publish)])[0]]  # where they stood before `until` was asked
    assert cfg["said"] == {"": "said", "gateway": "said gateway"}
    assert stack.Site.handed(json.loads(json.dumps(cfg["site"]))) == site and cfg["pidfile"] == str(tmp_path / stack.PIDFILE)
    st.down(grace=5)
    assert gone(gateway)


@pytest.mark.slow  # a real service, stopped by a signal
def test_an_adopted_service_that_ends_is_named_by_wait_and_one_gone_already_too(tmp_path):
    gateway = sleeper(0)
    ended(gateway)
    st = stack.Stack(tmp_path / "logs", sleep=lambda s: None)
    st.adopt({"pids": {"gateway": gateway.pid}})
    assert st.wait() == "gateway"
    gateway.wait()  # reaped by the stack already: its status is lost, it is still gone
    st.adopt({"pids": {"console": gateway.pid}})
    assert st.wait() == "console"


# ---- the start the waiter runs again


def adopting(monkeypatch, tmp_path, version=_wait.HAND_OVER, **pids):
    """The hand-over of a waiter whose services run where a start of the `verb` fixture starts them, by default."""
    site = stack.Site(tmp_path, tmp_path / "runtime", instance=tmp_path / "demo")
    handed = {"version": version, "pids": pids, "site": site.plain(), "watch": [], "pidfile": str(tmp_path / "runtime" / stack.PIDFILE)}
    monkeypatch.setenv(_wait.ADOPT, json.dumps(handed))


def test_a_start_hands_the_waiter_the_requests_files_and_what_it_would_say(tmp_path, start_cmd, FakeStack):
    fake = FakeStack()
    assert start_cmd(fake).exit_code == 0
    runtime = tmp_path / "runtime"
    assert fake.watch.files == (runtime / "RESTART", runtime / "UPDATE", runtime / "PUBLISH") and fake.watch.site.runtime == runtime
    assert fake.watch.said("") == "stopped"
    assert fake.watch.said("console") == f"START: console stopped; everything is stopped (logs in {runtime / 'logs'})"


def test_a_start_the_waiter_runs_again_adopts_the_services_and_restarts_when_asked(monkeypatch, tmp_path, start_cmd, FakeStack):
    adopting(monkeypatch, tmp_path, gateway=11, console=12)

    def asked(until):
        Cycle(tmp_path / "runtime")._ask("restart")
        assert until()
        return stack.RESTART

    fake = FakeStack(waits=[asked, lambda until: None])
    r = start_cmd(fake)
    assert r.exit_code == 0, r.output
    assert fake.calls[:3] == [("adopt", {"gateway": 11, "console": 12}), ("wait",), ("down",)]
    assert [c[0] for c in fake.calls[3:]] == ["run", "up", "wait", "down"] and _wait.ADOPT not in os.environ
    assert r.output.startswith("restarting: the instance's definition is read again") and r.output.count("debussy is up") == 1
    assert Cycle(tmp_path / "runtime").phase().state == "done"


def test_a_start_run_again_on_a_definition_that_does_not_read_runs_on_as_it_was(monkeypatch, tmp_path, verb, FakeStack):
    handed: list[dict[str, Any]] = []
    monkeypatch.setattr(stack, "hand_back", handed.append)
    Cycle(tmp_path / "runtime")._ask("restart")
    adopting(monkeypatch, tmp_path, gateway=11)
    fake = FakeStack()
    r = verb(fake, "start", toml="broken = [")
    assert r.exit_code == 0 and r.output.startswith("RESTART: BAD_INSTANCE") and "Debussy runs on as it was" in r.output
    assert fake.calls == [] and handed[-1]["pids"] == {"gateway": 11}
    failed = Cycle(tmp_path / "runtime").phase()
    assert failed.state == "failed" and "BAD_INSTANCE" in failed.why  # over, for the console
    adopting(monkeypatch, tmp_path, gateway=11)  # a publication waits: nothing to fail
    r = verb(FakeStack(), "start", toml="broken = [")
    assert r.output.startswith("PUBLISH: BAD_INSTANCE") and len(handed) == 2


@pytest.mark.parametrize("refused", ['[listen]\naddress = "0.0.0.0"\n', '[runners]\nlisten = "0.0.0.0"\n'], ids=["console", "runners"])
def test_a_restart_that_reads_an_address_it_must_not_serve_on_answers_the_same_through_the_waiter(
    refused, monkeypatch, tmp_path, verb, FakeStack
):
    """ADR 0107 holds on both paths of a restart: the definition read again asks the console, or the runners' door, to listen on every
    interface; it is refused, and the services start again where they ran, never on it."""

    def asked(until):
        (tmp_path / "demo" / "debussy.toml").write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n' + refused)
        Cycle(tmp_path / "runtime")._ask("restart")
        assert until()
        return stack.RESTART

    direct = verb(FakeStack(waits=[asked, lambda until: None]), "start")
    adopting(monkeypatch, tmp_path, gateway=11, console=12)
    Cycle(tmp_path / "runtime")._ask("restart")
    waited = verb(fake := FakeStack(waits=[lambda until: until() and stack.RESTART, lambda until: None]), "start", toml=refused)
    assert fake.calls[0] == ("adopt", {"gateway": 11, "console": 12}) and ("up", ["gateway", "console"]) in fake.calls
    for r in (direct, waited):
        assert r.exit_code == 0, r.output
        assert "every interface" in r.output and all(x.startswith("RESTART: ") for x in r.output.splitlines() if "0.0.0.0" in x)
        assert "restarting with the former definition\nports: gateway :3151 (default), console :3150 (default)\n\n" in r.output
    assert direct.output[direct.output.index("restarting:") :] == waited.output[waited.output.index("restarting:") :]


@pytest.mark.slow  # a real service, stopped by a signal
def test_a_hand_over_of_another_version_is_not_taken_everything_is_stopped_and_said(monkeypatch, tmp_path, start_cmd, FakeStack, signals):
    (tmp_path / "runtime").mkdir()
    (tmp_path / "runtime" / stack.PIDFILE).write_text("{}")
    gateway = sleeper()
    adopting(monkeypatch, tmp_path, version=0, gateway=gateway.pid)
    fake = FakeStack()
    r = start_cmd(fake)
    assert r.exit_code == 1 and "another version of debussy start" in r.output and fake.calls == []
    assert gone(gateway) and not (tmp_path / "runtime" / stack.PIDFILE).exists()


# ---- once, for real


@pytest.mark.slow
def test_a_real_waiter_runs_its_start_again_and_a_stop_during_that_exec_stops_everything(tmp_path):
    """A process that starts a service then becomes the waiter, as `debussy start` does: a request runs it again (the same pid), and a
    stop sent while it runs again is held, not lost nor fatal: the service is stopped, the pid file removed, exit 0."""
    script = tmp_path / "start.py"
    script.write_text(
        textwrap.dedent(f"""
        import subprocess, sys
        from debussy_cli import _wait

        handed = _wait.adopted()
        said = "again"
        if handed is None:
            svc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True)
            watch = [{str(tmp_path / "RESTART")!r}]
            said = f"up {{svc.pid}}"
            handed = {{"pids": {{"svc": svc.pid}}, "watch": watch, "runtime": "", "pidfile": {str(tmp_path / "pid")!r},
                       "said": {{"": "stopped", "svc": "svc ended"}}, "every": 0.05}}
        seen = _wait.look(handed["watch"])  # before it is said: a file written once it is said moves from here
        print(said, flush=True)
        _wait.become({{**handed, "seen": seen}})
        """)
    )
    (tmp_path / "pid").write_text("")
    start = subprocess.Popen([sys.executable, str(script)], stdout=subprocess.PIPE, text=True)
    assert start.stdout is not None
    word, svc = start.stdout.readline().split()
    assert word == "up"
    (tmp_path / "RESTART").write_text("asked")
    assert start.stdout.readline() == "again\n"  # the same process, run again: it hands the waiting back
    (tmp_path / "RESTART").write_text("asked again")
    time.sleep(0.1)  # the waiter runs the start again: a stop now is held
    start.send_signal(signal.SIGTERM)
    out, _ = start.communicate(timeout=20)
    assert start.returncode == 0 and out.rstrip().endswith("stopped") and not (tmp_path / "pid").exists()
    with pytest.raises(ProcessLookupError):
        os.kill(int(svc), 0)
