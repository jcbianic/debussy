"""A session at a runner lives as one at the Hub (ADR 0106, 300-1.5): the same stand-in for Claude Code, the same words, the same
results, whether the run is started here or by a runner that takes its order from the Hub. Through `Sessions`, `[hub, runner]`."""

import os
import stat
import time
from contextlib import suppress

import pytest

from conftest import SHEBANG
from debussy.kernel.caller import DIRECTOR, director
from debussy.kernel.process import runs
from debussy.kernel.settings import Settings
from debussy.kernel.work import Work
from debussy.runners import HubInMemory, Runners, serve
from debussy.schema import open_ledger
from debussy.session import FakeAgent, Sessions, SetCeilings, Start, Tell, performer
from debussy.session.claude import READER, ClaudeLocal
from debussy.session.harnesses import Harnesses
from debussy.session.remote import Remote

# A stand-in for `claude -p`: it says its group in `<prompt>.group`, says one step, waits for a file named after its prompt, then ends as that file says (`fail`: in error, exit 1).
STUB = """import json, os, sys, time
name = sys.stdin.read().split()[0]
gate = os.path.join(os.environ["GATES"], name)
open(gate + ".group", "w").write(str(os.getpgrp()))
def out(event):
    print(json.dumps(event), flush=True)
out({"type": "assistant", "message": {"content": [{"type": "text", "text": "je travaille"}]}})
while not os.path.exists(gate):
    time.sleep(0.02)
failed = open(gate).read() == "fail"
out({"type": "result", "result": "raté" if failed else "fait", "total_cost_usd": 0.25, "num_turns": 1, "is_error": failed})
sys.exit(1 if failed else 0)
"""


class World:
    def __init__(self, where, tmp_path, monkeypatch):
        stub = tmp_path / "claude"
        stub.write_text(f"{SHEBANG}{STUB}")
        stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
        self.gates = tmp_path / "gates"
        self.gates.mkdir()
        monkeypatch.setenv("GATES", str(self.gates))
        ledger = open_ledger(":memory:")
        runners = Runners(ledger, tmp_path / "runners")
        hub = tmp_path / "hub"
        roots = {"runtime": hub}
        if where == "hub":
            (hub / "work" / "1").mkdir(parents=True)  # a runner makes the folder of its work; the Hub's is made by whoever opens the work
            self.runner, self.turn = "", lambda: None
            claude = ClaudeLocal(
                hub / "logs", work=Work.of(Settings(home=None, runtime=hub)), claude=str(stub), claude_dir=tmp_path / "cd", roots=roots
            )
            harnesses = Harnesses([claude])
        else:
            self.runner = runners.join("jc", "laptop").id
            there = tmp_path / "runner"
            self.turn = serve(
                HubInMemory(runners, self.runner, roots), {"run": performer(there, {"DEBUSSY_CLAUDE": str(stub)})}, there
            ).turn
            harnesses = Harnesses([FakeAgent()], remote=Remote(runners, {"claude": READER}))  # the Hub runs nothing itself
        self.sessions = Sessions(ledger, harnesses, media=hub / "media", roots=roots, runners=runners)
        self.owner = director("jc") if self.runner else DIRECTOR  # a runner's ceilings are its Director's, the Hub's any Director's

    def said(self, name):
        """The steps of the run, once it says them."""
        for _ in range(500):
            self.pass_()
            if self.sessions.get(name, steps=5).steps:
                break
            time.sleep(0.02)
        return [s.text for s in self.sessions.get(name, steps=5).steps]

    def tell(self, name, text=None):
        start = Start(cwd="runtime:work/1", runner=self.runner)
        told = self.sessions.tell(Tell(name=name, text=text or f"go-{name}", start=start), DIRECTOR)
        self.turn()
        return told

    def pass_(self):
        """A pass of the Hub, then of the runner."""
        self.sessions.sweep()
        self.turn()
        self.sessions.sweep()

    def end(self, name, how="ok"):
        (self.gates / f".{name}").write_text(how)
        (self.gates / f".{name}").rename(self.gates / f"go-{name}")

    def alive(self, name):
        """Whether the run's group still runs (it said it when it started), zombies aside: ours is reaped first, since without /proc (macOS)
        a group of zombies is one that runs."""
        group = int((self.gates / f"go-{name}.group").read_text())
        with suppress(ChildProcessError):
            os.waitpid(group, os.WNOHANG)
        return runs(group)

    def settled(self, name):
        for _ in range(500):
            self.pass_()
            run = self.sessions.get(name).runs[-1]
            if run.status not in ("starting", "running"):
                return run
            time.sleep(0.02)
        raise AssertionError("the run did not end")


@pytest.fixture(params=["hub", "runner"])
def world(request, tmp_path, monkeypatch):
    return World(request.param, tmp_path, monkeypatch)


def test_a_told_session_starts_and_says_its_steps(world):
    assert world.tell("alpha").outcome == "started"
    assert world.said("alpha") == ["je travaille"]
    assert world.sessions.get("alpha").runs[0].status == "running"
    world.end("alpha")
    world.settled("alpha")


def test_a_second_session_is_held_at_the_cap_of_its_runner(world):
    world.sessions.set_ceilings(SetCeilings(cap=1, runner=world.runner), world.owner)
    assert world.tell("alpha").outcome == "started"
    assert world.tell("beta").outcome == "held"
    world.end("alpha")
    world.settled("alpha")


def test_a_stopped_session_is_killed_where_it_runs(world):
    world.tell("alpha")
    world.said("alpha")
    world.sessions.stop("alpha", DIRECTOR, reason="assez")
    run = world.sessions.get("alpha").runs[0]
    assert run.status == "stopped" and run.stop_reason == "assez"
    for _ in range(500):  # the run is gone there too, not only at the Hub
        world.turn()
        if not world.alive("alpha"):
            break
        time.sleep(0.02)
    assert not world.alive("alpha")


@pytest.mark.parametrize(("how", "status", "result"), [("ok", "done", "fait"), ("fail", "failed", "raté")])
def test_a_run_settles_done_or_failed_with_its_cost(world, how, status, result):
    world.tell("alpha")
    world.end("alpha", how)
    run = world.settled("alpha")
    assert (run.status, run.result, run.cost_usd) == (status, result, 0.25)
