"""What a landing does to what runs: the console v2 build, the units to restart and judge, the revert (service.land steps 3c, 3d, 5)."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

from guildery.service._land_ctx import Landing, Refused, Services, flat, run_merged
from guildery.service._land_remote import ship

BUILD_LOCK = "runtime/console2-build.lock"   # held by bin/console2 rebuild and by a landing that rebuilds or restarts the console v2
_LIB = re.compile(r"bin/lib/.*")
_MOVED = {"extensions/discord/responder": "bin/responder"}   # a unit's script that now lives in its extension
_GATEWAY = re.compile(r"bin/gateway|console2/gateway/.*")


def _plain(files: "list[str]") -> "list[str]":
    """The paths as they were before the code moved under core/ (the patterns below keep naming bin/, console2/)."""
    return [_MOVED.get(f, f[5:] if f.startswith("core/") else f) for f in files]


def needs_build(files: "list[str]") -> bool:
    """core/console2/ touched, its gateway and its docs apart. The console's `stale` (core/console2/gateway/guildery_gateway/versions_view.py) applies the same rule to
    git history: if one changes, change the other."""
    files = _plain(files)
    return any(f.startswith("console2/") and not f.startswith("console2/gateway/") and not f.endswith(".md") for f in files)


def units_for(files: "list[str]", built: bool) -> "list[str]":
    """The units that run the changed code, in the order they restart: the gateway before the console2 that talks to it. The
    gateway loads bin/lib/ (framing_check, svc), so a change there restarts it; the console v1 runs nowhere, a change to it
    restarts nothing."""
    files = _plain(files)
    units, gw = [], False
    if any(_LIB.fullmatch(f) for f in files):
        gw = True
    if "bin/responder" in files:
        units.append("guildery-responder")
    if any(_GATEWAY.fullmatch(f) for f in files):
        gw = True
    if gw:
        units.append("guildery-gateway")
    if built or gw or "bin/console2" in files:
        units.append("guildery-console2")
    return units


def touches_console(files: "list[str]") -> bool:
    """The landing builds or restarts the console v2 (so it takes BUILD_LOCK)."""
    return "guildery-console2" in units_for(files, needs_build(files))


def split_running(svc: Services, units: "list[str]") -> "tuple[list[str], list[str]]":
    """(running, not running) before the merge: a unit not running (not installed yet) is neither restarted nor judged."""
    up, down = [], []
    for u in units:
        (up if svc.is_active(u) else down).append(u)
    return up, down


def build_console2(ld: Landing, wt: Path) -> "str | None":
    """The console v2's production build in the worktree (into core/console2/.output.new, beside what serves). None when it
    passed, else the last 5 lines of its output, on one line."""
    code, out = run_merged([str(wt / "bin/console2"), "build"], wt)
    if code == 0:
        return None
    ld.raw_err(out)
    return flat("\n".join(ln[:200] for ln in out.rstrip("\n").splitlines()[-5:]))


def put_build(home: Path, wt: Path) -> bool:
    """The worktree's .output.new becomes core/console2/.output, the old one kept as .output.old; False when it could not."""
    d = home / "core/console2/.output"
    try:
        shutil.rmtree(f"{d}.old", ignore_errors=True)
        shutil.rmtree(f"{d}.next", ignore_errors=True)
        shutil.move(str(wt / "core/console2/.output.new"), f"{d}.next")
        if d.exists():
            shutil.move(str(d), f"{d}.old")
        shutil.move(f"{d}.next", str(d))
    except OSError:
        return False
    return True


def undo_build(home: Path) -> None:
    """The previous build back (none before: none after)."""
    d = home / "core/console2/.output"
    shutil.rmtree(d, ignore_errors=True)
    if Path(f"{d}.old").exists():
        shutil.move(f"{d}.old", str(d))


def restart(ld: Landing, svc: Services, units: "list[str]") -> "list[str]":
    """Restart each unit, wait LAND_SETTLE_S (3), and answer the ones not active."""
    for u in units:
        try:
            svc.restart(u)
        except Exception:   # a manager that fails is judged by is_active below, as `|| true` did
            pass
    try:
        settle = float(ld.env.get("LAND_SETTLE_S", "3"))
    except ValueError:
        settle = 3.0
    ld.sleep(settle)
    return [u for u in units if not svc.is_active(u)]


def revert_landing(ld: Landing, wt: Path, new: str, why: str) -> "str | None":
    """Revert `new` (the landed commit only) as a PR: in the card's worktree, detached on origin/main, the revert is committed,
    shipped and squash-merged, the branch checked out again (also on failure). The short id of the revert on origin, None when
    it did not get there (nothing is left committed anywhere)."""
    w = ld.git_of(wt)
    msg = f"Revert {ld.slug} landing ({flat(ld.commits)}): {why} (bin/land)"
    try:
        if not (w.ok("checkout", "-q", "--detach", "origin/main") and w.ok("revert", "--no-commit", new)
                and w.ok("commit", "-q", "-m", msg)):
            return None
        return ld.git.out("rev-parse", "--short", ship(ld, w.out("rev-parse", "HEAD"), msg))
    except Refused:
        return None
    finally:
        w.run("revert", "--abort")
        w.run("checkout", "-q", ld.slug)
