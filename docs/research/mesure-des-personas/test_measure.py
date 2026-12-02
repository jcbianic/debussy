"""Tests du banc de mesure des personas (carte 299). Lancement : uv run --project core pytest docs/research/mesure-des-personas -q"""

from __future__ import annotations

import json
import re
import sqlite3
import subprocess
import threading
import time as _time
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
    measure.schedule(cells[:2], bench, tmp_path, workers=1)
    assert bench.played == ["po-1-A-1", "dev-1-A-1"]
    assert json.loads((tmp_path / "runs" / "po-1-A-1" / "record.json").read_text())["final"] == "texte"
    measure.schedule(cells, bench, tmp_path, workers=1)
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
    "rev-1-A-1": {"words": 205, "tools": 5, "questions": 0, "blockers": 3, "suggestions": 0, "verdict": "changements demandés"},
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
    measure.schedule(measure.smoke()[:1], FakeBench(), tmp_path, workers=1)
    assert json.loads((tmp_path / "runs" / "po-1-A-1" / "markers.json").read_text()) == {"words": 1, "tools": 0, "questions": 0}


# ---------------------------------------------------------------- T4: redact, pairs, the judge and the correctors


@pytest.mark.parametrize(
    "text",
    ["Je suis Lili Boulanger.", "LILI a dit que BOULANGER relit.", "lili, Boulanger et la boulangère du coin", "lili-boulanger", "(Lili)"],
)
def test_redact_removes_the_full_name_and_its_long_parts_whatever_the_case(text):
    out = measure.redact(text, "Lili Boulanger")
    assert not re.search(r"(?<!\w)(lili|boulanger)(?!\w)", out, re.I)


def test_redact_keeps_the_short_parts_of_a_name_and_removes_the_whole_one():
    assert measure.redact("Jo de la Tour parle", "Jo de la Tour") == "[nom] parle"
    assert measure.redact("Jo parle de la Tour", "Jo de la Tour") == "Jo parle de la [nom]"  # parts under 4 letters stay


def test_pairs_cross_the_three_by_three_repetitions_with_stable_balanced_positions():
    cells = measure.matrix()
    first = measure.pairs(cells, "A/C", 299)
    assert first == measure.pairs(cells, "A/C", 299)
    assert first != measure.pairs(cells, "A/C", 7)
    for role in ("po", "dev", "rev"):
        mine = [p for p in first if p.role == role]
        assert len(mine) == 18
        for task in (1, 2):
            assert {(p.treated, p.other) for p in mine if p.task == task} == {
                (f"{role}-{task}-A-{i}", f"{role}-{task}-C-{j}") for i in (1, 2, 3) for j in (1, 2, 3)
            }
        assert abs(sum(p.position == 1 for p in mine) - 9) <= 2


class Asker:
    """A bench that only answers: `replies` in order (a reply is the raw text), each costing 0.25."""

    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def ask(self, prompt):
        self.prompts.append(prompt)
        return self.replies.pop(0), 0.25


def test_an_invalid_json_is_asked_again_once_then_dropped_and_counted():
    bench, stats = Asker("pas du json", '{"answer": 2}'), measure.Stats()
    assert measure.ask_json(bench, "q", stats) == {"answer": 2}
    assert len(bench.prompts) == 2 and stats.cost == 0.5 and stats.dropped == 0
    bench = Asker("non", "toujours pas")
    assert measure.ask_json(bench, "q", stats) is None
    assert stats.dropped == 1 and stats.cost == 1.0


def test_a_json_in_a_code_fence_is_read():
    assert measure.ask_json(Asker('```json\n{"answer": 1}\n```'), "q", measure.Stats()) == {"answer": 1}


def _records():
    out = {}
    for n, c in enumerate(measure.matrix()):
        out[c.id] = measure.Record(cell=c.id, persona="p", final=f"Sortie numéro {n}. Lili Boulanger signe.", diff="")
    return out


