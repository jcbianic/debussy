"""_threads: what `Talk`, `Converse` and `Publication` read of the conversations, once (private to the service layer).

The latest conversation of a subject, the settings of a thread (archived or not), the entries of `bridge/asks.md`, the
brief card of an ask, the way a mailbox file is read, and the wiring of the real adapters both services start from. None
of them reaches into another's private attributes: they share this.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping

from guildery.domain.session_ledger import Caller, Run, SessionEntry
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.sessions import Sessions

_ASK_LINE = re.compile(r"^- \[( |x)\] (.*)$")


def read_message(p: Path) -> tuple[dict, str]:
    """(frontmatter, body) of a mailbox file; ({}, "") when it cannot be read."""
    try:
        return StateStore.frontmatter(p.read_text(errors="replace"))
    except OSError:
        return {}, ""


def real_parts(home: Path | str, environ: Mapping[str, str] | None = None, *, readonly: bool = True,
               caller: Caller | None = None, warn: Callable[[str], None] = lambda text: None) -> tuple[StateStore, Settings, Sessions, Path]:
    """(store, settings, sessions, home) on the real adapters: guildery.conf of `home`, the home it names (GUILDERY_HOME, the
    environment's first: the state), its sessions (`Sessions.for_tree`; `readonly`: a reader's, the default)."""
    env = dict(os.environ if environ is None else environ)
    settings = Settings.load(home, env)
    sessions = Sessions.for_tree(home, env, readonly=readonly, caller=caller, warn=warn)
    home = Path(settings.get("GUILDERY_HOME") or home)
    return StateStore(home), settings, sessions, home


@dataclass(frozen=True)
class Turn:
    """One run of a conversation, with the session that carries it (a session `<role>@<thread>` has one run per turn)."""
    entry: SessionEntry
    run: Run

    @property
    def running(self) -> bool:
        return self.run.status in ("starting", "running")


def turns_of(sessions: Sessions, *, thread: str | None = None, role: str = "") -> list[Turn]:
    """The runs of the conversation sessions, newest first. `thread` a thread id: that thread's; "" (with `role`): the sessions of
    that role with no thread; None: every thread's (the sessions with a thread)."""
    out = []
    for v in sessions.list(role=role, thread=thread or "").sessions:
        if (thread is None and not v.entry.thread) or (thread == "" and v.entry.thread):
            continue
        out.extend(Turn(v.entry, r) for r in sessions.get(v.entry.id).runs)
    return sorted(out, key=lambda t: (t.run.started_at, t.run.id), reverse=True)


class Threads:
    """The conversation files of one home: `store` reads them, `settings` gives their folders, `clock` an aware datetime."""

    def __init__(self, store: StateStore, settings: Settings, *, home: Path | str, clock: Callable[[], datetime] | None = None):
        self._store = store
        home = Path(home)
        g = settings.get
        self._inbox = Path(g("INBOX") or home / "bridge/inbox")
        self._outbox = Path(g("OUTBOX") or home / "bridge/outbox")
        self._conv = Path(g("CONVERSATIONS") or home / "bridge/conversations")
        self._asks, self._briefs = home / "bridge/asks.md", home / "bridge/briefs"
        self._clock = clock or (lambda: datetime.now(PARIS))

    # bin/conversation --current: the latest conversation of a subject with activity, archived ones skipped.
    def current(self, subject: str) -> str:
        boxes = [self._inbox / "processed", self._outbox / "sent", self._outbox, self._inbox, *sorted(self._inbox.glob("to-*"))]
        files = []
        for d in boxes:
            for p in d.glob("*.md") if d.is_dir() else ():
                try:
                    files.append((p.stat().st_mtime_ns, str(p), p))
                except OSError:
                    pass
        pat = re.compile(rf"{re.escape(subject)}(-[0-9]{{8}}-[0-9]{{6}})?")
        for _, _, p in sorted(files, reverse=True):
            th = read_message(p)[0].get("thread", "")
            if th and pat.fullmatch(th) and not self.archived(th):
                return th
        return f"{subject}-{self._clock().astimezone(PARIS).strftime('%Y%m%d-%H%M%S')}" if self.archived(subject) else subject

    def settings_of(self, thread: str) -> dict:
        doc = self._store.read(self._conv / f"{thread}.json")
        return doc if isinstance(doc, dict) else {}

    def archived(self, thread: str) -> bool:
        st = self.settings_of(thread)
        return bool(st.get("archived") or st.get("deleted"))

    def card(self, key: str) -> dict | None:
        b = self._store.read(self._briefs / f"{key}.json")
        return b if isinstance(b, dict) and b.get("key") == key else None

    def parse_asks(self) -> dict:
        """asks.md entries: `- [ ] <date> <question> — options: A) … / B) … — context: …`, indented lines
        continuing them. The key is bin/lib/asks.py's `ask_key` (the first 90 characters, sha1)."""
        entries, cur = [], None
        for line in self._store.read(self._asks).splitlines():
            m = _ASK_LINE.match(line)
            if m:
                cur = {"done": m.group(1) == "x", "first": m.group(2).strip(), "lines": [m.group(2)]}
                entries.append(cur)
            elif cur and (line.startswith("  ") or not line.strip()):
                cur["lines"].append(line.strip())
            else:
                cur = None
        out: dict[str, list] = {"open": [], "closed": []}
        for e in entries:
            first = re.sub(r"\s+", " ", " ".join(x for x in e["lines"] if x).strip())
            date = first[:10] if re.match(r"\d{4}-\d{2}-\d{2}", first) else ""
            question, _, tail = first[len(date):].strip().partition(" — options:")
            options_s, _, context = tail.partition(" — context:")
            options = []
            if options_s.strip():
                for part in re.split(r"\s+/\s+(?=[A-D](?:\)|\s|$))", options_s.strip()):
                    m = re.match(r"([A-D])\)?\s*[:\-—]?\s*(.*)", part.strip(), re.S)
                    if m:
                        options.append({"key": m.group(1), "label": m.group(2).strip(" .") or m.group(1)})
            core = re.sub(r"\s*\(answered[^)]*\)", "", e["first"])
            out["closed" if e["done"] else "open"].append({
                "key": hashlib.sha1(core[:90].encode()).hexdigest()[:10], "date": date, "question": question.strip(),
                "options": options, "context": context.strip(), "raw": first})
        out["closed"] = out["closed"][-8:][::-1]
        return out
