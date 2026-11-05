"""supervision_board: what the console's Supervision panel reads, one overview of the supervisors (SUP-12, design § 8.6).

    board = SupervisionBoard.for_tree(code_root)
    board.overview()    # a dict, datetimes as aware datetimes: the caller (the gateway) puts it on the wire
    board.instance(id)  # one supervisor's detail (SUP-16): its actions, wakes, notes, asides, today's spend; KeyError if unknown

Read-only: nothing is written, no session settled (the records as they stand). Its own service so that Supervision keeps its
seven verbs and Custody its writer's methods: it reads the registry through Custody.registry() and the files those two write.

  at           the instant of the read: every age is the reader's to compute from it (no age is served)
  mode         SUP_WAKE (guildery.domain.supervision_board.mode); paused: NO_IMPROVE, else PAUSE, else None
  instances    the registry (runtime/supervision/tm/<id>.json), retired ones included: failures, down, slots
  down         the live instances down (2 failed wakes in a row), then the Board Master when it is
  costs        per family (tm-<board> of each board, then boardmaster) the Paris day's spend against its cap, as the wake's gate
               counts it (guildery.domain.supervise_caps.spent: the records' cost or running budget, the ledger's costs)
  per instance its last wake (runtime/supervision/wakes/<id>.json and the record it names: status; the day's wakes from the
               tick's `wake` sub-document), each live slot's card class and open episodes (runtime/supervision/cards/<id>.json,
               one file per slot, never a scan), each slot's last task-master note (its card's journal, memory/log/cards/<id>.jsonl:
               guildery.domain.supervision_board.last_note), its memo (memory/log/supervision/<id>.md, an excerpt) and its thread
  thread       the inbox messages (inbox/<role>/*.md pending, inbox/<role>/done/*.md read) and the replies (outbox/<role>.jsonl),
               oldest first, the newest 30 (guildery.domain.supervision_board.thread)
  board_master mode (SUP_BM, as the tick reads it), state (absent while operating/prompts/boardmaster.md is missing, off while
               SUP_BM is off and no wake of it runs), failures (runtime/supervision/boardmaster.json),
               its last report (runtime/supervision/board.json, shown even while absent), its word to the Director (its outbox,
               newest first), its memo and thread
  asides       the side questions (memory/log/supervision/asides.jsonl), newest first, 20 at most
  custody_faults  the registry's files that are no instance (Registry.unreadable): custody sets them aside until repaired

instance(id), for a task-master of the registry (retired ones included) or the Board Master, read only when asked (the console's sheet
of one supervisor, polled while open: it parses the whole ledger):
  actions      its lines of the ledger (by == id; supervise_caps.settled: an aside's pending line dropped once its final line follows),
               newest first, the last ACTIONS_DAYS days, ACTIONS_MAX at most
  wakes        its session records (role == id), newest first, WAKES_MAX at most: {run, started_at, ended_at, status, cost_usd,
               reason}, the reason the ledger's `wake` line of that run, else runtime/supervision/wakes/<id>.json when it names the run
  notes        the `note` lines it signed (by == id) in the journals of the cards of its slots, newest first
  asides       its side questions (asides.jsonl, by == id), newest first
  spent_today  {wakes_usd, asides_usd}: the Paris day's cost of its runs (a running one's budget) and of its ledger lines' costs
  postmortem   None (SUP-17 fills it)
"""
from __future__ import annotations

import json
import os
from collections.abc import Iterable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Mapping

from guildery.domain import moment, supervise_caps, supervision_board as rules
from guildery.domain.custody import Instance
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.custody import Custody
from guildery.service.sessions import Session, Sessions
from guildery.service.supervision import ACTIONS, ASIDES, INBOX, MEMO, OUTBOX, ROLE_PROMPTS, SUP, WAKES
from guildery.service.switches import Switches

BOARD_MASTER = SUP + "/boardmaster.json"
REPORT = SUP + "/board.json"
CARDS = SUP + "/cards/{}.json"
JOURNAL = "memory/log/cards/{}.jsonl"   # guildery.service.card_journal.CARDS_DIR: a slot's last note
ASIDES_MAX = 20
ACTIONS_DAYS, ACTIONS_MAX, WAKES_MAX = 7, 200, 50
TELL_MAX = 5
TEXT_MAX = 2000


