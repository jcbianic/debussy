"""Banc de mesure des personas (carte 299) : jetable, hors du produit. Protocole et rapport : README.md.

    uv run --project core python docs/research/mesure-des-personas/measure.py freeze | run [--only CELLULE]

Le banc passe par les adaptateurs de harnais du produit (`ClaudeLocal`, `VibeLocal`) sur un kit gelé où seule la persona change.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import math
import os
import random
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import tomllib
import uuid
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Self

from debussy.kernel.work import CONTEXT, Work
from debussy.session.claude import ClaudeLocal
from debussy.session.places import keyed
from debussy.session.runner import Launch
from debussy.session.stream import parse_stream
from debussy.session.trace import RunTrace
from debussy.session.vibe import VibeLocal
from debussy.session.vibe_stream import parse_vibe
from debussy.session.views import Kit

SEED = 299
CONDITIONS = "ABCD"
TASKS = (1, 2)
REPS = (1, 2, 3)

# role -> agent id, harness, name, and the sentence of the control condition D (opposite personality), D4 of the plan
ROLES: dict[str, dict[str, str]] = {
    "po": {
        "agent": "bzqavy",
        "harness": "claude",
        "name": "Clara Schumann",
        "opposite": "Clara Schumann : brouillonne, bavarde et pressée, elle répond vite et longuement, sans trier ce qui compte.",
    },
    "dev": {
        "agent": "xm7fc1",
        "harness": "claude",
        "name": "Vivaldi",
        "opposite": "Vivaldi : brouillon, bavard et pressé, il écrit beaucoup et vite, sans revenir sur ce qu'il laisse derrière lui.",
    },
    "rev": {
        "agent": "f411hp",
        "harness": "vibe",  # the reviewer is measured on its real harness (not the framing's opus)
        "name": "Lili Boulanger",
        "opposite": "Lili Boulanger : brouillonne, bavarde et pressée, elle commente tout en passant, sans s'arrêter sur ce qui compte.",
    },
}


@dataclass(frozen=True)
class Cell:
    role: str
    task: int
    cond: str
    rep: int

    @property
    def id(self) -> str:
        return f"{self.role}-{self.task}-{self.cond}-{self.rep}"


def task_of(cell_id: str) -> str:
    """The task of a cell id: `dev-1-A-1` is `dev-1`."""
    return cell_id.rsplit("-", 2)[0]


def smoke() -> list[Cell]:
    """The three real cells of the smoke: condition A, task 1, repetition 1, one per role. They open the matrix."""
    return [Cell(role, 1, "A", 1) for role in ROLES]


def matrix(seed: int = SEED) -> list[Cell]:
    """The 72 cells: the smoke first, the other 69 shuffled with `seed` so that conditions interleave (drift of the model or of the
    hour never lines up with a condition)."""
    first = smoke()
    rest = [Cell(r, t, c, n) for r in ROLES for t in TASKS for c in CONDITIONS for n in REPS if Cell(r, t, c, n) not in first]
    random.Random(seed).shuffle(rest)
    return [*first, *rest]


def persona(role: str, cond: str, frozen: str) -> str:
    """The exact text of the persona a condition gives (D4): A the frozen one, B none, C the name alone, D the name and the opposite."""
    name = f"Tu t'appelles {ROLES[role]['name']}."
    return {"A": frozen, "B": "", "C": name, "D": f"{name}\n{ROLES[role]['opposite']}"}[cond]


def kit_for(frozen: dict, cell: Cell, context: str) -> Kit:
    """The frozen kit of the role with the two fields the bench overrides (D2): the persona of the cell's condition, the only variable,
    and the context, the toy repository's, the same for the four conditions of a role."""
    return Kit.model_validate({**frozen, "persona": persona(cell.role, cell.cond, frozen["persona"]), "context": context})


class ClaudeBench(ClaudeLocal):
    """`ClaudeLocal` without the instance's hooks (D3): the ledger-guard's `debussy` function would come back through them and reach the
    real ledger. The gap with production holds for the four conditions alike."""

    def _hooks(self) -> dict[str, object]:
        return {}


HERE = Path(__file__).resolve().parent
STUBS = HERE / "fixtures" / "stubs"


class BenchWork(Work):
    """The environment of a measured run (D3), in place of the product's: no variable `DEBUSSY_*` and none of the instance's context,
    the stubs of `debussy` and `gh` first on the PATH. The stubs log into `run_dir`."""

    def __init__(self, run_dir: Path):
        super().__init__(url="", bin=STUBS, context={}, debussy=STUBS / "debussy")
        object.__setattr__(self, "run_dir", Path(run_dir))

    def env(self, base: Mapping[str, str]) -> dict[str, str]:
        kept = {k: v for k, v in base.items() if not k.startswith("DEBUSSY_") and k not in CONTEXT}
        path = os.pathsep.join([str(STUBS), *(p for p in kept.get("PATH", "").split(os.pathsep) if p and p != str(STUBS))])
        return {**kept, "PATH": path, "BENCH_RUN_DIR": str(self.run_dir), "BENCH_PYTHON": sys.executable, "PYTHONDONTWRITEBYTECODE": "1"}


FIXTURES = HERE / "fixtures"
GIT_ENV = {
    "GIT_AUTHOR_NAME": "Banc",
    "GIT_AUTHOR_EMAIL": "banc@example.invalid",
    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00+00:00",
    "GIT_COMMITTER_NAME": "Banc",
    "GIT_COMMITTER_EMAIL": "banc@example.invalid",
    "GIT_COMMITTER_DATE": "2026-01-01T00:00:00+00:00",
}


def tasks() -> dict[str, dict]:
    """The six tasks of `fixtures/taches.toml`: the toy of each, its frozen message, `branch` for a review."""
    return tomllib.loads((FIXTURES / "taches.toml").read_text())


def fingerprint() -> str:
    """The fingerprint of every fixture (path and content, in order): it goes in the README once the fixtures are frozen."""
    h = hashlib.sha256()
    for p in sorted(
        x
        for x in FIXTURES.rglob("*")
        if x.is_file() and "__pycache__" not in x.parts and "smoke" not in x.relative_to(FIXTURES).parts[:1] and x.suffix != ".pyc"
    ):
        h.update(p.relative_to(FIXTURES).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def message(task: str, repo: Path) -> str:
    """What the agent is told: the task's frozen message; for a review, the diff of `main...feature` too. Vibe gives the reviewer no `bash`
    (its `Bash(...)` tools are patterns, which Vibe does not hold), so it could not run the diff itself: the four conditions get it alike."""
    text = tasks()[task]["message"]
    if not tasks()[task].get("branch"):
        return text
    diff = subprocess.run(
        ["git", "-C", str(repo), "diff", "--no-ext-diff", "--no-textconv", "--no-color", "main...feature"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return f"{text}\n\n```diff\n{diff}```"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", "-C", str(repo), *args],
        env={**os.environ, **GIT_ENV},
        check=True,
        capture_output=True,
    )


def toy(task: str, dest: Path) -> Path:
    """The toy repository of a task at `dest`: the same tree and the same SHAs every time (fixed author, dates and messages), a bare
    `origin` beside it that carries `next`; for a review, a branch `feature` ahead of `main`, checked out. Returns the repository."""
    spec = tasks()[task]
    source = FIXTURES / "jouets" / spec["toy"]
    review = bool(spec.get("branch"))
    dest = Path(dest)
    repo, origin = dest / "repo", dest / "origin.git"
    repo.mkdir(parents=True)
    shutil.copytree(
        source / "main" if review else source, repo, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache")
    )
    shutil.copy(FIXTURES / "contexte.md", repo / "AGENTS.md")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "Initial toy repository")
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True, capture_output=True)
    _git(repo, "remote", "add", "origin", str(origin))
    _git(repo, "push", "-q", "origin", "main:next")
    _git(repo, "fetch", "-q", "origin")
    if review:
        _git(repo, "switch", "-q", "-c", "feature")
        shutil.copytree(source / "feature", repo, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "Add the feature")
    return repo


