"""_improve_cloud — an improve-<id> in Claude Code's cloud: the part of Cloud that is for the Guildery's own improvements.

Where it runs is a setting: `improve_where` in operating/workers.json (`cloud` or `local`, anything else local; the
console's Réglages › Concerts writes it). With `cloud`, `Sessions.open` sends every new improve-* there (a resume of a
local record stays local, a cloud record takes a `tell`); switching back is the same one setting, nothing else to undo.

What differs from a builder (_cloud.py), because an improvement has no issue and no PR, and lands from the machine:

  start    the worktree `.worktrees/improve-<id>` is made in the home from `main`, its branch pushed to origin (never
           `main`: the branch alone, which carries the home's commits not yet synced), the session started from it.
  report   the session says it is done by pushing the branch `report/improve-<id>`: one commit holding `report.md` (first
           line `done` or `BLOCKED: <why>`) and the proof it delivers (`improve-<id>.md`, `improve-<id>-*`), which
           `bridge/review/` cannot carry (git-ignored, and in the home). The watcher reads origin with git, no GitHub API.
  end      `done`: the proof copied to the home's bridge/review/, the worktree fast-forwarded to origin/improve-<id>
           (what `bin/land` takes), the record `done` (the tick lands it, as for a local run). `BLOCKED` or a branch that
           cannot follow origin: `failed`, its words in `result` (the governor's, as for a failed local run). Neither
           after CLOUD_TIMEOUT_S: `failed`, the session may still work, the governor gets the URL to archive.
  tell     a message reaches the session at once. `bin/land` rebases the branch in its worktree, so before a tell the
           rebased branch is pushed with a lease on the sha both sides last shared (never a bare force: a session that
           pushed since is not overwritten, the tell is refused) and the message says to reset on it. A record that had
           ended runs again, its watcher restarted.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from guildery.repository.git import GitError

if TYPE_CHECKING:
    from guildery.service.sessions import Sessions

TAIL = """

## En cloud (improve-<slug>)
This run's **Where: cloud**: you are in a Claude Code cloud session (your own VM), on a clone of the Guildery's repository,
on the branch `improve-<slug>` (`git switch improve-<slug>` if the session started on another one). `$GUILDERY_HOME`, its
runtime, the live services and `bin/land` do not exist here: what follows replaces every step above that names them
(the worktree in the home, the proof delivered in `<home>/bridge/review/`, landing).
- **Commit and push the branch**: `git push origin improve-<slug>`, one commit message line per change. Never push `main`,
  `release/*` or `auto/*` (a hook refuses), never a tag, never `--no-verify`, never another `core.hooksPath`.
- **Tests run here**, in this checkout: `bin/test --fast` from its root, and the smoke test AGENTS.md asks for (scripts run
  from a checkout resolve `GUILDERY_HOME` to it: an empty runtime, nothing live to reach). A change that touches `core/console2/`
  is built and judged by the landing, on the machine, not here.
- **You do not land.** The tick lands the branch from the machine once you have reported; do not try to merge it anywhere.
- **Report, once, as your last act**, when the branch is pushed (or when you cannot go on). Write `report.md`: its first line
  is `done`, or `BLOCKED: <the reason in one line>`, then what you changed and the checks you ran. If the card asks for a
  proof, `improve-<slug>.md` and its media `improve-<slug>-*` (what was run, what it showed, the test that covers the
  change) go with it. Then, from the repository's root:
```
repo=$PWD; out=$(mktemp -d); cp report.md improve-<slug>.md improve-<slug>-* "$out"/ 2>/dev/null
( cd "$out" && git init -q -b report/improve-<slug> && git config user.name "$(git -C "$repo" config user.name)" \\
  && git config user.email "$(git -C "$repo" config user.email)" && git add -A && git commit -qm "report improve-<slug>" \\
  && git push -q "$(git -C "$repo" remote get-url origin)" HEAD:refs/heads/report/improve-<slug> )
```
  Without that push the Guildery never learns you are done. After it, stop.
