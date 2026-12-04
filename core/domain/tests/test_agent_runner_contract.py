"""The seam to Claude Code holds one contract for its two adapters: what `ClaudeLocal` does with a real process, `FakeAgent` plays
for the tests. Each case runs on both, so the fake cannot drift from the real thing."""

import os
import stat
import sys
import time
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from debussy.kernel.settings import Settings
from debussy.kernel.work import Work
from debussy.runners import HubInMemory, Runners, serve
from debussy.schema import open_ledger
from debussy.session import FakeAgent, RateWindowView, performer
from debussy.session.claude import READER, ClaudeLocal
from debussy.session.harnesses import Harnesses
from debussy.session.places import PlaceKey
from debussy.session.remote import Remote
from debussy.session.runner import AgentRunner, Events, Launch, Ref
from debussy.session.trace import Call, Edit, Init, RunTrace, Said, Usage

# A stand-in for `claude -p`: it sets up, calls a tool, edits a file, reports its context and the account's rate limits, says one
# step, then waits until the test lets it end (a file named after the run) and prints its result, the text of that file.
STUB = """import json, os, sys, time
sys.stdin.read()
def out(event):
    print(json.dumps(event), flush=True)
out({"type": "system", "subtype": "init", "permissionMode": "plan", "model": "sonnet-x", "tools": ["Read"], "mcp_servers": [{"name": "github", "status": "connected"}]})
out({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Read", "input": {"file_path": "/w/a.py"}}]}})
out({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "42 lignes"}]}})
out({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t2", "name": "Edit", "input": {"file_path": "/w/a.py", "old_string": "x", "new_string": "y"}}]}})
out({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t2", "content": ""}]}})
out({"type": "assistant", "message": {"content": [], "usage": {"input_tokens": 1000}}})
out({"type": "rate_limit_event", "rate_limit_info": {"unifiedWindows": {"five_hour": {"utilization": 0.2, "resetsAt": 1794236400, "status": "allowed"}}}})
out({"type": "assistant", "message": {"content": [{"type": "text", "text": "je travaille"}]}})
if os.environ.get("BIG"):  # a long input and a long answer, for the cases that read a run whole
    out({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t3", "name": "Write", "input": {"file_path": "/w/big.py", "content": "w" * 5000}}]}})
    out({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t3", "content": "o" * 7000}]}})
gate = os.path.join(os.environ["GATES"], os.environ["DEBUSSY_TOKEN"])
open(os.path.join(os.environ["GATES"], "token"), "w").write(os.environ["DEBUSSY_TOKEN"])  # for a test that cannot know the token of a run at a runner
while not os.path.exists(gate):
    time.sleep(0.02)
out({"type": "result", "result": open(gate).read(), "total_cost_usd": 0.01, "num_turns": 1, "is_error": False, "modelUsage": {"m": {"contextWindow": 200000}}})
"""

# What a run of that stand-in leaves, on either adapter once it has ended.
TRACE = RunTrace(
    says=(Said("je travaille", 12),),
    calls=(
        Call("Read", "/w/a.py", "42 lignes", True, "", input_size=24, output_size=9),
        Call("Edit", "/w/a.py", "", True, "", input_size=62, input_cut=True),
    ),
    edits=(Edit("/w/a.py", "x", "y"),),
    init=Init("plan", "sonnet-x", ("Read",), (("github", "connected"),), seen=True),
    usage=Usage(1000, 200_000),
    order="tts",  # the two calls, then what it said: as the stream gave them
)
FIVE_HOUR = RateWindowView(kind="five_hour", used=0.2, resets_at="2026-11-09T15:00:00Z", status="allowed")


