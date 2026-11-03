"""_tick_release — steps 5a' and 5b of the heartbeat: the release train and the live stacks (private to `heartbeat`).

The steps of a release run as sessions (Director 2026-10-02), each asked for from the console and each a chantier (it waits for
a free slot): its grill (bin/grill), its review once every PR is integrated (bin/release-review), its mise au carré before
shipping (bin/straighten), its post-mortem once merged into main (bin/postmortem), and from Revue to Livraison bin/release-watch.
They stay commands of their own: the tick runs `bin/<id> scan`, in the order of operating/pipeline.json `release_steps`
(`release_model.next_steps`; a file absent or not of that form: the default list), and one that is missing or unknown is a log
line, the others still run. Before the drive, so a freed slot goes to what he asked for first.

`sync` is the tick's own (improve 2026-10-04-d38): main's fixes reach the open releases without waiting for their mise au carré.
An open release (origin's release/<v>, not merged into main by a merged PR or by ancestry with its milestone closed, not
archived) that origin/main isn't an ancestor of gets bridge/straighten/<v>.request with first line `sync`, once per head of main
(runtime/sync/<v>.main); `straighten scan` runs it by script. Not while straighten-<v> or sync-<v> runs or a request waits. An
auto lot follows main the same way once its PR auto/<lot> → main (label auto) is open: key auto-<lot>. A release en pause
(operating/RELEASE_OFF/<v>) gets no step.

  release-steps  5a'  the train's steps, in order
  stacks         5b   bin/stack refresh: redeploy the live stacks whose release branch moved, drop the merged ones. Module `stacks`
"""
from __future__ import annotations

import json
import re



from guildery.domain.release_model import next_steps
from guildery.repository.git import GitError
from guildery.service._tick_pass import Pass, Ports


def release_steps(p: Pass, x: Ports) -> None:
    if p.var("no_build"):
        p.step("5a' release steps: skipped (operating/NO_BUILD)")
        return p.log("build off: release-step scans skipped (operating/NO_BUILD)")
    base = p.settings.get("DELIVERY_BASE")
    if base:
        return p.step(f"5a' release steps: skipped (delivery mode: DELIVERY_BASE={base}, no release train)")
    try:
        docs = json.loads((p.home / "operating/pipeline.json").read_text())
    except (OSError, ValueError):
        docs = None
    steps = next_steps(docs)
    off_dir = p.home / "operating/RELEASE_OFF"
    off = " ".join(sorted(f.name for f in off_dir.iterdir() if f.is_file())) if off_dir.is_dir() else ""
    p.step(f"5a' release steps: {' '.join(steps) or 'none'}" + (f" (en pause, no step: {off})" if off else ""))
    if not steps:
        p.log("no release steps (operating/pipeline.json)")
    for sid in steps:
        if sid == "sync":
            try:
                rc = _sync(p, x)
            except Exception:
                rc = 1
            if rc:
                p.log(f"sync step failed rc={rc}")
        elif sid in ("grill", "release-review", "straighten", "release-watch", "postmortem"):
            script = p.bin / sid
            if not (script.is_file() and script.stat().st_mode & 0o111):
                p.log(f"release step {sid}: no script bin/{sid}, skipped (operating/pipeline.json)")
            elif sid == "release-watch" and not p.module_on("release-watch"):
                p.log("no release-watch: module off (MODULES_OFF)")
            elif p.dry:
                p.act(script, "scan")
            else:
                code, out = x.run([str(script), "scan"], None)
                if out:
                    p.append_log(out)
                if code:
                    p.log(f"{sid} scan failed rc={code}")
        else:
            p.log(f"unknown release step '{sid}', skipped (operating/pipeline.json)")


def _anc(g, a: str, b: str) -> bool:
    """`git merge-base --is-ancestor a b`."""
    try:
        g.read("merge-base", "--is-ancestor", a, b)
        return True
    except GitError:
        return False