"""

REBASED = ("Your branch `improve-<slug>` was rebased by the landing: before anything else, run `git fetch origin && git reset "
           "--hard origin/improve-<slug>` (you hold no uncommitted work), then do what follows. When it is done, push the "
           "branch and report again, as your first instructions say.\n\n")


def _slug(role: str) -> str:
    return role.removeprefix("improve-")


class ImproveCloud:
    def __init__(self, owner: "Sessions"):
        self._o = owner

    @staticmethod
    def is_improve(rec_or_role) -> bool:
        role = rec_or_role if isinstance(rec_or_role, str) else (rec_or_role.get("role") or "")
        return role.startswith("improve-")

    # ------------------------------------------------------------------ the setting

    def _file(self) -> Path:
        o = self._o
        return Path(o._settings.get("WORKERS_FILE") or o._home / "operating/workers.json")

    def where(self, value: str = "") -> str:
        """`improve_where` of operating/workers.json: `cloud` or `local` (a missing file, key or any other value reads local).
        With `value`, it is written (every other key of the file kept: the pool, the builders' settings) and returned."""
        from guildery.service.sessions import SessionError
        o = self._o
        doc = o._store.read(self._file())
        doc = doc if isinstance(doc, dict) else {}
        if value:
            if value not in ("local", "cloud"):
                raise SessionError(f"improve_where: local or cloud, not « {value} »", 2)
            doc["improve_where"] = value
            o._store.write(self._file(), doc)
        return "cloud" if doc.get("improve_where") == "cloud" else "local"

    def wanted(self) -> bool:
        return self.where() == "cloud"

    # ------------------------------------------------------------------ starting

    def prepare(self, role: str, prompt: str) -> tuple[str, str]:
        """(cwd, prompt) of an improvement started in the cloud: its worktree in the home, its branch on origin, the
        prompt with the cloud's section. SessionError when the branch cannot be put on origin (nothing started)."""
        from guildery.service.sessions import SessionError
        o = self._o
        wt = o._home / ".worktrees" / role
        try:
            o._git(str(o._home)).worktree(wt, role, branch=True, base="main")
            inner = o._git(str(wt))
            why = inner.follow(role)
            if why and why.endswith("cannot fetch it from origin"):
                err = inner.push(role, role, expect=None)
                if err:
                    raise SessionError(f"{role} not launched in the cloud: its branch could not be pushed ({err})", 1)
            elif why:
                raise SessionError(f"{role} not launched in the cloud: {why}", 5)
        except GitError as e:
            raise SessionError(f"{role} not launched in the cloud: {e}", 1) from e
        return str(wt), prompt.rstrip("\n") + TAIL.replace("<slug>", _slug(role))

    def note_sync(self, id: str) -> None:
        """Once started: the sha of the branch both sides share, the lease of a later tell."""
        o = self._o
        rec = o._record(id)
        try:
            sha = o._git(rec["cwd"]).read("rev-parse", f"refs/heads/{rec['role']}")
        except GitError:
            return
        o._update(id, lambda r: r.update(branch_sync=sha))

    # ------------------------------------------------------------------ the Director's message

    def before_tell(self, rec: dict) -> str:
        """What goes in front of the message: when the landing rebased the branch here, it is pushed first (lease on the
        shared sha) and the session is told to reset on it. SessionError when the session pushed since, or on a git failure."""
        from guildery.service.sessions import SessionError
        o = self._o
        slug, g = rec["role"], o._git(rec["cwd"])
        try:
            g.fetch(slug)
            remote = g.read("rev-parse", f"refs/remotes/origin/{slug}")
            local = g.read("rev-parse", f"refs/heads/{slug}")
            if remote == local:
                return ""
            try:
                g.read("merge-base", "--is-ancestor", local, remote)
                return ""   # here is behind: the watcher's follow will bring it, nothing to push
            except GitError as e:
                if e.returncode != 1:
                    raise
            if remote != rec.get("branch_sync"):
                raise SessionError(f"{slug}: the cloud session pushed since the branch was rebased here, and the two diverged: "
                                   "not overwritten, nothing sent (rebase or reset the worktree by hand, then tell again)", 4)
            err = g.push(slug, slug, expect=remote)
            if err:
                raise SessionError(f"{slug}: the rebased branch could not be pushed ({err}): nothing sent", 1)
            o._update(rec["id"], lambda r: r.update(branch_sync=local))
        except GitError as e:
            raise SessionError(f"{slug}: cannot compare the branch with origin ({e}): nothing sent", 1) from e
        return REBASED.replace("<slug>", _slug(slug))

    def resume_watch(self, rec: dict) -> None:
        """A record that had ended runs again after a tell: its watcher is detached again, its timeout starts now."""
        from guildery.service.sessions import SessionError
        from guildery.repository.agent_runner import CloudError
        o = self._o
        if rec.get("status") == "running":
            return   # its watcher is still there
        def again(r: dict) -> None:
            r["status"], r["told_at"], r["cloud_open"] = "running", o._now(), True
            r["result"] = f"En cloud : {r.get('cloud_url')}"
            r.pop("ended_at", None)
        o._update(rec["id"], again)
        try:
            pid = o._runner.watch_cloud(rec["id"])
        except CloudError as e:
            raise SessionError(str(e), 1) from e
        o._update(rec["id"], lambda r: r.update(pid=pid))

    # ------------------------------------------------------------------ the watcher

    def watch(self, id: str) -> None:
        """Until the session's report is on origin (a git error waits for the next poll)."""
        o = self._o
        s = o._settings
        poll, timeout = s.number("CLOUD_POLL_S", 120), s.number("CLOUD_TIMEOUT_S", 21600)
        rec = o._record(id)
        slug = rec["role"]
        ref = f"report/{slug}"
        g = o._git(str(o._home))
        t0 = datetime.fromisoformat(rec.get("told_at") or rec["started_at"]).timestamp()
        status = result = sha = ""
        while True:
            cur = o._record(id)
            if cur.get("status") != "running":
                return   # stopped meanwhile
            try:
                words = g.read("ls-remote", "origin", f"refs/heads/{ref}").split()
            except GitError:
                words = []
            sha = words[0] if words else ""
            if sha and sha != cur.get("report_seen"):
                status, result = self._end(rec, g, ref, sha)
                break
            if o._clock().timestamp() - t0 >= timeout:
                status = "timeout"
                result = f"Aucun rapport {ref} après {int(timeout // 60)} min : la session cloud continue peut-être, {rec.get('cloud_url') or ''}"
                break
            o._sleep(poll)

        def end(r: dict) -> None:
            if r.get("status") == "running":
                r["status"], r["ended_at"], r["result"] = ("failed" if status == "timeout" else status), o._now(), result[:2000]
                if status != "timeout":
                    r["cloud_open"] = False   # it reported its end: it holds nothing
                if sha:
                    r["report_seen"] = sha
        cur = o._update(id, end)
        if status == "timeout" and cur.get("status") == "failed":
            o._cloud.notice(cur, f"délai de {int(timeout // 60)} min sans rapport {ref}")

    def _end(self, rec: dict, g, ref: str, sha: str) -> tuple[str, str]:
        """The report read, its proof copied home, the worktree brought to what the session pushed: (done|failed, words)."""
        o = self._o
        slug = rec["role"]
        try:
            g.fetch(f"+refs/heads/{ref}:refs/remotes/origin/{ref}")
            text = g.blob(f"origin/{ref}", "report.md").decode("utf-8", "replace").strip()
            names = g.read("ls-tree", "--name-only", f"origin/{ref}").splitlines()
        except GitError as e:
            return "failed", f"rapport {ref} illisible : {e}"
        first = next((l for l in text.splitlines() if l.strip()), "")
        if first.upper().startswith("BLOCKED"):
            self._drop(g, ref)
            return "failed", text
        proof = re.compile(re.escape(slug) + r"(-[A-Za-z0-9._-]+)?\.[A-Za-z0-9]+")
        review = o._home / "bridge/review"
        try:
            for name in names:
                if proof.fullmatch(name):
                    review.mkdir(parents=True, exist_ok=True)
                    (review / name).write_bytes(g.blob(f"origin/{ref}", name))
        except (GitError, OSError) as e:
            return "failed", f"preuve du rapport {ref} non copiée : {e}"
        err = o._git(rec["cwd"]).follow(slug)
        if err:
            return "failed", f"{err}: la branche cloud n'est pas rejointe ici, rien n'est atterri. Rapport : {text[:600]}"
        self._drop(g, ref)
        o._update(rec["id"], lambda r: r.update(branch_sync=self._head(rec)))
        return "done", text

    def _head(self, rec: dict) -> str:
        try:
            return self._o._git(rec["cwd"]).read("rev-parse", f"refs/heads/{rec['role']}")
        except GitError:
            return ""

    @staticmethod
    def _drop(g, ref: str) -> None:
        try:
            g.push("", ref, expect=None)   # best effort: the next report is a new branch, not a forced one
        except GitError:
            pass
