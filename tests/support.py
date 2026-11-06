"""support — what the Guildery's tests share (bin/test).

Importing it puts bin/lib on sys.path, so a test imports a module by its name
(`import ux`). tmp_home(case) gives a test a throwaway home with the folders
the Guildery writes into, and points the path globals the bin/lib modules fix
at import (HOME, ASKS, DIR, …: audit § 3, « Pièges ») into it for the test's
duration: a test never reads or writes the live home.
"""
import importlib.machinery
import os
import importlib.util
import shutil
import sys
import tempfile
import unittest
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
# Per module: its path globals, relative to the home (tests/paths.py, not protected).
from .paths import PATHS  # noqa: E402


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
    home = Path(tempfile.mkdtemp(prefix="guildery-test-")).resolve()   # real path: macOS's /var/folders is /private/var, what a shell's pwd prints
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
            case.fail(f"path globals still under {ROOT}: {', '.join(stray)} (add them to tests/paths.py PATHS)")
    return home


# A stand-in for `systemd-run --user`: a test never starts a real unit. It does what the user
# manager does with a transient unit, without one: a service gets the manager's environment
# (MANAGER_ENV, the test's) plus its --setenv, never its caller's; a --scope keeps its caller's;
# --wait/--pipe run it in the foreground on the caller's fds, systemd-run exiting with its code;
# otherwise it runs detached in a session of its own and systemd-run exits 0 once it is started.
# -p StandardOutput=/StandardError=append:<file> as systemd. Each call is one JSON line in CALLS
# ({unit, scope, wait, setenv, cmd}).
SYSTEMD_RUN = '''#!{python}
import json, os, subprocess, sys
MANAGER_ENV, CALLS = {env!r}, {calls!r}
args, i, call, out = sys.argv[1:], 0, {{"unit": None, "scope": False, "wait": False, "setenv": {{}}}}, {{}}
while i < len(args) and args[i].startswith("-"):
    a = args[i]
    if a in ("-p", "--property"):
        k, _, v = args[i + 1].partition("=")
        if k in ("StandardOutput", "StandardError") and v.startswith("append:"):
            out[k] = v[len("append:"):]
        i += 2
        continue
    if a.startswith("--setenv="):
        k, _, v = a[len("--setenv="):].partition("=")
        call["setenv"][k] = v
    elif a.startswith("--unit="):
        call["unit"] = a[len("--unit="):]
    elif a == "--scope":
        call["scope"] = True
    elif a in ("--wait", "--pipe", "-P"):
        call["wait"] = True
    elif a not in ("--user", "--quiet", "-q", "--collect", "-G"):
        sys.exit(f"systemd-run stand-in: {{a}} not known")
    i += 1
call["cmd"] = cmd = args[i:]
with open(CALLS, "a") as f:
    f.write(json.dumps(call) + "\\n")
env = dict(os.environ) if call["scope"] else {{**MANAGER_ENV, **call["setenv"]}}
fds = {{"stdout": open(out["StandardOutput"], "a") if "StandardOutput" in out else None,
        "stderr": open(out["StandardError"], "a") if "StandardError" in out else None}}
if call["scope"] or call["wait"]:
    sys.exit(subprocess.run(cmd, env=env, **fds).returncode)
subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, start_new_session=True,
                 **{{k: v or subprocess.DEVNULL for k, v in fds.items()}})
'''


def systemd_run_shim(case, manager_env: dict) -> tuple[Path, Path]:
    """A directory holding the systemd-run stand-in (put it first in the caller's PATH, never in
    manager_env's) and the file its calls go to; both removed after the test `case`."""
    d = Path(tempfile.mkdtemp(prefix="guildery-systemd-run-"))
    case.addCleanup(shutil.rmtree, d, True)
    calls = d / "calls.jsonl"
    calls.touch()
    (d / "systemd-run").write_text(SYSTEMD_RUN.format(python=sys.executable, env=dict(manager_env), calls=str(calls)))
    (d / "systemd-run").chmod(0o755)
    return d, calls


ICE = os.environ.get("GUILDERY_ICE") == "1"


def ice(cls):
    """Frozen (on ice): code kept but no longer run in production (today the fork instance model: bin/instance-new,
    -prs, -request); its tests are kept, counted (skipped, so bin/land still sees them) and run again with
    GUILDERY_ICE=1. See operating/ice.md."""
    return unittest.skipUnless(ICE, "on ice: GUILDERY_ICE=1 runs it (operating/ice.md)")(cls)
