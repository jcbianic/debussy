"""The environment of the work Debussy launches (ADR 0075): no context of the instance, the launcher first on its PATH."""

import http.server
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from debussy.kernel.settings import Settings
from debussy.kernel.work import CONTEXT, Work


def an_instance(tmp_path: Path, name: str = "acme") -> Settings:
    """The settings of an instance whose folder has a space in its name, its Data under `tmp_path/st`."""
    folder = tmp_path / f"{name} instance"
    folder.mkdir()
    (folder / "debussy.toml").write_text(f'[instance]\nid = "{name}"\nname = "M"\nversion = "0.1.0"\n')
    return Settings.from_env({"DEBUSSY_INSTANCE": str(folder), "XDG_STATE_HOME": str(tmp_path / "st")})


def a_debussy(tmp_path: Path) -> Path:
    """The interpreter of a made-up environment whose `debussy` prints where it runs for, and its arguments."""
    bin_ = tmp_path / "venv" / "bin"
    bin_.mkdir(parents=True)
    script = bin_ / "debussy"
    script.write_text(
        f"#!{sys.executable}\nimport os, sys\n"
        "print(os.environ.get('DEBUSSY_INSTANCE'), os.environ.get('DEBUSSY_RUNTIME'), os.environ.get('DEBUSSY_SESSION_ID'), *sys.argv[1:], sep='|')\n"
    )
    script.chmod(0o755)
    return bin_ / "python"


def test_the_work_names_its_gateway_by_the_one_port_resolution_and_keeps_its_launcher_outside_the_runtime(tmp_path):
    s = an_instance(tmp_path)
    work = Work.of(s, tmp=tmp_path / "tmp")
    assert work.url == "http://127.0.0.1:3151" and work.context["DEBUSSY_GATEWAY_PORT"] == "3151"
    assert work.bin == tmp_path / "tmp" / f"debussy-{os.getuid()}-3151"
    assert s.runtime not in work.bin.parents  # the PATH no longer betrays the runtime
    other = Work.of(Settings.from_env({**s.env, "DEBUSSY_GATEWAY_PORT": "4000"}), tmp=tmp_path / "tmp")
    assert other.url == "http://127.0.0.1:4000" and other.bin.name == f"debussy-{os.getuid()}-4000"
    assert (
        other.context["DEBUSSY_GATEWAY_PORT"] == "4000"
    )  # what a command run for the work hands on, so that its own runs reach the gateway


def test_the_work_carries_no_debussy_variable_but_its_token_and_its_job_and_finds_its_launcher_first(tmp_path):
    s = an_instance(tmp_path)
    work = Work.of(s, tmp=tmp_path / "tmp")
    base = {
        **dict.fromkeys(CONTEXT, "/the/instance"),
        "DEBUSSY_SESSION_ID": "s-1",
        "DEBUSSY_RUN_ID": "r-1",
        "DEBUSSY_JOB_ID": "7",
        "DEBUSSY_TOKEN": "tok",
        "DEBUSSY_CLAUDE": "/bin/claude",
        "HOME": "/home/x",
        "PATH": f"/usr/bin{os.pathsep}{work.bin}{os.pathsep}/bin",
    }
    env = work.env(base)
    assert sorted(k for k in env if k.startswith("DEBUSSY_")) == ["DEBUSSY_JOB_ID", "DEBUSSY_TOKEN"]
    assert not set(CONTEXT) & env.keys() and env["HOME"] == "/home/x"
    assert env["PATH"].split(os.pathsep) == [str(work.bin), "/usr/bin", "/bin"]  # the launcher first, once
    assert work.env({})["PATH"] == str(work.bin)  # no PATH to keep: the launcher's folder alone, not the current one


def test_the_launcher_names_the_gateway_and_nothing_of_the_instance(tmp_path):
    s = an_instance(tmp_path)
    text = Work.of(s, tmp=tmp_path / "tmp").launcher()
    assert text.startswith("#!/usr/bin/env python3\n") and "http://127.0.0.1:3151" in text
    for secret in (str(s.runtime), str(s.runtime.resolve()), str(tmp_path), "venv", ".venv"):
        assert secret not in text
    compile(text, "debussy", "exec")  # it reads as Python


