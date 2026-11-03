"""talk: the words between the Director and the agents.

One place for what bin/tick (steps 2 and 2b), bin/conversation, bin/notify's caller, bin/console
(`messages()`, `thread_index()`, `write_inbox`, `/api/message`) and the gateway's mail.py each did:

  post(text, to=, thread=, ...)   the Director writes: a message in bridge/inbox/ (what the console's
                                  `write_inbox` does), the id it got
  route()                         bridge/inbox/*.md -> bridge/inbox/to-<id>/ by the `to:` of the roster
                                  (the governor by default, or `committee`); a message with no thread joins
                                  its agent's current conversation, `/new` opens another
  flush()                         bridge/outbox/*.md oldest first: each reply stamped (the session, model,
                                  effort and context of the turn that wrote it), a department's answer to the
                                  governor copied to its mailbox, then out to the Channel (or filed)
  messages()                      every message of the conversations, oldest first
  overview()                      what the Décisions and Conversations tabs list: the open asks (with the
                                  reader's card), the conversations, who can be written to
  thread(id)                      one conversation, its messages

The files are bin/tick's and bin/console's, byte for byte in format: `bridge/inbox/**`,
`bridge/outbox/**` (a markdown message with a `key: value` frontmatter; `thread:` ties it to a
conversation), `bridge/conversations/<thread>.json` (the Director's settings and archive of one),
`bridge/asks.md` and `bridge/briefs/<key>.json|.redo`. bin/tick, bin/converse and bin/conversation keep
running on the same files until they are ported: nothing here asks them to change.

Not here: the agent's turn (bin/converse spawns it, a conversation turn is not a `Sessions.tell`, which
refuses one), the reader of an ask (bin/brief), and the answers to an ask or a card (the gateway's
commands write them with `post(meta=...)`). The channel is a port (`repository.channel.Channel`).
"""
from __future__ import annotations

import json
import os
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Optional

from guildery.repository.channel import Channel
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.sessions import Sessions

THREAD_RE = re.compile(r"[a-z]+-[\w.\-]{1,60}")
_STAMP_SUFFIX = re.compile(r"-\d{8}-\d{6}$")
_ASK_LINE = re.compile(r"^- \[( |x)\] (.*)$")
_OBJECTION_THREAD = re.compile(r"scope-.*|grill-[0-9].*")
_RELAY_REPLY_TO = re.compile(r"[0-9]{8}T[0-9]{6}-governor-")
BUILTIN_THREADS = {
    "scope": {"lead": "product", "holds": True}, "grill": {"lead": "product", "holds": True},
    "grill-topic": {"lead": "owner"}, "proposal": {"lead": "ops"}, "dept": {"lead": "owner"},
    "committee": {"lead": "committee"},
}


class TalkError(ValueError):
    """What stopped `post`, in the words the console shows the Director."""


@dataclass(frozen=True)
class Message:
    """A conversation message. `who`: director (inbox) | guildery (outbox, or an inbox message `from:` a
    department); `handled`: filed (processed/, sent/); `inbound`: it came through the inbox; `meta`: its
    frontmatter, whole. `as_dict()` is the dict bin/console's `messages()` returns."""
    file: str
    who: str
    handled: bool
    inbound: bool
    mtime: float
    at: str
    thread: str
    to: str
    sender: str
    body: str
    attachments: tuple
    meta: Mapping = field(repr=False, compare=False, default_factory=dict)
    path: str = field(repr=False, compare=False, default="")   # where the file is (the renderer of a thread reads its body there)

    def as_dict(self) -> dict:
        m = self.meta
        keys = ("message_id", "reply_to", "ask", "pr", "verdict", "proof", "grill", "topic", "question", "review", "finding",
                "scope", "covers", "proposal", "answer", "idea", "screen_context", "screen_context_drawer", "card_context",
                "release", "channel", "model", "context", "effort", "summary", "summarize", "departments")
        out: dict[str, Any] = {"file": self.file, "who": self.who, "handled": self.handled, "mtime": self.mtime,
                               "inbound": self.inbound, "at": self.at,
                               "via": m.get("via", "discord" if self.who == "director" else "")}
        out |= {k: m.get(k, "") for k in keys}
        out |= {"thread": self.thread, "to": self.to, "from": self.sender, "work": m.get("work", "").lower(),
                "deliverable": [x.strip() for x in m.get("deliverable", "").split(",") if x.strip()],
                "attachments": list(self.attachments), "body": self.body}
        return out


