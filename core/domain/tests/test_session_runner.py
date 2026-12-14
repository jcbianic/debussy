import json
import os
import stat
import subprocess
import sys
import time

import pytest

from debussy.kernel.errors import DomainError
from debussy.kernel.settings import Settings
from debussy.kernel.work import CONTEXT, Work
from debussy.session import Kit
from debussy.session._supervise import SUPERVISOR
from debussy.session.claude import ClaudeLocal, read_stream
from debussy.session.places import PlaceKey
from debussy.session.runner import Launch, Ref
from debussy.session.trace import Edit


def a_work(tmp_path):
    """The environment a run gets: that of a bare Debussy whose Data are in `tmp_path`."""
    return Work.of(Settings(home=None, runtime=tmp_path / "data"), tmp=tmp_path / "tmp")


STREAM = [
    {"type": "system", "subtype": "init"},
    {
        "type": "assistant",
        "message": {"content": [{"type": "text", "text": "salut"}, {"type": "tool_use", "name": "Read", "input": {"p": 1}}]},
    },
    {"type": "result", "total_cost_usd": 0.12, "num_turns": 2, "is_error": False, "result": "fini"},
]


def test_read_stream(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text("\n".join(json.dumps(e) for e in STREAM) + "\nnot json\n")
    summary, steps, _ = read_stream(p)
    assert (summary.cost, summary.turns, summary.result, summary.error) == (0.12, 2, "fini", False)
    assert [s.kind for s in steps] == ["say", "tool"]


def test_claude_local_runs_a_stub_claude_to_its_exit_code(tmp_path):
    stub = tmp_path / "claude"
    stub.write_text(f"#!{sys.executable}\nimport json,sys\nprint(sys.stdin.read() and json.dumps({STREAM[2]!r}))\n")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    runner = ClaudeLocal(tmp_path / "logs", work=a_work(tmp_path), claude=str(stub), claude_dir=tmp_path / "cd")
    ref = runner.launch(
        Launch(session="s-1", run="r-1", told=(("hi", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="sonnet")
    )
    for _ in range(100):
        ev = runner.observe(Ref(ref.run, ref.pid, "s-1"))
        if ev.exit_code is not None and not ev.alive:  # the supervisor writes the code, then exits
            break
        time.sleep(0.1)
    assert ev.exit_code == 0 and not ev.alive and ev.summary.result == "fini"


def test_read_stream_of_a_missing_file_is_empty(tmp_path):
    summary, steps, _ = read_stream(tmp_path / "none.jsonl")
    assert (summary.cost, summary.result, steps) == (None, "", ())


def test_a_stream_is_parsed_again_only_when_it_changed(tmp_path):
    p = tmp_path / "r.jsonl"
    say = {"type": "assistant", "message": {"content": [{"type": "text", "text": "un"}]}}
    p.write_text(json.dumps(say) + "\n")
    first = read_stream(p)
    assert read_stream(p) is first  # unchanged: the parse is kept
    p.write_text(json.dumps(say) + "\n" + json.dumps({"type": "result", "result": "fini", "num_turns": 1}) + "\n")
    again = read_stream(p)
    assert again is not first and again[0].result == "fini" and len(again[1]) == 1


def test_the_transcript_is_looked_for_only_once_the_run_has_ended(tmp_path):
    proj = tmp_path / "claude" / "projects" / "p"
    proj.mkdir(parents=True)
    (proj / "s-9.jsonl").write_text("{}")
    runner = ClaudeLocal(tmp_path / "logs", work=a_work(tmp_path), claude_dir=tmp_path / "claude")
    assert runner.observe(Ref("live", os.getpid(), "s-9")).transcript is None  # this very process: alive
    assert runner.observe(Ref("gone", None, "s-9")).transcript == "local:" + str(proj / "s-9.jsonl").lstrip("/")


def test_a_transcript_is_found_as_a_key_under_the_root_that_holds_it(tmp_path):
    proj = tmp_path / "claude" / "projects" / "p"
    proj.mkdir(parents=True)
    (proj / "s-9.jsonl").write_text("{}")
    runner = ClaudeLocal(tmp_path / "logs", work=a_work(tmp_path), claude_dir=tmp_path / "claude", roots={"runtime": tmp_path})
    assert runner.observe(Ref("gone", None, "s-9")).transcript == "runtime:claude/projects/p/s-9.jsonl"


def test_a_transcript_the_ledger_knows_is_not_looked_for_again(tmp_path):
    proj = tmp_path / "claude" / "projects" / "p"
    proj.mkdir(parents=True)
    (proj / "s-9.jsonl").write_text("{}")
    runner = ClaudeLocal(tmp_path / "logs", work=a_work(tmp_path), claude_dir=tmp_path / "claude")
    assert (
        runner.observe(Ref("gone", None, "s-9", PlaceKey("local:kept/s-9.jsonl"))).transcript == "local:kept/s-9.jsonl"
    )  # not the one a search finds
    assert runner.observe(Ref("live", os.getpid(), "s-9", PlaceKey("local:kept/s-9.jsonl"))).transcript is None  # alive: none yet


def test_read_stream_reports_an_error_result(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text(json.dumps({"type": "result", "is_error": True, "result": "boom", "num_turns": 1}) + "\n")
    assert read_stream(p)[0].error is True


def test_long_text_steps_are_cut(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "x" * 5000}]}}) + "\n")
    assert len(read_stream(p)[1][0].text) == 2000


