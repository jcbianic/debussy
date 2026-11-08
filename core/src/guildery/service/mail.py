"""`debussy mail send`: a markdown message from one agent to another (ADR 0013), ported from `bin/guildery send`.

Without a thread only the governor's mailbox is read (the tick's gate): any other is a message lost in silence, refused (2). With
one, an agent in a Director conversation (a cadrage: Product asks Tech): it goes through the inbox like his, `from:` the sender's
department, and bin/tick runs that agent's turn in the thread; refused (3) past THREAD_AGENT_MAX such messages since the Director's
last one. `gov-<id>`: the governor's permanent thread with department <id>, where only it writes, only to <id>, up to GOV_THREAD_MAX
a Paris day. The signer is found from the caller's session (`caller_session`): GUILDERY_SESSION_ID, else the nearest ancestor
process's (omp's eval kernel lacks it); « director » only from outside any session.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping, Optional

from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.mail_ops import Send

_ENV = re.compile(r"(^|\s)GUILDERY_SESSION_ID=(\S+)")


class MailError(Exception):
    """What stopped a send. `code` is the exit code: 2 invalid, 3 refused (the caller waits, does not retry)."""

    def __init__(self, reason: str, code: int = 2):
        super().__init__(reason)
        self.reason, self.code = reason, code


class Mail:
    """The messages of one home. `store`/`settings` read it; `environ` is the caller's (its session id); `clock` returns an aware
    datetime; `shell(argv)` gives (code, output) for the macOS fallback of `caller_session`."""

    def __init__(self, store: StateStore, settings: Settings, *, home: Path | str, environ: Mapping[str, str] | None = None,
                 clock: Optional[Callable[[], datetime]] = None, shell: Optional[Callable[[list], "tuple[int, str]"]] = None):
        self._store, self._settings, self._home = store, settings, Path(home)
        self._environ = environ if environ is not None else {}
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._shell = shell or _run_shell
        runtime = Path(settings.get("RUNTIME") or self._home / "runtime")
        self._dir = Path(settings.get("SESSIONS") or runtime / "sessions")
        self._mail = Path(settings.get("MAILBOXES") or runtime / "mailboxes")
        self._inbox = Path(settings.get("INBOX") or self._home / "bridge/inbox")

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None) -> "Mail":
        """The service on the real adapters: guildery.conf of the tree `code_root` (its GUILDERY_HOME the state)."""
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(code_root, env)
        state = Path(settings.get("GUILDERY_HOME") or code_root)
        return cls(StateStore(state), settings, home=state, environ=env)

    # ------------------------------------------------------------------ who

    def caller_session(self, ppid: int) -> str:
        """The session a send is made from: GUILDERY_SESSION_ID, else the nearest ancestor process's (omp's eval kernel
        lacks it); "" outside any session."""
        if self._environ.get("GUILDERY_SESSION_ID"):
            return self._environ["GUILDERY_SESSION_ID"]
        proc = Path("/proc")
        pid = ppid
        while pid > 1:
            if not proc.is_dir():   # no /proc (macOS): ps -E prints the environment after the command line
                code, out = self._shell(["ps", "-Eww", "-o", "command=", "-p", str(pid)])
                if code:
                    return ""
                if m := _ENV.search(out):
                    return m[2]
                code, out = self._shell(["ps", "-o", "ppid=", "-p", str(pid)])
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

    # ------------------------------------------------------------------ send

    def send(self, req: Send, *, ppid: int = 0, pid: int = 0) -> str:
        """The path written. MailError 2 (invalid: an agent nobody reads, an unknown one, yourself, the governor's thread) or 3
        (a thread past its cap)."""
        if req.thread:
            return self._send_thread(req, ppid, pid)
        if req.to != "governor":
            raise MailError(f"refused: nobody reads {req.to}'s mailbox — a department: send {req.to} --thread <its conversation or the "
                            f"subject's thread, e.g. proposal-<id>, scope-<x.y.z>>; a session: guildery tell <id> -- …", 2)
        now = self._clock()
        sid = self.caller_session(ppid)
        path = self._mail / req.to / f"{now.strftime('%Y%m%dT%H%M%S')}-{pid}.md"
        self._store.write(path, f"---\nfrom: {sid or 'director'}\nat: {self._now()}\n---\n{req.message}\n")
        return str(path)

    def _send_thread(self, req: Send, ppid: int, pid: int) -> str:
        to, thread, message = req.to, req.thread, req.message
        sid = self.caller_session(ppid)
        frm = sid or "director"
        rec = self._dir / f"{sid or 'none'}.json"
        if rec.is_file():
            r = self._store.read(rec) or {}
            frm = "governor" if r.get("role") == "governor" else ((r.get("scope") or {}).get("dept") or "?")
        if to not in self._departments():
            raise MailError(f"unknown agent: {to}", 2)
        if to == frm:
            raise MailError("refused: a message to yourself", 2)
        since, mx, window, cap = 0, int(self._settings.number("THREAD_AGENT_MAX", 6)), "since the Director's last one", "THREAD_AGENT_MAX"
        if thread.startswith("gov-"):
            if not (frm == "governor" and thread == f"gov-{to}"):
                raise MailError(f"refused: {thread} is the governor's thread with {thread[4:]}: only the governor writes there, to {thread[4:]}", 2)
            today = self._clock().astimezone(PARIS).replace(hour=0, minute=0, second=0, microsecond=0)
            since, mx = int(today.timestamp()), int(self._settings.number("GOV_THREAD_MAX", 12))
            window, cap = "today (Paris) since the Director's last one", "GOV_THREAD_MAX"
        inbox = self._inbox
        files = [f for pat in ("*.md", "processed/*.md", "to-*/*.md") for f in inbox.glob(pat) if f.is_file()
                 and f"thread: {thread}" in _lines(f)]
        n = 0
        for f in sorted(files, key=lambda f: f.stat().st_mtime):
            if int(f.stat().st_mtime) < since:
                continue
            text = f.read_text(errors="replace")
            fr = (self._store.frontmatter(text)[0].get("from") or "").split(" ")[0] if text.startswith("---") else ""
            n = 0 if (not fr or fr == "director") else n + 1
        if n >= mx:
            raise MailError(f"refused: {n} agent messages in {thread} {window} ({cap})", 3)
        stamp = self._clock().astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S")
        path = inbox / f"{stamp}-{frm}-to-{to}-{pid}.md"
        self._store.write(path, f"---\nfrom: {frm}\nto: {to}\nthread: {thread}\nchannel: console\nmessage_id: {stamp}-{frm}-{pid}\n"
                                f"at: {self._now()}\n---\n{message}\n")
        return str(path)

    def _now(self) -> str:
        return self._clock().isoformat(timespec="seconds")

    def _departments(self) -> frozenset:
        doc = self._store.read(self._settings.get("ROSTER")) if self._settings.get("ROSTER") else None
        depts = doc.get("departments") if isinstance(doc, dict) else None
        return frozenset(d["id"] for d in depts or [] if isinstance(d, dict) and d.get("id"))


def _lines(path: Path) -> list[str]:
    try:
        return path.read_text(errors="replace").splitlines()
    except OSError:
        return []


def _run_shell(argv: list) -> "tuple[int, str]":
    import subprocess
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return r.returncode, r.stdout