@dataclass(frozen=True)
class Routed:
    file: str
    to: str
    thread: str
    new: bool = False        # `/new` alone: a conversation opened, nothing sent to the agent


@dataclass(frozen=True)
class Delivery:
    file: str
    how: str                 # discord | console | off (Discord off: filed) | kept (the channel refused: tried again next time)


@dataclass(frozen=True)
class Flushed:
    deliveries: tuple
    relayed: tuple           # (department, thread) of each answer copied to the governor's mailbox
    objections: tuple        # (department, thread): a second voice contested Product's proposal; the caller wakes Product


@dataclass(frozen=True)
class Reply:
    at: str
    handled: bool
    text: str


@dataclass(frozen=True)
class Ask:
    key: str
    date: str
    question: str
    options: tuple           # ((key, label), ...)
    context: str
    raw: str
    reply: Optional[Reply]
    redo: bool               # the Director asked the reader to read it again
    brief: Optional[dict]    # the reader's card, as written


@dataclass(frozen=True)
class ThreadRow:
    id: str
    subject: str
    title: str
    agent: str
    to: str
    departments: str
    count: int
    started: str
    last: str
    turns: int
    running: bool
    answered: bool
    replied: bool
    archived: str
    archive_after_summary: bool
    cost: float
    model: str
    effort: str
    context_tokens: Optional[int]
    context_window: Optional[int]
    context_pct: Optional[int]
    summary: str


@dataclass(frozen=True)
class Recipient:
    id: str
    name: str


@dataclass(frozen=True)
class Overview:
    asks: tuple
    closed: tuple            # the last 8 closed asks (Ask without reply, card or redo), newest first
    threads: tuple           # ThreadRow, most recently active first
    recipients: tuple


@dataclass(frozen=True)
class Thread:
    id: str
    subject: str
    agent: str
    archived: bool
    messages: tuple          # Message, oldest first


