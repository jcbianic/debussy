"""Banc de mesure des personas (carte 299) : jetable, hors du produit. Protocole et rapport : README.md.

    uv run --project core python docs/research/mesure-des-personas/measure.py freeze | run [--only CELLULE]

Le banc passe par les adaptateurs de harnais du produit (`ClaudeLocal`, `VibeLocal`) sur un kit gelé où seule la persona change.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import subprocess
import sqlite3
import sys
import tomllib
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path

from debussy.kernel.work import CONTEXT, Work
from debussy.session.claude import ClaudeLocal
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
        return {**kept, "PATH": path, "BENCH_RUN_DIR": str(self.run_dir), "BENCH_PYTHON": sys.executable}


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
    for p in sorted(x for x in FIXTURES.rglob("*") if x.is_file() and "__pycache__" not in x.parts and x.suffix != ".pyc"):
        h.update(p.relative_to(FIXTURES).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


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
    shutil.copytree(source / "main" if review else source, repo, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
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
    seconds: float = 0.0
    stubs: list[dict] = field(default_factory=list)


def write_record(folder: Path, record: Record) -> None:
    """`persona.txt` then `record.json`, the latter atomically and last: a folder with a `record.json` is a finished cell."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "persona.txt").write_text(record.persona)
    tmp = folder / "record.json.tmp"
    tmp.write_text(json.dumps(asdict(record), ensure_ascii=False, indent=1))
    tmp.replace(folder / "record.json")


def run_cells(cells: list[Cell], bench, workdir: Path) -> None:
    """Plays each cell that has no `record.json` yet (the resume is idempotent), one after the other."""
    for cell in cells:
        folder = Path(workdir) / "runs" / cell.id
        if not (folder / "record.json").is_file():
            write_record(folder, bench.play(cell))
