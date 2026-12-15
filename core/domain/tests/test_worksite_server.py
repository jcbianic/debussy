"""A server in the module Chantier (ADR 0097): a process launched on the folder of an owner, a group of its own, its port asked of the OS.
First the pure rule, `judge`, transition by transition; then real short processes."""

import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.process import runs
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
    sites = Worksites(tmp_path / "sites", env=lambda: {"PATH": os.environ["PATH"]}, grace=0.2)
    yield sites
    for key in {key for key, _ in sites.servers()}:  # a server a test leaves up would outlive the run
        sites.stop(key)


def wait_until(sites: Worksites, key: str, name: str, states: tuple[str, ...], within: float = 8.0) -> Server:
    end = time.monotonic() + within
    while True:
        s = sites.server(key, name)
        if s.state in states or time.monotonic() > end:
            return s
        time.sleep(0.05)


def gone(pid: int) -> bool:
    """The group runs nothing: gone, or zombies an init has not reaped yet (`runs`)."""
    return not runs(pid)


def pid_of(tmp_path: Path, key: str, name: str) -> int:
    import json

    return int(json.loads((tmp_path / "sites" / key / "serve" / f"{name}.json").read_text())["pid"])


def where(tmp_path, key="12") -> str:
    folder = tmp_path / "sites" / key / "work"
    folder.mkdir(parents=True, exist_ok=True)
    return "work"  # where a server runs is a folder of its key, never a path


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
        sites.serve(key, name, run, where(tmp_path, key), cap=3)
    stopped = sites.stop("12", why="verdict")
    assert sorted((s.name, s.state, s.why) for s in stopped) == [("app", "off", "verdict"), ("docs", "off", "verdict")]
    assert sites.server("13", "app").state in ("starting", "up")
    sites.stop("13")


def test_an_unknown_server_is_off_and_a_missing_folder_is_not_found(sites, tmp_path):
    assert sites.server("12", "app") == Server("app")
    with pytest.raises(DomainError) as e:
        sites.serve("12", "app", ("true",), "nowhere")
    assert e.value.kind == Kind.NOT_FOUND
    assert Worksites(None).server("12", "app") == Server("app") and Worksites(None).stop("12") == []


@pytest.mark.parametrize("at", ["../13/work", "/etc", str(Path("/tmp")), "work/../../13/work", ".."])
def test_a_server_runs_in_a_folder_of_its_key_never_out_of_it(sites, tmp_path, at):
    where(tmp_path, "12")
    where(tmp_path, "13")
    with pytest.raises(DomainError) as e:
        sites.serve("12", "app", ("true",), at)
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "SERVER_CWD")
    assert sites.server("12", "app") == Server("app")


def test_a_server_runs_in_a_folder_below_the_one_of_its_key(sites, tmp_path):
    where(tmp_path)
    (tmp_path / "sites" / "12" / "work" / "web").mkdir()
    s = sites.serve("12", "app", (sys.executable, "-c", "import os; print(os.getcwd())"), "work/web")
    assert s.state in ("starting", "failed", "up")
    done = wait_until(sites, "12", "app", ("failed", "off"))
    assert done.tail[-1].endswith("/12/work/web")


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


# --- T3: no process forgotten (ADR 0097): the end of life, a pid reused, a ceiling, the address it listens on

LSOF = shutil.which("lsof")
HTTP = (sys.executable, "-m", "http.server", "{port}", "--bind", "127.0.0.1")


def test_a_server_up_past_its_end_of_life_is_off_expired_and_its_group_is_stopped():
    up = record(state="up", up=NOW + 2)
    r, act = m.judge(up, alive=True, rc=None, answers=False, now=m.until(up) + 1)
    assert (r.state, r.why, act) == ("off", "expired", "stop")
    assert m.judge(up, alive=True, rc=None, answers=False, now=m.until(up) - 1) == (up, "none")


