"""The seam to a harness holds one contract for its adapters: what `ClaudeLocal` and `VibeLocal` do with a real process, `FakeAgent` plays
for the tests, and `remote` is Claude Code at a runner. Each case runs on all of them, so the fake cannot drift from the real thing."""

import os
import stat
import time
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import ClassVar

import pytest

from conftest import SHEBANG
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
from debussy.session.vibe import KEY, VibeLocal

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
open(os.path.join(os.environ["GATES"], "token"), "w").write(os.environ["DEBUSSY_TOKEN"])  # before it speaks: for a test that cannot know the token of a run at a runner
out({"type": "assistant", "message": {"content": [{"type": "text", "text": "je travaille"}]}})
if os.environ.get("BIG"):  # a long input and a long answer, for the cases that read a run whole
    out({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t3", "name": "Write", "input": {"file_path": "/w/big.py", "content": "w" * 5000}}]}})
    out({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t3", "content": "o" * 7000}]}})
for name in os.environ.get("SKILLS", "").split():  # the skills it calls, for the case that names them
    out({"type": "assistant", "message": {"content": [{"type": "text", "text": 'je prends "Skill"'}, {"type": "tool_use", "id": name, "name": "Skill", "input": {"skill": name}}]}})
gate = os.path.join(os.environ["GATES"], os.environ["DEBUSSY_TOKEN"])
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

NATIVE = "5b0f6d0e-7f0a-4c61-9a52-0d3c1f6e2a11"  # the id Vibe gives its session, in each entry of its stream

# A stand-in for `vibe -p --output streaming`: the same run as STUB, in Vibe's stream (an entry per message and per tool effect, shaped
# as `fixtures/vibe/derive-du-code/tools/stdout.jsonl`), and the `export.json` Vibe writes in `--output-dir` when it ends.
VIBE_STUB = f"""import json, os, sys, time
out_dir = sys.argv[sys.argv.index("--output-dir") + 1]
n = [0]
def out(entry):
    n[0] += 1
    print(json.dumps({{"id": "e%d" % n[0], "sessionId": "{NATIVE}", "turnId": "t", "generationStatus": "completed", **entry}}), flush=True)
def effect(tool, given, output):
    out({{"type": "effect", "title": tool, "detail": {{"toolName": tool, "input": given}}, "state": {{"status": "completed", "outputText": output}}, "toolCallId": "c%d" % n[0]}})
def say(text):
    out({{"type": "message", "role": "assistant", "content": [{{"type": "text", "text": text}}]}})
effect("read_file", {{"filePath": "/w/a.py"}}, "42 lignes")
effect("edit", {{"filePath": "/w/a.py", "oldString": "x", "newString": "y"}}, "")
open(os.path.join(os.environ["GATES"], "token"), "w").write(os.environ["DEBUSSY_TOKEN"])  # before it speaks, as STUB
say("je travaille")
if os.environ.get("BIG"):
    effect("write_file", {{"filePath": "/w/big.py", "content": "w" * 5000}}, "o" * 7000)
for name in os.environ.get("SKILLS", "").split():
    effect("skill", {{"name": name}}, "")
gate = os.path.join(os.environ["GATES"], os.environ["DEBUSSY_TOKEN"])
while not os.path.exists(gate):
    time.sleep(0.02)
say(open(gate).read())
os.makedirs(out_dir, exist_ok=True)
json.dump({{"outcome": "finished", "cost_usd": 0.01, "steps": 1, "session_id": "{NATIVE}"}}, open(os.path.join(out_dir, "export.json"), "w"))
"""
# The harnesses that play this contract, and what each says its own (a harness wired and not named here fails `test_every_harness_wired_plays_the_contract`).
PLAYS = {"local": "claude", "remote": "claude", "vibe": "vibe"}


@dataclass
class Fake:
    runner: FakeAgent
    harness = "claude"
    trace = TRACE
    rate_limits: ClassVar[tuple[RateWindowView, ...]] = (FIVE_HOUR,)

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
        for name in os.environ.get("SKILLS", "").split():
            self.runner.call(run, "Skill", name, skill=name)

    def transcript(self, ref: Ref) -> str:
        self.runner.transcript(ref.run, "local:cd/projects/p/s-1.jsonl")
        return "local:cd/projects/p/s-1.jsonl"

    def end(self, ref: Ref, result: str) -> None:
        self.runner.finish(ref.run, result=result, cost=0.01)

    def until_ended(self, ref: Ref) -> Events:
        return self.runner.observe(ref, steps=5)


@dataclass
class Local:
    runner: ClaudeLocal | VibeLocal
    gates: Path
    harness = "claude"
    trace = TRACE
    rate_limits: ClassVar[tuple[RateWindowView, ...]] = (FIVE_HOUR,)

    def started(self, ref: Ref) -> None:
        """The run has said all it says before it waits for its end: its first words come after its tools and its rate limits, so a
        case that reads either right after never races the stand-in (one step seen was not enough: the rest was still being written)."""
        for _ in range(200):
            if any(s.kind == "say" for s in self.runner.observe(ref, steps=9).steps):
                return
            time.sleep(0.02)
        raise AssertionError("the run said nothing")

    def transcript(self, ref: Ref) -> str:
        claude_dir = self.runner._claude_dir  # type: ignore[union-attr]
        path = claude_dir / "projects" / "p" / f"{ref.session}.jsonl"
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

    harness = "claude"
    trace = TRACE
    rate_limits: ClassVar[tuple[RateWindowView, ...]] = (FIVE_HOUR,)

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


class Vibe(Local):
    """The adapter `vibe`: `VibeLocal` on the stand-in of Vibe's stream. Two things it cannot say, each declared here from the docstring of
    `vibe_stream.py` and in no case: Vibe tells neither its init nor how full its context is, and its result is its last message (one more
    thing said); and its stream carries no rate limit (its quota goes by its account, `account/vibe.py`)."""

    harness = "vibe"
    trace = replace(TRACE, says=(*TRACE.says, Said("fini", 4)), order="ttss", init=Init(), usage=Usage())
    rate_limits: ClassVar[tuple[RateWindowView, ...]] = ()

    def transcript(self, ref: Ref) -> str:
        assert isinstance(self.runner, VibeLocal)
        path = self.runner._home / "logs" / "session" / "unified" / NATIVE
        path.mkdir(parents=True)
        return "local:" + str(path).lstrip("/")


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

    def skills(self, ref: Ref) -> Sequence[str]:
        self._turn()
        return self._hub.skills(replace(ref, harness="claude", runner=self._runner))

    def kill(self, ref: Ref) -> None:
        self._hub.kill(ref)
        self._turn()

    def ready(self, harness: str, runner: str = "") -> str:
        return self._hub.ready(harness, self._runner)


@pytest.fixture(params=["fake", *PLAYS])
def adapter(request, tmp_path, monkeypatch):
    if request.param == "fake":
        return Fake(FakeAgent())
    stub = tmp_path / PLAYS[request.param]
    stub.write_text(f"{SHEBANG}{VIBE_STUB if request.param == 'vibe' else STUB}")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    gates = tmp_path / "gates"
    gates.mkdir()
    monkeypatch.setenv("GATES", str(gates))
    if request.param == "vibe":
        home = tmp_path / "vibe-home"
        home.mkdir()
        (home / ".env").write_text(f"{KEY}=sk-not-a-key\n")
        return Vibe(
            VibeLocal(tmp_path / "logs", work=Work.of(Settings(home=None, runtime=tmp_path / "data")), vibe=str(stub), vibe_dir=home), gates
        )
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
    assert adapter.runner.ready(adapter.harness) == ""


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
    for _ in range(500):
        if not adapter.runner.observe(ref).alive:
            break
        time.sleep(0.01)
    ev = adapter.runner.observe(ref)
    assert not ev.alive and ev.exit_code is None
    adapter.runner.kill(ref)


def test_a_run_never_started_reads_as_gone(adapter):
    ev = adapter.runner.observe(Ref("ghost"))
    assert (ev.alive, ev.exit_code, ev.steps) == (False, None, ())


def test_a_run_leaves_the_same_trace_and_steps(adapter):
    ref = adapter.runner.launch(launch("r-1"))
    adapter.started(ref)
    adapter.end(ref, "fini")
    ev = adapter.until_ended(ref)
    assert ev.trace == adapter.trace
    steps = adapter.runner.observe(ref, steps=9).steps
    assert [s.kind for s in steps] == ["tool" if c == "t" else "say" for c in adapter.trace.order]
    assert [s.text.split(" ")[0] for s in steps if s.kind == "tool"] == [c.name for c in adapter.trace.calls]
    assert [s.text for s in steps if s.kind == "say"] == [s.text for s in adapter.trace.says]


def test_a_run_reports_the_rate_limits_it_saw(adapter):
    ref = adapter.runner.launch(launch("r-1"))
    adapter.started(ref)
    summary = adapter.runner.observe(ref).summary
    assert [(w.kind, w.used, w.resets_at, w.status) for w in summary.rate_limits] == [
        (w.kind, w.used, w.resets_at, w.status) for w in adapter.rate_limits
    ]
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
        f"{SHEBANG}import json, os\nprint(json.dumps({{'type': 'result', 'result': os.getcwd(), 'num_turns': 1}}), flush=True)\n"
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
        f"{SHEBANG}import json, sys\nprint(json.dumps({{'type': 'result', 'result': sys.stdin.read(), 'num_turns': 1}}), flush=True)\n"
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
    assert adapter.runner.verbatim(Ref("ghost", harness=adapter.harness)) is None


def test_the_skills_a_run_called_are_its_trace_s_a_name_a_call_and_a_run_without_a_stream_called_none(adapter, monkeypatch):
    monkeypatch.setenv("SKILLS", "tdd verify tdd")
    ref = adapter.runner.launch(launch("r-1"))
    adapter.started(ref)
    adapter.end(ref, "fini")
    trace = adapter.until_ended(ref).trace
    assert [*adapter.runner.skills(ref)] == [c.skill for c in trace.calls if c.skill] == ["tdd", "verify", "tdd"]
    assert [*adapter.runner.skills(Ref("ghost", harness=adapter.harness))] == []


@pytest.mark.proves("515:C3")
def test_every_harness_wired_plays_the_contract(tmp_path):
    from debussy.session import wire

    sessions = wire(open_ledger(":memory:"), Settings(home=None, runtime=tmp_path))
    # by the name of the harness: a third harness fails here until it plays the contract; a second adapter of a harness already named is not seen
    assert {h.harness for h in sessions.harnesses()} <= set(PLAYS.values())