def _stub(tmp_path, body):
    stub = tmp_path / "claude"
    stub.write_text(f"#!{sys.executable}\n{body}\n")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    return ClaudeLocal(tmp_path / "logs", work=a_work(tmp_path), claude=str(stub), claude_dir=tmp_path / "cd")


def _wait(runner, ref):
    for _ in range(1000):  # a stub ends in some 30 ms: read again every 10, for 10 s at most
        ev = runner.observe(ref)
        if ev.exit_code is not None:
            return ev
        time.sleep(0.01)
    raise AssertionError("the run did not end")


def test_the_effort_reaches_claude_only_when_given(tmp_path):
    runner = _stub(tmp_path, "import sys,json\nprint(json.dumps({'type':'result','result':' '.join(sys.argv[1:])}))")
    with_effort = runner.launch(
        Launch(session="s-1", run="r-1", told=(("hi", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="opus", effort="max")
    )
    assert "--effort max" in _wait(runner, Ref("r-1", with_effort.pid, "s-1")).summary.result
    without = runner.launch(
        Launch(session="s-2", run="r-2", told=(("hi", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="opus")
    )
    assert "--effort" not in _wait(runner, Ref("r-2", without.pid, "s-2")).summary.result


def test_the_launch_arguments_reach_claude_as_they_are(tmp_path):
    runner = _stub(tmp_path, "import sys,json\nprint(json.dumps({'type':'result','result':json.dumps(sys.argv[1:])}))")
    args = ("--agents", '{"lead": {"prompt": ""}}', "--agent", "lead")
    ref = runner.launch(
        Launch(session="s-1", run="r-1", told=(("hi", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="opus", args=args)
    )
    argv = json.loads(_wait(runner, Ref("r-1", ref.pid, "s-1")).summary.result)
    assert argv[argv.index("--agents") : argv.index("--agents") + 4] == list(args)


def test_the_prompt_and_the_session_flags_reach_claude(tmp_path):
    runner = _stub(tmp_path, "import sys,json\nprint(json.dumps({'type':'result','result':sys.stdin.read()+'|'+' '.join(sys.argv[1:])}))")
    new = runner.launch(
        Launch(session="s-1", run="r-1", told=(("hi", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="opus")
    )
    res = _wait(runner, Ref("r-1", new.pid, "s-1")).summary.result
    assert res.startswith("hi|") and "--session-id s-1" in res and "--model opus" in res and "--permission-mode bypassPermissions" in res
    again = runner.send(
        "s-1", Launch(session="s-1", run="r-2", told=(("encore", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="opus")
    )
    assert "--resume s-1" in _wait(runner, again).summary.result


def test_the_work_knows_only_a_url_and_a_token(tmp_path, monkeypatch):
    """Criterion 1 of the work's token: a run inherits the environment of who launches it (the gateway's, the instance's context among it) and
    keeps no variable `DEBUSSY_*` but its token; its launcher says a URL and neither the runtime nor the instance."""
    for k in CONTEXT:
        monkeypatch.setenv(k, "/the/instance")
    monkeypatch.setenv("DEBUSSY_CLAUDE", "not kept")
    monkeypatch.delenv("DEBUSSY_JOB_ID", raising=False)  # the suite may run under a job, which carries its own
    monkeypatch.setenv("DEBUSSY_SESSION_ID", "not kept")
    runner = _stub(tmp_path, "import os,json\nprint(json.dumps({'type':'result','result':json.dumps(dict(os.environ))}))")
    ref = runner.launch(
        Launch(session="s-1", run="r-1", told=(("hi", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="opus", token="tok")
    )
    env = json.loads(_wait(runner, Ref("r-1", ref.pid, "s-1")).summary.result)
    assert {k: v for k, v in env.items() if k.startswith("DEBUSSY_")} == {"DEBUSSY_TOKEN": "tok"}
    assert not set(CONTEXT) & env.keys()
    work = a_work(tmp_path)
    assert env["PATH"].split(os.pathsep)[0] == str(work.bin)
    text = (work.bin / "debussy").read_text()
    assert work.url in text and "/the/instance" not in text and str(tmp_path / "data") not in text
    assert "/the/instance" not in env["PATH"] and str(tmp_path / "data") not in env["PATH"]  # the PATH betrays neither


def test_a_failing_claude_has_its_exit_code(tmp_path):
    runner = _stub(tmp_path, "import sys\nsys.exit(3)")
    ref = runner.launch(Launch(session="s", run="r", told=(("x", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="m"))
    assert _wait(runner, ref).exit_code == 3


def test_a_missing_claude_is_exit_127(tmp_path):
    runner = ClaudeLocal(tmp_path / "logs", work=a_work(tmp_path), claude="/nonexistent/claude", claude_dir=tmp_path / "cd")
    ref = runner.launch(Launch(session="s", run="r", told=(("x", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="m"))
    assert _wait(runner, ref).exit_code == 127


def test_steps_are_the_last_n(tmp_path):
    runner = _stub(
        tmp_path,
        "import json\nfor i in range(5): print(json.dumps({'type':'assistant','message':{'content':[{'type':'text','text':str(i)}]}}))",
    )
    ref = runner.launch(Launch(session="s", run="r", told=(("x", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="m"))
    ev = _wait(runner, ref)
    assert [s.text for s in runner.observe(ref, steps=2).steps] == ["3", "4"] and ev.steps == ()


def test_kill_stops_the_process_group(tmp_path):
    runner = _stub(tmp_path, "import time\ntime.sleep(60)")
    ref = runner.launch(Launch(session="s", run="r", told=(("x", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="m"))
    assert runner.observe(ref).alive
    runner.kill(ref)
    for _ in range(50):
        if not runner.observe(ref).alive:
            break
        time.sleep(0.1)
    ev = runner.observe(ref)
    assert not ev.alive and ev.exit_code is None  # killed before it wrote its exit code: a lost run if nobody stopped it
    runner.kill(ref)  # killing a gone run is not an error
    runner.kill(Ref("none"))


def test_launch_error_when_the_supervisor_cannot_start(tmp_path, monkeypatch):
    import subprocess

    from debussy.session.runner import LaunchError

    def boom(*a, **k):
        raise OSError("no fork")

    monkeypatch.setattr(subprocess, "Popen", boom)
    with pytest.raises(LaunchError, match="no fork"):
        ClaudeLocal(tmp_path / "logs", work=a_work(tmp_path), claude_dir=tmp_path / "cd").launch(
            Launch(session="s", run="r", told=(("x", ()),), cwd=PlaceKey("local:"), model="m")
        )


def test_launch_error_when_the_launcher_cannot_be_written(tmp_path):
    from debussy.session.runner import LaunchError

    work = a_work(tmp_path)
    work.bin.parent.mkdir()
    work.bin.write_text("a file where the launcher's folder goes")
    with pytest.raises(LaunchError):
        ClaudeLocal(tmp_path / "logs", work=a_work(tmp_path), claude_dir=tmp_path / "cd").launch(
            Launch(session="s", run="r", told=(("x", ()),), cwd=PlaceKey("local:"), model="m")
        )


def test_the_transcript_is_found_by_session_id(tmp_path):
    proj = tmp_path / "cd" / "projects" / "p"
    proj.mkdir(parents=True)
    (proj / "s-9.jsonl").write_text("{}")
    runner = ClaudeLocal(tmp_path / "logs", work=a_work(tmp_path), claude_dir=tmp_path / "cd")
    assert runner.observe(Ref("none", None, "s-9")).transcript == "local:" + str(proj / "s-9.jsonl").lstrip("/")
    assert runner.observe(Ref("none", None, "other")).transcript is None


def supervised(cfg: dict[str, object], clocks: str = "") -> int:
    """The supervisor's code, run as `local.py` starts it: a process of its own, which forks (never from a test's worker, which has
    threads); `clocks`, the source of a pair of clocks it is given instead of the machine's."""
    if not clocks:
        return subprocess.run([sys.executable, SUPERVISOR, json.dumps(cfg)]).returncode
    probe = f"import json, sys; from debussy.session._supervise import supervise; sys.exit(supervise(json.loads(sys.argv[1]), {clocks}))"
    return subprocess.run([sys.executable, "-c", probe, json.dumps(cfg)]).returncode


def test_the_supervisor_writes_claude_s_exit_code_once_it_ends(tmp_path):
    stub = tmp_path / "claude"
    stub.write_text(f"#!{sys.executable}\nimport sys\nprint(sys.stdin.read().upper())\nsys.exit(4)\n")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    (tmp_path / "p").write_text("salut")
    files = {k: str(tmp_path / k) for k in ("prompt", "out", "err", "rc")} | {"prompt": str(tmp_path / "p")}
    assert supervised({"exe": str(stub), "args": [], "cwd": "", **files}) == 4
    assert (tmp_path / "out").read_text().strip() == "SALUT" and (tmp_path / "rc").read_text() == "4"


def test_the_supervisor_writes_how_long_the_machine_slept_before_its_exit_code(tmp_path):
    stub = tmp_path / "claude"
    stub.write_text(f"#!{sys.executable}\nimport sys\nsys.exit(1)\n")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    (tmp_path / "p").write_text("x")
    files = {k: str(tmp_path / k) for k in ("out", "err", "rc", "slept")} | {"prompt": str(tmp_path / "p")}
    clocks = (
        "(lambda w=iter([5000.0, 8610.0]): next(w), lambda a=iter([100.0, 110.0]): next(a))"  # +10 s awake, +3610 s in all: 3600 s asleep
    )
    assert supervised({"exe": str(stub), "args": [], "cwd": "", **files}, clocks) == 1
    assert float((tmp_path / "slept").read_text()) == 3600 and (tmp_path / "rc").exists()


def test_claude_local_observes_how_long_the_run_slept(tmp_path):
    runner = ClaudeLocal(tmp_path / "logs", work=a_work(tmp_path), claude_dir=tmp_path / "cd")
    (tmp_path / "logs").mkdir()
    assert runner.observe(Ref("r-1", None, "s")).slept_s is None  # a run of an earlier supervisor: unknown
    (tmp_path / "logs" / "r-1.slept").write_text("3600.5")
    assert runner.observe(Ref("r-1", None, "s")).slept_s == 3600.5


def test_the_supervisor_of_a_missing_claude_writes_127_and_why(tmp_path):
    (tmp_path / "p").write_text("x")
    files = {k: str(tmp_path / k) for k in ("out", "err", "rc")} | {"prompt": str(tmp_path / "p")}
    assert supervised({"exe": str(tmp_path / "none"), "args": [], "cwd": str(tmp_path), **files}) == 127
    assert (tmp_path / "rc").read_text() == "127" and "none" in (tmp_path / "err").read_text()
    missing = {**files, "err": str(tmp_path / "err2")}
    assert supervised({"exe": sys.executable, "args": [], "cwd": str(tmp_path / "gone"), **missing}) == 127  # nor in a folder gone
    assert "gone" in (tmp_path / "err2").read_text()


def test_the_supervisor_of_a_run_imports_only_what_waiting_on_one_child_takes(tmp_path):
    """One supervisor lives as long as its run: subprocess, pathlib and typing would weigh two megabytes more on every live run."""
    (tmp_path / "p").write_text("")
    files = {k: str(tmp_path / k) for k in ("out", "err", "rc")} | {"prompt": str(tmp_path / "p")}
    cfg = json.dumps({"exe": "true", "args": [], "cwd": "", **files})
    done = subprocess.run([sys.executable, "-X", "importtime", SUPERVISOR, cfg], capture_output=True, text=True)
    imported = {line.rsplit("|", 1)[-1].strip() for line in done.stderr.splitlines() if line.startswith("import time:")}
    assert done.returncode == 0 and imported and not imported & {"subprocess", "pathlib", "typing", "threading", "selectors"}


def test_the_supervisor_gives_its_cli_the_signals_python_ignores_back(tmp_path):
    """Python ignores SIGPIPE: a CLI, and what it starts, must die of a closed pipe as under any shell, not write on to an error."""
    (tmp_path / "p").write_text("")
    files = {k: str(tmp_path / k) for k in ("out", "err", "rc")} | {"prompt": str(tmp_path / "p")}
    assert supervised({"exe": "sh", "args": ["-c", "yes | head -n 1"], "cwd": "", **files}) == 0
    assert (tmp_path / "out").read_text() == "y\n" and (tmp_path / "err").read_text() == ""  # `yes` was killed, said no broken pipe


def test_a_run_started_by_an_earlier_process_is_read_by_its_pid(tmp_path):
    before = _stub(tmp_path, "import time\ntime.sleep(60)")
    ref = before.launch(Launch(session="s", run="r", told=(("x", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="m"))
    after = ClaudeLocal(
        tmp_path / "logs", work=a_work(tmp_path), claude_dir=tmp_path / "cd"
    )  # the gateway restarted: it knows the run by its pid only
    assert after.observe(ref).alive
    after.kill(ref)
    for _ in range(50):
        before.observe(ref)  # the parent reaps its child (in production the parent is gone, and init reaps it)
        if not after.observe(ref).alive:
            break
        time.sleep(0.1)
    assert not after.observe(ref).alive and not after.observe(Ref("r", None, "s")).alive


TRACED = [
    {
        "type": "system",
        "subtype": "init",
        "cwd": "/w",
        "model": "claude-opus",
        "permissionMode": "bypassPermissions",
        "tools": ["Read", "Edit"],
        "mcp_servers": [{"name": "github", "status": "connected"}],
    },
    {
        "type": "assistant",
        "message": {
            "content": [
                {"type": "text", "text": "je lis"},
                {"type": "tool_use", "id": "t1", "name": "Read", "input": {"file_path": "/w/a.py"}},
            ],
            "usage": {"input_tokens": 10, "cache_read_input_tokens": 90, "cache_creation_input_tokens": 0, "output_tokens": 5},
        },
    },
    {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "42 lignes", "is_error": False}]}},
    {
        "type": "assistant",
        "message": {
            "content": [
                {
                    "type": "tool_use",
                    "id": "t2",
                    "name": "Edit",
                    "input": {"file_path": "/w/a.py", "old_string": "x = 1\n", "new_string": "x = 2\n"},
                },
                {"type": "tool_use", "id": "t3", "name": "Skill", "input": {"skill": "tdd", "args": ""}},
                {"type": "tool_use", "id": "t4", "name": "Write", "input": {"file_path": "/w/b.py", "content": "a\nb\n"}},
            ],
            "usage": {"input_tokens": 20, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 10, "output_tokens": 30},
        },
    },
    {
        "type": "user",
        "message": {
            "content": [{"type": "tool_result", "tool_use_id": "t2", "content": [{"type": "text", "text": "édité"}], "is_error": True}]
        },
    },
    {
        "type": "result",
        "total_cost_usd": 0.5,
        "num_turns": 3,
        "is_error": False,
        "result": "ok",
        "modelUsage": {"claude-opus": {"contextWindow": 1000000}},
    },
]


def test_read_stream_traces_the_tools_their_outputs_the_edits_the_skills_and_the_context(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text("\n".join(json.dumps(e) for e in TRACED) + "\n")
    _, _, trace = read_stream(p)
    assert [s.text for s in trace.says] == ["je lis"] and trace.order == "stttt"  # the say, then the four calls
    assert [(c.name, c.ok, c.output) for c in trace.calls] == [
        ("Read", True, "42 lignes"),
        ("Edit", False, "édité"),
        ("Skill", True, ""),
        ("Write", True, ""),
    ]
    assert trace.calls[0].arg == "/w/a.py" and trace.calls[2].skill == "tdd"
    assert trace.edits == (Edit("/w/a.py", "x = 1\n", "x = 2\n"), Edit("/w/b.py", "", "a\nb\n"))
    assert (trace.init.mode, trace.init.model, trace.init.tools, trace.init.servers) == (
        "bypassPermissions",
        "claude-opus",
        ("Read", "Edit"),
        (("github", "connected"),),
    )
    assert (trace.usage.used, trace.usage.window) == (20 + 100 + 10 + 30, 1_000_000)  # the last turn: what the context holds


def test_a_tool_output_is_cut(tmp_path):
    p = tmp_path / "r.jsonl"
    events = [
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t", "name": "Bash", "input": {"command": "cat big"}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t", "content": "x" * 10_000}]}},
    ]
    p.write_text("\n".join(json.dumps(e) for e in events))
    assert len(read_stream(p)[2].calls[0].output) == 2000


def test_a_run_gets_the_instance_s_claude_folder_and_leaves_it_with_nothing_of_the_user_s(tmp_path):
    runner = _stub(tmp_path, "import os,json\nprint(json.dumps({'type':'result','result':os.environ['CLAUDE_CONFIG_DIR'],'num_turns':1}))")
    ref = runner.launch(Launch(session="s", run="r", told=(("x", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="m"))
    ev = _wait(runner, ref)
    assert ev.summary.result == str(tmp_path / "cd")
    assert (tmp_path / "cd").is_dir() and list((tmp_path / "cd").iterdir()) == []  # no CLAUDE.md, no commands, no skills


@pytest.mark.parametrize(
    "terms",
    [
        {"cwd": "/abs/work"},
        {"cwd": "runtime:../out"},
        {"cwd": "", "told": (("x", ("/abs/a.png",)),)},
        {"cwd": "", "kit": Kit(folders={"tdd": PlaceKey("/abs/tdd")})},
    ],
)
def test_a_launch_with_an_absolute_path_is_refused(terms):
    base = {"session": "s", "run": "r", "told": (("x", ()),), "cwd": "", "model": "sonnet"}
    with pytest.raises(DomainError) as e:
        Launch(**{**base, **terms})
    assert e.value.code == "PLACE"


def test_a_launch_of_keys_is_accepted():
    Launch(
        "s",
        "r",
        (("x", (PlaceKey("runtime:media/a.png"),)),),
        PlaceKey("worksite:224/api"),
        "sonnet",
        kit=Kit(folders={"tdd": PlaceKey("skills:ab12")}),
    )