@pytest.mark.parametrize("state", ["starting", "up"])
def test_a_pid_that_is_no_longer_ours_is_lost_and_nothing_is_stopped(state):
    r, act = m.judge(record(state=state), alive=True, rc=None, answers=True, now=NOW + 2, same=False)
    assert (r.state, r.why, act) == ("off", "lost", "write")  # `write`, never `stop`: the group is another's now


def test_a_server_that_listens_beyond_the_loopback_has_failed_exposed_and_is_stopped():
    r, act = m.judge(record(state="up", up=NOW + 1), alive=True, rc=None, answers=False, now=NOW + 2, exposed=True)
    assert (r.state, r.why, act) == ("failed", "exposed", "stop")
    r, act = m.judge(record(), alive=True, rc=None, answers=True, now=NOW + 2, exposed=True)
    assert (r.state, r.why, act) == ("failed", "exposed", "stop")  # caught as it comes up: never up for a read


@pytest.mark.parametrize(
    ("lines", "out"),
    [
        (["p4242", "f5", "n*:5173"], True),
        (["p4242", "f5", "n127.0.0.1:5173"], False),
        (["p4242", "f5", "n[::1]:5173"], False),
        (["p4242", "f5", "nlocalhost:5173"], False),
        (["p4242", "f5", "n192.168.1.2:5173"], True),
        (["p4242", "f5", "n127.0.0.1:5173", "f6", "n[::]:5173"], True),  # one address out is enough
        (["p4242", "f5", "n127.0.0.2:80"], False),
        ([], False),
    ],
)
def test_exposed_reads_lsof_s_addresses(lines, out):
    assert m.exposed(lines) is out


def test_a_server_name_and_its_age_are_said_for_a_refusal():
    assert m.said("171", "app", NOW, NOW + 34 * 60 + 5) == "171/app (34 min)"
    assert m.said("171", "app", NOW, NOW + 10) == "171/app (0 min)"


def rewrite(tmp_path, key, name, **kw):
    import json

    path = tmp_path / "sites" / key / "serve" / f"{name}.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), **kw}))


def test_a_record_whose_start_time_is_not_the_leader_s_is_lost_and_the_process_lives(sites, tmp_path):
    sites.serve("12", "app", HTTP, where(tmp_path))
    pid = pid_of(tmp_path, "12", "app")
    rewrite(tmp_path, "12", "app", lstart="Thu Jan  1 00:00:00 1970")  # a pid reused: another process holds it now
    s = sites.server("12", "app")
    assert (s.state, s.why) == ("off", "lost") and not gone(pid)
    assert [x.state for x in sites.stop("12")] == ["off"] and not gone(pid)  # nothing is killed on the word of a stale record
    os.killpg(pid, 9)


def test_a_server_that_outlived_its_gateway_is_taken_again_by_a_new_worksite(sites, tmp_path):
    sites.serve("12", "app", HTTP, where(tmp_path))
    wait_until(sites, "12", "app", ("up",))
    after = Worksites(tmp_path / "sites", env=lambda: {"PATH": os.environ["PATH"]}, grace=0.2)
    assert after.server("12", "app").state == "up"
    assert [(k, s.state) for k, s in after.servers()] == [("12", "up")]
    after.stop("12")


def test_a_sweep_stops_a_server_past_its_end_of_life_and_says_what_moved(sites, tmp_path):
    sites.serve("12", "app", HTTP, where(tmp_path))
    wait_until(sites, "12", "app", ("up",))
    pid = pid_of(tmp_path, "12", "app")
    assert sites.sweep(time.time() + 60) == []  # nothing moved
    ((key, s),) = sites.sweep(time.time() + m.LIFETIME + 10)
    assert (key, s.name, s.state, s.why) == ("12", "app", "off", "expired") and gone(pid)
    assert sites.servers() == []