def test_the_launcher_is_written_again_only_when_what_it_says_changes(tmp_path):
    s = an_instance(tmp_path)
    work = Work.of(s, tmp=tmp_path / "tmp")
    work.env({})
    launcher = work.bin / "debussy"
    assert os.access(launcher, os.X_OK)
    first = launcher.stat().st_ino
    work.env({})
    assert launcher.stat().st_ino == first  # the same text: left as it was
    again = Work.of(Settings.from_env({**s.env, "DEBUSSY_GATEWAY_PORT": "4000"}), tmp=tmp_path / "tmp")
    launcher.write_text("something else")
    work.env({})
    assert launcher.read_text() == work.launcher()  # another text: written again, whole
    assert again.bin != work.bin and list(work.bin.iterdir()) == [launcher]  # nothing left of the writing


def test_a_branch_s_code_run_in_the_work_finds_no_instance(tmp_path):
    """#610: the code of a branch of Debussy, run by an agent in its clone, opened the instance's ledger it found in its environment."""
    s = an_instance(tmp_path)
    clone = tmp_path / "clones" / "self"
    clone.mkdir(parents=True)
    work = Work.of(s, tmp=tmp_path / "tmp")
    inherited = {"PATH": "/usr/bin", **work.context}  # what a session had in its environment before ADR 0075
    assert Settings.from_env(inherited, cwd=clone).ledger == s.ledger
    there = Settings.from_env(work.env(inherited), cwd=clone)
    assert there.instance is None and there.ledger != s.ledger  # Data of its own


def test_the_work_carries_no_virtualenv_of_the_debussy_that_launches_it(tmp_path):
    """A `pip install` in the work would otherwise land in the instance's environment: only its own `bin` leaves the PATH."""
    s = an_instance(tmp_path)
    work = Work.of(s, tmp=tmp_path / "tmp")
    env = work.env({"VIRTUAL_ENV": "/i/.venv", "PATH": os.pathsep.join(["/i/.venv/bin", "/usr/bin", "/x/.venv/bin"])})
    assert "VIRTUAL_ENV" not in env
    assert env["PATH"].split(os.pathsep) == [str(work.bin), "/usr/bin", "/x/.venv/bin"]  # another environment's bin stays
    assert work.env({"PATH": "/i/.venv/bin:/usr/bin"})["PATH"].split(os.pathsep) == [
        str(work.bin),
        "/i/.venv/bin",
        "/usr/bin",
    ]  # no VIRTUAL_ENV: no entry is a venv's


def test_a_server_carries_no_debussy_variable_and_finds_no_launcher(tmp_path):
    """ADR 0097: a server the gateway launches would, with a `debussy` on its PATH, be the Director: stricter than `env`, which keeps who
    asks and the settings that name no Data."""
    s = an_instance(tmp_path)
    work = Work.of(s, tmp=tmp_path / "tmp")
    base = {
        **dict.fromkeys(CONTEXT, "/the/instance"),
        "DEBUSSY_SESSION_ID": "s-1",
        "DEBUSSY_CLAUDE": "/bin/claude",
        "HOME": "/home/x",
        "VIRTUAL_ENV": "/i/.venv",
        "PATH": os.pathsep.join(["/i/.venv/bin", "/usr/bin", str(work.bin), "/x/.venv/bin"]),
    }
    env = work.apart(base)
    assert not [k for k in env if k.startswith("DEBUSSY_")] and "VIRTUAL_ENV" not in env
    assert env["HOME"] == "/home/x"
    assert env["PATH"].split(os.pathsep) == [
        "/usr/bin",
        "/x/.venv/bin",
    ]  # neither the launcher nor the virtualenv's bin; no launcher written
    assert not work.bin.exists() and work.apart({}) == {}