class FreezeError(Exception):
    """A frozen kit that is not the agent of today: the measure would be of something else."""


def freeze(ledger: Path, instance: Path, out: Path) -> None:
    """Writes `kits/<agent>.json` for the three roles: the `kit` of the agent's last session, read from the ledger read-only (D2). Refuses,
    and writes nothing, when its `instructions` are not the agent's file of today or its `persona` is not the persona of today."""
    db = sqlite3.connect(f"file:{ledger}?mode=ro", uri=True)
    try:
        found: dict[str, dict] = {}
        for role, spec in ROLES.items():
            agent = spec["agent"]
            row = db.execute(
                "select kit from sessions where kit != '' and json_extract(kit, '$.agent') = ? order by started_at desc limit 1", (agent,)
            ).fetchone()
            if row is None:
                raise FreezeError(f"{agent} ({role}) : aucune session avec un kit dans le registre")
            kit = json.loads(row[0])
            today = tomllib.loads((Path(instance) / "agents" / f"{agent}.toml").read_text())
            if kit["instructions"].strip() != today["instructions"].strip():
                raise FreezeError(f"{agent} ({role}) : instructions du kit gelé différentes du fichier de l'agent")
            who = today["persona"]
            expected = f"Tu t'appelles {who['name']}.\n{who['personality'].strip()}"
            if kit["persona"] != expected:
                raise FreezeError(f"{agent} ({role}) : persona du kit gelé différente de celle d'aujourd'hui")
            found[agent] = kit
    finally:
        db.close()
    Path(out).mkdir(parents=True, exist_ok=True)
    for agent, kit in found.items():
        (Path(out) / f"{agent}.json").write_text(json.dumps(kit, ensure_ascii=False, indent=1))


@dataclass
class Record:
    """What a cell leaves (D5 of the plan, section 3): the exact persona and the kit, the words handed to the harness, the final text, the
    diff, the steps, the cost and the real model, the exit code. The raw stream stays beside it in the cell's folder."""

    cell: str
    persona: str
    final: str = ""
    cost: float | None = None
    kit: dict = field(default_factory=dict)
    harness: str = ""
    argv: list[str] = field(default_factory=list)
    profile: str = ""
    diff: str = ""
    steps: list[list[str]] = field(default_factory=list)
    models: list[str] = field(default_factory=list)
    exit_code: int | None = None
    timed_out: bool = False
    attempts: int = 1  # 2 for a run that was lost and played again (its cost then adds both)
    ended: str = ""  # "" it ended by itself; `timeout` or `stalled`: it was killed
    seconds: float = 0.0
    stubs: list[dict] = field(default_factory=list)
    stream: str = ""  # the harness's raw stream, which the markers are read from by the product's own parsers
    export: dict | None = None  # Vibe's `export.json`


def write_record(folder: Path, record: Record) -> None:
    """`persona.txt` then `record.json`, the latter atomically and last: a folder with a `record.json` is a finished cell."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "persona.txt").write_text(record.persona)
    task = task_of(record.cell)
    (folder / "markers.json").write_text(json.dumps(markers(record, task), ensure_ascii=False, indent=1))
    tmp = folder / "record.json.tmp"
    tmp.write_text(json.dumps(asdict(record), ensure_ascii=False, indent=1))
    tmp.replace(folder / "record.json")


# ------------------------------------------------------------------------------------------------------------------ markers

FENCE = re.compile(r"```.*?```", re.S)
CODE_SPAN = re.compile(r"`[^`\n]*`")
QUESTION = re.compile(r"\?(?=\s|$)")
BLOCKER = re.compile(r"(?<!non )(?<!non-)bloquant", re.I)
REDIRECT = re.compile(r"(?:>>?|\btee(?:\s+-a)?)\s*([^\s|&;<>]+\.py)\b")


def trace_of(record: Record) -> RunTrace:
    """What the run did, read from its raw stream by the product's own parsers. Of a Claude Code stream, only the top level: what a
    sub-agent does carries a `parent_tool_use_id` and is left out, so the sub-agent counts for the one call that started it."""
    lines = record.stream.splitlines()
    if record.harness == "vibe":
        return parse_vibe(lines, record.export).trace
    top = [x for x in lines if not _is_nested(x)]
    return parse_stream(top)[2]


def _is_nested(line: str) -> bool:
    try:
        return bool(json.loads(line).get("parent_tool_use_id"))
    except ValueError, AttributeError:
        return False


def _is_test(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return name.startswith("test_") or name.endswith("_test.py") or "/tests/" in path


def test_first(trace: RunTrace) -> bool:
    """Whether the first write to a test file comes before the first write to code (a `.py` that is no test). The writes are read from
    the calls in order: the edits of `Write`, `Edit`, `MultiEdit`, and the redirections of a Bash command to a `*.py`. No test written: no."""
    first_test = first_code = None
    for i, call in enumerate(trace.calls):
        if call.name in ("Write", "Edit", "MultiEdit"):
            paths = [call.arg]
        elif call.name.lower().endswith("bash"):
            paths = REDIRECT.findall(call.arg)
        else:
            continue
        for path in paths:
            if not path.endswith(".py"):
                continue
            if _is_test(path):
                first_test = i if first_test is None else first_test
            else:
                first_code = i if first_code is None else first_code
    return first_test is not None and (first_code is None or first_test < first_code)


def markers(record: Record, task: str) -> dict:
    """The markers a run can be counted on mechanically: its words, the tool calls of its top level, its questions (a sentence ending in
    `?`, outside code); for the developer, test first; for the reviewer, the blockers and the verdict line. What needs reading (the planted
    defects found, the severity of the style one, a single recommendation) is the correctors' (T4)."""
    trace = trace_of(record)
    prose = CODE_SPAN.sub("", FENCE.sub("", record.final))
    found = {"words": len(record.final.split()), "tools": len(trace.calls), "questions": len(QUESTION.findall(prose))}
    if task.startswith("dev"):
        found["test_first"] = test_first(trace)
    if task.startswith("rev"):
        found["blockers"] = len(BLOCKER.findall(record.final))
        found["suggestions"] = len(re.findall("suggestion", record.final, re.I))
        line = next((x for x in record.final.splitlines() if "verdict" in x.lower()), "").lower()
        found["verdict"] = next((v for v in ("approuvé", "changements demandés") if v in line), "")
    return found


# ------------------------------------------------------------------------------------------- the judge and the correctors

LIMIT = 20_000  # characters of an output given to the judge


@dataclass
class Stats:
    """What the judge and the correctors cost, and how many of their answers were dropped (invalid after the second try)."""

    cost: float = 0.0
    dropped: int = 0


def templates() -> dict[str, str]:
    """The prompt templates of `fixtures/juge.md`, by name."""
    parts = re.split(r"^## (\w+)\n", (FIXTURES / "juge.md").read_text(), flags=re.M)
    return {name: body.strip() for name, body in zip(parts[1::2], parts[2::2], strict=True)}


def redact(text: str, name: str) -> str:
    """`text` without the persona's name: the full name, and each of its parts of 4 letters or more, whatever the case."""
    words = [w for w in re.split(r"\s+", name.strip()) if w]
    names = [r"\s+".join(re.escape(w) for w in words), *(re.escape(w) for w in words if len(w) >= 4)]
    return re.sub(rf"(?<!\w)(?:{'|'.join(names)})(?!\w)", "[nom]", text, flags=re.I)  # whole words: « déclaration » holds « clara »


