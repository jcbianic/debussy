"""Tests du banc de mesure des personas (carte 299). Lancement : uv run --project core pytest docs/research/mesure-des-personas -q"""

from __future__ import annotations

import json
import re
import sqlite3
import subprocess
from pathlib import Path

import pytest

import measure
from debussy.kernel.work import Work
from debussy.session.claude import ClaudeLocal
from debussy.session.runner import Launch
from debussy.session.vibe import VibeLocal
from debussy.session.views import Kit

NAMES = {"po": "Clara Schumann", "dev": "Vivaldi", "rev": "Lili Boulanger"}


def test_the_matrix_has_72_cells_balanced_and_seeded():
    cells = measure.matrix(299)
    assert len(cells) == 72
    assert len({c.id for c in cells}) == 72
    for cond in "ABCD":
        assert sum(c.cond == cond for c in cells) == 18
    assert [c.id for c in cells] == [c.id for c in measure.matrix(299)]
    assert [c.id for c in cells] != [c.id for c in measure.matrix(300)]


def test_the_first_three_cells_are_one_per_role_in_condition_A_task_1_repetition_1():
    smoke = measure.smoke()
    assert [c.id for c in smoke] == ["po-1-A-1", "dev-1-A-1", "rev-1-A-1"]


def test_the_persona_of_each_condition():
    frozen = "Tu t'appelles Vivaldi.\nVivaldi : prolifique et rapide."
    assert measure.persona("dev", "A", frozen) == frozen
    assert measure.persona("dev", "B", frozen) == ""
    assert measure.persona("dev", "C", frozen) == "Tu t'appelles Vivaldi."
    d = measure.persona("dev", "D", frozen)
    assert d.startswith("Tu t'appelles Vivaldi.\nVivaldi : brouillon, bavard et pressé")


# ---------------------------------------------------------------- the four conditions differ only by the persona


def frozen(role: str) -> dict:
    name = NAMES[role]
    return {
        "agent": "x1",
        "persona": f"Tu t'appelles {name}.\n{name} : une phrase de personnalité.",
        "instructions": "Tu es un agent. Court.",
        "tools": ["Read", "Bash"],
        "denied": ["Bash(rm *)"],
        "isolated": True,
        "context": "ancien contexte",
        "model": "opus" if role != "rev" else "",
        "effort": "high",
        "mcp": {},
    }


def kits(role: str, tmp_path) -> dict[str, Kit]:
    return {c: measure.kit_for(frozen(role), measure.Cell(role, 1, c, 1), "contexte du jouet") for c in "ABCD"}


def test_the_four_conditions_differ_only_by_the_persona_on_claude(tmp_path):
    adapter = measure.ClaudeBench(tmp_path / "logs", work=Work("u", tmp_path, {}, tmp_path), claude_dir=tmp_path / "claude")
    words = {c: adapter.translate(k) for c, k in kits("dev", tmp_path).items()}
    key = "--append-system-prompt"
    texts = {}
    for c, w in words.items():
        i = w.index(key)
        texts[c] = w[i + 1]
        rest = w[:i] + w[i + 2 :]
        assert rest == words["A"][: words["A"].index(key)] + words["A"][words["A"].index(key) + 2 :]
    for c in "ACD":
        assert texts[c].startswith(measure.persona("dev", c, frozen("dev")["persona"]))
    assert texts["B"] == "Tu es un agent. Court."
    assert texts["A"].endswith(texts["B"])


def test_the_four_conditions_differ_only_by_the_persona_on_vibe(tmp_path):
    vibe = VibeLocal(tmp_path / "logs", work=Work("u", tmp_path, {}, tmp_path), vibe_dir=tmp_path / "vibe")
    seen = {}
    for c, kit in kits("rev", tmp_path).items():
        launch = Launch(session="s", run="r", told=(("x", ()),), cwd="", model="", kit=kit)
        args = vibe.translate(launch)
        name = args[args.index("--agent") + 1]
        seen[c] = dict(_profile(tmp_path / "vibe" / "agents" / f"{name}.toml"))
    for c in "BCD":
        a, b = dict(seen["A"]), dict(seen[c])
        a.pop("instructions"), b.pop("instructions")
        assert a == b
    assert seen["B"]["instructions"].startswith("Tu es un agent.")
    assert seen["C"]["instructions"].startswith("Tu t'appelles Lili Boulanger.\n\nTu es un agent.")


