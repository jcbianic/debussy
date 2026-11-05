"""_followups — what happens when a session's run ends, and the control plane's internal verbs.

`Followups.ended(record)` is what bin/guildery's `_finish` did after it had written the record: the context warning to
the Director (a conversation turn past CONTEXT_WARN_PCT of its window, once), the governor's mail when a conversation
turn was cut at its cap, the messages that waited for it (delivered as one resume), the tick's follow-up for a governor,
a department head or the committee (the Director is waiting on the reply), and the review of a builder that ended done
in a worktree of bin/build.

`Control` is what the detached supervisor of a run, and the operator, call by name (bin/guildery `_finish`, `_watch`,
`_cloudwatch`, `archived`, `send`): the verbs of Sessions that are not the ones its callers use. Sessions builds it
(`sessions.control`); this module is the private half of Sessions, it reaches into it.
"""
from __future__ import annotations

import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Optional

from guildery.repository.github import GithubError
from guildery.repository.state_store import PARIS

if TYPE_CHECKING:
    from guildery.service.sessions import Sessions, Told

_REVIEW = re.compile(r"\s*#*\s*Guildery review", re.I)
_THREAD = re.compile(r"[a-z]+-[A-Za-z0-9._-]{1,60}")
_ENV = re.compile(r"(^|\s)GUILDERY_SESSION_ID=(\S+)")
REVIEW_LOCK_WAIT_S = 120