class SupervisionBoard:
    """`home`: the state; `custody` its registry; `runs()` the session records, newest first; `clock()` the aware now."""

    def __init__(self, home: Path | str, store: StateStore, settings: Settings, custody: Custody,
                 runs: Callable[[], Iterable[Session]], *, clock: Callable[[], datetime] | None = None):
        self._home, self._store, self._settings = Path(home), store, settings
        self._custody, self._runs = custody, runs
        self._clock = clock or (lambda: datetime.now(PARIS))

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None, *,
                 clock: Callable[[], datetime] | None = None) -> "SupervisionBoard":
        """The service on the real adapters: guildery.conf of the tree `code_root`, its GUILDERY_HOME the state; a reader's
        Sessions (records as they stand)."""
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(code_root, env)
        state = Path(settings.get("GUILDERY_HOME") or code_root)
        sessions = Sessions.for_tree(code_root, env, supervised=False)
        return cls(state, StateStore(state), settings, Custody(state, StateStore(state)),
                   lambda: sessions.list(settle=False), clock=clock)

    def overview(self) -> dict:
        now = self._clock()
        runs = list(self._runs())
        switches = Switches(self._home, self._settings)
        paused = next((f for f in ("NO_IMPROVE", "PAUSE") if switches.on(f)), None)
        registry = self._custody.registry()
        reg = registry.instances
        instances = [self._instance(i, runs, now) for i in reg]
        bm = self._board_master(runs)
        down = [i["id"] for i in instances if i["down"]] + (["boardmaster"] if bm["state"] == "down" else [])
        families = [f"tm-{b}" for b in sorted({i.board for i in reg} or {"self"})] + ["boardmaster"]
        return {"at": now, "mode": rules.mode(self._settings.get("SUP_WAKE")), "paused": paused, "down": down,
                "costs": [self._cost(f, runs, now) for f in families], "instances": instances, "board_master": bm,
                "asides": self._asides(), "custody_faults": list(registry.unreadable)}

    def instance(self, iid: str) -> dict:
        """One supervisor's detail (the module's doc): `iid` a task-master of the registry or boardmaster; KeyError otherwise."""
        now = self._clock()
        if iid == "boardmaster":
            cards: list[str] = []
        else:
            inst = next((i for i in self._custody.registry().instances if i.id == iid), None)
            if inst is None:
                raise KeyError(iid)
            cards = [s.card for s in inst.slots]
        runs = list(self._runs())
        ledger = supervise_caps.settled(_jsonl(self._home / ACTIONS))
        since = now - timedelta(days=ACTIONS_DAYS)
        mine = [(t, l) for l in ledger if l.get("by") == iid and (t := _when(l.get("at"))) is not None and t >= since]
        mine.sort(key=lambda x: x[0], reverse=True)
        actions = [{"at": t, "verb": _str(l.get("verb")), "card": _str(l.get("card")), "run": _str(l.get("run")),
                    "episode": _str(l.get("episode")), "cost_usd": _usd(l.get("cost_usd")), "result": _str(l.get("result"))[:TEXT_MAX]}
                   for t, l in mine[:ACTIONS_MAX]]
        reasons = {l.get("run"): _str(l.get("reason")) for l in ledger if l.get("verb") == "wake" and l.get("reason")}
        last = self._doc(WAKES.format(iid))
        if isinstance(last.get("run"), str) and isinstance(last.get("reason"), str):
            reasons.setdefault(last["run"], last["reason"])
        own = sorted((r for r in runs if r.role == iid), key=lambda r: r.started_at or "", reverse=True)[:WAKES_MAX]
        wakes = [{"run": r.id, "started_at": _when(r.started_at), "ended_at": _when(r.ended_at), "status": r.status,
                  "cost_usd": _usd(r.budget_usd if r.running else r.cost_usd), "reason": reasons.get(r.id, "")} for r in own]
        notes = []
        for card in dict.fromkeys(cards):
            for l in _jsonl(self._home / JOURNAL.format(card)):
                if l.get("kind") == "note" and l.get("from") == "taskmaster" and l.get("by") == iid and (t := _when(l.get("at"))):
                    notes.append({"at": t, "card": card, "topic": _str(l.get("topic")), "text": _str(l.get("text"))})
        notes.sort(key=lambda n: n["at"], reverse=True)
        asides = [{"at": t, "card": _str(a.get("card")), "q": rules.excerpt(_str(a.get("q")), 600), "a": rules.excerpt(_str(a.get("a")), 600),
                   "tier": _str(a.get("tier")), "cost_usd": _usd(a.get("cost_usd"))}
                  for a in _jsonl(self._home / ASIDES) if a.get("by") == iid and (t := _when(a.get("at"))) is not None]
        asides.sort(key=lambda a: a["at"], reverse=True)
        day = now.astimezone(PARIS).date()
        today = lambda t: t is not None and t.astimezone(PARIS).date() == day   # noqa: E731
        wakes_usd = sum(w["cost_usd"] or 0.0 for w in wakes if today(w["started_at"]))
        asides_usd = sum(_usd(l.get("cost_usd")) or 0.0 for l in ledger
                         if l.get("by") == iid and l.get("verb") == "aside" and today(_when(l.get("at"))))
        return {"id": iid, "at": now, "actions": actions, "wakes": wakes, "notes": notes, "asides": asides,
                "spent_today": {"wakes_usd": round(wakes_usd, 2), "asides_usd": round(asides_usd, 2)}, "postmortem": None}

    # ------------------------------------------------------------------ parts

    def _instance(self, inst: Instance, runs: list[Session], now: datetime) -> dict:
        return {"id": inst.id, "board": inst.board, "created_at": inst.created_at, "retired_at": inst.retired_at,
                "failures": inst.failures, "last_failure_at": inst.last_failure_at,
                "down": inst.retired_at is None and rules.down(inst.failures),
                "slots": [self._slot(s) for s in inst.slots], "wake": self._wake(inst, runs, now),
                "memo": self._memo(inst.id), "threads": self._thread(inst.id)}

    def _slot(self, s) -> dict:
        doc = self._doc(CARDS.format(s.card)) if s.ended_at is None else {}
        eps = doc.get("episodes") if isinstance(doc.get("episodes"), dict) else {}
        episodes = sorted(({"id": e["id"], "cause": e["cause"], "since": _when(e.get("since")), "step": _str(e.get("step")),
                            "detail": _str(e.get("detail"))}
                           for e in eps.values() if isinstance(e, dict) and isinstance(e.get("id"), str) and isinstance(e.get("cause"), str)),
                          key=lambda e: e["id"])
        return {"card": s.card, "assigned_at": s.assigned_at, "ended_at": s.ended_at, "outcome": s.outcome,
                "card_class": doc.get("class") if isinstance(doc.get("class"), str) else None,
                "class_since": _when(doc.get("since")), "episodes": episodes,
                "last_note": rules.last_note(_jsonl(self._home / JOURNAL.format(s.card)))}

    def _wake(self, inst: Instance, runs: list[Session], now: datetime) -> dict | None:
        doc = self._doc(WAKES.format(inst.id))
        run = doc.get("run") if isinstance(doc.get("run"), str) else ""
        if not run:
            return None
        rec = next((r for r in runs if r.id == run), None)
        tick = inst.extra.get("wake") if isinstance(inst.extra.get("wake"), dict) else {}
        day = tick.get("day") if isinstance(tick.get("day"), dict) else {}
        today = day.get("date") == now.astimezone(PARIS).date().isoformat()
        return {"run": run, "at": _when(doc.get("at")), "reason": _str(doc.get("reason")),
                "status": rec.status if rec is not None else "unknown",
                "wakes_today": int(day.get("wakes") or 0) if today else 0}

    def _cost(self, family: str, runs: list[Session], now: datetime) -> dict:
        spent = supervise_caps.spent(family, ((r.role, r.started_at, (r.budget_usd if r.running else r.cost_usd) or 0.0) for r in runs),
                                     _jsonl(self._home / ACTIONS), now=now, tz=PARIS)
        cap = self._settings.number("SUP_BM_DAY_USD" if family == "boardmaster" else "SUP_TM_DAY_USD", 0)
        return {"family": family, "spent_usd": spent, "cap_usd": cap}

    def _board_master(self, runs: list[Session]) -> dict:
        doc = self._doc(BOARD_MASTER)
        failures = doc.get("failures") if isinstance(doc.get("failures"), int) and not isinstance(doc.get("failures"), bool) else 0
        run = self._doc(WAKES.format("boardmaster")).get("run")
        rec = next((r for r in runs if r.id == run), None) if isinstance(run, str) and run else None
        report = self._doc(REPORT)
        told = [{"at": _when(l.get("at")), "text": _str(l.get("text"))[:TEXT_MAX]}
                for l in _jsonl(self._home / OUTBOX.format("boardmaster")) if _when(l.get("at"))]
        mode = rules.mode(self._settings.get("SUP_BM"))
        return {"state": rules.board_master_state(prompt=(self._home / ROLE_PROMPTS["boardmaster"]).is_file(), failures=failures,
                                                  running=rec is not None and rec.running, mode=mode),
                "mode": mode,
                "failures": failures,
                "report": ({"text": report["report"][:TEXT_MAX], "at": _when(report.get("report_at"))}
                           if isinstance(report.get("report"), str) and report["report"].strip() else None),
                "tell_director": sorted(told, key=lambda t: t["at"], reverse=True)[:TELL_MAX],
                "memo": self._memo("boardmaster"), "threads": self._thread("boardmaster")}

    def _memo(self, role: str) -> dict | None:
        p = self._home / MEMO.format(role)
        try:
            text, at = p.read_text(errors="replace"), p.stat().st_mtime
        except OSError:
            return None
        return {"text": rules.excerpt(text), "at": datetime.fromtimestamp(at, PARIS)} if text.strip() else None

    def _thread(self, role: str) -> list[dict]:
        folder = self._home / INBOX.format(role)
        messages = [_message(f, "pending") for f in _files(folder)] + [_message(f, "read") for f in _files(folder / "done")]
        replies = [{"at": _when(l.get("at")), "from": role, "text": _str(l.get("text"))[:TEXT_MAX], "state": "reply"}
                   for l in _jsonl(self._home / OUTBOX.format(role))]
        return rules.thread(messages, replies)

    def _asides(self) -> list[dict]:
        found = [{"at": t, "by": _str(a.get("by")), "card": _str(a.get("card")), "q": rules.excerpt(_str(a.get("q")), 600),
                  "a": rules.excerpt(_str(a.get("a")), 600),
                  "cost_usd": a["cost_usd"] if isinstance(a.get("cost_usd"), (int, float)) and not isinstance(a.get("cost_usd"), bool) else None}
                 for a in _jsonl(self._home / ASIDES) if (t := _when(a.get("at"))) is not None]
        found.sort(key=lambda a: a["at"], reverse=True)
        return found[:ASIDES_MAX]

    def _doc(self, rel: str) -> dict:
        doc = self._store.read(self._home / rel)
        return doc if isinstance(doc, dict) else {}


def _when(v) -> datetime | None:
    return moment.parse(v) if isinstance(v, str) and v else None


def _usd(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _str(v) -> str:
    return v if isinstance(v, str) else ""


def _files(folder: Path) -> list[Path]:
    try:
        return sorted(folder.glob("*.md"))
    except OSError:
        return []


def _message(f: Path, state: str) -> dict:
    """An inbox file: its front matter's `from` and `at`, its body (2000 characters at most)."""
    try:
        body = f.read_text(errors="replace")
    except OSError:
        body = ""
    head: dict = {}
    if body.startswith("---\n") and "\n---\n" in body[4:]:
        front, body = body[4:].split("\n---\n", 1)
        head = dict(l.split(": ", 1) for l in front.splitlines() if ": " in l)
    return {"at": _when(head.get("at")), "from": head.get("from", "?"), "text": body.strip()[:TEXT_MAX], "state": state}


def _jsonl(p: Path) -> list[dict]:
    try:
        text = p.read_text(errors="replace")
    except OSError:
        return []
    out = []
    for line in text.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict):
            out.append(d)
    return out
