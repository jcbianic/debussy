"""support — what the Guildery's tests share (bin/test).

Importing it puts bin/lib on sys.path, so a test imports a module by its name
(`import ux`). tmp_home(case) gives a test a throwaway home with the folders
the Guildery writes into, and points the path globals the bin/lib modules fix
at import (HOME, ASKS, DIR, …: audit § 3, « Pièges ») into it for the test's
duration: a test never reads or writes the live home.
"""
import importlib.machinery
import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]   # the tree under test (the home, or a worktree)
LIB = ROOT / "bin/lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

DIRS = (
    "bridge/inbox/processed", "bridge/outbox/sent", "bridge/briefs", "bridge/grills",
    "bridge/release-reviews", "bridge/straighten", "bridge/archives", "departments", "operating",
    "memory/log/ux", "memory/log/events", "runtime/sessions", "runtime/mailboxes/governor/processed",
    "runtime/verify/queue", "runtime/verify/results", "runtime/verify/logs",
)
# Per module: its path globals, relative to the home.
PATHS = {
    "asks": {"HOME": ".", "ASKS": "bridge/asks.md", "BRIEFS": "bridge/briefs"},
    "ux": {"DIR": "memory/log/ux"},
    "release_steps": {"HOME": ".", "INBOX": "bridge/inbox", "OUTBOX": "bridge/outbox",
                      "SESSIONS": "runtime/sessions", "GRILLS": "bridge/grills",
                      "REVIEWS": "bridge/release-reviews", "STRAIGHTEN": "bridge/straighten",
                      "ARCHIVES": "bridge/archives"},
    "factory": {"RECORDS": "runtime/sessions", "CLAUDE": ".claude", "OMP": ".omp/agent"},
    "auto_scope": {"HOME": ".", "CATALOGUE": "operating/routines.json", "RUNS": "memory/log/routines.jsonl"},
    "auto_merge": {"HOME": ".", "RESULTS": "runtime/verify/results"},
}


def load_script(name: str):
    """A bin/ script without .py as a module, `bin/auto-merge` → `auto_merge`,
    loaded once (its main() never runs: `__name__` is not "__main__")."""
    mod = name.replace("-", "_")
    if mod not in sys.modules:
        loader = importlib.machinery.SourceFileLoader(mod, str(ROOT / "bin" / name))
        spec = importlib.util.spec_from_loader(mod, loader)
        m = importlib.util.module_from_spec(spec)
        sys.modules[mod] = m
        loader.exec_module(m)
    return sys.modules[mod]


def tmp_home(case) -> Path:
    """A throwaway home with DIRS, removed after the test `case`; the path globals
    of the bin/lib modules imported so far point into it until then. A module
    still holding a Path under the tree afterwards (a global PATHS doesn't know)
    fails the test before it can touch the live home."""
    home = Path(tempfile.mkdtemp(prefix="guildery-test-"))
    case.addCleanup(shutil.rmtree, home, True)
    for d in DIRS:
        (home / d).mkdir(parents=True, exist_ok=True)
    for name, globs in PATHS.items():
        mod = sys.modules.get(name)
        if mod is None:
            continue
        for g, rel in globs.items():
            p = mock.patch.object(mod, g, home / rel)
            p.start()
            case.addCleanup(p.stop)
        stray = [f"{name}.{k}" for k, v in vars(mod).items() if isinstance(v, Path) and v.is_relative_to(ROOT)]
        if stray:
            case.fail(f"path globals still under {ROOT}: {', '.join(stray)} (add them to tests/support.py PATHS)")
    return home