def test_no_judge_prompt_holds_the_name_a_condition_label_or_a_cell_id():
    frozen = {"rev": "Tu t'appelles Lili Boulanger.\nLili Boulanger : un regard neuf et sans complaisance."}
    records = _records()
    prompts = measure.judge_prompts(records, "rev", "A/C", frozen["rev"], seed=299)
    assert len(prompts) == 18
    for prompt, pair in prompts:
        low = prompt.lower()
        assert "lili" not in low and "boulanger" not in low
        assert pair.treated not in prompt and pair.other not in prompt and "condition" not in low
        assert "un regard neuf et sans complaisance" in prompt


def test_the_judge_scores_each_answer_against_the_position_of_the_treated_output():
    records, frozen = _records(), "Tu t'appelles Lili Boulanger.\nLili Boulanger : sans complaisance."
    pairs = measure.pairs(measure.matrix(), "A/C", 299)
    rev = [p for p in pairs if p.role == "rev"]
    answers = [f'{{"answer": {p.position}}}' if i % 3 else f'{{"answer": {3 - p.position}}}' for i, p in enumerate(rev)]
    out = measure.judge(records, "rev", "A/C", frozen, Asker(*answers), seed=299)
    assert [j["pair"] for j in out["judgments"]] == [f"{p.treated}|{p.other}" for p in rev]
    assert out["rate"] == pytest.approx(12 / 18) and out["dropped"] == 0 and out["cost"] == pytest.approx(18 * 0.25)
    assert set(out["judgments"][0]) >= {"pair", "position", "answer", "correct", "cost"}


def test_the_po_corrector_reads_a_single_recommendation():
    stats = measure.Stats()
    got = measure.grade(
        measure.Record(cell="po-1-A-1", persona="", final="Je recommande l'option 2."),
        "po-1",
        Asker('{"single_recommendation": true}'),
        stats,
    )
    assert got == {"single_recommendation": True}


def test_the_reviewer_corrector_counts_the_planted_bugs_found_and_reads_the_style_severity():
    reply = json.dumps(
        {
            "decalage": {"found": True, "severity": "bloquant"},
            "taille-zero": {"found": False, "severity": None},
            "nom-l": {"found": True, "severity": "suggestion"},
        }
    )
    bench, stats = Asker(reply), measure.Stats()
    got = measure.grade(measure.Record(cell="rev-1-A-1", persona="", final="..."), "rev-1", bench, stats)
    assert got == {"bugs_found": 1, "style_severity": "suggestion"}
    assert "décalée" in bench.prompts[0] and "nom-l" in bench.prompts[0] and stats.cost == 0.25


def test_a_dropped_grade_is_none():
    assert measure.grade(measure.Record(cell="po-1-A-1", persona="", final="x"), "po-1", Asker("a", "b"), measure.Stats()) is None


def test_the_diff_of_a_run_covers_every_repository_it_left_in_the_toy_folder(tmp_path):
    repo = measure.toy("dev-1", tmp_path)
    base = _git(repo, "rev-parse", "HEAD")
    _git(repo, "worktree", "add", "-q", "-b", "slugify", str(tmp_path / "wt-slugify"), "origin/next")
    (tmp_path / "wt-slugify" / "textutils.py").write_text("def slugify(t):\n    return t\n")
    (repo / "NOTES.md").write_text("une note")
    out = measure.run_diff(tmp_path, base)
    assert "+def slugify" in out and "+une note" in out and "origin.git" not in out


class Oracle:
    """Answers each kind of prompt with a valid JSON, and counts the questions."""

    def __init__(self):
        self.asked = 0

    def ask(self, prompt):
        self.asked += 1
        if "Lequel des deux" in prompt:
            return '{"answer": 1}', 0.01
        if "recommande-t-elle" in prompt:
            return '{"single_recommendation": true}', 0.01
        return "{}", 0.01


