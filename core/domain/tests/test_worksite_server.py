"""A server in the module Chantier (ADR 0097): a process launched on the folder of an owner, a group of its own, its port asked of the OS.
First the pure rule, `judge`, transition by transition; then real short processes."""

import os
import socket
import sys
import time
from pathlib import Path

import pytest

from debussy.kernel.errors import DomainError, Kind
from debussy.worksite import Server, Worksites
from debussy.worksite import model as m

NOW = 1_000_000.0


def record(**kw) -> m.Record:
    return m.Record(**{"state": "starting", "port": 5000, "pid": 4242, "lstart": "x", "started": NOW, **kw})


# ---- the rule, pure


def test_argv_puts_the_port_where_the_command_says_even_inside_a_word():
    assert m.argv(("pnpm", "dev", "--port", "{port}", "--host=127.0.0.1:{port}"), 5173) == [
        "pnpm",
        "dev",
        "--port",
        "5173",
        "--host=127.0.0.1:5173",
    ]


def test_a_server_that_answers_is_up_and_one_that_does_not_waits():
    r, act = m.judge(record(), alive=True, rc=None, answers=True, now=NOW + 3)
    assert (r.state, r.up, act) == ("up", NOW + 3, "write")
    assert m.judge(record(), alive=True, rc=None, answers=False, now=NOW + 3) == (record(), "none")


def test_a_server_that_never_answers_fails_by_timeout_and_its_group_is_stopped():
    r, act = m.judge(record(), alive=True, rc=None, answers=False, now=NOW + m.START_WITHIN + 1)
    assert (r.state, r.why, act) == ("failed", "timeout", "stop")
    assert m.judge(record(), alive=True, rc=None, answers=False, now=NOW + 5, within=4)[0].why == "timeout"


@pytest.mark.parametrize("state", ["starting", "up"])
def test_a_command_that_exits_by_itself_is_a_failure_with_its_code(state):
    r, act = m.judge(record(state=state), alive=False, rc=1, answers=False, now=NOW + 2)
    assert (r.state, r.why, r.code, act) == ("failed", "exit", 1, "stop")  # the group is cleaned: a child may have outlived the command
    assert m.judge(record(state=state), alive=True, rc=0, answers=True, now=NOW + 2)[0].code == 0  # the code wins over an answer


def test_a_leader_gone_with_no_return_code_is_lost():
    r, act = m.judge(record(state="up"), alive=False, rc=None, answers=False, now=NOW + 2)
    assert (r.state, r.why, act) == ("off", "lost", "write")


@pytest.mark.parametrize("state", ["off", "failed"])
def test_a_server_that_is_off_or_failed_stays_as_it_is(state):
    r = record(state=state, why="manual")
    assert m.judge(r, alive=False, rc=3, answers=True, now=NOW + 99) == (r, "none")


def test_a_server_up_stays_up_while_it_lives_and_its_end_of_life_is_set_at_its_launch():
    up = record(state="up", up=NOW + 2)
    assert m.judge(up, alive=True, rc=None, answers=False, now=NOW + 99) == (up, "none")
    assert m.until(up) == NOW + m.LIFETIME


def test_the_view_of_a_record_says_what_a_person_reads_and_keeps_the_tail_short():
    log = "\n".join(f"l{i}" for i in range(50))
    s = m.shown("app", record(state="failed", why="exit", code=2, up=0), log)
    assert (s.name, s.state, s.why, s.code, s.port) == ("app", "failed", "exit", 2, 5000)
    assert s.tail == tuple(f"l{i}" for i in range(30, 50)) and len(s.tail) == m.TAIL
    assert s.started_at == "1970-01-12T13:46:40Z" and s.until == "1970-01-12T14:46:40Z" and s.up_at == ""
    assert m.shown("app", None, "") == Server("app")


# ---- real processes


@pytest.fixture
def sites(tmp_path):
    return Worksites(tmp_path / "sites", env=lambda: {"PATH": os.environ["PATH"]}, grace=0.2)


def wait_until(sites: Worksites, key: str, name: str, states: tuple[str, ...], within: float = 8.0) -> Server:
    end = time.monotonic() + within
    while True:
        s = sites.server(key, name)
        if s.state in states or time.monotonic() > end:
            return s
        time.sleep(0.05)


def gone(pid: int) -> bool:
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return True
    return False


def pid_of(tmp_path: Path, key: str, name: str) -> int:
    import json

    return int(json.loads((tmp_path / "sites" / key / "serve" / f"{name}.json").read_text())["pid"])


def where(tmp_path, key="12") -> str:
    folder = tmp_path / "sites" / key / "work"
    folder.mkdir(parents=True, exist_ok=True)
    return str(folder)


def test_a_server_goes_from_starting_to_up_when_its_port_answers_and_stop_kills_its_group(sites, tmp_path):
    run = (sys.executable, "-m", "http.server", "{port}", "--bind", "127.0.0.1")
    s = sites.serve("12", "app", run, where(tmp_path))
    assert s.state == "starting" and s.port > 0 and s.started_at and s.until
    s = wait_until(sites, "12", "app", ("up", "failed"))
    assert s.state == "up" and s.up_at
    socket.create_connection(("127.0.0.1", s.port), timeout=1).close()
    pid = pid_of(tmp_path, "12", "app")
    (stopped,) = sites.stop("12")
    assert (stopped.state, stopped.why) == ("off", "manual") and gone(pid)
    assert sites.server("12", "app").state == "off"


