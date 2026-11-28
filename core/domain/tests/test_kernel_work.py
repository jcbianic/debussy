"""The environment of the work Debussy launches (ADR 0075): no context of the instance, the launcher first on its PATH."""

import os
import subprocess
import sys
from pathlib import Path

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


def test_the_work_carries_no_context_of_the_instance_and_finds_its_launcher_first(tmp_path):
    s = an_instance(tmp_path)
    work = Work.of(s)
    base = {
        **dict.fromkeys(CONTEXT, "/the/instance"),
        "DEBUSSY_SESSION_ID": "s-1",
        "DEBUSSY_RUN_ID": "r-1",
        "DEBUSSY_JOB_ID": "7",
        "DEBUSSY_CLAUDE": "/bin/claude",
        "PATH": f"/usr/bin{os.pathsep}{s.runtime / 'bin'}{os.pathsep}/bin",
    }
    env = work.env(base)
    assert not set(CONTEXT) & env.keys()  # where the instance is: gone
    assert {k: env[k] for k in ("DEBUSSY_SESSION_ID", "DEBUSSY_RUN_ID", "DEBUSSY_JOB_ID", "DEBUSSY_CLAUDE")} == {
        "DEBUSSY_SESSION_ID": "s-1",
        "DEBUSSY_RUN_ID": "r-1",
        "DEBUSSY_JOB_ID": "7",
        "DEBUSSY_CLAUDE": "/bin/claude",
    }  # who asks, and what names no Data: kept
    assert env["PATH"].split(os.pathsep) == [str(s.runtime / "bin"), "/usr/bin", "/bin"]  # the launcher first, once
    assert work.env({})["PATH"] == str(s.runtime / "bin")  # no PATH to keep: the launcher's folder alone, not the current one


def test_the_launcher_reaches_the_instance_with_its_context(tmp_path):
    s = an_instance(tmp_path)
    work = Work.of(s, python=a_debussy(tmp_path))
    env = work.env({"PATH": os.environ["PATH"], "DEBUSSY_SESSION_ID": "s-1"})
    out = subprocess.run(["debussy", "card", "show", "--id", "4"], env=env, cwd=tmp_path, capture_output=True, text=True, check=True)
    assert s.instance is not None
    assert out.stdout.strip().split("|") == [str(s.instance.folder.resolve()), str(s.runtime.resolve()), "s-1", "card", "show", "--id", "4"]


def test_the_launcher_is_written_again_only_when_what_it_says_changes(tmp_path):
    s = an_instance(tmp_path)
    work = Work.of(s, python=a_debussy(tmp_path))
    work.env({})
    launcher = s.runtime / "bin" / "debussy"
    first = launcher.stat().st_ino
    work.env({})
    assert launcher.stat().st_ino == first  # the same text: left as it was
    Work.of(s, python=tmp_path / "other" / "python").env({})
    assert launcher.stat().st_ino != first and "other/debussy" in launcher.read_text()  # another Debussy runs: written again
    assert list((s.runtime / "bin").iterdir()) == [launcher]  # nothing left of the writing


def test_a_branch_s_code_run_in_the_work_finds_no_instance(tmp_path):
    """#610: the code of a branch of Debussy, run by an agent in its clone, opened the instance's ledger it found in its environment."""
    s = an_instance(tmp_path)
    clone = tmp_path / "clones" / "self"
    clone.mkdir(parents=True)
    work = Work.of(s)
    inherited = {"PATH": "/usr/bin", **work.context}  # what a session had in its environment before ADR 0075
    assert Settings.from_env(inherited, cwd=clone).ledger == s.ledger
    there = Settings.from_env(work.env(inherited), cwd=clone)
    assert there.instance is None and there.ledger != s.ledger  # Data of its own


def test_the_work_carries_no_virtualenv_of_the_debussy_that_launches_it(tmp_path):
    """A `pip install` in the work would otherwise land in the instance's environment: only its own `bin` leaves the PATH."""
    s = an_instance(tmp_path)
    work = Work.of(s)
    env = work.env({"VIRTUAL_ENV": "/i/.venv", "PATH": os.pathsep.join(["/i/.venv/bin", "/usr/bin", "/x/.venv/bin"])})
    assert "VIRTUAL_ENV" not in env
    assert env["PATH"].split(os.pathsep) == [str(s.runtime / "bin"), "/usr/bin", "/x/.venv/bin"]  # another environment's bin stays
    assert work.env({"PATH": "/i/.venv/bin:/usr/bin"})["PATH"].split(os.pathsep) == [
        str(s.runtime / "bin"),
        "/i/.venv/bin",
        "/usr/bin",
    ]  # no VIRTUAL_ENV: no entry is a venv's


def test_a_server_carries_no_debussy_variable_and_finds_no_launcher(tmp_path):
    """ADR 0097: a server the gateway launches would, with a `debussy` on its PATH, be the Director: stricter than `env`, which keeps who
    asks and the settings that name no Data."""
    s = an_instance(tmp_path)
    work = Work.of(s)
    base = {
        **dict.fromkeys(CONTEXT, "/the/instance"),
        "DEBUSSY_SESSION_ID": "s-1",
        "DEBUSSY_CLAUDE": "/bin/claude",
        "HOME": "/home/x",
        "VIRTUAL_ENV": "/i/.venv",
        "PATH": os.pathsep.join(["/i/.venv/bin", "/usr/bin", str(s.runtime / "bin"), "/x/.venv/bin"]),
    }
    env = work.apart(base)
    assert not [k for k in env if k.startswith("DEBUSSY_")] and "VIRTUAL_ENV" not in env
    assert env["HOME"] == "/home/x"
    assert env["PATH"].split(os.pathsep) == [
        "/usr/bin",
        "/x/.venv/bin",
    ]  # neither the launcher nor the virtualenv's bin; no launcher written
    assert not (s.runtime / "bin").exists() and work.apart({}) == {}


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
    }
    gateway = {"PATH": "/gateway/bin", "DEBUSSY_CAP": "4", "DEBUSSY_SESSION_ID": "gw", "DEBUSSY_TOKEN": "gw", "DEBUSSY_JOB_ID": "9"}
    env = work.relayed(client, gateway, Bearer("s-1", "r-1"))
    assert (env["DEBUSSY_SESSION_ID"], env["DEBUSSY_RUN_ID"]) == ("s-1", "r-1")
    assert (env["DEBUSSY_TOKEN"], env["DEBUSSY_JOB_ID"]) == ("tok", "7")  # the client's own, the two it keeps
    assert env["DEBUSSY_RUNTIME"] == work.context["DEBUSSY_RUNTIME"]  # the instance's, never the client's
    assert env["DEBUSSY_CAP"] == "4" and "VIRTUAL_ENV" not in env  # the gateway's other settings; the context the work never carries
    assert env["PATH"] == "/usr/bin" and env["HOME"] == "/home/x"
    assert "DEBUSSY_JOB_ID" not in work.relayed({}, gateway, Bearer("s", "r"))  # none given: the gateway's is not lent