class Talk:
    """The messages of one home. `store` reads and writes it, `settings` gives its paths and flags,
    `sessions` the turns of the conversations (read, never settled), `channel` where replies go (None:
    they are filed only), `push` an extra channel every outgoing reply is also given (bin/push),
    `clock` an aware datetime."""

    def __init__(self, store: StateStore, settings: Settings, sessions: Sessions, channel: Channel | None = None, *,
                 home: Path | str, push: Channel | None = None, clock: Callable[[], datetime] | None = None):
        self._store, self._settings, self._sessions = store, settings, sessions
        self._channel, self._push = channel, push
        self._home = Path(home)
        self._clock = clock or (lambda: datetime.now(PARIS))
        g = settings.get
        runtime = Path(g("RUNTIME") or self._home / "runtime")
        self._inbox = Path(g("INBOX") or self._home / "bridge/inbox")
        self._outbox = Path(g("OUTBOX") or self._home / "bridge/outbox")
        self._conv = Path(g("CONVERSATIONS") or self._home / "bridge/conversations")
        self._summaries = Path(g("SUMMARIES") or self._home / "memory/log/conversations")
        self._mail = Path(g("MAILBOXES") or runtime / "mailboxes")
        self._asks, self._briefs = self._home / "bridge/asks.md", self._home / "bridge/briefs"
        self._off = Path(g("DISCORD_OFF_FILE") or self._home / "operating/DISCORD_OFF")
        self._roster = Path(g("ROSTER") or self._home / "departments/roster.json")
        self._act: Optional[Callable[..., None]] = None   # the tick's dry run: acts reported, nothing written
        self._note: Callable[[str], None] = lambda text: None   # the tick's log lines

    @classmethod
    def open(cls, home: Path | str, environ: Mapping[str, str] | None = None, channel: Channel | None = None,
             push: Channel | None = None) -> "Talk":
        """The service on the real adapters: guildery.conf of `home` (the code), the files of the home it names
        (GUILDERY_HOME, the environment's first: the state), its sessions (read only: the agent
        runner is never started from here). `channel`/`push`: where replies go (none: filed only)."""
        from guildery.repository.agent_runner import ClaudeCli
        from guildery.service.ledger import Ledger
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(home, env)
        home = Path(settings.get("GUILDERY_HOME") or home)
        store = StateStore(home)
        try:
            prices = json.loads(settings.get("MODEL_PRICES") or "{}")
        except ValueError:
            prices = {}
        runner = ClaudeCli(settings.get("LOGS") or Path(home) / "runtime/logs", settings.get("CLAUDE_DIR") or Path.home() / ".claude",
                           prices if isinstance(prices, dict) else {})
        sessions = Sessions(store, settings, runner, Ledger(store, settings, home=home), home=home)
        return cls(store, settings, sessions, channel, home=home, push=push)

    # ------------------------------------------------------------------ post

    def post(self, text: str, *, to: str = "", thread: str = "", release: str = "", reply_to: str = "",
             meta: Mapping | None = None) -> str:
        """The Director writes (the console's `/api/message`): `bridge/inbox/<UTC stamp>-director.md`, from
        `director` via `console`, its `message_id` returned. `to`: a roster id (the governor by default; a
        cadrage or a grill is its lead's), `thread`: a conversation (every one but the governor's main chat
        stays in the console), `meta`: other frontmatter keys. TalkError: empty message, unknown recipient,
        invalid thread."""
        text = text.replace("\r", "").strip()[:4000]
        if not text:
            raise TalkError("message vide")
        to = " ".join(to.split())[:20] or "governor"
        if to not in {r.id for r in self._recipients()}:
            raise TalkError("destinataire inconnu")
        head: dict[str, Any] = {"to": to}
        if thread:
            if not THREAD_RE.fullmatch(thread):
                raise TalkError("fil invalide")
            head["thread"] = thread
            if to == "governor" and (lead := self._holder(_subject(thread))):
                head["to"] = lead
            if _subject(thread) != "dept-governor":
                head["channel"] = "console"
        if release:
            head["release"] = " ".join(release.split())[:40]
        if reply_to:
            head["in_reply_to"] = " ".join(reply_to.split())[:80]
        now = self._clock().astimezone(timezone.utc)
        stamp = now.strftime("%Y%m%dT%H%M%S")
        mid = f"console-{stamp}-{secrets.token_hex(2)}"
        top = {"from": "director", "via": "console", "to": "governor", "message_id": mid,
               "at": now.strftime("%Y-%m-%dT%H:%M:%SZ")} | head | dict(meta or {})
        body = "---\n" + "".join(f"{k}: {v}\n" for k, v in top.items() if v not in (None, "")) + "---\n" + text + "\n"
        final, i = self._inbox / f"{stamp}-director.md", 1
        while final.exists():
            final = self._inbox / f"{stamp}-{i}-director.md"
            i += 1
        self._store.write(final, body)
        return mid

    # ----------------------------------------------------------------- route

    def route(self, *, act: Optional[Callable[..., None]] = None, log: Optional[Callable[[str], None]] = None) -> list[Routed]:
        """bin/tick step 2: every `bridge/inbox/*.md` to `bridge/inbox/to-<id>/`. `to:` outside the roster
        (and `committee`) is the governor's. A Director message written on Discord turns Discord back on
        (the flag file goes). With no `thread:` it joins its agent's current conversation (`dept-<id>`);
        `/new` as its first word opens `dept-<id>-<Paris stamp>`, and alone it only opens it: the
        message is filed processed and a note goes to the outbox. `log(line)`: what the tick writes in its log for each
        message (`routed <file> → <to>`, `new conversation <thread>`, `discord back on: the Director wrote there`);
        `act(*words)`: a dry run, nothing is written, each act is given as the words bin/tick's `act` prints."""
        self._act, self._note = act, log or (lambda text: None)
        try:
            return self._route()
        finally:
            self._act, self._note = None, (lambda text: None)

    def _route(self) -> list[Routed]:
        ids = {r.id for r in self._recipients()} - {"governor"} | {"governor", "committee"}
        out = []
        for f in sorted(self._inbox.glob("*.md")):
            meta, body = self._parse(f)
            to = meta.get("to", "").replace('"', "").replace("'", "").replace("@", "")
            if to not in ids:
                to = "governor"
            if meta.get("via") == "discord" and self._off.exists():
                if self._act:
                    self._act("rm", "-f", self._off)
                else:
                    self._off.unlink(missing_ok=True)
                self._note("discord back on: the Director wrote there")
            thread, new = meta.get("thread", ""), False
            if to != "committee" and not thread:
                text = re.sub(r"^@[A-Za-z]+[ \t]+", "", body.lstrip("\n"), count=1)
                if re.match(r"/new([ \t\r\n]|$)", text):
                    thread = f"dept-{to}-{self._clock().astimezone(PARIS).strftime('%Y%m%d-%H%M%S')}"
                    self._fm_add(f, "thread", thread)
                    if not re.sub(r"^/new", "", text, count=1).strip():
                        self._opened(to, thread, meta.get("message_id", ""))
                        self._move(f, self._inbox / "processed")
                        self._note(f"new conversation {thread}")
                        out.append(Routed(f.name, to, thread, True))
                        continue
                else:
                    thread = self._current(f"dept-{to}")
                    self._fm_add(f, "thread", thread)
            self._move(f, self._inbox / f"to-{to}", mkdir=True)
            self._note(f"routed {f.name} → {to}")
            out.append(Routed(f.name, to, thread))
        return out

    # ----------------------------------------------------------------- flush

    def flush(self, *, act: Optional[Callable[..., None]] = None, log: Optional[Callable[[str], None]] = None,
              wake: Optional[Callable[[str, str, str], None]] = None) -> Flushed:
        """bin/tick step 2b: `bridge/outbox/*.md` oldest first (by mtime: the names are written by models).
        Each reply is stamped when it has no `model:` (`session`, `model`, `effort`, `context` of the turn of its
        author in its thread that started before the file), a reply without a thread joins the governor's
        current conversation, a department's answer to the governor goes to its mailbox once (`relayed:`),
        and then: a console thread (`channel: console`) is filed; so is every reply while Discord is off
        (flag file or module), after the push; else it is pushed, sent and filed (sent: the channel
        accepted it, else it stays for the next flush). `log(line)`: the tick's log lines (`relay: …`, `filed <file> (…)`,
        `sent <file>`); `act(*words)`: a dry run (nothing is written or sent, acts reported as in `route`); `wake(department,
        thread, session)`: called, once the reply is stamped, for each objection: the caller wakes Product."""
        self._act, self._note = act, log or (lambda text: None)
        try:
            return self._flush(wake)
        finally:
            self._act, self._note = None, (lambda text: None)

    def _flush(self, wake: Optional[Callable[[str, str, str], None]]) -> Flushed:
        ids = {r.id for r in self._recipients()}
        deliveries, relayed, objections = [], [], []
        files = sorted(self._outbox.glob("*.md"), key=lambda p: p.stat().st_mtime_ns)
        for f in files:
            if not f.exists():
                continue
            meta, _ = self._parse(f)
            thread = meta.get("thread", "")
            if not meta.get("model"):
                sid, model, ctx, effort = self._writer(thread, f.stat().st_mtime, meta.get("from", ""))
                if sid:
                    self._fm_add(f, "session", sid)
                    if model:
                        self._fm_add(f, "model", model)
                    if effort:
                        self._fm_add(f, "effort", effort)
                    if ctx and not meta.get("context"):
                        self._fm_add(f, "context", ctx)
                    author = meta.get("from", "")
                    if meta.get("objection") == "yes" and _OBJECTION_THREAD.fullmatch(thread) and author not in ("", "product", "governor", "guildery"):
                        objections.append((author, thread))
                        if wake:
                            wake(author, thread, sid)
            meta, body = self._parse(f)
            self._journal_summary(meta, f)
            if not thread:
                thread = self._current("dept-governor")
                self._fm_add(f, "thread", thread)
                meta, body = ({**meta, "thread": thread}, body) if self._act else self._parse(f)
            if (r := self._relay(f, meta, body, ids)):
                relayed.append(r)
            sent = self._outbox / "sent"
            raw = f.read_text(errors="replace")
            if re.search(r"^channel:[ \t]*console", raw, re.M):
                self._move(f, sent)
                self._note(f"filed {f.name} (console thread)")
                deliveries.append(Delivery(f.name, "console"))
                continue
            off = self._off.exists() or "discord" in self._settings.words("MODULES_OFF") or self._channel is None
            if self._act:   # a dry run: what would go out, nothing sent
                self._act("bin/push" if off else "bin/notify")
            elif self._push is not None:
                self._push.send(raw)
            if off:
                self._move(f, sent)
                self._note(f"filed {f.name} (discord off)")
                deliveries.append(Delivery(f.name, "off"))
            elif self._act or self._channel.send(raw):
                self._move(f, sent)
                self._note(f"sent {f.name}")
                deliveries.append(Delivery(f.name, "discord"))
            else:
                deliveries.append(Delivery(f.name, "kept"))
        return Flushed(tuple(deliveries), tuple(relayed), tuple(objections))

    # -------------------------------------------------------------- messages

    def messages(self) -> list[Message]:
        """Every conversation message, oldest first (by mtime): the Director's (inbox, processed, the boxes
        of the heads) and the Guildery's (outbox, sent). A message with no `thread:` belongs to the main
        chat `dept-governor`; an inbox message `from:` a department (one asking another in a thread)
        is the Guildery's."""
        boxes = [(self._inbox, "director", False), (self._inbox / "processed", "director", True),
                 (self._outbox, "guildery", False), (self._outbox / "sent", "guildery", True)]
        boxes += [(d, "director", False) for d in sorted(self._inbox.glob("to-*"))]
        out = []
        for d, who, handled in boxes:
            if not d.is_dir():
                continue
            for p in d.glob("*.md"):
                try:
                    mtime = p.stat().st_mtime
                except OSError:
                    continue
                meta, body = self._parse(p)
                inbound = who == "director"
                w = "guildery" if inbound and meta.get("from", "director") != "director" else who
                at = _ts(meta["at"]) if meta.get("at") else None
                out.append(Message(
                    p.name, w, handled, inbound, mtime, _iso(at.timestamp() if at else mtime),
                    meta.get("thread", "") or "dept-governor", meta.get("to", ""), meta.get("from", ""), body.strip(),
                    tuple(a.strip() for a in meta.get("attachments", "").split(",") if a.strip()), meta, str(p)))
        out.sort(key=lambda m: m.mtime)
        return out

    # -------------------------------------------------------------- overview

    def overview(self) -> Overview:
        """The open asks (with the reader's card and the Director's reply, once he sent one), the last
        closed ones, the conversations (most recently active first: `thread_index` of bin/console) and
        who can be written to."""
        msgs = self.messages()
        parsed = self._parse_asks()
        answered: dict[str, Reply] = {}
        for m in msgs:
            if m.meta.get("ask"):
                answered[m.meta["ask"]] = Reply(m.at, m.handled, m.body)
        asks = tuple(Ask(a["key"], a["date"], a["question"], tuple((o["key"], o["label"]) for o in a["options"]), a["context"],
                         a["raw"], answered.get(a["key"]), (self._briefs / f"{a['key']}.redo").exists(), self._card(a["key"]))
                     for a in parsed["open"])
        closed = tuple(Ask(a["key"], a["date"], a["question"], (), a["context"], a["raw"], None, False, None) for a in parsed["closed"])
        return Overview(asks, closed, self._threads(msgs), tuple(self._recipients()))

    def thread(self, id: str) -> Thread | None:
        """The messages of one conversation, oldest first; None for a malformed id or a thread with no
        message."""
        if not re.fullmatch(r"[a-z][a-z0-9]*-[\w.\-]{1,70}", id):
            return None
        msgs = tuple(m for m in self.messages() if m.thread == id)
        if not msgs:
            return None
        return Thread(id, _subject(id), self._agent(_subject(id), msgs[0].to), bool(self._settings_of(id).get("archived")), msgs)

    # -------------------------------------------------------------- internal

    def _parse(self, p: Path) -> tuple[dict, str]:
        try:
            return StateStore.frontmatter(p.read_text(errors="replace"))
        except OSError:
            return {}, ""

    def _fm_add(self, p: Path, key: str, value: str) -> None:
        """bin/tick's fm_add: a frontmatter line right after the opening `---` (the frontmatter itself when
        missing), the file's mtime kept: it orders conversations."""
        if self._act:
            self._act("fm_add", p, key, value)
            return
        st = p.stat()
        text = p.read_text(errors="replace")
        first, nl, rest = text.partition("\n")
        text = f"{first}\n{key}: {value}\n{rest}" if re.fullmatch(r"---[ \t]*", first) else f"---\n{key}: {value}\n---\n{text}"
        self._store.write(p, text)
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))

    def _move(self, p: Path, folder: Path, mkdir: bool = False) -> None:
        if self._act:
            if mkdir:
                self._act("mkdir", "-p", folder)
            self._act("mv", p, f"{folder}/")
            return
        folder.mkdir(parents=True, exist_ok=True)
        os.replace(p, folder / p.name)

    def _put(self, path: Path, doc: Any, **kw) -> None:
        """Write a file (a dry run only says so)."""
        if self._act:
            self._act("write", path)
        else:
            self._store.write(path, doc, **kw)

    def _recipients(self) -> list[Recipient]:
        out = [Recipient("governor", "Maestro")]
        doc = self._store.read(self._roster)
        for r in (doc or {}).get("departments", []) if isinstance(doc, dict) else []:
            if isinstance(r, dict) and isinstance(r.get("id"), str) and r["id"] != "governor":
                out.append(Recipient(r["id"], str(r.get("name") or r.get("label") or r["id"])))
        return out

    def _opened(self, to: str, thread: str, message_id: str) -> None:
        name = next((r.name for r in self._recipients() if r.id == to), "")
        stamp = self._clock().astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S")
        self._put(self._outbox / f"{stamp}-new-{to}.md",
                  f"---\nfrom: guildery\nthread: {thread}\nreply_to: {message_id}\nping: false\n---\n"
                          f"Nouvelle conversation avec {name} (modèle {self._settings.get('MODEL_default')}) : elle repart de zéro.\n")

    # bin/conversation --current: the latest conversation of a subject with activity, archived ones skipped.
    def _current(self, subject: str) -> str:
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
            th = self._parse(p)[0].get("thread", "")
            if th and pat.fullmatch(th) and not self._archived(th):
                return th
        return f"{subject}-{self._clock().astimezone(PARIS).strftime('%Y%m%d-%H%M%S')}" if self._archived(subject) else subject

    def _settings_of(self, thread: str) -> dict:
        doc = self._store.read(self._conv / f"{thread}.json")
        return doc if isinstance(doc, dict) else {}

    def _archived(self, thread: str) -> bool:
        st = self._settings_of(thread)
        return bool(st.get("archived") or st.get("deleted"))

    # bin/tick writer(): the session that wrote a reply.
    def _writer(self, thread: str, mtime: float, author: str) -> tuple[str, str, str, str]:
        role = "governor" if author == "governor" else "" if author in ("", "guildery", "director", "committee") else f"dept-{author}"
        limit = datetime.fromtimestamp(mtime, timezone.utc)
        best = None
        for s in self._sessions.list(settle=False):
            r = s.raw
            if not (r.get("thread") is None and r.get("role") == "governor" if thread == "" else r.get("thread") == thread):
                continue
            if role and r.get("role") != role:
                continue
            started = _ts(s.started_at)
            if started is None or started > limit:
                continue
            if best is None or started > best[0]:
                best = (started, s)
        if best is None:
            return "", "", "", ""
        s = best[1]
        r = s.raw
        ctx = ""
        if (r.get("context_window") or 0) > 0 and s.status != "running":
            ctx = str((r.get("context_tokens") or 0) * 100 // r["context_window"])
        return s.id, str(r.get("model_id") or r.get("model") or ""), ctx, str(r.get("effort") or "")

    def _journal_summary(self, meta: dict, f: Path) -> None:
        s = meta.get("summary", "")
        if not s or not (self._home / s).is_file():
            return
        now = self._clock().astimezone(PARIS)
        day = self._home / "memory/journal" / f"{now.strftime('%Y-%m-%d')}.md"
        old = day.read_text(errors="replace") if day.exists() else ""
        self._put(day, old + f"\n## {now.strftime('%H:%M')} (Paris {now.strftime('%m-%d')}) — résumé de conversation\n"
                                     f"{meta.get('from', '')} · `{meta.get('thread', '')}` : {s}\n")
        st = self._settings_of(meta.get("thread", ""))
        if st.get("archive_after_summary"):   # « Résumer et archiver »: archived once the summary exists
            st["archived"] = now.isoformat(timespec="seconds")
            del st["archive_after_summary"]
            if self._act:
                self._act("write", f"{self._conv / meta['thread']}.json.tmp")
                self._act("mv", f"{self._conv / meta['thread']}.json.tmp", self._conv / f"{meta['thread']}.json")
            else:
                self._store.write(self._conv / f"{meta['thread']}.json", st, indent=None)

    def _relay(self, f: Path, meta: dict, body: str, ids: set) -> tuple | None:
        """A department's answer to the governor goes to its mailbox (it wakes its ops run), once."""
        of, th = meta.get("from", ""), meta.get("thread", "")
        if of in ("", "governor", "committee") or of not in ids or meta.get("relayed"):
            return None
        if not (th.startswith("gov-") or meta.get("to") == "governor" or _RELAY_REPLY_TO.match(meta.get("reply_to", ""))):
            return None
        now = self._clock()
        stamp = now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S")
        self._put(self._mail / "governor" / f"{stamp}-answer-{f.name}",
                  f"---\nfrom: {of}\nthread: {th}\nreply: bridge/outbox/sent/{f.name}\nat: {now.isoformat(timespec='seconds')}\n---\n"
                          f"[@{of}] réponse dans `{th}` :\n\n{body}{'' if body.endswith(chr(10)) or not body else chr(10)}")
        self._fm_add(f, "relayed", "governor")
        self._note(f"relay: {of}'s answer in {th} → governor")
        return of, th

    # --- conversations (bin/console thread_index) and who leads them (operating/workflows.json)

    def _threads_conf(self) -> dict:
        doc = self._settings.operating("workflows")
        t = doc.get("threads") if isinstance(doc, dict) and doc.get("version") == 1 else None
        ok = isinstance(t, dict) and all(isinstance(k, dict) and isinstance(k.get("lead"), str) and k["lead"]
                                         and isinstance(k.get("holds", False), bool) for k in t.values())
        return t if ok else BUILTIN_THREADS

    def _lead(self, subject: str) -> str:
        conf = self._threads_conf()
        p = max((p for p in conf if subject.startswith(p + "-")), key=len, default="")
        lead = conf.get(p, {}).get("lead") or "governor"
        if lead != "owner":
            return lead
        return "governor" if p == "grill-topic" else subject[len(p) + 1:]

    def _holder(self, subject: str) -> str:
        conf = self._threads_conf()
        p = max((p for p in conf if subject.startswith(p + "-")), key=len, default="")
        return self._lead(subject) if conf.get(p, {}).get("holds") else ""

    def _agent(self, subject: str, to: str = "") -> str:
        return self._holder(subject) or to or self._lead(subject)

    def _threads(self, msgs: list[Message]) -> tuple:
        idx: dict[str, dict] = {}
        for i, m in enumerate(msgs):
            t = idx.setdefault(m.thread, {"id": m.thread, "subject": _subject(m.thread), "to": "", "departments": "",
                                          "count": 0, "started": m.at, "title": "", "replied": False})
            t["count"] += 1
            t["last"], t["_i"] = m.at, i
            t["_model"] = m.who == "guildery" and not m.inbound
            t["replied"] = t["replied"] or t["_model"]
            if m.who == "director":
                t["to"] = t["to"] or m.to
                t["departments"] = t["departments"] or m.meta.get("departments", "")
                t["title"] = t["title"] or re.sub(r"[*#>_`]", "", m.body).strip().split("\n")[0][:90]
        turns: dict[str, list] = {}
        for s in self._sessions.list(settle=False):   # newest first
            if s.thread:
                turns.setdefault(s.thread, []).append(s)
        out = []
        for t in sorted(idx.values(), key=lambda t: t["_i"], reverse=True):
            model_last = t["_model"]
            ts = turns.get(t["id"], [])
            running = any(s.running for s in ts)
            done = next((s for s in ts if not s.running and s.raw.get("context_window")), None)
            st = self._settings_of(t["id"])
            window = done.raw["context_window"] if done else None
            tokens = (done.raw.get("context_tokens") or 0) if done else None
            out.append(ThreadRow(
                t["id"], t["subject"], t["title"], self._agent(t["subject"], t["to"]), t["to"], t["departments"], t["count"],
                t["started"], t["last"], len(ts), running, bool(model_last and not running), t["replied"],
                st.get("archived", "") or "", bool(st.get("archive_after_summary")),
                round(sum(s.cost_usd or 0 for s in ts), 2), (ts[0].raw.get("model_id") or ts[0].model) if ts else "",
                (ts[0].raw.get("effort") or "") if ts else "", tokens, window,
                int(tokens * 100 / window) if done else None,
                f"memory/log/conversations/{t['id']}.md" if (self._summaries / f"{t['id']}.md").exists() else ""))
        return tuple(out)

    # --- asks (bin/lib/asks.py)

    def _card(self, key: str) -> dict | None:
        b = self._store.read(self._briefs / f"{key}.json")
        return b if isinstance(b, dict) and b.get("key") == key else None

    def _parse_asks(self) -> dict:
        """asks.md entries: `- [ ] <date> <question> — options: A) … / B) … — context: …`, indented lines
        continuing them. The key is bin/lib/asks.py's `ask_key` (the first 90 characters, sha1)."""
        import hashlib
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


def _subject(thread: str) -> str:
    return _STAMP_SUFFIX.sub("", thread)


def _ts(s: Any) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=PARIS)
    except ValueError:
        return None


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).astimezone(PARIS).isoformat(timespec="seconds")