def test_serve_twice_gives_one_process_and_the_same_port(sites, tmp_path):
    run = (sys.executable, "-m", "http.server", "{port}", "--bind", "127.0.0.1")
    first = sites.serve("12", "app", run, where(tmp_path))
    pid = pid_of(tmp_path, "12", "app")
    second = sites.serve("12", "app", run, where(tmp_path))
    assert second.port == first.port and pid_of(tmp_path, "12", "app") == pid
    sites.stop("12")


def test_a_command_that_exits_is_a_failure_with_its_code_and_the_end_of_its_log(sites, tmp_path):
    run = (sys.executable, "-c", "import sys; print('boom'); sys.exit(1)")
    sites.serve("12", "app", run, where(tmp_path))
    s = wait_until(sites, "12", "app", ("failed",))
    assert (s.state, s.why, s.code) == ("failed", "exit", 1) and "boom" in s.tail
    again = sites.serve(
        "12", "app", (sys.executable, "-c", "print('second')"), where(tmp_path)
    )  # a failed one is launched anew, its log cut
    assert again.state == "starting"
    assert "boom" not in wait_until(sites, "12", "app", ("failed",)).tail


def test_a_server_that_never_answers_fails_by_timeout_and_its_group_is_killed(tmp_path):
    sites = Worksites(tmp_path / "sites", env=lambda: {"PATH": os.environ["PATH"]}, grace=0.2, within=0.5)
    sites.serve("12", "app", ("sleep", "60"), where(tmp_path))
    pid = pid_of(tmp_path, "12", "app")
    s = wait_until(sites, "12", "app", ("failed",))
    assert (s.state, s.why) == ("failed", "timeout") and gone(pid)


def test_what_a_command_is_stubborn_about_is_killed_after_the_grace(sites, tmp_path):
    stubborn = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('ready', flush=True); time.sleep(60)"
    sites.serve("12", "app", (sys.executable, "-c", stubborn), where(tmp_path))
    pid = pid_of(tmp_path, "12", "app")
    time.sleep(0.4)
    (s,) = sites.stop("12", "app")
    assert s.state == "off" and gone(pid)


def test_a_server_sees_neither_a_debussy_variable_nor_the_launcher_and_is_told_its_port(tmp_path):
    env = {"PATH": os.environ["PATH"], "KEPT": "yes"}
    sites = Worksites(tmp_path / "sites", env=lambda: env)
    dump = "import os; print(os.environ.get('PORT'), os.environ.get('HOST'), os.environ.get('KEPT'), sorted(k for k in os.environ if k.startswith('DEBUSSY')), sys.argv[1])"
    s = sites.serve("12", "app", (sys.executable, "-c", "import sys; " + dump, "{port}"), where(tmp_path))
    done = wait_until(sites, "12", "app", ("failed",))
    assert done.tail == (f"{s.port} 127.0.0.1 yes [] {s.port}",)


def test_the_command_is_never_read_by_a_shell(sites, tmp_path):
    marker = tmp_path / "marker"
    sites.serve("12", "app", ("echo", "a;touch", str(marker), "$(id)"), where(tmp_path))
    done = wait_until(sites, "12", "app", ("failed",))
    assert not marker.exists() and done.tail == (f"a;touch {marker} $(id)",)


def test_stop_without_a_name_stops_every_server_of_the_key_and_no_other(sites, tmp_path):
    run = (sys.executable, "-m", "http.server", "{port}", "--bind", "127.0.0.1")
    for key, name in [("12", "app"), ("12", "docs"), ("13", "app")]:
        sites.serve(key, name, run, where(tmp_path, key))
    stopped = sites.stop("12", why="verdict")
    assert sorted((s.name, s.state, s.why) for s in stopped) == [("app", "off", "verdict"), ("docs", "off", "verdict")]
    assert sites.server("13", "app").state in ("starting", "up")
    sites.stop("13")


def test_an_unknown_server_is_off_and_a_missing_folder_is_not_found(sites, tmp_path):
    assert sites.server("12", "app") == Server("app")
    with pytest.raises(DomainError) as e:
        sites.serve("12", "app", ("true",), str(tmp_path / "nowhere"))
    assert e.value.kind == Kind.NOT_FOUND
    assert Worksites(None).server("12", "app") == Server("app") and Worksites(None).stop("12") == []


# --- the drift of the folder from the commit deposited (ADR 0097)


def test_the_gap_of_a_folder_is_modified_before_elsewhere_before_ahead_before_at():
    from debussy.git import Drift

    assert m.gap(Drift("a1b2c3d", 0, 0)) == "at"
    assert m.gap(Drift("a1b2c3d", 3, 0)) == "ahead"
    assert m.gap(Drift("a1b2c3d", None, 0)) == "elsewhere"
    assert m.gap(Drift("a1b2c3d", 3, 2)) == "modified"  # modified wins over ahead
    assert m.gap(Drift("a1b2c3d", None, 1)) == "modified"  # and over elsewhere


def test_a_worksite_reads_the_drift_of_a_folder_through_the_module_git_and_says_its_gap(tmp_path):
    import subprocess

    def git(*a):
        return subprocess.run(
            ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@e.org", "-c", "commit.gpgsign=false", *a],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    git("init", "-q", "-b", "main")
    git("commit", "-q", "--allow-empty", "-m", "one")
    deposited = git("rev-parse", "HEAD")
    sites = Worksites(tmp_path / "cards")
    d = sites.drift(tmp_path, deposited)
    assert d is not None and (d.gap, d.ahead, d.modified) == ("at", 0, 0)
    (tmp_path / "x").write_text("1")
    d = sites.drift(tmp_path, deposited)
    assert d is not None and (d.gap, d.modified, d.head) == ("modified", 1, git("rev-parse", "--short", "HEAD"))
    assert sites.drift(tmp_path / "nowhere", deposited) is None