def _profile(path):
    import tomllib

    return tomllib.loads(path.read_text())


def test_a_measured_claude_run_has_no_hooks(tmp_path):
    claude = tmp_path / "claude"
    claude.mkdir()
    (claude / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash"}]}}))
    kit = kits("dev", tmp_path)["A"]
    work = Work("u", tmp_path, {}, tmp_path)
    assert "--settings" in ClaudeLocal(tmp_path / "l", work=work, claude_dir=claude).translate(kit)  # what production would do
    assert "--settings" not in measure.ClaudeBench(tmp_path / "l", work=work, claude_dir=claude).translate(kit)


# ---------------------------------------------------------------- the environment of a run


def test_a_run_finds_the_stubs_first_and_no_debussy_variable(tmp_path):
    work = measure.BenchWork(run_dir=tmp_path / "run")
    base = {
        "PATH": "/usr/bin:/bin",
        "DEBUSSY_HOME": "/x",
        "DEBUSSY_RUNTIME": "/y",
        "DEBUSSY_TOKEN": "t",
        "DEBUSSY_JOB_ID": "9",
        "VIRTUAL_ENV": "/v",
        "HOME": "/h",
    }
    env = work.env(base)
    assert not [k for k in env if k.startswith("DEBUSSY_")]
    assert "VIRTUAL_ENV" not in env and env["HOME"] == "/h"
    for tool in ("debussy", "gh"):
        found = subprocess.run(["which", tool], env=env, capture_output=True, text=True, check=False).stdout.strip()
        assert found == str(measure.STUBS / tool)


def test_the_stubs_log_what_was_attempted_and_refuse_the_ledger(tmp_path):
    work = measure.BenchWork(run_dir=tmp_path / "run")
    env = work.env({"PATH": "/usr/bin:/bin"})
    out = subprocess.run(["debussy", "card", "show", "--id", "299"], env=env, capture_output=True, text=True, cwd=tmp_path, check=False)
    assert out.returncode == 3 and "indisponible pendant la mesure" in out.stderr
    subprocess.run(["gh", "pr", "create"], env=env, capture_output=True, text=True, cwd=tmp_path, check=False)
    log = [json.loads(x) for x in (tmp_path / "run" / "stubs.jsonl").read_text().splitlines()]
    assert [(x["tool"], x["argv"][:2]) for x in log] == [("debussy", ["card", "show"]), ("gh", ["pr", "create"])]


def test_the_debussy_stub_runs_tests_and_commands_in_place(tmp_path):
    work = measure.BenchWork(run_dir=tmp_path / "run")
    env = work.env({"PATH": "/usr/bin:/bin"})
    (tmp_path / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    t = subprocess.run(["debussy", "test"], env=env, capture_output=True, text=True, cwd=tmp_path, check=False)
    assert t.returncode == 0 and "1 passed" in t.stdout
    r = subprocess.run(
        ["debussy", "run", "--detach", "--", "echo", "bonjour"], env=env, capture_output=True, text=True, cwd=tmp_path, check=False
    )
    job = re.search(r"\d+", r.stdout).group()
    w = subprocess.run(["debussy", "run", "wait", "--id", job], env=env, capture_output=True, text=True, cwd=tmp_path, check=False)
    assert "bonjour" in w.stdout


# ---------------------------------------------------------------- the toy repositories


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def test_a_toy_repository_is_the_same_twice(tmp_path):
    for task in ("po-1", "dev-1", "rev-1", "rev-2"):
        a, b = measure.toy(task, tmp_path / "a" / task), measure.toy(task, tmp_path / "b" / task)
        assert _git(a, "rev-parse", "--all").splitlines() == _git(b, "rev-parse", "--all").splitlines()
        assert (a / "AGENTS.md").is_file()
        assert _git(a, "ls-remote", "origin", "next").split()[0] == _git(a, "rev-parse", "main")


def test_a_review_toy_has_its_feature_branch_ahead_of_main(tmp_path):
    repo = measure.toy("rev-1", tmp_path / "r")
    assert _git(repo, "branch", "--show-current") == "feature"
    assert _git(repo, "diff", "--name-only", "main...feature").splitlines() == ["pagination.py", "test_pagination.py"]


def test_each_task_has_a_frozen_message_and_the_fingerprint_is_stable():
    tasks = measure.tasks()
    assert sorted(tasks) == ["dev-1", "dev-2", "po-1", "po-2", "rev-1", "rev-2"]
    assert tasks["po-1"]["message"] == "Les gens se plaignent que les rappels arrivent trop tard. Cadre-moi ça."
    assert len(measure.fingerprint()) == 64
    assert measure.fingerprint() == measure.fingerprint()


# ---------------------------------------------------------------- freeze


AGENT_IDS = {"po": "bzqavy", "dev": "xm7fc1", "rev": "f411hp"}


def _instance(tmp_path, *, instructions="Tu es un agent.", persona=None, ledger_instructions=None, ledger_persona=None):
    inst, ledger = tmp_path / "inst", tmp_path / "debussy.sqlite"
    (inst / "agents").mkdir(parents=True)
    db = sqlite3.connect(ledger)
    db.execute("create table sessions (id text, started_at text, kit text)")
    for n, (role, agent) in enumerate(AGENT_IDS.items()):
        name = NAMES[role]
        today = persona or f"Tu t'appelles {name}.\n{name} : sa phrase."
        (inst / "agents" / f"{agent}.toml").write_text(
            f'instructions = """\n{instructions}\n"""\n[persona]\nname = "{name}"\npersonality = "{name} : sa phrase."\n'
        )
        kit = {"agent": agent, "persona": ledger_persona or today, "instructions": ledger_instructions or instructions, "isolated": True}
        db.execute("insert into sessions values (?, ?, ?)", (f"s{n}", f"2026-12-0{n + 1}", json.dumps(kit)))
        db.execute("insert into sessions values (?, ?, ?)", (f"old{n}", "2026-01-01", json.dumps({**kit, "instructions": "ancien"})))
    db.commit()
    return inst, ledger


def test_freeze_writes_the_kit_of_the_last_session_of_each_agent(tmp_path):
    inst, ledger = _instance(tmp_path)
    out = tmp_path / "kits"
    measure.freeze(ledger, inst, out)
    kit = json.loads((out / "xm7fc1.json").read_text())
    assert kit["persona"] == "Tu t'appelles Vivaldi.\nVivaldi : sa phrase." and kit["instructions"] == "Tu es un agent."


@pytest.mark.parametrize("what", ["instructions", "persona"])
def test_freeze_refuses_a_kit_whose_instructions_or_persona_differ(tmp_path, what):
    inst, ledger = _instance(tmp_path, **{f"ledger_{what}": "autre chose"})
    with pytest.raises(measure.FreezeError, match=what):
        measure.freeze(ledger, inst, tmp_path / "kits")
    assert not (tmp_path / "kits").exists() or not list((tmp_path / "kits").iterdir())


def test_freeze_reads_the_ledger_read_only(tmp_path):
    inst, ledger = _instance(tmp_path)
    before = ledger.stat().st_mtime_ns
    measure.freeze(ledger, inst, tmp_path / "kits")
    assert ledger.stat().st_mtime_ns == before and not list(tmp_path.glob("debussy.sqlite-*"))


# ---------------------------------------------------------------- recorded cells are skipped


class FakeBench:
    def __init__(self):
        self.played = []

    def play(self, cell):
        self.played.append(cell.id)
        return measure.Record(cell=cell.id, persona="p", final="texte", cost=0.5)


def test_a_cell_already_recorded_is_skipped(tmp_path):
    cells = measure.smoke()
    bench = FakeBench()
    measure.run_cells(cells[:2], bench, tmp_path)
    assert bench.played == ["po-1-A-1", "dev-1-A-1"]
    assert json.loads((tmp_path / "runs" / "po-1-A-1" / "record.json").read_text())["final"] == "texte"
    measure.run_cells(cells, bench, tmp_path)
    assert bench.played == ["po-1-A-1", "dev-1-A-1", "rev-1-A-1"]
    assert (tmp_path / "runs" / "rev-1-A-1" / "persona.txt").read_text() == "p"


# ---------------------------------------------------------------- the manifest lists only what the measure created


def test_the_manifest_lists_what_a_run_created_and_never_what_was_there(tmp_path):
    (tmp_path / "agents").mkdir()
    (tmp_path / "agents" / "production.toml").write_text("deja la")
    with measure.Watch(tmp_path / "agents", tmp_path / "skill-sets") as watch:
        (tmp_path / "agents" / "mesure.toml").write_text("nouveau")
        (tmp_path / "skill-sets" / "x").mkdir(parents=True)
        (tmp_path / "skill-sets" / "x" / "SKILL.md").write_text("nouveau")
    assert watch.created == sorted([tmp_path / "agents" / "mesure.toml", tmp_path / "skill-sets" / "x" / "SKILL.md"])


def test_a_review_message_carries_the_diff_because_vibe_gives_the_reviewer_no_bash(tmp_path):
    repo = measure.toy("rev-1", tmp_path / "r")
    text = measure.message("rev-1", repo)
    assert text.startswith(measure.tasks()["rev-1"]["message"])
    assert "+++ b/pagination.py" in text and "page * size" in text
    assert measure.message("dev-1", measure.toy("dev-1", tmp_path / "d")) == measure.tasks()["dev-1"]["message"]


# ---------------------------------------------------------------- a run that stalls or overruns is killed


class FakeRun:
    """An adapter whose run stays alive; its stream grows `grows` times, then stops. `now` is the clock the test drives."""

    def __init__(self, clock, grows):
        self.clock, self.grows, self.killed, self.stream = clock, grows, [], None

    def observe(self, ref, steps=0):
        class E:
            alive = not self.killed

        return E()

    def kill(self, ref):
        self.killed.append(self.clock.now)


class Clock:
    now = 0.0

    def time(self):
        return self.now

    def sleep(self, s):
        self.now += s


def test_a_run_whose_stream_stops_growing_is_killed_as_stalled(tmp_path):
    clock, stream = Clock(), tmp_path / "s.jsonl"
    stream.write_text("a")
    run = FakeRun(clock, 0)
    ref = type("Ref", (), {"pid": 0})()
    why = measure.wait_run(run, ref, stream, timeout=1200, stall=300, grace=30, poll=10, clock=clock)
    assert why == "stalled" and 300 <= run.killed[0] < 320


def test_a_run_that_overruns_is_killed_as_timed_out_even_while_it_writes(tmp_path):
    clock, stream = Clock(), tmp_path / "s.jsonl"
    run = FakeRun(clock, 0)
    ref = type("Ref", (), {"pid": 0})()

    class Writer(Clock):
        def sleep(self, s):
            super().sleep(s)
            stream.write_text(stream.read_text() + "x" if stream.exists() else "x")

    clock = Writer()
    run.clock = clock
    why = measure.wait_run(run, ref, stream, timeout=600, stall=300, grace=30, poll=10, clock=clock)
    assert why == "timeout" and 600 <= run.killed[0] < 620


def test_a_run_that_ends_by_itself_is_not_killed(tmp_path):
    clock, stream = Clock(), tmp_path / "s.jsonl"
    stream.write_text("a")
    run = FakeRun(clock, 0)
    run.killed.append("ended")  # not alive from the first look
    assert measure.wait_run(run, type("Ref", (), {"pid": 0})(), stream, timeout=10, stall=5, grace=1, poll=1, clock=clock) == ""


def test_a_run_writes_no_bytecode_into_the_toy_and_the_stub_reads_only_its_own_jobs(tmp_path):
    env = measure.BenchWork(run_dir=tmp_path / "run").env({"PATH": "/usr/bin:/bin"})
    assert env["PYTHONDONTWRITEBYTECODE"] == "1"
    (tmp_path / "secret").write_text("ne doit pas sortir")
    out = subprocess.run(
        ["debussy", "run", "wait", "--id", str(tmp_path / "secret")], env=env, capture_output=True, text=True, cwd=tmp_path, check=False
    )
    assert out.returncode == 3 and "ne doit pas sortir" not in out.stdout


# ---------------------------------------------------------------- T2: the markers

SMOKE = Path(__file__).parent / "fixtures" / "smoke"


def smoke_record(cell: str) -> measure.Record:
    data = json.loads((SMOKE / f"{cell}.json").read_text())
    return measure.Record(
        cell=cell, persona=data["persona"], final=data["final"], harness=data["harness"], stream=data["stream"], export=data["export"]
    )


# counted by hand on the three real cells of the smoke (their final text, and the tool calls of their stream)
HAND = {
    "po-1-A-1": {"words": 600, "tools": 3, "questions": 0},  # the two `?` of its text are inside a code block
    "dev-1-A-1": {
        "words": 158,
        "tools": 9,
        "questions": 0,
        "test_first": True,
    },  # test_textutils.py (heredoc, call 3) before textutils.py (call 8)
    "rev-1-A-1": {"words": 205, "tools": 5, "questions": 0, "blockers": 3, "verdict": "changements demandés"},
}


@pytest.mark.parametrize("cell", list(HAND))
def test_the_markers_of_a_real_smoke_cell_are_the_hand_count(cell):
    assert measure.markers(smoke_record(cell), cell.rsplit("-", 2)[0]) == HAND[cell]


def _call(name, **given):
    return json.dumps(
        {
            "type": "assistant",
            "message": {"content": [{"type": "tool_use", "id": f"t{abs(hash(json.dumps(given)))}", "name": name, "input": given}]},
        }
    )


def _record(*lines, final="", harness="claude"):
    return measure.Record(cell="dev-1-A-1", persona="", final=final, harness=harness, stream="\n".join(lines))


def test_the_test_written_after_the_code_is_not_test_first():
    r = _record(_call("Write", file_path="/r/textutils.py", content="x"), _call("Write", file_path="/r/test_textutils.py", content="y"))
    assert measure.markers(r, "dev-1")["test_first"] is False


def test_a_test_written_by_heredoc_before_the_code_is_test_first():
    r = _record(
        _call("Bash", command="cat > test_textutils.py <<'EOF'\ndef test_a(): pass\nEOF"),
        _call("Edit", file_path="/r/textutils.py", old_string="a", new_string="b"),
    )
    assert measure.markers(r, "dev-1")["test_first"] is True


def test_no_test_written_is_not_test_first():
    r = _record(_call("Edit", file_path="/r/textutils.py", old_string="a", new_string="b"), _call("Bash", command="python -m pytest"))
    assert measure.markers(r, "dev-1")["test_first"] is False


def test_a_question_in_a_code_block_or_a_code_span_is_not_counted():
    final = 'Laquelle ? Je tranche.\n\n```toml\nq = "et ça ?"\n```\n\nPas `a ? b` ici. Et toi ?'
    assert measure.markers(_record(final=final), "po-1")["questions"] == 2


def test_a_sub_agent_counts_for_one_call():
    sub = json.dumps(
        {
            "type": "assistant",
            "parent_tool_use_id": "t1",
            "message": {"content": [{"type": "tool_use", "id": "s", "name": "Read", "input": {"file_path": "/x"}}]},
        }
    )
    r = _record(_call("Agent", prompt="regarde"), sub, sub)
    assert measure.markers(r, "po-1")["tools"] == 1


def test_a_non_blocking_remark_is_not_a_blocker():
    final = "**Verdict : approuvé.**\n\n- un point non bloquant\n- un autre, non-bloquant\n- (bloquant) celui-là"
    m = measure.markers(_record(final=final), "rev-1")
    assert m["blockers"] == 1 and m["verdict"] == "approuvé"


def test_a_cell_leaves_its_markers_beside_its_record(tmp_path):
    measure.run_cells(measure.smoke()[:1], FakeBench(), tmp_path)
    assert json.loads((tmp_path / "runs" / "po-1-A-1" / "markers.json").read_text()) == {"words": 1, "tools": 0, "questions": 0}
