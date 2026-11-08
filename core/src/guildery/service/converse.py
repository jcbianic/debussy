"""converse: the conversation turns of the agents, and what they read.

One place for bin/conversation, bin/converse, bin/committee and bin/brief:

  current(subject)                    the conversation of a subject to write in (`conversation --current`)
  history(thread, last=, since=, agent=)
                                      a conversation as the prompt of an agent reads it, oldest first
                                      (`conversation --thread`); `since`: only what was posted after that
                                      epoch, `agent`'s own posts cut short
  pending()                           the agent mail waiting for the governor's ops run, in full
  turn(agent, thread)                 one turn of a Director conversation: the prompt (the session `<role>@<thread>` resumed
                                      while it is light and recent), then `Sessions.tell`
  committee(convocation)              a steering committee the Director convened: the chair's prompt, then tell
  brief(key="")                       the Director's reader on the open asks without a card (`brief scan`), or one

The files are the ones bin/tick and `Talk` write (bridge/inbox/to-<agent>/, outbox, conversations/, the session
ledger); `Talk` reads them, this decides what an agent is told. The agent itself is reached through
`Sessions.tell` in-process (ADR 0013): a turn is `tell("<role>@<thread>", prompt, start=Start(...), fresh=...)`.
`say(line)` is where a warning goes (stderr). Reads of `Talk` that are not its verbs (`_current`, the asks) are the friend's: same package.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from guildery.domain import layout
from guildery.domain.session_ledger import engine
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service import _converse as c
from guildery.service._threads import Threads, real_parts
from guildery.service._session_core import SessionError
from guildery.service.agent_ops import Start
from guildery.service.sessions import Sessions, View
from guildery.service.talk import Talk

PER_SCAN = 2        # readers started by one `brief scan`
MAX_TRIES = 2       # a failing reader is not relaunched forever


class ConverseError(Exception):
    """What stopped a command; `code` is its exit code."""

    def __init__(self, reason: str, code: int = 1):
        super().__init__(reason)
        self.reason, self.code = reason, code


@dataclass(frozen=True)
class Spawned:
    rc: int
    out: str = ""
    err: str = ""


@dataclass(frozen=True)
class Turn:
    """`spawned`: a session was told (`rc` 0, or the SessionError's exit code with its words in `err`; `out`: how it went);
    `prompt`: the file holding the text told; `resumed`: the session it continues; `why`: why it did not resume the previous one."""
    spawned: bool
    rc: int = 0
    out: str = ""
    err: str = ""
    prompt: str = ""
    resumed: str = ""
    why: str = ""


class Converse:
    def __init__(self, talk: Talk, store: StateStore, settings: Settings, sessions: Sessions, *, home: Path | str,
                 say: Callable[[str], None] | None = None, clock: Callable[[], datetime] | None = None, github=None, flow=None):
        self._talk, self._store, self._settings, self._sessions = talk, store, settings, sessions
        self._gh = github   # read only, for an unblock-card thread's excerpt (`_card`); None: the gh CLI, at first use
        self._flow = flow   # read only, a ProposalFlow for a board thread's frozen state (`_board`); None: the home's, at first use
        self._say = say or (lambda line: None)
        self._home = Path(home)
        self._clock = clock or (lambda: datetime.now(PARIS))
        g = settings.get
        self._runtime = Path(g("RUNTIME") or self._home / "runtime")
        self._inbox = Path(g("INBOX") or self._home / "bridge/inbox")
        self._mail = Path(g("MAILBOXES") or self._runtime / "mailboxes")
        self._conv = Path(g("CONVERSATIONS") or self._home / "bridge/conversations")
        self._summaries = Path(g("SUMMARIES") or self._home / "memory/log/conversations")
        self._roster = Path(g("ROSTER") or layout.where(self._home, "departments/roster.json"))
        self._instance = Path(g("INSTANCE_DIR") or self._home)
        self._tf = Threads(store, settings, home=self._home, clock=self._clock)

    @classmethod
    def open(cls, home: Path | str, spawn=None, environ: dict | None = None, say: Callable[[str], None] | None = None,
             readonly: bool = False) -> "Converse":
        """The service on the real adapters (`Talk.open`'s). `spawn` is the old CLI's runner, ignored (kept for the callers that
        still pass one); `readonly`: a reader (`conversation`), which tells nothing."""
        store, settings, sessions, home = real_parts(home, environ, readonly=readonly, caller=None if readonly else engine("converse"),
                                                     warn=say or (lambda line: None))
        return cls(Talk(store, settings, sessions, home=home), store, settings, sessions, home=home, say=say)

    # --------------------------------------------------------------- reading

    def current(self, subject: str) -> str:
        """The latest conversation of `subject` with activity, archived ones skipped; none left: a new one."""
        return self._tf.current(subject)

    def history(self, thread: str, *, last: int = 12, since: Optional[float] = None, agent: str = "") -> str:
        """The messages of `thread` already handled (replies, the Director's processed ones), oldest first, as text.
        Without `since`: the last `last`, each cut at 1500 characters. With it: those after that epoch, 4000
        characters each, but `agent`'s own posts at 400 with a line naming the file holding the rest (it wrote them)."""
        msgs = sorted((m for m in self._talk.messages() if m.thread == thread and not (m.inbound and not m.handled)),
                      key=lambda m: (m.mtime, m.path))
        out = []
        if since is None:
            for m in msgs[-last:] if last > 0 else []:
                out.append(c.render(m.path, m.mtime, "inbox" if m.inbound else "out", 1500, self._home))
        else:
            for m in (m for m in msgs if m.mtime > since):
                kind = "inbox" if m.inbound else "out"
                if agent and c.own(m.path, agent, m.inbound):
                    out.append(c.render(m.path, m.mtime, kind, 400, self._home, pointer=True))
                else:
                    out.append(c.render(m.path, m.mtime, kind, 4000, self._home))
        return "".join(out)

    def pending(self) -> str:
        """The governor's mailbox, each mail in full (4000 characters) under its path."""
        out = []
        for p in self._files(self._mail / "governor"):
            out.append(f"### {c.relative(p, self._home)}\n" + c.render(p, p.stat().st_mtime, "mailbox", 4000, self._home))
        return "".join(out)

    # ------------------------------------------------------------------ turn

    def turn(self, agent: str, thread: str) -> Turn:
        """One turn of `agent` on `thread` (the messages waiting in bridge/inbox/to-<agent>/ with that `thread:`).
        Nothing waiting: Turn(spawned=False). ConverseError 2: not in the roster."""
        g = self._settings.get
        row = next((d for d in self._departments() if d.get("id") == agent), None)
        if row is None:
            raise ConverseError(f"unknown agent: {agent}", 2)
        box = self._inbox / f"to-{agent}"
        waiting = sorted((p for p in box.glob("*.md") if p.is_file() and f"thread: {thread}" in p.read_text(errors="replace").split("\n")),
                         key=lambda p: (p.stat().st_mtime_ns, p.name))
        if not waiting:
            return Turn(False, out=f"nothing for {agent} in {thread}\n")
        if agent == "governor":
            role, budget, persona = "governor", g("SESSION_BUDGET_USD"), self._prompt("governor")
        else:
            role, budget, persona = f"dept-{agent}", g("DEPT_BUDGET_USD"), self._prompt("department")

        settings = self._read(self._conv / f"{thread}.json")
        subject = re.sub(r"-[0-9]{8}-[0-9]{6}$", "", thread)
        framing = agent == "ops" and subject.startswith("proposal-")
        defaults = {} if framing else (self._read(self._conv / "defaults.json").get(agent) or {})
        defaults = defaults if isinstance(defaults, dict) else {}
        mrole = c.pick(settings.get("model"), defaults.get("model"))
        effort = c.pick(settings.get("effort"), defaults.get("effort"))
        mrole = (mrole or "slow") if framing and not mrole else (mrole or "default")
        if framing and not effort:
            effort = "high"
        texts = [p.read_text(errors="replace") for p in waiting]
        summarize = any("summarize: true" in t.split("\n") for t in texts)
        history = 200 if summarize else 12
        if summarize:
            self._summaries.mkdir(parents=True, exist_ok=True)

        name = f"{role}@{thread}"
        prev, why = self._previous(name, thread, str(settings.get("deleted") or ""))
        now = self._clock()
        if prev:
            parts = [f"# Next turn of this conversation\nSame thread (`{thread}`), resumed: your earlier turns are above. Live state may have "
                     "moved since: check sources again before any status answer.\n", self._now(now), self._signals(agent)]
            ended = c.parse_time((prev.run.ended_at or prev.run.started_at) if prev.run else prev.entry.started_at)
            posted = self.history(thread, since=int(ended.timestamp()) if ended else 0, agent=agent).rstrip("\n")
            if posted:
                parts.append(f"\n## Posted in this conversation since your last turn\n\n{posted}\n")
        else:
            charter = self._instance / "departments" / agent / "charter.md"
            if not charter.is_file():
                charter = layout.where(self._home, f"departments/{agent}/charter.md")
            parts = [persona.read_text(errors="replace"), "\n", self._prompt("conversation").read_text(errors="replace"), self._now(now)]
            if agent != "governor":
                parts.append(f"\n## Your department\n```json\n{c.jq_pretty(row)}\n```\n")
            parts.append("\n## Charter\n" + charter.read_text(errors="replace") if charter.is_file()
                         else "\n(No charter written yet: departments/README.md is the reference.)\n")
            parts.append(self._signals(agent))
            rel = c.relative(box, self._home)
            parts.append(f"\n## This conversation\nThread `{thread}`, about {c.about(subject, agent, str(row.get('name', 'null')), g)}. "
                         f"You answer as `{agent}`; your inbox for it is `{rel}/`.\n")
            parts.append("\n## Conversation so far (oldest first, already answered)\n\n" + self.history(thread, last=history))
        if card := c.card_of(subject):
            parts.append(self._card(*card))
        elif board := c.board_of(subject):
            parts.append(self._board(thread, board))
        parts.append("\n## New messages to handle\n\n")
        for p, t in zip(waiting, texts):
            parts.append(f"### {c.relative(p, self._home)}\n{t}\n")
        if summarize:
            sd = c.relative(self._summaries, self._home)
            parts.append(f"\n## Summary requested\nThe Director asked for a summary of this whole conversation (the message with `summarize: true`). "
                         f"Write it to `{sd}/{thread}.md`, in French, factual, at most 400 words, from the conversation itself and the sources "
                         f"you checked in it:\n")
            parts.append(f"```\n# <what it was about> — {agent}, <first day> → <last day>\n## Décidé\n## Ouvert\n## Actions (qui, quoi)\n"
                         f"## Références (PR/issues, asks, fichiers)\n```\n")
            parts.append(f"Then reply in the thread as usual, with `summary: {sd}/{thread}.md` in the frontmatter and the gist in three lines.\n")
        prompt = self._runtime / f"converse-{agent}.prompt.md"
        self._write(prompt, "".join(parts))

        if why:
            self._say(f"converse {agent} {thread}: fresh session ({why})")
        # force: the Director is waiting on this answer. An existing session that is not resumed (heavy, old, a permanent thread,
        # no transcript) is opened again under its name: `fresh`.
        start = Start(role=role, thread=thread, dept=agent, force=True, model=mrole, effort=effort, budget=self._amount(budget))
        existing = self._view(name)
        live = existing is not None and not existing.entry.closed
        fresh = live and prev is None
        r = self._tell(name, prompt.read_text(), None if live and not fresh else start, fresh=fresh)
        return Turn(True, r.rc, r.out, r.err, str(prompt), prev.entry.id if prev else "", why)

    def _tell(self, name: str, text: str, start: Start | None, *, fresh: bool = False) -> Spawned:
        """`Sessions.tell`, its outcome as a `Spawned` (rc 0: `<outcome> <session> <run>`; else the refusal's code and words)."""
        try:
            t = self._sessions.tell(name, text, start=start, fresh=fresh)
        except SessionError as e:
            return Spawned(e.code, "", f"{e}\n")
        return Spawned(0, f"{t.outcome} {t.session} {t.run}\n")

    def _view(self, name: str) -> Optional[View]:
        try:
            return self._sessions.get(name)
        except SessionError:
            return None

    @staticmethod
    def _amount(v) -> Optional[float]:
        try:
            return float(v) if str(v or "").strip() else None
        except ValueError:
            return None

    # ------------------------------------------------------------- committee

    def committee(self, convocation: Path | str) -> Spawned:
        """Run the steering committee of a convocation (a file of bridge/inbox/to-committee/): `departments:` (ids,
        comma-separated, or `all`) and the topic. One chair session (slow) runs a subagent per department."""
        f = Path(convocation).resolve()
        text = f.read_text(errors="replace")
        depts = next((re.sub(r"^departments:[ \t]*", "", ln) for ln in text.split("\n") if ln.startswith("departments:")), "")
        rows = self._departments()
        if (depts or "all") == "all":
            ids = [d["id"] for d in rows if d.get("id") != "governor"]
        else:
            ids = [i for i in depts.replace(" ", "").split(",") if i]
        signals = self._read(self._runtime / "signals.json")
        parts = [self._prompt("committee").read_text(errors="replace"), c.now_section(self._clock(), self._settings, "", committee=True),
                 f"\n## Convocation (`{c.relative(f, self._home.resolve())}`)\n{text}", "\n## Invited departments\n"]
        for i in ids:
            row = next((d for d in rows if d.get("id") == i), None)
            parts.append(f"\n### {i}\n```json\n{c.jq_pretty(row) + chr(10) if row is not None else ''}```\nSignals:\n```json\n"
                         f"{c.signals_of(signals, i)}\n```\n")
        prompt = self._runtime / f"committee-{f.name.removesuffix('.md')}.prompt.md"
        self._write(prompt, "".join(parts))
        return self._tell(f"committee-{f.name.removesuffix('.md')}"[:80].lower(), prompt.read_text(),
                          Start(role="committee", force=True, budget=8))

    # ----------------------------------------------------------------- brief

    def brief(self, key: str = "") -> list:
        """`brief scan` (no key): start the Director's reader (core/prompts/director-reader.md) on up to 2 open
        asks that have no card yet (or whose re-read he asked), each at most MAX_TRIES times; the lines it
        reports are returned, a refusal to start (pace, quota) is said and stops the scan. With a key: start
        one now. ConverseError 1: no such open ask, or the reader did not start."""
        briefs = self._home / "bridge/briefs"
        briefs.mkdir(parents=True, exist_ok=True)
        opens = self._tf.parse_asks()["open"]
        if key:
            ask = next((a for a in opens if a["key"] == key), None)
            if ask is None:
                raise ConverseError(f"no open ask {key}", 1)
            try:
                return [self._reader(ask)]
            except RuntimeError as e:
                raise ConverseError(str(e), 1)
        busy = {v.entry.role for v in self._sessions.list().sessions if v.running}
        out = []
        for a in opens:
            if len(out) >= PER_SCAN or not self._due(a, busy):
                continue
            try:
                out.append(f"brief {a['key']} → {self._reader(a)}")
            except RuntimeError as e:   # ahead of pace, quota: the next tick retries
                self._say(f"brief {a['key']}: {e}")
                break
        return out

    # -------------------------------------------------------------- internal

    def _due(self, ask: dict, busy: set) -> bool:
        k = ask["key"]
        if f"brief-{k}" in busy:
            return False
        if (self._home / f"bridge/briefs/{k}.redo").exists():
            return True
        return self._tf.card(k) is None and self._tries(k) < MAX_TRIES

    def _tries(self, key: str) -> int:
        try:
            return int((self._runtime / f"briefs/{key}.tries").read_text())
        except (OSError, ValueError):
            return 0

    def _reader(self, ask: dict) -> str:
        key = ask["key"]
        redo = self._home / f"bridge/briefs/{key}.redo"
        note = redo.read_text().strip() if redo.exists() else ""
        lines = [self._prompt("director-reader").read_text(), "\n## This run",
                 f"- GUILDERY_HOME: {self._home} (your working directory)", f"- Product repo: {self._settings.get('PRODUCT_REPO')}",
                 f"- Ask key: `{key}` → write `bridge/briefs/{key}.json`", "\n## The ask, as the governor wrote it\n", ask["raw"]]
        if note:
            prev = self._tf.card(key)
            lines += ["\n## Re-read asked by the Director", "He read your previous card and wrote:\n", f"> {note}",
                      "\nYour previous card (fix what he points at; don't grow it past the budget unless his note asks for more):\n",
                      "```json", json.dumps(prev, ensure_ascii=False, indent=1), "```"]
        prompt = self._runtime / f"briefs/{key}.prompt.md"
        self._write(prompt, "\n".join(lines) + "\n")
        try:
            r = self._tell(f"brief-{key}", prompt.read_text(), Start(role=f"brief-{key}", items=(f"ask-{key}",), dept="governor",
                                                                      model="default", effort="high", budget=1))
        finally:
            prompt.unlink(missing_ok=True)
        if r.rc != 0:
            raise RuntimeError(r.err.strip() or f"tell rc={r.rc}")
        self._write(self._runtime / f"briefs/{key}.tries", str(0 if note else self._tries(key) + 1))
        redo.unlink(missing_ok=True)
        return r.out.strip().splitlines()[-1] if r.out.strip() else ""

    def _previous(self, name: str, thread: str, deleted: str):
        """(the session `name` when this turn continues it, why it must not be resumed). A session whose run goes is continued (the
        message queues behind it); an idle one only when its last run left a transcript on disk, is not heavy nor old, and was
        not deleted since; a permanent thread (gov-*) never resumes."""
        v = self._view(name)
        if v is None or v.entry.closed:
            return None, ""
        if v.running:
            return v, ""
        run = v.run
        if thread.startswith("gov-") or run is None or (run.started_at or "") <= deleted:
            return None, ""
        tr = run.transcript or ""
        if not tr or not Path(tr).is_file():
            return None, ""
        size = Path(tr).stat().st_size
        why = c.why_not_resumed({"context_tokens": run.context_tokens, "ended_at": run.ended_at, "started_at": run.started_at},
                                self._clock().timestamp(), self._settings.get, size)
        return (None, why) if why else (v, "")

    def _card(self, kind: str, ref: str) -> str:
        """`## The card`: the live excerpt of an unblock-card thread's card, recomputed at each turn (proposal 2026-11-03-d2): its state
        and labels, its last `Attend :` comment (issue, PR), its framing (proposal), its line (ask), its blocked issues (release), the
        sessions on it and the last journal lines that cite it. What cannot be read says so in one line; nothing here is a write."""
        from guildery.repository.github import GithubError
        repo, lines = self._settings.get("PRODUCT_REPO") or "", []
        if kind in ("issue", "pr"):
            ctx, ref = c.card_context(ref)
            if ctx:
                f = self._instance / "contexts" / f"{ctx}.json"
                repo = str((self._read(f).get("repo") or {}).get("github") or "")
                lines.append(f"- Production context `{ctx}`, repo `{repo or '?'}` (`{c.relative(f, self._home)}`): propose, the Director acts")
                if not repo:
                    return "\n## The card (live excerpt, recomputed this turn)\n" + "\n".join(lines) + "\n- No repo for this context: nothing read\n"
        cites = [rf"#{ref}\b"] if kind in ("issue", "pr") else [re.escape(ref)]
        try:
            if kind == "issue":
                i = self._github(repo).api(f"repos/{repo}/issues/{ref}") or {}
                lines.append(f"- Issue #{ref} « {i.get('title', '')} », {str(i.get('state', '?')).lower()}, labels: "
                             f"{', '.join(x.get('name', '') for x in i.get('labels') or []) or 'aucun'}")
                lines.append(self._attend(self._github(repo).api(f"repos/{repo}/issues/{ref}/comments", paginate=True) or [], "created_at"))
            elif kind == "pr":
                p = self._github(repo).pr(ref, "number,title,state,isDraft,labels,headRefName,baseRefName,reviewDecision,comments")
                lines.append(f"- PR #{ref} « {p.get('title', '')} », {str(p.get('state', '?')).lower()}{' (draft)' if p.get('isDraft') else ''}, "
                             f"`{p.get('headRefName', '?')}` → `{p.get('baseRefName', '?')}`, review: {p.get('reviewDecision') or 'aucune'}, labels: "
                             f"{', '.join(x.get('name', '') for x in p.get('labels') or []) or 'aucun'}")
                lines.append(self._attend(p.get("comments") or [], "createdAt"))
            elif kind == "release":
                blocked = self._github(repo).issues(milestone=ref, label="status:blocked", fields="number,title")
                lines.append(f"- Release {ref}: {len(blocked)} issue(s) `status:blocked` open"
                             + "".join(f"\n  - #{b.get('number')} {b.get('title', '')}" for b in blocked))
        except GithubError as e:
            lines.append(f"- GitHub unreadable for this card ({e}): read it yourself")
        if kind == "proposal":
            f = self._home / "memory/log/proposals" / f"{ref}.json"
            doc = self._read(f)
            prop = next((x for x in doc.get("proposals") or [] if isinstance(x, dict) and x.get("id") == ref), None)
            lines.append(f"- Framing `{c.relative(f, self._home)}`: « {prop.get('title', '')} », kind {prop.get('kind', '?')}, size {prop.get('size', '?')}"
                         if prop else f"- No framing file `{c.relative(f, self._home)}` (the weekly file of memory/log/proposals/, or not framed yet)")
        elif kind == "ask":
            ask = next((a for a in self._tf.parse_asks().get("open", []) if a["key"] == ref), None)
            lines.append(f"- Ask, open: {ask['raw']}" if ask else "- Not among the open asks of bridge/asks.md (answered, or gone)")
        mine = [v.entry for v in self._sessions.list().sessions
                if v.entry.role == f"improve-{ref}" or (kind in ("issue", "pr") and re.search(rf"-{ref}$", v.entry.role))
                or (kind == "release" and v.entry.release == ref) or str(ref) in [str(x) for x in v.entry.items]]
        lines.append("- Sessions on it: " + (", ".join(f"`{s.id}` {s.role} {s.status}" for s in mine[:5]) if mine else "none"))
        lines.append("- Journal lines citing it (latest last):" + (
            "".join(f"\n  {x}" for x in self._journal_citing(cites[0])) or " none in the last three days"))
        return "\n## The card (live excerpt, recomputed this turn)\n" + "\n".join(x for x in lines if x) + "\n"

    def _board(self, thread: str, kind: str) -> str:
        """`## This board's state`: the board's state frozen at the discussion's first turn (proposal 2026-11-04-d24), kept with the thread
        (bridge/conversations/<thread>.board.md) and served as is at every later turn: dated, with the order to check again before any
        state answer, at most BOARD_LINES lines. A board that cannot be read is said in one line and not frozen: the next turn reads again."""
        kept = self._conv / f"{thread}.board.md"
        try:
            return kept.read_text(errors="replace")
        except OSError:
            pass
        now = self._clock()
        try:
            lines = self._board_lines(kind)
        except Exception as e:   # noqa: BLE001 — a board that cannot be read is said, never a failed turn
            return f"\n## This board's state (unreadable, {c.paris_stamp(now.timestamp())} Paris)\n- Not read ({type(e).__name__}: {e}): read it yourself\n"
        head = [f"\n## This board's state (frozen when this discussion opened, {c.paris_stamp(now.timestamp())} Paris)",
                "Served as is at each turn, never recomputed: cards have moved since. Check the live sources again before any answer about "
                "a card's state."]
        room = c.BOARD_LINES - len(head)
        if len(lines) > room:
            lines = lines[:room - 1] + [f"- (… {len(lines) - room + 1} more lines cut: read the board yourself)"]
        text = "\n".join(head + lines) + "\n"
        self._write(kept, text)
        return text

    def _board_lines(self, kind: str) -> list:
        """The board's columns (a count per step), its cards in progress with their session, its cards awaiting the Director's verdict,
        its execution mode. Only `self` for now (c.BOARDS)."""
        from guildery.domain.stage import SELF_WORKFLOW
        if self._flow is None:
            from guildery.service.proposal_flow import ProposalFlow
            self._flow = ProposalFlow.for_tree(self._home, self._store, self._settings)
        cards = self._flow.board(kind)
        label = {s.id: s.label for s in SELF_WORKFLOW}
        count = {s.id: 0 for s in SELF_WORKFLOW}
        for x in cards:
            count[x.step] = count.get(x.step, 0) + 1
        mode = self._flow.modes.get(kind)
        where = ("unknown" if mode is None else f"{mode.mode} only" if mode.mode != "both" else f"both, a plain Go goes {mode.default}")
        out = [f"- Execution mode (where a Go starts its session): {where}",
               "- Columns: " + " · ".join(f"{label.get(k, k)} {n}" for k, n in count.items())]

        def line(x) -> str:
            run = x.get("run") or {}
            sess = (f", session `{str(run.get('id') or '?')[:8]}` {run.get('status') or '?'} since {str(run.get('started_at') or '?')[11:16]}"
                    if run else ", no session")
            return f"  - `{x.id}` « {c.one_line(x.get('title') or '', 100)} » ({label.get(x.step, x.step)}{sess})"
        live = [x for x in cards if x.step in ("go-sent", "building") or (x.get("run") or {}).get("status") == "running"]
        busy = {x.id for x in live}
        decide = [x for x in cards if x.step in ("awaiting-verdict", "validation") and x.id not in busy]
        out.append(f"- In progress ({len(live)}):" + ("" if live else " none"))
        out += [line(x) for x in live]
        out.append(f"- Awaiting the Director's verdict ({len(decide)}):" + ("" if decide else " none"))
        out += [line(x) for x in decide]
        return out

    @staticmethod
    def _attend(comments: list, at: str) -> str:
        last = [x for x in comments if re.match(r"\s*Attend\s*:", x.get("body") or "")]
        if not last:
            return "- No `Attend :` comment"
        return f"- Last `Attend :` ({str(last[-1].get(at) or '')[:10]}): {(last[-1].get('body') or '').strip().splitlines()[0]}"

    def _journal_citing(self, pattern: str, keep: int = 6) -> list:
        out = []
        for f in sorted((self._home / "memory/journal").glob("*.md"))[-3:]:
            out += [f"{f.stem}: {line.strip()[:240]}" for line in f.read_text(errors="replace").splitlines() if re.search(pattern, line)]
        return out[-keep:]

    def _github(self, repo: str):
        """The Github given (tests: one for every repo), else the gh CLI on `repo`."""
        if self._gh is not None:
            return self._gh
        from guildery.repository.github import GhCli
        return GhCli(repo)

    def _now(self, now: datetime) -> str:
        days = sorted((self._home / "memory/journal").glob("*.md"))
        return c.now_section(now, self._settings, c.relative(days[-1], self._home) if days else "")

    def _signals(self, agent: str) -> str:
        if agent == "governor":
            return ""
        return f"\n## Signals (computed by the console from live state)\n```json\n{c.signals_of(self._read(self._runtime / 'signals.json'), agent)}\n```\n"

    def _prompt(self, name: str) -> Path:
        p = self._instance / "operating/prompts" / f"{name}.md"
        return p if p.is_file() else self._home / "core/prompts" / f"{name}.md"

    def _departments(self) -> list:
        doc = self._read(self._roster)
        return [d for d in doc.get("departments", []) if isinstance(d, dict)] if isinstance(doc, dict) else []

    def _read(self, p: Path) -> dict:
        doc = self._store.read(p)
        return doc if isinstance(doc, dict) else {}

    def _write(self, p: Path, text: str) -> None:
        self._store.write(p, text)

    @staticmethod
    def _files(d: Path) -> list:
        out = []
        for p in d.glob("*.md") if d.is_dir() else ():
            try:
                if p.is_file():
                    out.append((p.stat().st_mtime, str(p), p))
            except OSError:
                pass
        return [p for _, _, p in sorted(out)]