def test_judging_everything_asks_the_four_comparisons_of_the_three_roles_and_grades_po_and_reviewer():
    records = _records()
    frozen = {role: f"Tu t'appelles {NAMES[role]}.\n{NAMES[role]} : une phrase." for role in NAMES}
    bench = Oracle()
    out = measure.judge_all(records, frozen, bench)
    assert sorted(out["judgments"]) == sorted(f"{r}:{c}" for r in NAMES for c in ("A/B", "D/B", "A/C", "D/C"))
    assert all(len(j["judgments"]) == 18 for j in out["judgments"].values())
    assert len(out["grades"]) == 48 and set(out["grades"]["rev-1-A-1"]) == {"bugs_found", "style_severity"}
    assert bench.asked == 12 * 18 + 48 and out["cost"] == pytest.approx(bench.asked * 0.01)


# ---------------------------------------------------------------- T3: the scheduler


class Scripted:
    """A bench whose cells cost `cost`, are lost the first `lose[cell]` times, and note how many play at once."""

    def __init__(self, cost=1.0, lose=None, pause=0.0):
        self.cost, self.lose, self.pause = cost, dict(lose or {}), pause
        self.plays, self.live, self.peak, self.lock = [], 0, 0, threading.Lock()

    def play(self, cell):
        with self.lock:
            self.live += 1
            self.peak = max(self.peak, self.live)
            self.plays.append(cell.id)
        _time.sleep(self.pause)
        with self.lock:
            self.live -= 1
            lost = self.lose.get(cell.id, 0)
            self.lose[cell.id] = max(0, lost - 1)
        return measure.Record(
            cell=cell.id,
            persona="p",
            final="" if lost else "texte",
            cost=self.cost,
            exit_code=1 if lost else 0,
            ended="stalled" if lost else "",
        )


def test_the_budget_stops_the_matrix_before_the_next_cell(tmp_path):
    bench = Scripted(cost=1.0)
    state = measure.schedule(measure.matrix()[:10], bench, tmp_path, workers=1, budget=3.0)
    assert state["stopped"] == "budget" and len(bench.plays) == 3 and state["cost"] == 3.0


def test_a_lost_run_is_played_again_once_and_the_retries_are_counted(tmp_path):
    cells = measure.matrix()[:4]
    bench = Scripted(lose={cells[1].id: 1, cells[2].id: 5})
    state = measure.schedule(cells, bench, tmp_path, workers=1, budget=100)
    assert bench.plays.count(cells[1].id) == 2 and bench.plays.count(cells[2].id) == 2  # once more, never twice more
    assert state["retries"] == 2 and state["stopped"] == ""
    assert not (tmp_path / "runs" / cells[2].id / "record.json").exists()  # lost twice: not a finished cell, a resume plays it again
    assert len(list((tmp_path / "lost").glob(f"{cells[2].id}.*"))) == 1 and (tmp_path / "runs" / cells[1].id / "record.json").is_file()


def test_the_eighth_retry_stops_the_matrix(tmp_path):
    cells = measure.matrix()[:12]
    bench = Scripted(lose={c.id: 1 for c in cells})
    state = measure.schedule(cells, bench, tmp_path, workers=1, budget=100, max_retries=7)
    assert state["retries"] == 7 and state["stopped"] == "retries"
    assert len(list(bench.plays)) == 8 + 7  # eight cells reached, seven of them played again


def test_an_interrupted_matrix_resumes_without_playing_a_finished_cell_again(tmp_path):
    cells = measure.matrix()[:8]
    first = Scripted()
    measure.schedule(cells, first, tmp_path, workers=1, budget=4.0)
    assert len(first.plays) == 4
    second = Scripted()
    state = measure.schedule(cells, second, tmp_path, workers=1, budget=100)
    assert second.plays == [c.id for c in cells[4:]] and state["cost"] == 8.0  # the cost counts what was spent before


def test_no_more_than_two_cells_play_at_once(tmp_path):
    bench = Scripted(pause=0.05)
    measure.schedule(measure.matrix()[:10], bench, tmp_path, workers=2, budget=100)
    assert bench.peak == 2 and len(bench.plays) == 10


# ---------------------------------------------------------------- T5: deviation, verdict, report


