"""Banc de mesure des personas (carte 299) : jetable, hors du produit. Protocole et rapport : README.md.

    uv run --project core python docs/research/mesure-des-personas/measure.py freeze | run [--only CELLULE]

Le banc passe par les adaptateurs de harnais du produit (`ClaudeLocal`, `VibeLocal`) sur un kit gelé où seule la persona change.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import random
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
import tomllib
import uuid
from collections.abc import Mapping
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
        "harness": "vibe",  # Q1: the reviewer is measured on its real harness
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
    ended: str = ""  # "" it ended by itself; `timeout` or `stalled`: it was killed
    seconds: float = 0.0
    stubs: list[dict] = field(default_factory=list)
    stream: str = ""  # the harness's raw stream, which the markers are read from by the product's own parsers
    export: dict | None = None  # Vibe's `export.json`


def write_record(folder: Path, record: Record) -> None:
    """`persona.txt` then `record.json`, the latter atomically and last: a folder with a `record.json` is a finished cell."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "persona.txt").write_text(record.persona)
    task = record.cell.rsplit("-", 2)[0]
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
        line = next((x for x in record.final.splitlines() if "verdict" in x.lower()), "").lower()
        found["verdict"] = next((v for v in ("approuvé", "changements demandés") if v in line), "")
    return found


def run_cells(cells: list[Cell], bench, workdir: Path) -> None:
    """Plays each cell that has no `record.json` yet (the resume is idempotent), one after the other."""
    for cell in cells:
        folder = Path(workdir) / "runs" / cell.id
        if not (folder / "record.json").is_file():
            write_record(folder, bench.play(cell))


@dataclass(frozen=True)
class Where:
    """Where the bench works and what it borrows from the instance: the folder of work (kits, runs; outside the repository), the instance's
    folder (its agents and skills), its runtime (the pulled skills), and the Claude and Vibe folders its runs get (their login and key)."""

    workdir: Path
    instance: Path = Path("/Users/jcbianic/projects/perso/medicis")
    runtime: Path = Path("/Users/jcbianic/.local/state/debussy/medicis")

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
    def __init__(self, where: Where, *, timeout: float = 1200, stall: float = 600, grace: float = 30, poll: float = 3):
        self.where, self.timeout, self.stall, self.grace, self.poll = where, timeout, stall, grace, poll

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
                    adapter, ref, logs / f"{cell.id}.jsonl", timeout=self.timeout, stall=self.stall, grace=self.grace, poll=self.poll
                )
                timed_out = bool(why)
                events = adapter.observe(ref, steps=10**6)
        finally:  # an interrupted cell leaves its manifest line too
            manifest = [*watch.created]
            if harness == "claude":
                manifest += sorted((w.claude_dir / "projects").glob(f"*/{launch.session}.jsonl"))
            _note(Path(w.workdir) / "manifest.json", cell.id, [str(x) for x in manifest])
        _git(repo, "add", "-A")
        diff = subprocess.run(["git", "-C", str(repo), "diff", "--cached", base], capture_output=True, text=True, check=False).stdout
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
        elif why and now - killed_at > grace and ref.pid:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(ref.pid, signal.SIGKILL)
        clock.sleep(poll)
    return why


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


def _note(path: Path, cell: str, written: list[str]) -> None:
    """The manifest of what a run wrote outside the work folder (D3): kept to be removed at the end, and nothing else."""
    data = json.loads(path.read_text()) if path.is_file() else {}
    data[cell] = written
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="measure.py", description=__doc__)
    ap.add_argument("command", choices=["freeze", "run"])
    ap.add_argument("--workdir", type=Path, default=Path.home() / ".local/state/debussy/measure-299")
    ap.add_argument("--instance", type=Path, default=Where.instance)
    ap.add_argument("--runtime", type=Path, default=Where.runtime)
    ap.add_argument("--only", help="one cell, e.g. dev-1-A-1; `smoke` for the three of the smoke")
    a = ap.parse_args(argv)
    where = Where(a.workdir, a.instance, a.runtime)
    if a.command == "freeze":
        freeze(where.ledger, where.instance, where.workdir / "kits")
        return 0
    cells = matrix()
    if a.only == "smoke":
        cells = smoke()
    elif a.only:
        cells = [c for c in cells if c.id == a.only]
        if not cells:
            ap.error(f"cellule inconnue : {a.only}")
    run_cells(cells, Bench(where), where.workdir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