@dataclass
class Fake:
    runner: FakeAgent

    def started(self, ref: Ref) -> None:
        run = ref.run
        self.runner.init(run, mode="plan", model="sonnet-x", tools=("Read",), servers=(("github", "connected"),))
        self.runner.call(run, "Read", "/w/a.py", output="42 lignes")
        self.runner.edit(run, "/w/a.py", "x", "y")
        self.runner.usage(run, used=1000, window=200_000)
        self.runner.rate_limits(run, FIVE_HOUR)
        self.runner.say(run, "je travaille")
        if os.environ.get("BIG"):
            self.runner.write(run, "/w/big.py", "w" * 5000, output="o" * 7000)

    def transcript(self, ref: Ref) -> str:
        self.runner.transcript(ref.run, "local:cd/projects/p/s-1.jsonl")
        return "local:cd/projects/p/s-1.jsonl"

    def end(self, ref: Ref, result: str) -> None:
        self.runner.finish(ref.run, result=result, cost=0.01)

    def until_ended(self, ref: Ref) -> Events:
        return self.runner.observe(ref, steps=5)


@dataclass
class Local:
    runner: ClaudeLocal
    gates: Path

    def started(self, ref: Ref) -> None:
        for _ in range(200):
            if self.runner.observe(ref, steps=1).steps:
                return
            time.sleep(0.02)
        raise AssertionError("the run said nothing")

    def transcript(self, ref: Ref) -> str:
        path = self.runner._claude_dir / "projects" / "p" / f"{ref.session}.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text("{}\n")
        return "local:" + str(path).lstrip("/")

    def end(self, ref: Ref, result: str) -> None:
        written = self.gates / f".{ref.run}"  # written apart, then renamed: the stand-in never reads a gate that is there and still empty
        written.write_text(result)
        written.rename(self.gates / ref.run)

    def until_ended(self, ref: Ref) -> Events:
        for _ in range(1000):
            ev = self.runner.observe(ref, steps=5)
            if not ev.alive and ev.exit_code is not None:
                return ev
            time.sleep(0.01)
        raise AssertionError("the run did not end")


class AtRunner:
    """The adapter `remote`: the same stand-in, run by a runner that takes its orders from the Hub after each verb (`turn`)."""

    def __init__(self, tmp_path, stub: Path, gates: Path):
        runtime = tmp_path / "runner"
        self.gates = gates
        runners = Runners(open_ledger(":memory:"), tmp_path / "runners")
        self.id = runners.join("jc", "laptop").id
        self.turn = serve(HubInMemory(runners, self.id, {}), {"run": performer(runtime, {"DEBUSSY_CLAUDE": str(stub)})}, runtime).turn
        self.runner = _Turning(Harnesses([], remote=Remote(runners, {"claude": READER})), self.id, self.turn)

    def started(self, ref: Ref) -> None:
        Local.started(self, ref)  # type: ignore[arg-type]

    def transcript(self, ref: Ref) -> str:
        path = Local.transcript(self, ref)  # type: ignore[arg-type]
        return (
            "runtime:" + path.split("/runner/", 1)[1]
        )  # under the runner's own root, so the key crosses the protocol as a key, never as a path

    def end(self, ref: Ref, result: str) -> None:
        written = self.gates / f".{ref.run}"
        written.write_text(result)
        written.rename(self.gates / (self.gates / "token").read_text())  # the secret of the take, which the run said

    def until_ended(self, ref: Ref) -> Events:
        return Local.until_ended(self, ref)  # type: ignore[arg-type]


class _Turning:
    """The Hub's side of `remote`, each verb followed by a turn of the runner."""

    def __init__(self, hub: Harnesses, runner: str, turn):
        self._hub, self._runner, self._turn = hub, runner, turn
        self._claude_dir: Path | None = None

    def launch(self, launch: Launch) -> Ref:
        ref = self._hub.launch(replace(launch, runner=self._runner, harness="claude"))
        self._turn()
        return ref

    def send(self, session: str, launch: Launch) -> Ref:
        ref = self._hub.send(session, replace(launch, runner=self._runner, harness="claude"))
        self._turn()
        return ref

    def observe(self, ref: Ref, steps: int = 0) -> Events:
        self._turn()
        return self._hub.observe(ref, steps)

    def verbatim(self, ref: Ref) -> RunTrace | None:
        self._turn()
        return self._hub.verbatim(replace(ref, harness="claude", runner=self._runner))

    def kill(self, ref: Ref) -> None:
        self._hub.kill(ref)
        self._turn()

    def ready(self, harness: str, runner: str = "") -> str:
        return self._hub.ready(harness, self._runner)