def test_relayed_takes_who_asks_from_the_token_never_from_the_client(tmp_path):
    from debussy.kernel.caller import Bearer

    work = Work.of(an_instance(tmp_path))
    client = {
        "PATH": "/usr/bin",
        "HOME": "/home/x",
        "DEBUSSY_TOKEN": "tok",
        "DEBUSSY_JOB_ID": "7",
        "DEBUSSY_SESSION_ID": "someone-else",
        "DEBUSSY_RUN_ID": "another-run",
        "DEBUSSY_RUNTIME": "/the/client/runtime",
        "DEBUSSY_CAP": "99",
        "VIRTUAL_ENV": "/the/client/venv",
        "PYTHONPATH": "/a/branch/core/domain",
        "PYTHONHOME": "/a/python",
        "UV_PROJECT_ENVIRONMENT": "/a/branch/.venv",
    }
    gateway = {"PATH": "/gateway/bin", "DEBUSSY_CAP": "4", "DEBUSSY_SESSION_ID": "gw", "DEBUSSY_TOKEN": "gw", "DEBUSSY_JOB_ID": "9"}
    env = work.relayed(client, gateway, Bearer("s-1", "r-1"))
    assert (env["DEBUSSY_SESSION_ID"], env["DEBUSSY_RUN_ID"]) == ("s-1", "r-1")
    assert (env["DEBUSSY_TOKEN"], env["DEBUSSY_JOB_ID"]) == ("tok", "7")  # the client's own, the two it keeps
    assert env["DEBUSSY_RUNTIME"] == work.context["DEBUSSY_RUNTIME"]  # the instance's, never the client's
    assert env["DEBUSSY_CAP"] == "4" and "VIRTUAL_ENV" not in env  # the gateway's other settings; the context the work never carries
    assert env["PATH"] == "/usr/bin" and env["HOME"] == "/home/x"
    assert not {"PYTHONPATH", "PYTHONHOME", "UV_PROJECT_ENVIRONMENT"} & set(env)  # the work never picks the code the seat's CLI runs
    assert "DEBUSSY_JOB_ID" not in work.relayed({}, gateway, Bearer("s", "r"))  # none given: the gateway's is not lent


def test_the_launcher_folder_is_the_users_alone_and_a_looser_one_is_refused(tmp_path):
    work = Work.of(an_instance(tmp_path), tmp=tmp_path / "tmp")
    work.env({})
    assert work.bin.stat().st_mode & 0o777 == 0o700
    work.bin.chmod(0o755)
    (work.bin / "debussy").unlink()
    with pytest.raises(OSError, match="0700"):
        work.env({})


def test_the_launcher_says_a_restart_of_the_gateway_is_to_be_run_again():
    from debussy.kernel.work import LAUNCHER_SOURCE

    assert "a restart of the instance does this" in LAUNCHER_SOURCE and "run the command again" in LAUNCHER_SOURCE


def a_launcher(tmp_path: Path, port: int) -> Path:
    """The launcher of this machine's gateway at `port`, written as the work finds it."""
    work = Work.of(
        Settings(home=None, runtime=tmp_path / "rt", instance=None, env={"DEBUSSY_GATEWAY_PORT": str(port)}), tmp=tmp_path / "tmp"
    )
    work.env({})
    return work.bin / "debussy"


def test_the_launcher_of_the_hubs_own_work_loads_no_more_than_it_speaks(tmp_path):
    """Every command of an agent starts the launcher: to this machine's gateway it speaks plain HTTP (http.client), no urllib.request,
    and no hashlib, which a Hub's door in TLS alone needs (its pin)."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]  # nothing listens there once closed
    probe = (
        "import atexit, sys; atexit.register(lambda: print(sorted(m for m in ('urllib.request', 'hashlib') if m in sys.modules))); "
        f"sys.argv = ['debussy', 'whoami']; exec(compile(open({str(a_launcher(tmp_path, port))!r}).read(), 'debussy', 'exec'))"
    )
    done = subprocess.run(["python3", "-c", probe], env={**os.environ, "DEBUSSY_TOKEN": "tok"}, capture_output=True, text=True)
    assert (done.returncode, done.stdout.strip()) == (1, "[]") and "not reached" in done.stderr


def test_a_gateway_that_answers_an_error_has_the_launcher_say_it_and_exit_1(tmp_path):
    class Failing(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            self.send_response(500)
            self.send_header("content-length", "6")
            self.end_headers()
            self.wfile.write(b"broken")

        def log_message(self, *a):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Failing)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        launcher = a_launcher(tmp_path, server.server_address[1])
        done = subprocess.run(
            [str(launcher), "x"], env={"PATH": os.environ["PATH"], "DEBUSSY_TOKEN": "tok"}, capture_output=True, text=True
        )
    finally:
        server.shutdown()
    assert done.returncode == 1 and not done.stdout and "the gateway answers 500: broken" in done.stderr