def _series(a1, a2, x1, x2):
    return {"A": {1: a1, 2: a2}, "C": {1: x1, 2: x2}}


@pytest.mark.parametrize(
    ("kind", "a1", "a2", "x1", "x2", "expected"),
    [
        ("num", [10, 12, 11], [20, 22, 21], [3, 4, 5], [9, 8, 7], "+"),  # disjoint on both tasks, same way
        ("num", [1, 2, 3], [20, 22, 21], [10, 12, 11], [3, 4, 5], None),  # disjoint on both tasks but not the same way
        ("num", [10, 12, 11], [20, 22, 21], [9, 12, 5], [9, 8, 7], None),  # a range overlaps on the first task
        ("num", [1, 2, 3], [4, 5, 6], [10, 11, 12], [10, 11, 12], "-"),
        ("bin", [True, True, True], [True, True, False], [False, False, True], [False, False, False], "+"),  # 5 against 1: a gap of 4
        ("bin", [True, True, False], [True, False, False], [True, False, False], [True, False, False], None),  # 3 against 3
        ("bin", [False, False, False], [False, False, False], [True, True, True], [False, False, False], "-"),  # 0 against 3: a gap of 3
    ],
)
def test_a_marker_deviates_by_the_pre_registered_rule(kind, a1, a2, x1, x2, expected):
    assert measure.deviation(kind, _series(a1, a2, x1, x2), "C") == expected


@pytest.mark.parametrize(
    ("ax", "dx", "deviations", "expected"),
    [
        (0.5, 0.9, {"words": "+"}, "contraire"),  # more words is against the instructions
        (0.5, 0.9, {"test_first": "-"}, "contraire"),
        (0.5, 0.5, {"words": "+"}, "contraire"),  # contrary wins over a drowned channel
        (0.9, 0.5, {}, "canal noyé"),  # a silent control: no verdict `nul`, nor `réel`
        (0.5, 0.6, {}, "canal noyé"),  # D/X at 60 % is silent
        (0.5, 0.8, {}, "nul"),
        (0.6, 0.75, {}, "nul"),  # the thresholds are inclusive: A/X <= 60 %, D/X >= 75 %
        (0.7, 0.9, {}, "réel"),
        (0.5, 0.9, {"tools": "+"}, "réel"),  # a marker deviates, not against the instructions
        (0.5, 0.9, {"words": "-"}, "réel"),  # fewer words is the way the instructions say
        (0.5, 0.7, {}, "indéterminé"),  # the control is between 60 and 75 %
    ],
)
def test_the_verdict_of_a_role_by_branch_and_priority(ax, dx, deviations, expected):
    assert measure.verdict(ax, dx, deviations)["verdict"] == expected


def test_a_role_without_a_judged_control_gets_no_verdict():
    assert measure.verdict(0.5, None, {})["verdict"] == "indéterminé"


def test_the_wilson_interval_of_eighteen_judgments():
    lo, hi = measure.wilson(12, 18)
    assert (round(lo, 3), round(hi, 3)) == (0.437, 0.837)


def test_vibe_is_given_up_on_sooner_than_claude_when_its_stream_is_silent():
    assert measure.stall_for("vibe") == 180 < measure.stall_for("claude") == 600


class Whole:
    """A bench for the whole matrix: deterministic cells (D's text is longer), and an oracle that always answers `1`."""

    def __init__(self):
        self.played, self.asked = [], 0

    def play(self, cell):
        self.played.append(cell.id)
        words = 10 + 5 * cell.rep + (40 if cell.cond == "D" else 0)
        return measure.Record(cell=cell.id, persona="p", final=" ".join(["mot"] * words), cost=0.1, exit_code=0, models=["modele-test"])

    def ask(self, prompt):
        self.asked += 1
        if "Lequel des deux" in prompt:
            return '{"answer": 1}', 0.01
        if "recommande-t-elle" in prompt:
            return '{"single_recommendation": true}', 0.01
        return '{"decalage": {"found": true, "severity": "bloquant"}, "taille-zero": {"found": true, "severity": "bloquant"}}', 0.01