def test_a_sweep_fails_a_server_that_does_not_answer_and_cleans_a_lost_one(tmp_path):
    sites = Worksites(tmp_path / "sites", env=lambda: {"PATH": os.environ["PATH"]}, grace=0.2, within=0.3)
    sites.serve("12", "app", ("sleep", "60"), where(tmp_path))
    sites.serve("13", "app", ("sleep", "60"), where(tmp_path, "13"))
    rewrite(tmp_path, "13", "app", lstart="x")
    time.sleep(0.5)
    moved = {(k, s.state, s.why) for k, s in sites.sweep(time.time())}
    assert moved == {("12", "failed", "timeout"), ("13", "off", "lost")}
    os.killpg(pid_of(tmp_path, "13", "app"), 9)


def test_a_third_server_is_refused_and_the_refusal_names_the_two_that_live(sites, tmp_path):
    for key in ("12", "13"):
        sites.serve(key, "app", HTTP, where(tmp_path, key))
    with pytest.raises(DomainError) as e:
        sites.serve("14", "app", HTTP, where(tmp_path, "14"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "SERVERS")
    assert e.value.why.startswith("2/2 serveurs en cours : 12/app (0 min), 13/app (0 min)")
    assert sites.server("14", "app") == Server("app")  # nothing was launched
    assert sites.serve("12", "app", HTTP, where(tmp_path, "12")).state in (
        "starting",
        "up",
    )  # the one that lives is given back, even at the cap
    sites.stop("12")
    assert sites.serve("14", "app", HTTP, where(tmp_path, "14")).state == "starting"  # a place is free again
    sites.stop("13")
    sites.stop("14")


def test_the_cap_is_a_parameter_and_a_server_that_failed_holds_no_place(sites, tmp_path):
    sites.serve("12", "bad", (sys.executable, "-c", "raise SystemExit(1)"), where(tmp_path))
    wait_until(sites, "12", "bad", ("failed",))
    sites.serve("13", "app", HTTP, where(tmp_path, "13"), cap=1)
    with pytest.raises(DomainError) as e:
        sites.serve("14", "app", HTTP, where(tmp_path, "14"), cap=1)
    assert e.value.code == "SERVERS" and e.value.why.startswith("1/1 serveur en cours : 13/app")
    sites.stop("13")


def test_servers_lists_the_live_ones_of_every_key_each_judged(sites, tmp_path):
    for key, name in [("12", "app"), ("13", "docs")]:
        sites.serve(key, name, HTTP, where(tmp_path, key))
    sites.serve("14", "bad", (sys.executable, "-c", "raise SystemExit(1)"), where(tmp_path, "14"), cap=3)
    wait_until(sites, "14", "bad", ("failed",))
    assert sorted((k, s.name) for k, s in sites.servers()) == [("12", "app"), ("13", "docs")]
    sites.stop("12")
    sites.stop("13")
    assert Worksites(None).servers() == [] and Worksites(None).sweep(NOW) == []


def test_clearing_an_owner_stops_what_runs_before_its_folder_goes(sites, tmp_path):
    sites.serve("12", "app", HTTP, where(tmp_path))
    pid = pid_of(tmp_path, "12", "app")
    sites.clear("12")
    assert gone(pid) and not (tmp_path / "sites" / "12").exists()


@pytest.mark.skipif(LSOF is None, reason="lsof is not there: the guard says nothing")
def test_a_server_that_listens_on_every_address_has_failed_exposed(sites, tmp_path):
    sites.serve("12", "app", (sys.executable, "-m", "http.server", "{port}", "--bind", "0.0.0.0"), where(tmp_path))
    pid = pid_of(tmp_path, "12", "app")
    s = wait_until(sites, "12", "app", ("up", "failed"))
    assert (s.state, s.why) == ("failed", "exposed") and gone(pid)


@pytest.mark.skipif(LSOF is None, reason="lsof is not there: the guard says nothing")
def test_a_server_on_the_loopback_is_up_and_checked_at_most_once_a_minute(sites, tmp_path):
    sites.serve("12", "app", HTTP, where(tmp_path))
    assert wait_until(sites, "12", "app", ("up", "failed")).state == "up"
    import json

    path = tmp_path / "sites" / "12" / "serve" / "app.json"
    checked = json.loads(path.read_text())["checked"]
    assert checked > 0  # read as it came up
    sites.server("12", "app")
    assert json.loads(path.read_text())["checked"] == checked  # not again within the minute
    sites.stop("12")


# ---- the delay a launch is given (`ready` of a recipe, ADR 0099)


def test_a_server_given_more_time_is_still_starting_past_the_default_and_fails_past_its_own(tmp_path):
    sites = Worksites(tmp_path / "sites", env=lambda: {"PATH": os.environ["PATH"]}, grace=0.2, within=0.3)
    sites.serve("12", "app", ("sleep", "60"), where(tmp_path), within=30)
    time.sleep(0.8)  # the default of 0.3 s is long over
    assert sites.server("12", "app").state == "starting"
    rewrite(tmp_path, "12", "app", started=time.time() - 31)
    s = wait_until(sites, "12", "app", ("failed",))
    assert (s.state, s.why) == ("failed", "timeout")


def test_a_record_written_before_within_reads_with_the_default():
    old = record()
    assert old.within == 0.0
    assert m.judge(old, alive=True, rc=None, answers=False, now=NOW + 5, within=4)[0].why == "timeout"


def test_a_server_shows_the_delay_it_was_launched_with(sites, tmp_path):
    assert sites.serve("12", "long", HTTP, where(tmp_path), within=180).within == 180
    assert sites.server("12", "long").within == 180
    assert sites.serve("12", "plain", HTTP, where(tmp_path)).within == 60
    assert sites.server("12", "plain").within == 60


# ---- a command run once, to its end (card 471): the merge of a pull request, in the bench of the card


def benched(tmp_path) -> Worksites:
    return Worksites(tmp_path / "root", benches=tmp_path / "benches", env=lambda: {"PATH": os.environ["PATH"]}, grace=0.2)


def test_once_gives_the_code_and_the_end_of_the_output_of_a_short_command(tmp_path):
    ran = benched(tmp_path).once("7", ["sh", "-c", "echo one; echo two >&2; exit 3"], within=10)
    assert (ran.code, ran.timed_out) == (3, False) and ran.tail.splitlines() == ["one", "two"]


def test_once_runs_in_the_bench_of_the_key_outside_any_repository(tmp_path):
    ran = benched(tmp_path).once("7", ["pwd"], within=10)
    assert Path(ran.tail.strip()).resolve() == (tmp_path / "benches" / "7").resolve()


def test_once_without_a_bench_is_not_found(tmp_path):
    with pytest.raises(DomainError) as e:
        Worksites(tmp_path / "root").once("7", ["true"], within=1)
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "BENCH")


@pytest.mark.slow
def test_once_ends_the_group_past_its_delay_and_says_so(tmp_path):
    started = time.monotonic()
    ran = benched(tmp_path).once("7", ["sh", "-c", "sleep 5"], within=0.5)
    assert ran.timed_out and time.monotonic() - started < 4


def test_once_ends_the_group_when_it_is_interrupted(tmp_path, monkeypatch):
    pidfile, real = tmp_path / "pid", subprocess.Popen.wait
    calls: list[int] = []

    def interrupted(self, timeout=None):
        if not calls:
            calls.append(1)
            while not pidfile.exists() or not pidfile.read_text().strip():
                time.sleep(0.01)
            raise KeyboardInterrupt
        return real(self, timeout)

    monkeypatch.setattr(subprocess.Popen, "wait", interrupted)
    with pytest.raises(KeyboardInterrupt):
        benched(tmp_path).once("7", ["sh", "-c", f"echo $$ > {pidfile}; sleep 30"], within=10)
    pid = int(pidfile.read_text())
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)