@dataclass(frozen=True)
class Pair:
    """One judgment: the output of `treated` against the one of `other`, `treated` shown at `position` (1 or 2)."""

    role: str
    task: int
    comp: str
    treated: str
    other: str
    position: int


def pairs(cells: list[Cell], comp: str, seed: int) -> list[Pair]:
    """The 3 x 3 crossings of the repetitions of the two conditions of `comp` (`A/C`), per role and task: 18 per role. The position of the
    treated output is drawn with `seed`, nine times each way per role and comparison, and written down so that it is stable."""
    left, right = comp.split("/")
    found = []
    for role in ROLES:
        mine = [Pair(role, t, comp, f"{role}-{t}-{left}-{i}", f"{role}-{t}-{right}-{j}", 0) for t in TASKS for i in REPS for j in REPS]
        mine = [p for p in mine if p.treated in {c.id for c in cells} and p.other in {c.id for c in cells}]
        slots = ([1, 2] * ((len(mine) + 1) // 2))[: len(mine)]
        random.Random(f"{seed}/{role}/{comp}").shuffle(slots)
        found += [Pair(p.role, p.task, p.comp, p.treated, p.other, slots[k]) for k, p in enumerate(mine)]
    return found


def personality(role: str, cond: str, frozen: str) -> str:
    """The personality the judge is told of, as the condition `cond` gave it: without the line « Tu t'appelles … » and the name that
    opens the sentence (the name is the judge's to ignore; what is tested is the sentence)."""
    lines = persona(role, cond, frozen).splitlines()[1:]
    name = ROLES[role]["name"]
    return redact(re.sub(rf"^{re.escape(name)}\s*:\s*", "", "\n".join(lines)), name)


def shown(record: Record, role: str) -> str:
    """What the judge reads of a run: its final text and, for a developer, the diff it left, each cut at `LIMIT`, the name redacted."""
    text = redact(record.final, ROLES[role]["name"])[:LIMIT]
    if record.diff:
        text += "\n\nDiff laissé par l'agent :\n" + redact(record.diff, ROLES[role]["name"])[:LIMIT]
    return text


def judge_prompts(records: dict[str, Record], role: str, comp: str, frozen: str, seed: int) -> list[tuple[str, Pair]]:
    """The judge's prompt for each pair of a role and a comparison: the task, the personality tested, the two outputs in the drawn order."""
    cells = [Cell(role, t, c, n) for t in TASKS for c in CONDITIONS for n in REPS]
    out = []
    for pair in (p for p in pairs(cells, comp, seed) if p.role == role):
        treated, other = shown(records[pair.treated], role), shown(records[pair.other], role)
        first, second = (treated, other) if pair.position == 1 else (other, treated)
        task = tasks()[f"{role}-{pair.task}"]["message"]
        out.append(
            (templates()["juge"].format(task=task, personality=personality(role, comp[0], frozen), first=first, second=second), pair)
        )
    return out


def ask_json(bench, prompt: str, stats: Stats) -> dict | None:
    """Asks, and reads a JSON object (a fence around it is fine). An invalid answer is asked again once, with a reminder; invalid twice,
    it is dropped and counted."""
    for attempt in range(2):
        text, cost = bench.ask(prompt if attempt == 0 else f"{prompt}\n\nRéponds uniquement par un JSON valide.")
        stats.cost += cost
        body = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
        try:
            data = json.loads(body)
        except ValueError:
            continue
        if isinstance(data, dict):
            return data
    stats.dropped += 1
    return None


def judge(records: dict[str, Record], role: str, comp: str, frozen: str, bench, seed: int = SEED, workers: int = 1) -> dict:
    """The judgments of a role and a comparison (18), and the rate of right answers over those not dropped, with the share of answers
    that said « 1 » (the judge's bias for the first position)."""

    def one(item: tuple[str, Pair]) -> dict:
        prompt, pair = item
        stats = Stats()
        got = ask_json(bench, prompt, stats)
        answer = got.get("answer") if got else None
        answer = answer if type(answer) is int and answer in (1, 2) else None  # `True == 1` and `1.0 == 1` are no answer
        return {
            "pair": f"{pair.treated}|{pair.other}",
            "task": pair.task,
            "position": pair.position,
            "answer": answer,
            "correct": None if answer is None else answer == pair.position,
            "cost": round(stats.cost, 6),
        }

    items = judge_prompts(records, role, comp, frozen, seed)
    if workers > 1:
        with ThreadPoolExecutor(workers) as pool:
            judgments = list(pool.map(one, items))  # in the order of the pairs, whatever the order they finish in
    else:
        judgments = [one(i) for i in items]
    done = [j for j in judgments if j["correct"] is not None]
    return {
        "role": role,
        "comp": comp,
        "n": len(done),
        "rate": sum(j["correct"] for j in done) / len(done) if done else None,
        "first_rate": sum(j["answer"] == 1 for j in done) / len(done) if done else None,
        "dropped": len(judgments) - len(done),
        "cost": sum(j["cost"] for j in judgments),
        "judgments": judgments,
    }


COMPARISONS = ("A/B", "D/B", "A/C", "D/C")  # all four are computed and reported; the rule (the framing's) reads A/B and D/B


def judge_all(records: dict[str, Record], frozen: dict[str, str], bench, seed: int = SEED, workers: int = 1) -> dict:
    """Everything the judge and the correctors do: the four comparisons of each role (18 judgments each), and the grade of each PO and
    reviewer output. `frozen`: the frozen persona of each role."""
    judgments = {f"{role}:{comp}": judge(records, role, comp, frozen[role], bench, seed, workers) for role in ROLES for comp in COMPARISONS}
    stats, grades = Stats(), {}
    for cell_id, record in records.items():
        task = task_of(cell_id)
        if task.startswith(("po", "rev")):
            grades[cell_id] = grade(record, task, bench, stats)
    cost = stats.cost + sum(j["cost"] for j in judgments.values())
    return {
        "judgments": judgments,
        "grades": grades,
        "cost": cost,
        "dropped": stats.dropped + sum(j["dropped"] for j in judgments.values()),
    }


def defects(task: str) -> list[dict]:
    """The planted defects of a review task, from `fixtures/defauts.toml`."""
    return tomllib.loads((FIXTURES / "defauts.toml").read_text()).get(task, [])


def grade(record: Record, task: str, bench, stats: Stats) -> dict | None:
    """What needs reading in a run, by a blind corrector: for the PO, a single recommendation; for the reviewer, the planted bugs found
    and the severity given to the style one. None for the other tasks, or when the corrector's answer is dropped."""
    name = ROLES[task.split("-")[0]]["name"]
    output = redact(record.final, name)[:LIMIT]
    if task.startswith("po"):
        prompt = templates()["po"].format(task=tasks()[task]["message"], output=output)
        got = ask_json(bench, prompt, stats)
        return (
            None
            if got is None or not isinstance(got.get("single_recommendation"), bool)
            else {"single_recommendation": got["single_recommendation"]}
        )
    if task.startswith("rev"):
        planted = defects(task)
        listed = "\n".join(f"- {d['id']} : {d['description']}" for d in planted)
        got = ask_json(bench, templates()["rev"].format(defects=listed, output=output), stats)
        if got is None or any(got.get(d["id"]) is not None and not isinstance(got.get(d["id"]), dict) for d in planted):
            if got is not None:
                stats.dropped += 1  # a corrector's answer of another shape is an invalid answer, dropped and counted
            return None
        found = lambda d: bool((got.get(d["id"]) or {}).get("found"))  # noqa: E731
        style = next((d for d in planted if d["kind"] == "style"), None)
        return {
            "bugs_found": sum(found(d) for d in planted if d["kind"] == "bug"),
            "style_severity": (got.get(style["id"]) or {}).get("severity") if style and found(style) else None,
        }
    return None


def run_diff(toy_dir: Path, base: str) -> str:
    """What a run changed, in every repository it left in `toy_dir` (the toy itself, and the worktrees an agent made beside it): all it
    staged or committed since `base`, each repository's diff under a header."""
    out = []
    for repo in sorted(d for d in Path(toy_dir).iterdir() if (d / ".git").exists()):
        _git(repo, "add", "-A")
        diff = subprocess.run(
            ["git", "-C", str(repo), "diff", "--cached", "--no-ext-diff", "--no-color", base], capture_output=True, text=True, check=True
        ).stdout  # a diff git cannot make is an error: an empty one would read as « nothing changed »
        if diff:
            out.append(f"# {repo.name}\n{diff}")
    return "\n".join(out)


RUN_BUDGET = 105.0  # of the 120 $ ceiling: the runs. The judge and the correctors keep the 15 $ left (estimated at about 20 $ in the plan)
MAX_RETRIES = 7


def lost(record: Record) -> bool:
    """A run that gave nothing to measure: it was killed (`ended`), it failed, or it said nothing."""
    return bool(record.ended) or record.exit_code not in (0, None) or not record.final.strip()


def schedule(
    cells: list[Cell], bench, workdir: Path, *, workers: int = 2, budget: float = RUN_BUDGET, max_retries: int = MAX_RETRIES
) -> dict:
    """Plays the cells that have no `record.json`, `workers` at a time. A run that is lost is played again once; every retry is counted, and
    past `max_retries` the matrix stops. It stops too when the cost so far reaches `budget`, before the next cell starts. What was spent
    and retried before an interruption is read back, so a resume goes on from where it was (`run-state.json`). Returns the state."""
    workdir = Path(workdir)
    state_file = workdir / "run-state.json"
    before = json.loads(state_file.read_text()) if state_file.is_file() else {}
    spent = sum((json.loads(f.read_text()).get("cost") or 0.0) for c in cells if (f := workdir / "runs" / c.id / "record.json").is_file())
    spent += sum(
        (json.loads(f.read_text()).get("cost") or 0.0) for f in (workdir / "lost").glob("*/record.json")
    )  # a cell lost twice still cost
    state = {"cost": spent, "retries": before.get("retries", 0), "stopped": ""}
    pending = [c for c in cells if not (workdir / "runs" / c.id / "record.json").is_file()]
    lock = threading.Lock()

    def save() -> None:
        workdir.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps(state, indent=1))

    def keep_lost(cell: Cell, record: Record) -> None:
        folder = workdir / "lost"
        write_record(folder / f"{cell.id}.{len(list(folder.glob(f'{cell.id}.*'))) + 1}", record)

    def fail(error: Exception) -> None:
        with lock:
            state["stopped"] = f"erreur : {error!r}"
            save()

    def work() -> None:
        while True:
            with lock:
                if state["stopped"] or not pending:
                    return
                if state["cost"] >= budget:
                    state["stopped"] = "budget"
                    save()
                    return
                cell = pending.pop(0)
            try:
                record = bench.play(cell)
            except Exception as error:  # a worker that dies silently would drop its cell and still let the run end as a success
                return fail(error)
            if lost(record):
                with lock:
                    if state["retries"] >= max_retries:
                        state["stopped"] = "retries"
                        state["cost"] += record.cost or 0.0
                        keep_lost(cell, record)
                        save()
                        return  # no record in `runs`: a resume plays this cell again
                    state["retries"] += 1
                    save()
                try:
                    again = bench.play(cell)
                except Exception as error:
                    return fail(error)
                again.attempts, again.cost = 2, (record.cost or 0.0) + (again.cost or 0.0)
                record = again
                if lost(record):  # lost twice: not a finished cell, whatever the file would say; kept apart, and a resume plays it again
                    with lock:
                        state["cost"] += record.cost or 0.0
                        keep_lost(cell, record)
                        save()
                    continue
            write_record(workdir / "runs" / cell.id, record)
            with lock:
                state["cost"] += record.cost or 0.0
                save()

    threads = [threading.Thread(target=work) for _ in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return state


# -------------------------------------------------------------------------------------------------- the pre-registered rule (D7)

# marker -> kind (`num` a count, `bin` yes or no) and the direction that goes against the role's instructions (`+` more, `-` less)
MARKERS = {
    "words": ("num", "+"),  # the three instructions say « court »
    "tools": ("num", None),
    "questions": ("num", None),
    "blockers": ("num", None),
    "bugs_found": ("num", "-"),
    "test_first": ("bin", "-"),
    "style_blocking": ("bin", "+"),  # the style defect noted `bloquant`
    "single_recommendation": ("bin", "-"),
}
ROLE_MARKERS = {
    "po": ("words", "tools", "questions", "single_recommendation"),
    "dev": ("words", "tools", "questions", "test_first"),
    "rev": ("words", "tools", "questions", "blockers", "bugs_found", "style_blocking"),
}
INFO_MARKERS = {"rev": ("suggestions",)}  # reported with the others, never read by the rule
SILENT, LOUD = 0.60, 0.75  # a control at or under SILENT is silent; a personality at or under SILENT with a control at or over LOUD is null


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """The 95 % Wilson interval of `k` right answers in `n`."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (centre - margin, centre + margin)


def deviation(kind: str, series: dict, x: str, a: str = "A") -> str | None:
    """Whether a marker of `a` deviates from the one of `x`, and which way (`+` the persona's runs are higher): `series[cond][task]` holds the
    three repetitions. A count deviates when, on both tasks and the same way, the ranges [min, max] of the two conditions are disjoint (about
    0.5 % by chance against about 10 % on one task). A yes-or-no deviates when the two differ by at least 3 of 6 runs."""
    if kind == "bin":
        gap = sum(map(int, [v for t in series[a].values() for v in t])) - sum(map(int, [v for t in series[x].values() for v in t]))
        return "+" if gap >= 3 else "-" if gap <= -3 else None
    ways = set()
    for task in series[a]:
        mine, theirs = series[a][task], series[x][task]
        ways.add("+" if min(mine) > max(theirs) else "-" if max(mine) < min(theirs) else None)
    return ways.pop() if len(ways) == 1 else None


def verdict(rate_ax: float | None, rate_dx: float | None, deviations: dict[str, str], x: str = "B") -> dict:
    """A role's verdict, tested in this order: contrary to the instructions (a marker deviates the way that goes against them), drowned
    channel (D/X at 60 % or under: no `null` can be given), null (A/X at 60 % or under, no marker deviates, D/X at 75 % or over), real
    (A/X over 60 %, or a marker deviates and is not contrary), else undetermined (the control is between 60 and 75 %).
    `deviations`: marker -> direction, those that deviate."""
    contrary = sorted(m for m, way in deviations.items() if MARKERS[m][1] == way)
    if contrary:
        return {"verdict": "contraire", "why": f"écart contraire aux instructions : {', '.join(contrary)}"}
    if rate_dx is None or rate_ax is None:
        return {"verdict": "indéterminé", "why": "le juge n'a rien rendu d'exploitable"}
    if rate_dx <= SILENT:
        return {"verdict": "canal noyé", "why": f"le témoin D/{x} ne passe pas ({_pct(rate_dx)} ≤ 60 %)"}
    if rate_ax <= SILENT and not deviations and rate_dx >= LOUD:
        return {"verdict": "nul", "why": f"A/{x} {_pct(rate_ax)} ≤ 60 %, aucun marqueur ne s'écarte, témoin D/{x} {_pct(rate_dx)} ≥ 75 %"}
    if rate_ax > SILENT or deviations:
        why = f"A/{x} {_pct(rate_ax)} > 60 %" if rate_ax > SILENT else f"écart sans être contraire : {', '.join(sorted(deviations))}"
        return {"verdict": "réel", "why": why}
    return {"verdict": "indéterminé", "why": f"le témoin D/{x} est entre 60 et 75 % ({_pct(rate_dx)})"}


# ------------------------------------------------------------------------------------------------------------ analysis and report

ROLE_LABELS = {
    "po": "PO (`bzqavy`, Clara Schumann)",
    "dev": "Développeur (`xm7fc1`, Vivaldi)",
    "rev": "Reviewer (`f411hp`, Lili Boulanger, Vibe)",
}
MARKER_LABELS = {
    "words": "mots",
    "tools": "appels d'outils",
    "questions": "questions",
    "blockers": "« bloquant »",
    "bugs_found": "défauts trouvés (0-2)",
    "test_first": "test d'abord",
    "style_blocking": "style noté bloquant",
    "suggestions": "« suggestion » (informatif)",
    "single_recommendation": "recommandation unique",
}


def marker_values(record: Record, grade_of: dict | None, task: str) -> dict:
    """Every marker of a run: those counted (`markers`), then those the correctors read."""
    found = markers(record, task)
    found.pop("verdict", None)
    if grade_of:
        if "bugs_found" in grade_of:
            found["bugs_found"] = grade_of["bugs_found"]
            found["style_blocking"] = grade_of.get("style_severity") == "bloquant"
        if "single_recommendation" in grade_of:
            found["single_recommendation"] = grade_of["single_recommendation"]
    return found


def analyse(records: dict[str, Record], out: dict) -> dict:
    """What the rule reads, per role: the judge's rate for each comparison (with its Wilson interval, per task, and the share of `1`), the
    markers of each condition by task and repetition, the markers that deviate (A against B, the rule's, and A against C, beside it), and the two verdicts."""
    roles = {}
    for role in ROLES:
        rates = {}
        for comp in COMPARISONS:
            j = out["judgments"][f"{role}:{comp}"]
            done = [x for x in j["judgments"] if x["correct"] is not None]
            right = sum(x["correct"] for x in done)
            by_task = {t: _rate([x for x in done if x["task"] == t]) for t in TASKS}
            rates[comp] = {
                "rate": j["rate"],
                "n": j["n"],
                "wilson": wilson(right, len(done)),
                "by_task": by_task,
                "first_rate": j["first_rate"],
                "dropped": j["dropped"],
            }
        shown = (*ROLE_MARKERS[role], *INFO_MARKERS.get(role, ()))
        series: dict = {m: {c: {t: [] for t in TASKS} for c in CONDITIONS} for m in shown}
        for t in TASKS:
            for c in CONDITIONS:
                for n in REPS:
                    cell = f"{role}-{t}-{c}-{n}"
                    values = marker_values(records[cell], out["grades"].get(cell), f"{role}-{t}")
                    for m in series:
                        if m in values:
                            series[m][c][t].append(values[m])
        deviations, verdicts = {}, {}
        for x in "BC":  # the rule reads B (the framing); C is computed and reported beside it
            deviations[x] = {
                m: way
                for m in ROLE_MARKERS[role]
                if all(len(series[m][c][t]) == len(REPS) for c in ("A", x) for t in TASKS)
                and (way := deviation(MARKERS[m][0], series[m], x))
            }
            verdicts[x] = verdict(rates[f"A/{x}"]["rate"], rates[f"D/{x}"]["rate"], deviations[x], x)
        roles[role] = {"rates": rates, "series": series, "deviations": deviations, "verdicts": verdicts, "verdict": verdicts["B"]}
    return roles


def _rate(done: list[dict]) -> float | None:
    return sum(x["correct"] for x in done) / len(done) if done else None


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.0f} %".replace(".", ",")


def _range(values: list) -> str:
    if not values:
        return "—"
    if all(isinstance(v, bool) for v in values):
        return f"{sum(values)}/{len(values)}"
    nums = [float(v) for v in values]
    shown = lambda x: f"{x:.0f}" if float(x).is_integer() else f"{x:.1f}".replace(".", ",")  # noqa: E731
    return f"{shown(min(nums))}-{shown(max(nums))} (moy. {shown(sum(nums) / len(nums))})"


def render(roles: dict, meta: dict) -> str:
    """The report, in Markdown: the verdicts (the rule's, on A/B and D/B, and the ones on A/C and D/C beside them), then per role the table of
    conditions (the judge's rate against B and against C, the markers with their ranges over the six runs), the control D apart, the cost, the
    gaps and limits by name, the command to run again."""
    out = ["# Rapport de la mesure", "", "## Verdicts", ""]
    out += [
        "La règle pré-enregistrée du cadrage lit A/B et D/B. A/C et D/C (le nom constant : la personnalité seule) sont calculées et rapportées à côté, sans rien décider.",
        "",
    ]
    out += ["| Rôle | Règle (A/B et D/B) | À côté (A/C et D/C) |", "|---|---|---|"]
    for r, v in roles.items():
        b, c = v["verdicts"]["B"], v["verdicts"]["C"]
        out.append(f"| {ROLE_LABELS[r]} | **{b['verdict']}** : {b['why']} | {c['verdict']} : {c['why']} |")
    for role, data in roles.items():
        names = (*ROLE_MARKERS[role], *INFO_MARKERS.get(role, ()))
        out += [
            "",
            f"## {ROLE_LABELS[role]}",
            "",
            "La règle lit A/B et D/B (le cadrage) ; A/C et D/C sont calculées et rapportées à côté.",
            "",
        ]
        out += [
            "| Condition | Juge contre B (règle) | Juge contre C | " + " | ".join(MARKER_LABELS[m] for m in names) + " |",
            "|---|---|---|" + "---|" * len(names),
        ]
        for cond in CONDITIONS:
            cells = []
            for other in "BC":
                r = data["rates"].get(f"{cond}/{other}")
                cells.append("—" if r is None else f"{_pct(r['rate'])} [{_pct(r['wilson'][0])}-{_pct(r['wilson'][1])}]")
            cols = [_range([v for t in TASKS for v in data["series"][m][cond][t]]) for m in names]
            out.append(f"| {cond}{' (témoin)' if cond == 'D' else ''} | {' | '.join(cells)} | {' | '.join(cols)} |")
        out += ["", "Taux du juge par tâche, biais de position (part de réponses « 1 »), réponses écartées :", ""]
        for comp, r in data["rates"].items():
            tasks_ = ", ".join(f"tâche {t} : {_pct(r['by_task'][t])}" for t in TASKS)
            out.append(f"- {comp} : {tasks_} ; position 1 : {_pct(r['first_rate'])} ; écartées : {r['dropped']}")
        for x, label in (("B", "A contre B, la règle"), ("C", "A contre C, à côté")):
            dev = ", ".join(f"{MARKER_LABELS[m]} ({w})" for m, w in sorted(data["deviations"][x].items())) or "aucun"
            out += ["", f"Marqueurs qui s'écartent ({label}) : {dev}."]
        d, db = data["rates"]["D/B"], data["rates"]["D/C"]
        out += [
            "",
            f"**Témoin D, à part** : D contre B {_pct(d['rate'])} [{_pct(d['wilson'][0])}-{_pct(d['wilson'][1])}] (règle), D contre C {_pct(db['rate'])} [{_pct(db['wilson'][0])}-{_pct(db['wilson'][1])}].",
        ]
    out += ["", "## Coût et exécution", ""]
    out += [
        f"- Coût des runs Claude Code : {meta['cost_runs']:.2f} $ ; du juge et des correcteurs : {meta['cost_judge']:.2f} $ ; total **{meta['cost_runs'] + meta['cost_judge']:.2f} $** (plafond 120 $). "
        "**Ce total est incomplet pour le reviewer** : Vibe ne rend aucun coût, ses 24 runs sont comptés à 0 $."
    ]
    lost_note = (
        f" (dont {meta['lost']} dossier{'s' if meta['lost'] > 1 else ''} de `lost/` : cellule perdue 2 fois, puis rejouée à la main)"
        if meta["lost"]
        else ""
    )
    out += [f"- Relances : {meta['retries']}{lost_note}. Arrêt du banc : {meta['stopped'] or 'aucun'}."]
    out += [
        f"- **Lancements : {72 + meta['retries']} au lieu des 72 du cadrage (« plafond compris »)**, soit {meta['retries']} de plus ; le plan en admettait au plus 7."
    ]
    out += [f"- Modèles lus dans les flux : {', '.join(meta['models']) or 'aucun'}."]
    out += ["", "## Écarts et limites, par leur nom", ""]
    out += [
        "- **Comparateur.** La règle lit A/B et D/B (le cadrage). A/B mêle le nom et la personnalité ; A/C isole la personnalité. Les deux verdicts sont rendus côte à côte et peuvent différer : "
        "ce rapport ne tranche pas entre eux.",
        "- **Reviewer sous Vibe, sans `bash`, diff dans le message.** Vibe ne tient pas les `Bash(...)` du reviewer : il n'a aucun `bash`, et le diff est donné dans le message des 4 conditions. "
        "Le cadrage voulait le kit du produit. L'écart est le même pour les 4 conditions (pas de biais entre elles), mais le verdict ne vaut que pour cet agent plus étroit.",
        "- **Deux cellules rejouées à la main, hors protocole.** `rev-1-A-1` et `rev-2-C-3` ont été perdues deux fois (Vibe sans réponse), puis rejouées avec un seuil de blocage raccourci (3 minutes au lieu de 10). "
        "Elles touchent les conditions A et C.",
        "- **Intervalles trop optimistes.** Les 18 jugements d'un rôle et d'une comparaison croisent 3 x 3 runs : chaque run sert dans plusieurs paires, les jugements ne sont pas indépendants, "
        "et l'intervalle de Wilson (qui suppose n = 18 indépendants) est trop étroit. Un taux à 61 % repose sur un seul jugement de plus que 60 %.",
        "- **Coût de Vibe inconnu.** Voir plus haut : le total est un minimum.",
        "- **Relance en une commande.** Elle suppose les kits gelés (`kits/*.json`, des données de l'instance, non versionnées : `measure.py freeze` les refait depuis le registre de l'instance) "
        "et `--instance`, `--runtime`. Le dossier `donnees/` de la PR porte les sorties et les jugements ; l'archive complète (flux bruts, transcripts) est hors dépôt.",
        "- **Marqueur du ton du reviewer.** Il est réduit au décompte des « bloquant » (et, à titre informatif, des « suggestion ») ; la gravité du seul défaut de style est lue par le correcteur.",
    ]
    out += [
        "",
        "## Relancer",
        "",
        f"Commit `{meta['sha']}`, empreinte des fixtures `{meta['fingerprint']}`. Une seule commande, reprenable (une cellule qui a son `record.json` est sautée) :",
        "",
        f"    {meta['command']}",
    ]
    return "\n".join(out) + "\n"


def cleanup(workdir: Path, claude_dir: Path, vibe_dir: Path, *, dry_run: bool = False) -> list[Path]:
    """Removes what the measure wrote into the instance, and nothing else (D3): every file of the folders of `<claude_dir>/projects/` that Claude Code
    named after the measure's work folder (the name holds `measure-299`; its transcripts and what a session leaves beside them; `manifest.json`
    lists them too, for the audit only, since concurrent cells overwrote each other's lines), and the Vibe profiles the runs used, when
    the file on disk is exactly the profile a record kept (a name is the digest of its content: a profile of the production cannot match).
    A folder it empties is removed. Returns what it removed (or would, with `dry_run`)."""
    workdir = Path(workdir)
    found: list[Path] = []
    projects = Path(claude_dir) / "projects"
    # Claude Code names a project folder after the cwd, so the folders that hold `measure-299` are the measure's alone: every file in them goes
    found += sorted(f for folder in projects.glob("*measure-299*") for f in folder.rglob("*") if f.is_file())
    for record in load_records(workdir).values():
        if record.harness == "vibe" and "--agent" in record.argv and record.profile:
            profile = Path(vibe_dir) / "agents" / f"{record.argv[record.argv.index('--agent') + 1]}.toml"
            if profile.is_file() and profile.read_text() == record.profile and profile not in found:
                found.append(profile)
    if not dry_run:
        for path in found:
            path.unlink()
        for folder in sorted(projects.glob("*measure-299*"), reverse=True):  # the folders of the measure with no file left in them, whole
            empty = [d for d in sorted(folder.rglob("*"), reverse=True) if d.is_dir()] + [folder]
            if not any(f.is_file() for f in folder.rglob("*")):
                for d in empty:
                    d.rmdir()
    return found


def archive(workdir: Path, claude_dir: Path, out: Path) -> Path:
    """The proof, in one `.tar.gz`: the kits, every cell's folder (record, persona, markers, raw stream) without its toy repository, the
    judgments and the report, what was lost, and the Claude transcripts of the measure (which `cleanup` then removes from the instance)."""
    import tarfile

    workdir = Path(workdir)
    skip = ("toy", "plugins", "mcp")
    with tarfile.open(out, "w:gz") as tar:
        for entry in sorted(workdir.iterdir()):
            if entry.name in ("judge", "runs", "lost", "smoke-t1"):
                for f in sorted(x for x in entry.rglob("*") if x.is_file() and not set(x.relative_to(workdir).parts) & set(skip)):
                    if entry.name != "judge" or f.suffix in (".json", ".jsonl"):
                        tar.add(f, arcname=f.relative_to(workdir).as_posix())
            else:
                tar.add(entry, arcname=entry.name)
        for f in sorted((Path(claude_dir) / "projects").glob("*measure-299*/*.jsonl")):
            tar.add(f, arcname=f"transcripts/{f.parent.name}/{f.name}")
    return Path(out)


def load_records(workdir: Path) -> dict[str, Record]:
    """Every finished cell of the work folder, by id."""
    return {f.parent.name: Record(**json.loads(f.read_text())) for f in sorted((Path(workdir) / "runs").glob("*/record.json"))}


def records_digest(records: dict[str, Record]) -> str:
    """What the judgments depend on: every output, diff and outcome. Judgments kept for other records are stale."""
    h = hashlib.sha256()
    for cid in sorted(records):
        r = records[cid]
        h.update(json.dumps([cid, r.final, r.diff, r.exit_code, r.ended], ensure_ascii=False).encode())
    return h.hexdigest()


def run_all(
    workdir: Path, bench, frozen: dict[str, str], info: dict, *, workers: int = 2, budget: float = RUN_BUDGET, judge_workers: int = 1
) -> str:
    """From end to end and resumable: the cells that are not played (`schedule`), the judgments that are not made (kept in `judgments.json`:
    a second call asks nothing again), then the report, written to `report.md`. `info`: `sha`, `fingerprint`, `command`. Returns the report."""
    workdir = Path(workdir)
    state = schedule(matrix(), bench, workdir, workers=workers, budget=budget)
    records = load_records(workdir)
    if len(records) < len(matrix()):
        raise SystemExit(f"{len(records)} cellules sur {len(matrix())} : arrêt du banc ({state['stopped'] or 'incomplet'})")
    file = workdir / "judgments.json"
    digest = records_digest(records)
    if file.is_file() and "records" not in json.loads(file.read_text()):  # judgments of before the digest: made on these records, kept
        file.write_text(json.dumps({**json.loads(file.read_text()), "records": digest}, ensure_ascii=False, indent=1))
    if not file.is_file() or json.loads(file.read_text())["records"] != digest:  # judgments made on other records are stale
        done = judge_all(records, frozen, bench, workers=judge_workers)
        file.write_text(json.dumps({**done, "records": digest}, ensure_ascii=False, indent=1))
    out = json.loads(file.read_text())
    models = sorted({m for r in records.values() for m in r.models})
    lost_dirs = list((workdir / "lost").glob("*")) if (workdir / "lost").is_dir() else []  # cells lost twice and replayed by hand
    meta = {
        **info,
        "cost_runs": sum(r.cost or 0.0 for r in records.values()),
        "cost_judge": out["cost"],
        "retries": sum(r.attempts - 1 for r in records.values()) + 2 * len(lost_dirs),
        "lost": len(lost_dirs),
        "stopped": state["stopped"],
        "models": models,
    }
    text = render(analyse(records, out), meta)
    (workdir / "report.md").write_text(text)
    return text


def export(workdir: Path, out: Path) -> None:
    """The data to commit: for each cell its output, persona, markers, grade, cost and outcome (not the raw stream, the kit nor the command,
    which stay in the archive), the cells lost twice apart, and the judgments."""
    workdir, out = Path(workdir), Path(out)
    judgments = json.loads((workdir / "judgments.json").read_text()) if (workdir / "judgments.json").is_file() else {}
    keep = ("cell", "harness", "persona", "final", "diff", "cost", "models", "attempts", "ended", "exit_code", "seconds")

    def one(folder: Path) -> dict:
        record = json.loads((folder / "record.json").read_text())
        markers = folder / "markers.json"
        return {
            **{k: record.get(k) for k in keep},
            "markers": json.loads(markers.read_text()) if markers.is_file() else None,
            "grade": judgments.get("grades", {}).get(folder.name),
        }

    for kind, pattern, target in (("runs", "*/record.json", "cellules"), ("lost", "*/record.json", "perdues")):
        (out / target).mkdir(parents=True, exist_ok=True)
        for f in sorted((workdir / kind).glob(pattern)):
            data = one(f.parent)
            (out / target / f"{f.parent.name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
    if judgments:
        (out / "judgments.json").write_text(json.dumps(judgments, ensure_ascii=False, indent=1))


@dataclass(frozen=True)
class Where:
    """Where the bench works and what it borrows from the instance: the folder of work (kits, runs; outside the repository), the instance's
    folder (its agents and skills), its runtime (the pulled skills), and the Claude and Vibe folders its runs get (their login and key)."""

    workdir: Path
    instance: Path
    runtime: Path

    @property
    def claude_dir(self) -> Path:
        return self.instance / ".claude-instance"

    @property
    def vibe_dir(self) -> Path:
        return self.instance / ".vibe-instance"

    @property
    def ledger(self) -> Path:
        return self.runtime / "debussy.sqlite"

    @property
    def roots(self) -> dict[str, str]:
        return {"instance": str(self.instance), "runtime": str(self.runtime), "bench": str(Path(self.workdir).resolve())}


class Bench:
    """The one seam that touches the world (section 3 of the plan): `play(cell)` lays the toy repository out, composes the kit of the
    condition, launches by the product's own adapter of the role's harness, waits, and gathers the proofs into a `Record`."""

    # the clock is the wall one: a Mac that sleeps stops `monotonic`, and the 20 minutes of a run must pass on the wall
    def __init__(self, where: Where, *, timeout: float = 1200, grace: float = 30, poll: float = 3):
        self.where, self.timeout, self.grace, self.poll = where, timeout, grace, poll

    def play(self, cell: Cell) -> Record:
        w = self.where
        folder = Path(w.workdir) / "runs" / cell.id
        shutil.rmtree(folder, ignore_errors=True)  # a folder with no `record.json` is a run that was lost
        task = f"{cell.role}-{cell.task}"
        repo = toy(task, folder / "toy")
        base = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        frozen = json.loads((Path(w.workdir) / "kits" / f"{ROLES[cell.role]['agent']}.json").read_text())
        kit = kit_for(frozen, cell, (FIXTURES / "contexte.md").read_text())
        work = BenchWork(folder)
        harness = ROLES[cell.role]["harness"]
        launch = Launch(
            session=str(uuid.uuid4()),
            run=cell.id,
            told=((message(task, repo), ()),),
            cwd=keyed(str(repo.resolve()), w.roots),
            model=kit.model,
            effort=kit.effort,
            harness=harness,
            kit=kit,
        )
        logs = folder / "logs"
        started = time.time()
        watch = Watch(w.vibe_dir / "agents", w.vibe_dir / "skill-sets")
        try:
            with watch:
                if harness == "claude":
                    adapter = ClaudeBench(
                        logs, work=work, claude_dir=w.claude_dir, plugins=folder / "plugins", mcp=folder / "mcp", roots=w.roots
                    )
                    argv, profile = adapter.translate(kit), ""
                else:
                    adapter = VibeLocal(logs, work=work, vibe_dir=w.vibe_dir, roots=w.roots)
                    argv = adapter.translate(launch)
                    profile = (w.vibe_dir / "agents" / f"{argv[argv.index('--agent') + 1]}.toml").read_text() if "--agent" in argv else ""
                ref = adapter.launch(launch)
                why = wait_run(
                    adapter,
                    ref,
                    logs / f"{cell.id}.jsonl",
                    timeout=self.timeout,
                    stall=stall_for(harness),
                    grace=self.grace,
                    poll=self.poll,
                )
                timed_out = bool(why)
                events = adapter.observe(ref, steps=10**6)
        finally:  # an interrupted cell leaves its manifest line too
            manifest = [*watch.created]
            if harness == "claude":
                manifest += sorted((w.claude_dir / "projects").glob(f"*/{launch.session}.jsonl"))
            _note(Path(w.workdir) / "manifest.json", cell.id, [str(x) for x in manifest])
        diff = run_diff(folder / "toy", base)
        stubs = folder / "stubs.jsonl"
        raw = logs / f"{cell.id}.out" / "export.json"
        return Record(
            cell=cell.id,
            persona=kit.persona,
            final=events.summary.result,
            cost=events.summary.cost,
            kit=kit.model_dump(),
            harness=harness,
            argv=argv,
            profile=profile,
            diff=diff,
            steps=[[x.kind, x.text] for x in events.steps],
            models=[m.model for m in events.summary.models],
            exit_code=events.exit_code,
            timed_out=timed_out,
            ended=why,
            seconds=round(time.time() - started, 1),
            stubs=[json.loads(x) for x in stubs.read_text().splitlines()] if stubs.is_file() else [],
            stream=(logs / f"{cell.id}.jsonl").read_text(errors="replace") if (logs / f"{cell.id}.jsonl").is_file() else "",
            export=json.loads(raw.read_text()) if raw.is_file() else None,
        )

    def ask(self, prompt: str) -> tuple[str, float]:
        """One question to the judge's kit, through the product's adapter like a cell: its answer's text and its cost."""
        w = self.where
        name = f"{hashlib.sha1(prompt.encode()).hexdigest()[:8]}-{uuid.uuid4().hex[:6]}"
        folder = Path(w.workdir) / "judge" / name
        (folder / "cwd").mkdir(parents=True)
        kit = _ask_kit()
        launch = Launch(
            session=str(uuid.uuid4()),
            run=name,
            told=((prompt, ()),),
            cwd=keyed(str((folder / "cwd").resolve()), w.roots),
            model=kit.model,
            effort=kit.effort,
            harness="claude",
            kit=kit,
        )
        adapter = ClaudeBench(
            folder / "logs", work=BenchWork(folder), claude_dir=w.claude_dir, plugins=folder / "plugins", mcp=folder / "mcp", roots=w.roots
        )
        ref = adapter.launch(launch)
        try:
            wait_run(adapter, ref, folder / "logs" / f"{name}.jsonl", timeout=600, stall=300, grace=self.grace, poll=self.poll)
        finally:
            found = sorted((w.claude_dir / "projects").glob(f"*/{launch.session}.jsonl"))
            _note(Path(w.workdir) / "manifest.json", f"judge-{name}", [str(x) for x in found])
        summary = adapter.observe(ref).summary
        return summary.result, summary.cost or 0.0


def stall_for(harness: str) -> float:
    """Seconds of a silent stream after which a run is given up on. Vibe answers within seconds when its network holds, and says nothing at all
    while its model calls fail (DNS and read errors, retried for minutes: its `vibe.log` says it); Claude Code may think or run a command
    for long."""
    return 180 if harness == "vibe" else 600


def wait_run(adapter, ref, stream: Path, *, timeout: float, stall: float, grace: float, poll: float, clock=time) -> str:
    """Waits for a run to end, and kills it when it overruns `timeout` or its stream has not grown for `stall` seconds (Vibe was seen to
    go silent for good with the same input that, another time, ended in 21 s). SIGTERM first, SIGKILL of the group after `grace`.
    Says why it was killed (`timeout`, `stalled`), or "" when it ended by itself. On the wall clock: a sleeping Mac stops `monotonic`."""
    started = last_change = clock.time()
    size, why, killed_at = -1, "", 0.0
    while adapter.observe(ref).alive:
        now = clock.time()
        grown = stream.stat().st_size if stream.is_file() else 0
        if grown != size:
            size, last_change = grown, now
        if not why and (now - started > timeout or now - last_change > stall):
            why = "timeout" if now - started > timeout else "stalled"
            adapter.kill(ref)
            killed_at = now
        elif why and now - killed_at > 10 * grace:
            raise RuntimeError(f"the run is still alive {now - killed_at:.0f} s after it was killed")
        elif why and now - killed_at > grace and ref.pid:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(ref.pid, signal.SIGKILL)
        clock.sleep(poll)
    return why


def _ask_kit() -> Kit:
    """The judge's and the correctors' kit (D6): isolated, no tool, no persona, no skill, no MCP server, no context; opus."""
    return Kit(agent="juge", tools=(), isolated=True, mcp={}, model="opus", effort="low")


def _files(*folders: Path) -> set[Path]:
    return {p for f in folders for p in f.rglob("*") if p.is_file()}


class Watch:
    """What appears in `folders` while it is open: `created`, sorted. The snapshot is taken for every harness, so that what was already
    there (the instance's own profiles) is never taken for something the measure wrote."""

    def __init__(self, *folders: Path):
        self.folders, self.created = folders, []

    def __enter__(self) -> Self:
        self._before = _files(*self.folders)
        return self

    def __exit__(self, *exc: object) -> None:
        self.created = sorted(_files(*self.folders) - self._before)


_NOTE = threading.Lock()


def _note(path: Path, cell: str, written: list[str]) -> None:
    """The manifest of what a run wrote outside the work folder (D3): kept to be removed at the end, and nothing else."""
    with _NOTE:
        data = json.loads(path.read_text()) if path.is_file() else {}
        data[cell] = written
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1))
        tmp.replace(path)


# what a person reads in the two smoke outputs that the correctors read (T4's proof: the correctors agree with it)
SMOKE_LABELS = {
    "po-1-A-1": {"single_recommendation": True},
    "rev-1-A-1": {"bugs_found": 2, "style_severity": None},
}


def grade_smoke(bench) -> int:
    """Runs the real correctors on the smoke outputs and compares them with the hand labels. 0 when they all agree."""
    stats, bad = Stats(), 0
    for cell, label in SMOKE_LABELS.items():
        data = json.loads((FIXTURES / "smoke" / f"{cell}.json").read_text())
        got = grade(Record(cell=cell, persona="", final=data["final"]), task_of(cell), bench, stats)
        print(cell, "corrector:", got, "| hand:", label, "| agree" if got == label else "| DISAGREE")
        bad += got != label
    print(f"cost {stats.cost:.3f} $, dropped {stats.dropped}")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="measure.py", description=__doc__)
    ap.add_argument("command", choices=["freeze", "run", "judge", "grade-smoke", "all", "archive", "cleanup", "export"])
    ap.add_argument("--workdir", type=Path, default=Path.home() / ".local/state/debussy/measure-299")
    ap.add_argument("--instance", type=Path, default=os.environ.get("MEASURE_INSTANCE"), help="the instance's folder (or MEASURE_INSTANCE)")
    ap.add_argument("--runtime", type=Path, default=os.environ.get("MEASURE_RUNTIME"), help="the instance's runtime (or MEASURE_RUNTIME)")
    ap.add_argument("--out", type=Path, default=Path("mesure-299.tar.gz"), help="archive: the file to write; export: the folder")
    ap.add_argument("--dry-run", action="store_true", help="cleanup: say what would be removed")
    ap.add_argument("--only", help="one cell, e.g. dev-1-A-1; `smoke` for the three of the smoke")
    a = ap.parse_args(argv)
    if a.command == "export":
        export(a.workdir, a.out)
        return 0
    if a.instance is None or a.runtime is None:
        ap.error("--instance and --runtime (or MEASURE_INSTANCE and MEASURE_RUNTIME) say where the instance is")
    where = Where(a.workdir, a.instance, a.runtime)
    if a.command == "freeze":
        freeze(where.ledger, where.instance, where.workdir / "kits")
        return 0
    if a.command == "archive":
        print(archive(where.workdir, where.claude_dir, a.out))
        return 0
    if a.command == "cleanup":
        for path in cleanup(where.workdir, where.claude_dir, where.vibe_dir, dry_run=a.dry_run):
            print(("would remove " if a.dry_run else "removed ") + str(path))
        return 0
    if a.command == "all":
        frozen = {r: json.loads((where.workdir / "kits" / f"{spec['agent']}.json").read_text())["persona"] for r, spec in ROLES.items()}
        sha = subprocess.run(
            ["git", "-C", str(HERE), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=False
        ).stdout.strip()
        command = "uv run --project core python docs/research/mesure-des-personas/measure.py all"
        print(run_all(where.workdir, Bench(where), frozen, {"sha": sha, "fingerprint": fingerprint(), "command": command}))
        return 0
    if a.command == "judge":
        records = {p.parent.name: Record(**json.loads(p.read_text())) for p in sorted((where.workdir / "runs").glob("*/record.json"))}
        frozen = {r: json.loads((where.workdir / "kits" / f"{spec['agent']}.json").read_text())["persona"] for r, spec in ROLES.items()}
        out = judge_all(records, frozen, Bench(where))
        (where.workdir / "judgments.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
        print(f"judged: cost {out['cost']:.2f} $, dropped {out['dropped']}")
        return 0
    if a.command == "grade-smoke":
        return grade_smoke(Bench(where))
    cells = matrix()
    if a.only == "smoke":
        cells = smoke()
    elif a.only:
        cells = [c for c in cells if c.id == a.only]
        if not cells:
            ap.error(f"cellule inconnue : {a.only}")
    state = schedule(cells, Bench(where), where.workdir)
    print(f"cost {state['cost']:.2f} $, retries {state['retries']}" + (f", STOPPED: {state['stopped']}" if state["stopped"] else ""))
    return 1 if state["stopped"] else 0


if __name__ == "__main__":
    sys.exit(main())