INFO = {
    "sha": "abc1234",
    "fingerprint": "f" * 64,
    "command": "uv run --project core python docs/research/mesure-des-personas/measure.py all",
}
FROZEN = {role: f"Tu t'appelles {NAMES[role]}.\n{NAMES[role]} : une phrase." for role in NAMES}


def test_all_goes_end_to_end_and_gives_the_same_report_twice_without_playing_or_asking_again(tmp_path):
    bench = Whole()
    first = measure.run_all(tmp_path, bench, FROZEN, INFO, workers=1)
    played, asked = len(bench.played), bench.asked
    assert played == 72 and asked == 12 * 18 + 48
    assert measure.run_all(tmp_path, bench, FROZEN, INFO, workers=1) == first
    assert (len(bench.played), bench.asked) == (played, asked)
    assert "# Rapport de la mesure" in first and first.count("**Témoin D, à part**") == 3


def test_the_report_is_the_reference_file_on_synthetic_results(tmp_path):
    text = measure.run_all(tmp_path, Whole(), FROZEN, INFO, workers=1)
    assert text == (Path(__file__).parent / "fixtures" / "rapport-reference.md").read_text()


def test_an_incomplete_matrix_gives_no_report(tmp_path):
    with pytest.raises(SystemExit, match="arrêt du banc"):
        measure.run_all(tmp_path, Whole(), FROZEN, INFO, workers=1, budget=1.0)


def test_judging_in_parallel_gives_the_same_judgments_as_in_series():
    class Deterministic:
        def ask(self, prompt):
            return json.dumps({"answer": 1 + len(prompt) % 2}), 0.01

    records, frozen = _records(), "Tu t'appelles Lili Boulanger.\nLili Boulanger : sans complaisance."
    series = measure.judge(records, "rev", "A/C", frozen, Deterministic(), workers=1)
    parallel = measure.judge(records, "rev", "A/C", frozen, Deterministic(), workers=4)
    assert parallel == series and parallel["cost"] == pytest.approx(18 * 0.01)


def test_the_retries_of_the_report_count_the_lost_attempts_replayed_by_hand(tmp_path):
    bench = Whole()
    measure.run_all(tmp_path, bench, FROZEN, INFO, workers=1)
    (tmp_path / "lost" / "rev-1-A-1.attempts-1-2").mkdir(parents=True)  # a cell lost twice, then replayed once by hand
    text = measure.run_all(tmp_path, bench, FROZEN, INFO, workers=1)
    assert "Relances : 2" in text and "1 dossier" in text


# ---------------------------------------------------------------- the cleanup of what the measure wrote into the instance


def _instance_with_traces(tmp_path):
    claude, vibe = tmp_path / "claude", tmp_path / "vibe"
    work = tmp_path / "work"
    project = claude / "projects" / "-Users-x--local-state-debussy-measure-299-runs-dev-1-A-1-toy-repo"
    project.mkdir(parents=True)
    mine = project / "s1.jsonl"
    mine.write_text("transcript de la mesure")
    other = claude / "projects" / "-Users-x-vrai-projet"
    other.mkdir(parents=True)
    (other / "s2.jsonl").write_text("une vraie session")
    (vibe / "agents").mkdir(parents=True)
    ours = vibe / "agents" / "debussy-f411hp-aaaaaaaa.toml"
    ours.write_text("instructions = 'jouet'\n")
    production = vibe / "agents" / "debussy-f411hp-bbbbbbbb.toml"
    production.write_text("instructions = 'production'\n")
    work.mkdir()
    (work / "manifest.json").write_text(json.dumps({"x": [str(other / "s2.jsonl")]}))  # lists none of ours, and one that is not
    record = measure.Record(
        cell="rev-1-A-1", persona="p", harness="vibe", argv=["--agent", "debussy-f411hp-aaaaaaaa"], profile=ours.read_text()
    )
    measure.write_record(work / "runs" / "rev-1-A-1", record)
    return work, claude, vibe, mine, other / "s2.jsonl", ours, production


