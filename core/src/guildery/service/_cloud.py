"""_cloud — a builder in Claude Code's cloud (proposal 2026-10-22-d3), the part of Sessions that is not a local run.

`open(..., cloud=True)` starts `claude --cloud` from the builder's worktree (its branch pushed), under a pty; the
record is `agent: claude-cloud`, `session` the cloud session's id, `cloud_url`, `branch`, `where: cloud`,
`cloud_open: true`, its `pid` the watcher's. The watcher (`watch`, run detached as `bin/guildery _cloudwatch`) reads
GitHub every CLOUD_POLL_S: the branch's open PR labelled pr:ready-for-review ends the record done (the PR taken out
of draft here: the cloud's GitHub proxy refuses GraphQL), then the worktree follows origin/<branch> and the review
starts as for a local builder; a comment starting BLOCKED on its issue (its PR without one) since the start ends it
done, its text the result; neither after CLOUD_TIMEOUT_S: failed.

A closed record may leave its cloud session alive (Security, 2026-10-22): at `stop` and at the timeout the governor
gets the URL to archive (`notice`), and the branch is not started again in the cloud until `archived`; a session
that reported its end holds nothing. A tell reaches it at once and holds the branch again.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional

from guildery.repository.agent_runner import CloudError
from guildery.repository.github import GithubError
from guildery.service._improve_cloud import ImproveCloud

if TYPE_CHECKING:   # the owner is a Sessions: this module is its private half
    from guildery.service.sessions import Sessions

_BLOCKED = re.compile(r"\s*BLOCKED")


class Cloud:
    def __init__(self, owner: "Sessions"):
        self._o = owner
        self._improve = ImproveCloud(owner)   # the Guildery's own improve-* (no issue, no PR, landed from the machine)

    # ------------------------------------------------------------------ starting

    def live(self, cwd: str) -> str:
        """`<record id[0:8]> <url>` of a cloud session that may still be working the branch checked out at `cwd`
        (a running record, or one that `stop`, the timeout or a lost watcher closed, or one a tell woke up again:
        cloud_open, until `archived`); "" when none."""
        o = self._o
        branch = o._git(cwd).read("branch", "--show-current")
        if not branch:
            return ""
        for r in o._records():
            if r.get("agent") == "claude-cloud" and r.get("cloud_open") is True and r.get("branch") == branch:
                return f"{r['id'][:8]} {r.get('cloud_url') or ''}"
        return ""

    def start(self, id: str) -> dict:
        """The record written: the session started from its cwd, the record completed, its watcher detached. A launch
        that started nothing ends the record failed (SessionError 1)."""
        o = self._o
        rec = o._record(id)
        branch = o._git(rec["cwd"]).read("branch", "--show-current")
        try:
            session, url = o._runner.cloud_launch(id, rec["cwd"], o._dir / f"{id}.prompt.md")
        except CloudError as e:
            lines = [l for l in (e.text.splitlines() + [e.why]) if l.strip()][-2:]
            o._mirror.ended(o._update(id, lambda r: r.update(status="failed", ended_at=o._now(), result=("cloud launch failed: " + " ".join(lines))[:400])))
            from guildery.service.sessions import SessionError
            raise SessionError(f"spawn of {rec['role']} failed: claude --cloud started no session ({o._logs}/{id}.err)", 1) from e

        def complete(r: dict) -> None:
            r["session"], r["cloud_url"], r["where"], r["cloud_open"], r["result"] = session, url, "cloud", True, f"En cloud : {url}"
            if branch:
                r["branch"] = branch
        o._update(id, complete)
        if ImproveCloud.is_improve(rec):
            self._improve.note_sync(id)
        try:
            pid = o._runner.watch_cloud(id)
        except CloudError as e:
            from guildery.service.sessions import SessionError
            raise SessionError(str(e), 1) from e
        return o._update(id, lambda r: r.update(pid=pid))

    # ------------------------------------------------------------------ an improve-* (_improve_cloud)

    def improve_wanted(self) -> bool:
        """operating/workers.json says `improve_where: cloud`."""
        return self._improve.wanted()

    def improve_prepare(self, role: str, prompt: str) -> tuple[str, str]:
        """(cwd, prompt) of a new improve-* started in the cloud: its worktree and branch made and pushed here."""
        return self._improve.prepare(role, prompt)

    def improve_where(self, value: str = "") -> str:
        """The value in force, `local` or `cloud`; `value` sets it (SessionError 2 for another)."""
        return self._improve.where(value)

    # ------------------------------------------------------------------ the Director's message

    def tell(self, rec: dict, message: str, sender: str = "director"):
        """Queued into the cloud session by Claude Code (which returns at once), whether a turn runs or not, under the header of
        its `sender` (Sessions' `_tell_header`); a copy in runtime/tell/<session>/sent/. The session works again and nobody
        watches its end: its branch is held."""
        from guildery.service.sessions import SessionError, Told, _tell_header
        o = self._o
        key = rec.get("session") or rec["id"]
        at = o._now()
        improve = ImproveCloud.is_improve(rec)
        front = self._improve.before_tell(rec) if improve else ""
        text = f"{_tell_header([sender], at)}\n{front}{message}\n"
        try:
            o._runner.cloud_send(key, text)
        except CloudError as e:
            raise SessionError(e.why, 1) from e
        o._update(rec["id"], lambda r: r.update(cloud_open=True))
        if improve:   # it works again and reports again: its end is watched again
            self._improve.resume_watch(rec)
        now = o._clock()
        stamp = now.strftime("%Y%m%dT%H%M%S") + f"{now.microsecond * 1000:09d}"
        o._store.write(o._tell / key / "sent" / f"{stamp}.md", f"---\nfrom: {sender}\nat: {at}\nto: {rec['id']}\n---\n{message}\n")
        return Told("queued", key)

    # ------------------------------------------------------------------ what a closed record may leave behind

    def notice(self, rec: dict, why: str) -> str:
        """One mail to the governor (who tells the Director now) and the same text, returned for the caller's
        stderr; "" when the cloud session is not open."""
        if rec.get("cloud_open") is not True:
            return ""
        o = self._o
        sid, url, branch = rec["id"][:8], rec.get("cloud_url") or "(URL inconnue)", rec.get("branch") or "?"
        text = (f"La session cloud de {rec.get('role')} ({sid}) reste ouverte : son enregistrement est fermé ({why}), pas la session, "
                f"qui peut encore pousser sa branche {branch} et écrire sur GitHub. Seul l'archivage la coupe : à archiver sur "
                f"claude.ai/code, {url}. Une fois archivée : `bin/guildery archived {sid}`. D'ici là, sa branche n'est pas relancée "
                f"(`bin/guildery tell {sid} -- …` pour continuer avec elle).")
        o._store.post(o._mail / "governor", "cloud",
                      text + "\nDis-le au Director maintenant (pas de reply_to) : le lien à archiver est ci-dessus.",
                      f"cloud-open-{sid}", headers={"at": o._now()})
        o._warn(text)
        return text

    def archived(self, id: str) -> None:
        """The Director archived the cloud session on claude.ai/code: its branch may be started again."""
        from guildery.service.sessions import SessionError
        o = self._o
        rid = o._resolve(id)
        if o._record(rid).get("agent") != "claude-cloud":
            raise SessionError(f"{rid} is not a cloud session", 2)
        o._update(rid, lambda r: r.update(cloud_open=False))

    # ------------------------------------------------------------------ the watcher

    def watch(self, id: str) -> None:
        """Until the session's end is read on GitHub (a gh error waits for the next poll); an improve-*'s, on origin."""
        o = self._o
        if ImproveCloud.is_improve(o._record(id)):
            return self._improve.watch(id)
        s = o._settings
        poll, timeout = s.number("CLOUD_POLL_S", 120), s.number("CLOUD_TIMEOUT_S", 21600)
        repo = s.get("PRODUCT_REPO")
        rec = o._record(id)
        t0 = datetime.fromisoformat(rec["started_at"]).timestamp()
        since = datetime.fromtimestamp(t0, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        branch = rec.get("branch") or ""
        issue = next((i[len("issue-"):] for i in (rec.get("scope") or {}).get("items") or [] if re.fullmatch(r"issue-[0-9]+", i)), "")
        status, result, ready = "", "", False
        while True:
            if o._record(id).get("status") != "running":
                return   # stopped meanwhile
            pr, draft, ready, blocked = "", False, False, ""
            if branch:
                try:
                    found = o._github.api(f"repos/{repo}/pulls?head={repo.split('/')[0]}:{branch}&state=open")
                    if isinstance(found, list) and found and isinstance(found[0], dict):
                        pr, draft = str(found[0].get("number")), found[0].get("draft") is True
                        ready = "pr:ready-for-review" in [l.get("name") for l in found[0].get("labels") or [] if isinstance(l, dict)]
                except GithubError:
                    pass
            on = issue or pr
            if on:
                try:
                    comments = o._github.api(f"repos/{repo}/issues/{on}/comments?since={since}&per_page=100")
                    hits = [c.get("body") for c in comments or [] if isinstance(c, dict) and _BLOCKED.match(c.get("body") or "")]
                    blocked = hits[-1] if hits else ""
                except GithubError:
                    pass
            if ready:
                status, result = "done", f"PR #{pr} prête (pr:ready-for-review)"
                if draft:
                    try:
                        o._github.ready(int(pr))
                    except GithubError:
                        result += ", encore en brouillon : gh pr ready a échoué"
                break
            if blocked:
                status, result = "done", blocked
                break
            if o._clock().timestamp() - t0 >= timeout:
                status = "failed"
                result = f"Aucune PR prête ni BLOCKED après {int(timeout // 60)} min : la session cloud continue peut-être, {rec.get('cloud_url') or ''}"
                break
            o._sleep(poll)

        def end(r: dict) -> None:
            if r.get("status") == "running":
                r["status"], r["ended_at"], r["result"] = status, o._now(), result[:2000]
                if status == "done":
                    r["cloud_open"] = False
        cur = o._update(id, end)
        o._mirror.ended(cur)
        if status == "failed" and cur.get("status") == "failed":
            self.notice(cur, f"délai de {int(timeout // 60)} min sans PR prête ni BLOCKED")
        if ready and cur.get("status") == "done":
            err = o._git(cur["cwd"]).follow(branch)
            if err:
                o._followups.log(f"review.auto: build {id[:8]} ({branch}): {err}: no review, left to bin/sweep")
            else:
                o._followups.auto_review(id)