@pytest.fixture(params=["fake", "local", "remote"])
def adapter(request, tmp_path, monkeypatch):
    if request.param == "fake":
        return Fake(FakeAgent())
    stub = tmp_path / "claude"
    stub.write_text(f"#!{sys.executable}\n{STUB}")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    gates = tmp_path / "gates"
    gates.mkdir()
    monkeypatch.setenv("GATES", str(gates))
    if request.param == "remote":
        at_runner = AtRunner(tmp_path, stub, gates)
        at_runner.runner._claude_dir = Settings(home=None, runtime=tmp_path / "runner").claude_dir
        return at_runner
    return Local(
        ClaudeLocal(
            tmp_path / "logs", work=Work.of(Settings(home=None, runtime=tmp_path / "data")), claude=str(stub), claude_dir=tmp_path / "cd"
        ),
        gates,
    )


def launch(run: str, session: str = "s-1") -> Launch:
    return Launch(session=session, run=run, told=(("bonjour", ()),), cwd=PlaceKey(""), model="sonnet", token=run)


def test_a_ready_harness_says_nothing(adapter):
    assert adapter.runner.ready("claude") == ""


def test_a_launched_run_is_alive_and_says_its_steps(adapter):
    runner: AgentRunner = adapter.runner
    ref = runner.launch(launch("r-1"))
    adapter.started(ref)
    ev = runner.observe(ref, steps=1)
    assert ev.alive and ev.exit_code is None and [(s.kind, s.text) for s in ev.steps] == [("say", "je travaille")]
    assert runner.observe(ref).steps == ()
    adapter.end(ref, "fini")
    adapter.until_ended(ref)


def test_an_ended_run_has_its_exit_code_its_result_and_its_cost(adapter):
    ref = adapter.runner.launch(launch("r-1"))
    adapter.started(ref)
    adapter.end(ref, "fini")
    ev = adapter.until_ended(ref)
    assert (ev.alive, ev.exit_code, ev.summary.result, ev.summary.cost, ev.summary.error) == (False, 0, "fini", 0.01, False)


def test_a_resumed_session_gets_a_run_of_its_own(adapter):
    first = adapter.runner.launch(launch("r-1"))
    adapter.started(first)
    adapter.end(first, "un")
    adapter.until_ended(first)
    again = adapter.runner.send("s-1", launch("r-2"))
    assert again.run == "r-2" and (again.pid is None or again.pid != first.pid)  # the Hub knows no pid of a run at a runner
    adapter.started(again)
    adapter.end(again, "deux")
    assert adapter.until_ended(again).summary.result == "deux"


def test_a_killed_run_is_gone_with_no_exit_code(adapter):
    ref = adapter.runner.launch(launch("r-1"))
    adapter.started(ref)
    adapter.runner.kill(ref)
    for _ in range(100):
        if not adapter.runner.observe(ref).alive:
            break
        time.sleep(0.05)
    ev = adapter.runner.observe(ref)
    assert not ev.alive and ev.exit_code is None
    adapter.runner.kill(ref)  # killing a gone run is not an error


def test_a_run_never_started_reads_as_gone(adapter):
    ev = adapter.runner.observe(Ref("ghost"))
    assert (ev.alive, ev.exit_code, ev.steps) == (False, None, ())


def test_a_run_leaves_the_same_trace_and_steps(adapter):
    ref = adapter.runner.launch(launch("r-1"))
    adapter.started(ref)
    adapter.end(ref, "fini")
    ev = adapter.until_ended(ref)
    assert ev.trace == TRACE
    steps = adapter.runner.observe(ref, steps=9).steps
    assert [s.kind for s in steps] == ["tool", "tool", "say"]
    assert [s.text.split(" ")[0] for s in steps[:2]] == ["Read", "Edit"] and steps[2].text == "je travaille"