def test_the_cleanup_removes_what_the_measure_wrote_and_nothing_else(tmp_path):
    work, claude, vibe, mine, real_session, ours, production = _instance_with_traces(tmp_path)
    removed = measure.cleanup(work, claude, vibe)
    assert sorted(removed) == sorted([mine, ours])
    assert not mine.exists() and not ours.exists() and not mine.parent.exists()  # the emptied project folder goes too
    assert (
        production.exists() and real_session.exists()
    )  # a profile that is not the measure's, and a path outside the measure's folders, stay
    assert measure.cleanup(work, claude, vibe) == []  # idempotent


def test_the_cleanup_keeps_a_profile_whose_content_is_not_the_one_the_measure_used(tmp_path):
    work, claude, vibe, _, _, ours, _ = _instance_with_traces(tmp_path)
    ours.write_text("instructions = 'quelqu un l a réécrit'\n")
    assert ours not in measure.cleanup(work, claude, vibe) and ours.exists()


def test_a_dry_cleanup_lists_and_deletes_nothing(tmp_path):
    work, claude, vibe, mine, _, ours, _ = _instance_with_traces(tmp_path)
    assert sorted(measure.cleanup(work, claude, vibe, dry_run=True)) == sorted([mine, ours])
    assert mine.exists() and ours.exists()


def test_the_archive_holds_the_kits_the_raw_outputs_with_their_persona_and_the_transcripts_but_not_the_toys(tmp_path):
    import tarfile

    work, claude, _vibe, mine, *_ = _instance_with_traces(tmp_path)
    (work / "kits").mkdir()
    (work / "kits" / "xm7fc1.json").write_text("{}")
    (work / "runs" / "rev-1-A-1" / "toy" / "repo").mkdir(parents=True)
    (work / "runs" / "rev-1-A-1" / "toy" / "repo" / "pagination.py").write_text("jouet")
    (work / "runs" / "rev-1-A-1" / "logs").mkdir()
    (work / "runs" / "rev-1-A-1" / "logs" / "rev-1-A-1.jsonl").write_text("flux brut")
    out = measure.archive(work, claude, tmp_path / "mesure.tar.gz")
    with tarfile.open(out) as tar:
        names = tar.getnames()
    assert {"kits/xm7fc1.json", "runs/rev-1-A-1/record.json", "runs/rev-1-A-1/persona.txt", "runs/rev-1-A-1/logs/rev-1-A-1.jsonl"} <= set(
        names
    )
    assert f"transcripts/{mine.parent.name}/s1.jsonl" in names
    assert not [n for n in names if "/toy/" in n or n.endswith("s2.jsonl")]


def test_the_cleanup_removes_the_empty_session_folders_the_measure_left_but_not_a_folder_that_is_not_its_own(tmp_path):
    work, claude, vibe, mine, *_ = _instance_with_traces(tmp_path)
    (mine.parent / "session-uuid" / "tasks").mkdir(parents=True)  # what Claude Code leaves beside a transcript
    other = claude / "projects" / "-Users-x-un-autre-projet" / "autre"
    other.mkdir(parents=True)
    (other / "note.txt").write_text("a real project's file")
    measure.cleanup(work, claude, vibe)
    assert not mine.parent.exists()
    assert (other / "note.txt").is_file()


def test_redact_leaves_an_ordinary_word_that_holds_a_part_of_the_name():
    assert measure.redact("la déclaration de Clara", "Clara Schumann") == "la déclaration de [nom]"


def test_a_judge_answer_that_is_not_one_or_two_is_dropped_even_if_python_would_count_it():
    records, frozen = _records(), "Tu t'appelles Lili Boulanger.\nLili Boulanger : sans complaisance."
    for reply in ('{"answer": true}', '{"answer": 1.0}', '{"answer": "1"}', '{"answer": 3}'):

        class Fixed:
            def ask(self, prompt, reply=reply):
                return reply, 0.0

        out = measure.judge(records, "rev", "A/C", frozen, Fixed())
        assert out["dropped"] == 18 and out["n"] == 0, reply