def _sync(p: Pass, x: Ports) -> int:
    if p.dry:
        p.step("5a' sync: non évalué : dépend de gh (git fetch, gh)")
        return 0
    home, g, gh = p.home, x.inklyne, x.github
    sync_dir = p.runtime / "sync"
    p.mkdir(sync_dir, home / "bridge/straighten")
    try:
        g.fetch("main", "+refs/heads/release/*:refs/remotes/origin/release/*", "+refs/heads/auto/*:refs/remotes/origin/auto/*", prune=True)
        main = g.read("rev-parse", "-q", "--verify", "refs/remotes/origin/main")
    except GitError:
        return 1
    roles = [s.role for s in x.sessions.list(settle=False, status="running")]
    repo = p.settings.get("INKLYNE_REPO")
    try:
        open_ms = {m.get("title") for m in gh.api(f"repos/{repo}/milestones?state=open&per_page=100") or []}
    except Exception:
        open_ms = set()

    def settled(v: str) -> bool:
        return (sync_dir / f"{v}.main").exists() and (sync_dir / f"{v}.main").read_text().rstrip("\n") == main

    def busy(v: str) -> bool:
        return f"straighten-{v}" in roles or f"sync-{v}" in roles

    try:
        refs = g.read("for-each-ref", "--format=%(refname)", "refs/remotes/origin/release/").split("\n")
    except GitError:
        refs = []
    for ref in filter(None, refs):
        v = ref.removeprefix("refs/remotes/origin/release/")
        req = home / "bridge/straighten" / f"{v}.request"
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", v) or (home / "operating/RELEASE_OFF" / v).exists() or settled(v):
            continue
        if _anc(g, main, ref):   # up to date
            continue
        # Ancestry means merged only once its milestone is closed: a release just cut, nothing merged into it yet, sits behind
        # main too and must follow it.
        if _anc(g, ref, main) and v not in open_ms:
            continue
        if (home / "bridge/archives" / f"{v}.release.json").exists() or busy(v) or req.exists():
            continue
        # Squash merges leave no ancestry (bin/stack open_releases): a merged PR to main settles this head of main; gh
        # unavailable, next tick.
        try:
            merged = gh.prs(base="main", head=f"release/{v}", state="merged", fields="number", limit=30)
        except Exception:
            continue
        if merged:
            p.write(sync_dir / f"{v}.main", main + "\n")
            continue
        p.write(req, "sync\n")
        p.write(sync_dir / f"{v}.main", main + "\n")
        p.log(f"sync: release/{v} behind main {main[:8]}, requested")
    try:
        lots = [pr.get("headRefName", "") for pr in gh.prs(base="main", state="open", label="auto", fields="headRefName", limit=50)]
    except Exception:
        return 1
    for br in lots:
        m = re.fullmatch(r"auto/([0-9]{4}-[0-9]{2}-[0-9]{2}(-[0-9]+)?)", br)
        if not m:
            continue
        v, ref = f"auto-{m[1]}", f"refs/remotes/origin/{br}"
        req = home / "bridge/straighten" / f"{v}.request"
        try:
            g.read("rev-parse", "-q", "--verify", ref)
        except GitError:
            continue
        if (home / "operating/RELEASE_OFF" / v).exists() or settled(v) or _anc(g, main, ref) or busy(v) or req.exists():
            continue
        p.write(req, "sync\n")
        p.write(sync_dir / f"{v}.main", main + "\n")
        p.log(f"sync: {br} behind main {main[:8]}, requested")
    return 0


def stacks(p: Pass, x: Ports) -> None:
    if not p.module_on("stacks"):
        p.step("5b stacks: module off")
        return p.log("no stacks: module off (MODULES_OFF)")
    p.step("5b stacks: module on")
    if p.dry:
        return p.act(p.bin / "stack", "refresh")
    r = x.stacks()
    if r.out:
        p.out.write(r.out)
    if r.err:
        p.append_log(r.err)
    if r.code:
        p.log(f"stack refresh failed rc={r.code}")