def test_a_run_reports_the_rate_limits_it_saw(adapter):
    ref = adapter.runner.launch(launch("r-1"))
    adapter.started(ref)
    summary = adapter.runner.observe(ref).summary
    assert [(w.kind, w.used, w.resets_at, w.status) for w in summary.rate_limits] == [("five_hour", 0.2, "2026-11-09T15:00:00Z", "allowed")]
    adapter.end(ref, "fini")
    adapter.until_ended(ref)


def test_an_ended_run_gives_the_transcript_of_its_session(adapter):
    ref = adapter.runner.launch(launch("r-1"))
    adapter.started(ref)
    assert adapter.runner.observe(ref).transcript is None
    path = adapter.transcript(ref)
    adapter.end(ref, "fini")
    assert adapter.until_ended(ref).transcript == path


def test_the_real_adapter_launches_in_the_folder_a_key_of_place_resolves_to(tmp_path):
    stub = tmp_path / "claude"
    stub.write_text(
        f"#!{sys.executable}\nimport json, os\nprint(json.dumps({{'type': 'result', 'result': os.getcwd(), 'num_turns': 1}}), flush=True)\n"
    )
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    runtime = tmp_path / "data"
    (runtime / "work" / "224").mkdir(parents=True)
    runner = ClaudeLocal(
        tmp_path / "logs",
        work=Work.of(Settings(home=None, runtime=runtime)),
        claude=str(stub),
        claude_dir=tmp_path / "cd",
        roots={"runtime": runtime},
    )
    ref = runner.launch(Launch(session="s-1", run="r-1", told=(("go", ()),), cwd=PlaceKey("runtime:work/224"), model="sonnet"))
    for _ in range(500):
        ev = runner.observe(ref, steps=5)
        if not ev.alive and ev.exit_code is not None:
            break
        time.sleep(0.02)
    assert Path(ev.summary.result).resolve() == (runtime / "work" / "224").resolve()


def test_a_launch_with_an_absolute_cwd_is_refused():
    from debussy.kernel.errors import DomainError

    with pytest.raises(DomainError) as e:
        Launch(session="s", run="r", told=(("x", ()),), cwd=PlaceKey("/etc"), model="m")
    assert e.value.code == "PLACE"


def test_a_launch_carries_its_files_as_keys_and_the_harness_reads_them_at_their_path(tmp_path):
    stub = tmp_path / "claude"
    stub.write_text(
        f"#!{sys.executable}\nimport json, sys\nprint(json.dumps({{'type': 'result', 'result': sys.stdin.read(), 'num_turns': 1}}), flush=True)\n"
    )
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    runtime = tmp_path / "data"
    runner = ClaudeLocal(
        tmp_path / "logs",
        work=Work.of(Settings(home=None, runtime=runtime)),
        claude=str(stub),
        claude_dir=tmp_path / "cd",
        roots={"runtime": runtime},
    )
    launch = Launch(
        session="s-1", run="r-1", told=(("regarde", (PlaceKey("runtime:media/sessions/s-1/a.png"),)),), cwd=PlaceKey(""), model="sonnet"
    )
    assert "/" not in launch.told[0][1][0].split(":", 1)[0] and launch.prompt.count("runtime:media/sessions/s-1/a.png") == 1
    ref = runner.launch(launch)
    for _ in range(500):
        ev = runner.observe(ref, steps=5)
        if not ev.alive and ev.exit_code is not None:
            break
        time.sleep(0.02)
    assert str(runtime / "media/sessions/s-1/a.png") in ev.summary.result and "runtime:media" not in ev.summary.result


@pytest.mark.proves("341:C7")
def test_a_run_read_whole_gives_every_input_and_output_in_full_and_a_run_without_a_stream_gives_none(adapter, monkeypatch):
    monkeypatch.setenv("BIG", "1")
    ref = adapter.runner.launch(launch("r-1"))
    adapter.started(ref)
    adapter.end(ref, "fini")
    adapter.until_ended(ref)
    whole = adapter.runner.verbatim(ref)
    assert whole is not None
    big = next(c for c in whole.calls if c.name == "Write")
    assert big.input == {"file_path": "/w/big.py", "content": "w" * 5000} and big.output == "o" * 7000
    assert adapter.runner.verbatim(Ref("ghost", harness="claude")) is None