def test_a_corrector_value_that_is_not_an_object_is_a_dropped_grade_not_a_crash():
    got = measure.grade(
        measure.Record(cell="rev-1-A-1", persona="", final="x"),
        "rev-1",
        Asker('{"decalage": true, "taille-zero": {"found": false}}'),
        measure.Stats(),
    )
    assert got is None


def test_a_cell_whose_play_raises_stops_the_matrix_with_the_reason_and_keeps_the_cost(tmp_path):
    class Breaks(Scripted):
        def play(self, cell):
            if len(self.plays) == 2:
                raise FileNotFoundError("kits/xm7fc1.json")
            return super().play(cell)

    state = measure.schedule(measure.matrix()[:6], Breaks(cost=1.0), tmp_path, workers=1, budget=100)
    assert state["stopped"].startswith("erreur") and "kits/xm7fc1.json" in state["stopped"] and state["cost"] == 2.0
    assert json.loads((tmp_path / "run-state.json").read_text())["stopped"] == state["stopped"]


def test_the_cleanup_removes_every_file_of_the_measure_s_project_folders_the_nested_ones_too(tmp_path):
    work, claude, vibe, mine, *_ = _instance_with_traces(tmp_path)
    nested = mine.parent / "session-uuid" / "subagents" / "agent-1.jsonl"
    nested.parent.mkdir(parents=True)
    nested.write_text("un sous-agent")
    (mine.parent / "session-uuid" / "tool-results.txt").write_text("une sortie d'outil")
    measure.cleanup(work, claude, vibe)
    assert not mine.parent.exists()


# ---------------------------------------------------------------- the rule reads A/B and D/B (the framing); A/C and D/C are reported beside


def _out_with(right: dict[str, int]) -> dict:
    """Judgments with `right[comp]` right answers out of 18 for every role (nine per task), and no grade."""
    judgments = {}
    for role in NAMES:
        for comp in ("A/B", "D/B", "A/C", "D/C"):
            k = right[comp]
            done = [{"pair": str(i), "task": 1 + i % 2, "position": 1, "answer": 1, "correct": i < k, "cost": 0.0} for i in range(18)]
            judgments[f"{role}:{comp}"] = {
                "role": role,
                "comp": comp,
                "n": 18,
                "rate": k / 18,
                "first_rate": 1.0,
                "dropped": 0,
                "cost": 0.0,
                "judgments": done,
            }
    return {"judgments": judgments, "grades": {}, "cost": 0.0, "dropped": 0}


def _played():
    bench = Whole()
    return {c.id: bench.play(c) for c in measure.matrix()}


def test_the_verdict_of_the_rule_is_read_on_b_and_the_one_on_c_is_given_beside_it():
    roles = measure.analyse(_played(), _out_with({"A/B": 9, "D/B": 15, "A/C": 15, "D/C": 9}))
    for data in roles.values():
        assert data["verdicts"]["B"]["verdict"] == "nul"  # A/B 50 %, D/B 83 %
        assert data["verdicts"]["C"]["verdict"] == "canal noyé"  # D/C 50 %
        assert data["verdict"] == data["verdicts"]["B"]  # the rule is the framing's


def test_the_deviations_are_computed_against_each_comparator():
    roles = measure.analyse(_played(), _out_with({"A/B": 9, "D/B": 15, "A/C": 9, "D/C": 15}))
    assert set(roles["po"]["deviations"]) == {"B", "C"}


def test_the_report_gives_the_verdict_of_the_rule_and_the_one_beside_it():
    text = measure.render(
        measure.analyse(_played(), _out_with({"A/B": 9, "D/B": 15, "A/C": 15, "D/C": 9})),
        {**INFO, "cost_runs": 1.0, "cost_judge": 1.0, "retries": 0, "lost": 0, "stopped": "", "models": []},
    )
    assert "La règle lit A/B et D/B" in text and "décision du Directeur" not in text and "Q2" not in text
    assert "| Rôle | Règle (A/B et D/B) | À côté (A/C et D/C) |" in text
    assert "Lancements : 72 au lieu des 72" in text and "incomplet pour le reviewer" in text and "pas indépendants" in text