def run_shell(argv: list, env: Optional[dict] = None) -> "tuple[int, str]":
    """A command of the Guildery (bin/tick, bin/pr-review, ps): (exit code, stdout + stderr); (127, "") when it cannot run."""
    try:
        p = subprocess.run(argv, capture_output=True, text=True, stdin=subprocess.DEVNULL, env=env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except OSError:
        return 127, ""


class Followups:
    def __init__(self, owner: "Sessions"):
        self._o = owner

    def log(self, text: str) -> None:
        """One line in runtime/logs/tick.log (the review of a builder says what it did there)."""
        o = self._o
        o._logs.mkdir(parents=True, exist_ok=True)
        with open(o._logs / "tick.log", "a", encoding="utf-8") as f:
            f.write(f"{o._clock().isoformat(timespec='seconds')} {text}\n")

    def ended(self, rec: dict) -> None:
        """After a run's record was written."""
        o = self._o
        role, thread = rec.get("role") or "", rec.get("thread") or ""
        if thread:
            self.warn_context(rec, thread)
            if role == "governor":
                try:
                    self.cut_turn(rec, thread)
                except OSError:
                    pass
        o._deliver(rec)
        # The Director is waiting on the reply (governor, a department head, a committee): post or file it now,
        # not at the next 15-min tick (and pick up messages that arrived while it ran).
        if role == "governor" or role.startswith("dept-") or role == "committee":
            o._shell([str(o._code / "bin/tick"), "--followup"])
        if (role == "build" or role.startswith("build-")) and o._record(rec["id"]).get("status") == "done":
            self.auto_review(rec["id"])

    # ------------------------------------------------------------------ the Director's conversation

    def warn_context(self, rec: dict, thread: str) -> None:
        """Past CONTEXT_WARN_PCT of the model's window, tell the Director once, in the conversation itself."""
        o = self._o
        rec = o._record(rec["id"])
        ctx, win = rec.get("context_tokens") or 0, rec.get("context_window") or 0
        if not isinstance(win, (int, float)) or win <= 0:
            return
        pct = int(ctx * 100 // win)
        warn_pct = int(o._settings.number("CONTEXT_WARN_PCT", 50))
        prev = 0
        frm = rec.get("resumed_from")
        if frm and o._file(frm).is_file():
            p = o._record(frm)
            if (p.get("context_window") or 0) > 0:
                prev = int((p.get("context_tokens") or 0) * 100 // p["context_window"])
        if not (pct >= warn_pct and prev < warn_pct):
            return
        model = rec.get("model_id") or rec.get("model")
        # Same channel as the conversation: a console thread stays in the console.
        files = [f for f in (o._inbox / "processed").glob("*.md") if f"thread: {thread}" in _lines(f)]
        newest = max(files, key=lambda f: f.stat().st_mtime, default=None)
        console = newest is not None and any(re.match(r"channel:\s*console", l) for l in _lines(newest))
        tail = ("Démarre une nouvelle conversation (＋ Nouvelle conversation)." if console
                else "Démarre une nouvelle conversation : ＋ dans la console, ou écris `/new` ici.")
        body = (f"⚠️ Cette conversation remplit {pct} % du contexte de {model} ({int(ctx) // 1000}k sur {int(win) // 1000}k tokens) : "
                f"chaque réponse relit tout cet historique, elle devient plus lente et plus chère. {tail}")
        headers = {"thread": thread, "channel": "console" if console else "", "ping": "false", "context": pct}
        o._store.post(o._outbox, "guildery", body, "context-warning", headers=headers)

    def cut_turn(self, rec: dict, thread: str) -> None:
        """A governor conversation turn stopped by its cap: its messages stay in bridge/inbox/to-governor/, in the
        tick's seen list, so no turn takes them again; one mail hands the reply it owes to the next ops run
        (governor.md § Ops runs). None once it filed them (its reply came first)."""
        o = self._o
        rec = o._record(rec["id"])
        if rec.get("budget_exceeded") in (None, False):
            return
        box = o._inbox / "to-governor"
        msgs = sorted((f for f in box.glob("*.md") if f"thread: {thread}" in _lines(f)), key=lambda f: f.stat().st_mtime) if box.is_dir() else []
        if not msgs:
            return
        from guildery.service.sessions import _usd
        lines = [f"Tour de conversation du gouverneur coupé à son plafond, ses messages pas encore rangés : session {rec['id']}"
                 f" ({_usd(rec['budget_exceeded'])} sur {_usd(rec.get('budget_usd') or 0)}), fil `{thread}`. Sa réponse est due, sauf si elle est"
                 " déjà dans bridge/outbox/ (governor.md § Ops runs). Ses messages, encore dans la boîte :"]
        for m in msgs:
            meta, _ = o._store.frontmatter(m.read_text(errors="replace"))
            console = any(re.match(r"channel:\s*console", l) for l in _lines(m))
            lines.append(f"- `{m.relative_to(o._home) if m.is_relative_to(o._home) else m}` "
                         f"(message_id: {meta.get('message_id') or '?'}{', channel: console' if console else ''})")
        o._store.post(o._mail / "governor", "budget", "\n".join(lines), f"turn-cut-{rec['id'][:8]}", headers={"at": o._now()})

    # ------------------------------------------------------------------ the review of a builder

    def auto_review(self, id: str) -> None:
        """A builder that ended done in a worktree of bin/build: its open PR onto release/* gets `bin/pr-review` now,
        not after the next sweep pass and a governor wake. Only when no Guildery review is newer than the PR's last
        commit, no session runs in the worktree, fewer than DRIVE_MAX_WORKERS chantiers run and the machine keeps up.
        Anything else (no PR, cap full, gh error, spawn refused) starts nothing: bin/sweep and the governor stay the
        fallback. tick.log says what it did; a start is also a review.auto event."""
        o = self._o
        rec = o._record(id)
        root = o._settings.get("INKLYNE_DIR").rstrip("/") + "/.claude/worktrees/"
        wt = (rec.get("cwd") or "").rstrip("/")
        if not wt.startswith(root) or len(wt) <= len(root):
            return
        branch = wt[len(root):]

        def note(text: str) -> None:
            self.log(f"review.auto: build {id[:8]} ({branch}): {text}")
        deadline = o._clock().timestamp() + REVIEW_LOCK_WAIT_S
        while True:   # one check at a time: two builders ending together don't both take the last slot
            with o._store.lock(o._runtime / "auto-review.lock", wait=False) as held:
                if held:
                    self._review(rec, id, wt, branch, note)
                    return
            if o._clock().timestamp() >= deadline:
                note("lock busy, left to bin/sweep")
                return
            o._sleep(1)

    def _review(self, rec: dict, id: str, wt: str, branch: str, note: Callable[[str], None]) -> None:
        o = self._o
        workers = sum(1 for r in o._records() if r.get("status") == "running" and r.get("worker") is True)
        cap = o._queue.pool().max_workers
        if workers >= cap:
            return note(f"cap full ({workers}/{cap} chantiers), left to bin/sweep")
        sat = o._queue.saturation()
        if sat:
            return note(f"machine saturée ({sat}), left to bin/sweep")
        try:
            prs = o._github.prs(head=branch, state="open", fields="number,baseRefName")
        except GithubError:
            return note("gh pr list failed, left to bin/sweep")
        pr = next((p["number"] for p in prs if str(p.get("baseRefName") or "").startswith("release/")), None)
        if pr is None:
            return note("no open PR onto release/*")
        try:
            view = o._github.pr(pr, "commits,comments")
        except GithubError:
            return note(f"gh pr view {pr} failed, left to bin/sweep")
        commits = (view or {}).get("commits") or []
        commit_at = (commits[-1].get("committedDate") if commits else "") or ""
        if not commit_at:
            return note(f"PR #{pr} has no commit")
        reviews = [c.get("createdAt") for c in (view or {}).get("comments") or [] if _REVIEW.match(c.get("body") or "")]
        review_at = reviews[-1] if reviews else ""
        if review_at and _epoch(review_at) >= _epoch(commit_at):
            return note(f"PR #{pr} already reviewed since its last commit")
        busy = ", ".join(f"{r.get('role')} {r['id'][:8]}" for r in o._records() if r.get("status") == "running"
                         and (r.get("role") == f"review-{pr}" or (r.get("cwd") or "").rstrip("/") == wt))
        if busy:
            return note(f"PR #{pr}: {busy} running in the worktree")
        code, out = o._shell([str(o._code / "bin/pr-review"), str(pr)])
        lines = out.strip().splitlines() or [""]
        if code:
            return note(f"bin/pr-review {pr} refused, left to bin/sweep: {lines[-1]}")
        sid = lines[-1]
        note(f"PR #{pr} unreviewed since {commit_at}: bin/pr-review {pr} → review-{pr} {sid[:8]}")
        o._store.log("review.auto", pr=pr, branch=branch, build=id, session=sid, commit_at=commit_at)


class Control:
    """The internal verbs of bin/guildery."""

    def __init__(self, owner: "Sessions"):
        self._o = owner

    def finish(self, id: str, rc: int, runner_pid: int = 0) -> None:
        """`_finish`: called by the run's supervisor when claude has exited, with its own pid. What the session left
        running is stopped first, its place in the pool freed (before the followups), then the record is settled
        (cost, turns, tokens, result, `budget_exceeded`, context) and `Followups.ended` runs. A stopped record is left."""
        o = self._o
        if runner_pid:
            self.reap(id, runner_pid)
            o._queue.pool_release(runner_pid)
        rec = o._record(id)
        if rec.get("status") == "stopped":
            return
        o._settle(rec, o._runner.events(o._ref(rec)), rc)

    def reap(self, id: str, runner_pid: int) -> list:
        """`_reap`: what the session left running is stopped, one session.reaped event per process killed."""
        o = self._o
        role = (o._record(id).get("role") or "") if o._file(id).is_file() else ""
        killed = o._runner.reap(id, runner_pid)
        for k in killed:
            o._store.log("session.reaped", id=id[:8], session=id, role=role, pid=k["pid"], cmd=k["cmd"], signal=k["signal"])
        return killed

    def watch(self, id: str, pid: int) -> None:
        """`_watch`, run next to claude by its supervisor: while process `pid` lives, learn the session and its
        transcript once known (every second until then, every 10 s after) and alert the governor once past the
        record's alert_usd; the run goes on."""
        o = self._o
        while o._alive(pid):
            rec = o._record(id)
            if rec.get("status") == "running":
                try:
                    rec = o._watch(rec, o._runner.events(o._ref(rec)))
                except Exception:   # the watcher keeps watching the run
                    pass
            o._sleep(10 if rec.get("transcript") else 1)

    def drain(self, *, dry: bool, usage_rc: Callable[[], int], spawn: Callable[[list], "tuple[int, str]"],
              say: Callable[[str], None], sleep: Callable[[float], None] = time.sleep) -> None:
        """`bin/spawn-drain`: start the oldest chantier waiting in runtime/spawn-queue/, if it may (see `_spawn_queue._drain`).
        `usage_rc`: `usage check`; `spawn(argv)`: `guildery spawn <argv>` (exit code, output); `say`: the dry run's lines."""
        o = self._o
        o._queue.drain(dry=dry, usage_rc=usage_rc, spawn=spawn, github=o._github, repo=o._settings.get("INKLYNE_REPO"),
                       say=say, sleep=sleep)

    def compact(self, mode: str, day: str = "", *, run: Callable[[list], "tuple[int, str]"], stdout: Callable[[list], "tuple[int, str]"],
                spawn: Callable[[list], "tuple[int, str]"], out: Callable[[str], None], err: Callable[[str], None]) -> int:
        """`bin/compact daily|weekly|production [day]` (see `_compact`): the event log flushed, the purges, then the review's
        session started through `spawn` (`guildery spawn`'s arguments). `run`: a command with its stdout and stderr kept;
        `stdout`: one with its stdout alone. Returns bin/compact's exit code."""
        from guildery.service._compact import Compact
        o = self._o
        return Compact(store=o._store, settings=o._settings, github=o._github, git=o._git, home=o._code, state=o._home,
                       clock=o._clock, run=run, stdout=stdout, spawn=spawn, out=out, err=err).run(mode, day)

    def stderr_tail(self, id: str, lines: int = 50) -> str:
        """The last lines of the run's stderr file (`guildery logs`); "" when it is empty or absent."""
        try:
            return "\n".join((self._o._logs / f"{id}.err").read_text(errors="replace").splitlines()[-lines:])
        except OSError:
            return ""

    def cloudwatch(self, id: str) -> None:
        o = self._o
        o._cloud.watch(id)

    def improve_where(self, value: str = "") -> str:
        """Where a new improve-* runs, `local` or `cloud` (operating/workers.json improve_where; `value` sets it): the
        sessions already started stay where they are. SessionError 2 for another value."""
        return self._o._cloud.improve_where(value)

    def card_mode(self, value: str = "") -> str:
        """How a new idea of the Guildery's board is run, `classic` or `orchestrated` (operating/workers.json card_mode: orchestrated
        when absent or anything but "classic", unless operating/prompts/orchestrator.md is not installed, then classic: what the board
        says too; `value` sets it, every other key kept). SessionError 2 for another value."""
        from guildery.domain.card_log import MODES, ORCHESTRATOR, board_mode
        from guildery.service.sessions import SessionError
        o = self._o
        path = Path(o._settings.get("WORKERS_FILE") or o._home / "operating/workers.json")
        doc = o._store.read(path)
        doc = doc if isinstance(doc, dict) else {}
        if value:
            if value not in MODES:
                raise SessionError(f"card_mode: {' or '.join(MODES)}, not « {value} »", 2)
            doc["card_mode"] = value
            o._store.write(path, doc)
        return board_mode(doc.get("card_mode"), (o._home / ORCHESTRATOR).is_file())

    def deliver(self, id: str) -> "Told":
        """What waits in runtime/tell/<session> for session `id` (a run of it, any) is delivered now as one resume, as the end of a
        run does: the tick's way to unstick a queue that no run's end will serve (a message queued while the resume was refused).
        `Told('queued')` when nothing waits or a run of it goes. SessionError as `tell` (1 no such run, 3 refused: the messages stay)."""
        o = self._o
        rid = o._resolve(id)
        key = o._record(rid).get("session") or rid
        with o._store.lock(o._tell / f"{key}.lock"):
            return o._deliver_locked(key)

    def archived(self, id: str) -> str:
        """The full id of the record archived."""
        o = self._o
        rid = o._resolve(id)
        o._cloud.archived(rid)
        return rid

    # ------------------------------------------------------------------ messages

    def caller_session(self, ppid: int) -> str:
        """The session a send is made from: GUILDERY_SESSION_ID, else the nearest ancestor process's (omp's eval kernel
        lacks it); "" outside any session."""
        o = self._o
        if o._environ.get("GUILDERY_SESSION_ID"):
            return o._environ["GUILDERY_SESSION_ID"]
        proc = Path("/proc")
        pid = ppid
        while pid > 1:
            if not proc.is_dir():   # no /proc (macOS): ps -E prints the environment after the command line
                code, out = o._shell(["ps", "-Eww", "-o", "command=", "-p", str(pid)])
                if code:
                    return ""
                if m := _ENV.search(out):
                    return m[2]
                code, out = o._shell(["ps", "-o", "ppid=", "-p", str(pid)])
                pid = int(out.strip()) if code == 0 and out.strip().isdigit() else 0
                continue
            try:
                env = (proc / str(pid) / "environ").read_bytes().split(b"\0")
            except OSError:
                return ""
            for kv in env:
                if kv.startswith(b"GUILDERY_SESSION_ID=") and len(kv) > 20:
                    return kv[20:].decode(errors="replace")
            try:
                status = (proc / str(pid) / "status").read_text()
            except OSError:
                return ""
            pid = next((int(l.split()[1]) for l in status.splitlines() if l.startswith("PPid:")), 0)
        return ""

    def send(self, to: str, message: str, *, thread: str = "", ppid: int = 0, pid: int = 0) -> str:
        """`send`: a markdown message. Without a thread only the governor's mailbox is read (the tick's gate): any
        other is a message lost in silence, refused (SessionError 2). With one, an agent in a Director conversation
        (a cadrage: Product asks Tech): it goes through the inbox like his, `from:` the sender's department, and
        bin/tick runs that agent's turn in the thread; refused past THREAD_AGENT_MAX such messages since the
        Director's last one. gov-<id>: the governor's permanent thread with department <id>, where only it writes,
        only to <id>, up to GOV_THREAD_MAX a Paris day. The path written."""
        from guildery.service.sessions import SessionError
        o = self._o
        if thread:
            return self._send_thread(to, thread, message, ppid, pid)
        if to != "governor":
            raise SessionError(f"refused: nobody reads {to}'s mailbox — a department: send {to} --thread <its conversation or the "
                               f"subject's thread, e.g. proposal-<id>, scope-<x.y.z>>; a session: guildery tell <id> -- …", 2)
        now = o._clock()
        sid = self.caller_session(ppid)
        path = o._mail / to / f"{now.strftime('%Y%m%dT%H%M%S')}-{pid}.md"
        o._store.write(path, f"---\nfrom: {sid or 'director'}\nat: {o._now()}\n---\n{message}\n")
        return str(path)

    def _send_thread(self, to: str, thread: str, message: str, ppid: int, pid: int) -> str:
        from guildery.service.sessions import SessionError
        o = self._o
        sid = self.caller_session(ppid)
        frm = sid or "director"
        rec = o._dir / f"{sid or 'none'}.json"
        if rec.is_file():
            r = o._store.read(rec) or {}
            frm = "governor" if r.get("role") == "governor" else ((r.get("scope") or {}).get("dept") or "?")
        if to not in o._departments():
            raise SessionError(f"unknown agent: {to}", 2)
        if to == frm:
            raise SessionError("refused: a message to yourself", 2)
        if not _THREAD.fullmatch(thread):
            raise SessionError(f"invalid thread: {thread}", 2)
        if not message:
            raise SessionError("empty message", 2)
        since, mx, window, cap = 0, int(o._settings.number("THREAD_AGENT_MAX", 6)), "since the Director's last one", "THREAD_AGENT_MAX"
        if thread.startswith("gov-"):
            if not (frm == "governor" and thread == f"gov-{to}"):
                raise SessionError(f"refused: {thread} is the governor's thread with {thread[4:]}: only the governor writes there, to {thread[4:]}", 2)
            today = o._clock().astimezone(PARIS).replace(hour=0, minute=0, second=0, microsecond=0)
            since, mx = int(today.timestamp()), int(o._settings.number("GOV_THREAD_MAX", 12))
            window, cap = "today (Paris) since the Director's last one", "GOV_THREAD_MAX"
        inbox = o._inbox
        files = [f for pat in ("*.md", "processed/*.md", "to-*/*.md") for f in inbox.glob(pat) if f.is_file()
                 and f"thread: {thread}" in _lines(f)]
        n = 0
        for f in sorted(files, key=lambda f: f.stat().st_mtime):
            if int(f.stat().st_mtime) < since:
                continue
            text = f.read_text(errors="replace")
            fr = (o._store.frontmatter(text)[0].get("from") or "").split(" ")[0] if text.startswith("---") else ""
            n = 0 if (not fr or fr == "director") else n + 1
        if n >= mx:
            raise SessionError(f"refused: {n} agent messages in {thread} {window} ({cap})", 3)
        stamp = o._clock().astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S")
        path = inbox / f"{stamp}-{frm}-to-{to}-{pid}.md"
        o._store.write(path, f"---\nfrom: {frm}\nto: {to}\nthread: {thread}\nchannel: console\nmessage_id: {stamp}-{frm}-{pid}\n"
                             f"at: {o._now()}\n---\n{message}\n")
        return str(path)


def _lines(path: Path) -> list[str]:
    try:
        return path.read_text(errors="replace").splitlines()
    except OSError:
        return []


def _epoch(text: str) -> float:
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0