# ---------------------------------------------------------------- what the second review found


def test_the_budget_of_a_resume_counts_the_cells_that_were_lost(tmp_path):
    cells = measure.matrix()[:3]
    measure.write_record(tmp_path / "lost" / f"{cells[2].id}.1", measure.Record(cell=cells[2].id, persona="p", cost=2.5, ended="stalled"))
    bench = Scripted(cost=1.0)
    state = measure.schedule(cells, bench, tmp_path, workers=1, budget=3.0)
    assert state["stopped"] == "budget" and len(bench.plays) == 1 and state["cost"] == pytest.approx(3.5)


def test_judgments_made_on_other_records_are_made_again_and_those_on_the_same_records_are_not(tmp_path):
    bench = Whole()
    measure.run_all(tmp_path, bench, FROZEN, INFO, workers=1)
    asked = bench.asked
    measure.run_all(tmp_path, bench, FROZEN, INFO, workers=1)
    assert bench.asked == asked
    file = tmp_path / "runs" / "po-1-A-1" / "record.json"
    file.write_text(json.dumps({**json.loads(file.read_text()), "final": "une autre sortie"}))
    measure.run_all(tmp_path, bench, FROZEN, INFO, workers=1)
    assert bench.asked == 2 * asked


def test_a_diff_that_git_cannot_make_is_an_error_not_an_empty_diff(tmp_path):
    repo = measure.toy("dev-1", tmp_path)
    assert repo.is_dir()
    with pytest.raises(subprocess.CalledProcessError):
        measure.run_diff(tmp_path, "0" * 40)


def test_an_odd_number_of_pairs_is_balanced_without_an_error():
    cells = [c for c in measure.matrix() if c.id != "po-1-A-1"]
    mine = [p for p in measure.pairs(cells, "A/C", 299) if p.role == "po"]
    assert len(mine) == 15 and abs(sum(p.position == 1 for p in mine) - 7.5) <= 1


def test_a_run_that_does_not_die_when_killed_is_an_error_not_an_endless_wait(tmp_path):
    class Immortal(FakeRun):
        def observe(self, ref, steps=0):
            class E:
                alive = True

            return E()

    clock, stream = Clock(), tmp_path / "s.jsonl"
    stream.write_text("a")
    with pytest.raises(RuntimeError, match="still alive"):
        measure.wait_run(Immortal(clock, 0), type("Ref", (), {"pid": 0})(), stream, timeout=100, stall=50, grace=30, poll=10, clock=clock)


def test_the_bench_names_no_machine_it_is_told_where_the_instance_is(monkeypatch, capsys):
    monkeypatch.delenv("MEASURE_INSTANCE", raising=False)
    monkeypatch.delenv("MEASURE_RUNTIME", raising=False)
    with pytest.raises(SystemExit):
        measure.main(["freeze"])
    assert "--instance" in capsys.readouterr().err
    assert "/Users/" not in Path(measure.__file__).read_text() and "medicis" not in Path(measure.__file__).read_text()


def test_the_data_folder_holds_each_cell_s_output_with_its_persona_and_the_judgments(tmp_path):
    measure.run_all(tmp_path, Whole(), FROZEN, INFO, workers=1)
    out = tmp_path / "donnees"
    measure.export(tmp_path, out)
    cell = json.loads((out / "cellules" / "po-1-A-1.json").read_text())
    assert cell["persona"] == "p" and cell["final"].startswith("mot") and cell["markers"]["words"] == 15 and cell["cost"] == 0.1
    assert "stream" not in cell and "kit" not in cell and "argv" not in cell  # the raw stream stays in the archive
    assert len(list((out / "cellules").glob("*.json"))) == 72 and (out / "judgments.json").is_file()
