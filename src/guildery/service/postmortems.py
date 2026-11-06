"""postmortems: the post-mortems of the task-masters and the Board Master's roll-ups, read and written (SUP-17).

    pm = Postmortems.for_tree(code_root)
    pm.pending()                     Pending(facts: retired instances with no report, rollups: the groups of SUP_PM_EVERY_TM sealed
                                     task-master reports no roll-up covers, oldest first, waiting: the reports at status `facts`)
    pm.record_facts("tm-self-1")     the report's facts, written once (guildery.domain.postmortem.facts); "bm-next": the next
                                     roll-up bm-<n>, its covers chosen under the lock (None when no full group waits)
    pm.judge(id, text, by=, run=)    the judgment (JSON text) of the report's own writer (the instance; the Board Master for a
                                     roll-up), kept where its evidence holds (postmortem.judgment_clean), once: judged and sealed
    pm.seal(id, why)                 a report at `facts` sealed `facts-only` (no judgment in time, or SUP_PM_*=det)
    pm.list(kind=, instance=, cause=, outcome=, since=)   the reports, newest facts first
    pm.get(id)                       {json, md} of one report, None when there is none

Files: memory/log/supervision/postmortems/<id>.json and its <id>.md rendered from it, kept for ever; nothing writes after
`sealed_at`. Every write holds runtime/supervision/registry.lock and reads the file again inside it, so a report is created
once (a second record_facts finds it) and a roll-up never covers a report another one covers. One event per stage,
`postmortem {id, report: tm|bm, stage: facts|judged|sealed}` (the event's `kind` is the log's), at the stage's own time: a call
that finds its file written but its event or markdown missing (a kill in between) completes them, once.
"""
from __future__ import annotations

import json
import os
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from guildery.domain import custody, moment, postmortem, supervise_caps
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.custody import LOCK, TM_DIR
from guildery.service.supervision import ACTIONS, ASIDES, EVENTS, landed_cards, proposals

DIR = "memory/log/supervision/postmortems"
_ID = re.compile(r"tm-[a-z0-9]+-[1-9][0-9]*|bm-[1-9][0-9]*")
NEXT = "bm-next"


class PostmortemRefused(Exception):
    """A post-mortem write refused: no such report or instance, not its writer, already judged or sealed, nothing left."""


@dataclass(frozen=True)
class Pending:
    facts: tuple[str, ...] = ()                     # retired instances whose report is not written
    rollups: tuple[tuple[str, ...], ...] = ()       # the groups a roll-up would cover, oldest first
    waiting: tuple[str, ...] = ()                   # reports at status `facts` (a judgment may come)


class Postmortems:
    """`home`: the state, `store` its files, `settings` guildery.conf; `journals()` the cards' journals ({card: Journal});
    `runs()` the session records (role, status, cost_usd, started_at, id); `clock()` the aware now."""

    def __init__(self, home: Path | str, store: StateStore, settings: Settings, *, journals: Callable[[], Mapping],
                 runs: Callable[[], Iterable], clock: Callable[[], datetime] | None = None):
        self._home, self._store, self._settings = Path(home), store, settings
        self._journals, self._runs = journals, runs
        self._clock = clock or (lambda: datetime.now(PARIS))

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None) -> "Postmortems":
        """The service on the real adapters: the state is the GUILDERY_HOME of the tree `code_root`'s guildery.conf."""
        from guildery.service.card_journal import CardJournal
        from guildery.service.sessions import Sessions
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(code_root, env)
        state = Path(settings.get("GUILDERY_HOME") or code_root)
        return cls(state, StateStore(state), settings, journals=lambda: CardJournal.for_tree(code_root, env).journals(),
                   runs=lambda: Sessions.for_tree(code_root, env).list(settle=False))

    def pending(self) -> Pending:
        """What waits (Pending's doc)."""
        docs = self._docs()
        tm = [d for d in docs if d.get("kind") == "tm"]
        bm = [d for d in docs if d.get("kind") == "bm"]
        have = {d.get("id") for d in docs}
        retired = tuple(i.id for i in self._registry() if i.retired_at is not None and i.id not in have)
        every = int(self._settings.number("SUP_PM_EVERY_TM", 5) or 0)
        groups = tuple(tuple(g) for g in postmortem.uncovered(tm, bm, every))
        return Pending(retired, groups, tuple(str(d.get("id")) for d in docs if d.get("status") == "facts"))

    def record_facts(self, id: str) -> dict | None:
        """The report `id`'s facts, written once (the module's doc); the document as written. PostmortemRefused for an instance
        that is unknown or not retired; None for "bm-next" when no full group waits."""
        if id != NEXT and not (_ID.fullmatch(id) and id.startswith("tm-")):
            raise PostmortemRefused(f"{id}: no task-master instance (or {NEXT})")
        with self._store.lock(LOCK):
            if id == NEXT:
                docs = self._docs()
                groups = postmortem.uncovered([d for d in docs if d.get("kind") == "tm"], [d for d in docs if d.get("kind") == "bm"],
                                              int(self._settings.number("SUP_PM_EVERY_TM", 5) or 0))
                if not groups:
                    return None
                n = 1 + max((int(str(d["id"])[3:]) for d in docs if d.get("kind") == "bm" and _ID.fullmatch(str(d.get("id")))), default=0)
                by_id = {d.get("id"): d for d in docs}
                doc = self._rollup(f"bm-{n}", [by_id[i] for i in groups[0]])
            else:
                doc = self._read(id)
                if doc is None:
                    inst = next((i for i in self._registry() if i.id == id), None)
                    if inst is None or inst.retired_at is None:
                        raise PostmortemRefused(f"{id}: {'not retired' if inst else 'no such instance'}")
                    doc = self._facts(inst)
            if self._read(doc["id"]) is None:
                self._store.write(self._json(doc["id"]), doc)
        self._complete(doc)
        return doc

    def judge(self, id: str, text: str, *, by: str, run: str = "") -> dict:
        """The judgment `text` (a JSON object) of the report `id` by its writer `by`, kept where it holds; the report judged and
        sealed. PostmortemRefused (nothing written) when it cannot be."""
        try:
            judgment = json.loads(text)
        except ValueError as e:
            raise PostmortemRefused(f"the judgment is no JSON: {e}") from None
        with self._store.lock(LOCK):
            doc = self._open(id)
            writer = "boardmaster" if doc.get("kind") == "bm" else doc.get("instance")
            if by != writer:
                raise PostmortemRefused(f"{id}: judged by {writer} only")
            clean, faults = postmortem.judgment_clean(judgment, doc)
            if clean is None:
                raise PostmortemRefused(f"{id}: nothing of the judgment holds ({'; '.join(faults) or 'empty'})")
            now = _iso(self._clock())
            doc = {**doc, "status": "judged", "judged_at": now, "sealed_at": now, "judgment": {"by": by, "run": run, **clean},
                   "dropped": faults}
            self._store.write(self._json(id), doc)
        self._complete(doc)
        return doc

    def seal(self, id: str, why: str) -> dict:
        """The report `id` at `facts` sealed `facts-only` with `why`; PostmortemRefused when it is not at `facts`."""
        with self._store.lock(LOCK):
            doc = {**self._open(id), "status": "facts-only", "sealed_at": _iso(self._clock()), "sealed_why": why}
            self._store.write(self._json(id), doc)
        self._complete(doc)
        return doc

    def list(self, *, kind: str | None = None, instance: str | None = None, cause: str | None = None, outcome: str | None = None,
             since: datetime | None = None) -> list[dict]:
        """The reports matching every filter given, newest `facts_at` first: `instance` a task-master's own report or a roll-up
        covering it; `cause`, `outcome` in its index; `since` its facts written then or later."""
        out = []
        for d in self._docs():
            ix = d.get("index") if isinstance(d.get("index"), Mapping) else {}
            at = moment.parse(d.get("facts_at")) if isinstance(d.get("facts_at"), str) else None
            if (kind and d.get("kind") != kind) or (cause and cause not in (ix.get("causes") or [])) \
                    or (outcome and outcome not in (ix.get("outcomes") or [])) or (since and (at is None or at < since)) \
                    or (instance and d.get("id") != instance and instance not in (d.get("covers") or [])):
                continue
            out.append(d)
        return sorted(out, key=lambda d: (str(d.get("facts_at") or ""), str(d.get("id"))), reverse=True)

    def get(self, id: str) -> dict | None:
        """{json: the report, md: its markdown ("" when absent)}, None when there is no such report."""
        if not _ID.fullmatch(id or ""):
            return None
        doc = self._read(id)
        if doc is None:
            return None
        return {"json": doc, "md": self._store.read(self._home / DIR / f"{id}.md")}

    # ------------------------------------------------------------------ internal

    def _json(self, id: str) -> Path:
        return self._home / DIR / f"{id}.json"

    def _read(self, id: str) -> dict | None:
        doc = self._store.read(self._json(id))
        return doc if isinstance(doc, dict) and doc.get("id") == id else None

    def _open(self, id: str) -> dict:
        """The report `id` at status `facts` (under the lock), else PostmortemRefused."""
        doc = self._read(id) if _ID.fullmatch(id or "") else None
        if doc is None:
            raise PostmortemRefused(f"{id}: no such report")
        if doc.get("sealed_at") or doc.get("status") != "facts":
            raise PostmortemRefused(f"{id}: already {doc.get('status')}, sealed {doc.get('sealed_at')}")
        return doc

    def _docs(self) -> list[dict]:
        out = []
        for f in sorted((self._home / DIR).glob("*.json")):
            doc = self._store.read(f)
            if isinstance(doc, dict) and doc.get("id") == f.stem and doc.get("kind") in ("tm", "bm"):
                out.append(doc)
        return out

    def _registry(self) -> list[custody.Instance]:
        out = []
        for f in sorted((self._home / TM_DIR).glob("*.json")):
            inst = custody.of_doc(self._store.read(f))
            if inst is not None and inst.id == f.stem:
                out.append(inst)
        return out

    def _events(self, since: datetime | None, until: datetime | None) -> list[dict]:
        lo = since.astimezone(PARIS).date().isoformat() if since else ""
        hi = until.astimezone(PARIS).date().isoformat() if until else "9999"
        out = []
        for f in sorted((self._home / EVENTS).glob("*.jsonl")):
            if lo <= f.stem <= hi:
                out += _jsonl(f)
        return out

    def _facts(self, inst: custody.Instance) -> dict:
        wakes = [{"run": r.id, "status": r.status, "cost_usd": r.cost_usd, "at": getattr(r, "started_at", None),
                  "resumed": bool(getattr(r, "resumed_from", "")), **_context_of(r)}
                 for r in self._runs() if getattr(r, "role", "") == inst.id]
        return postmortem.facts(inst, self._journals(), self._events(inst.created_at, inst.retired_at),
                                _jsonl(self._home / ACTIONS), _jsonl(self._home / ASIDES), wakes, self._clock())

    def _rollup(self, id: str, docs: list[dict]) -> dict:
        lines = proposals(self._home)
        journals = self._journals()
        landed = landed_cards(self._home, {d["card"] for d in lines}, min((str(d.get("at") or "")[:10] for d in lines), default=""))
        open_ = supervise_caps.open_cards(lines, journals, landed)
        props = [{**p, "state": "open" if p["card"] in open_.get(str(p.get("cause")), []) else "landed" if p["card"] in landed
                  else "closed"} for p in lines]
        runs = [{"run": r.id, "status": r.status, "cost_usd": r.cost_usd, "at": r.started_at} for r in self._runs()
                if getattr(r, "role", "") == "boardmaster"]
        return postmortem.rollup(id, docs, props, runs, _jsonl(self._home / ACTIONS), self._clock(),
                                 open_causes={c: cards[0] for c, cards in open_.items() if cards})

    def _complete(self, doc: dict) -> None:
        """The report's markdown rendered again when it differs, and each stage it reached said once (the module's doc)."""
        md = postmortem.render(doc)
        if self._store.read(self._home / DIR / f"{doc['id']}.md") != md:
            self._store.write(self._home / DIR / f"{doc['id']}.md", md)
        stages = [("facts", doc.get("facts_at"))]
        if doc.get("judged_at"):
            stages.append(("judged", doc["judged_at"]))
        if doc.get("sealed_at"):
            stages.append(("sealed", doc["sealed_at"]))
        for stage, at in stages:
            when = moment.parse(at) if isinstance(at, str) else None
            if when is not None and not self._said(doc["id"], stage, when):
                self._store.log("postmortem", when=when, id=doc["id"], report=doc.get("kind"), stage=stage)

    def _said(self, id: str, stage: str, when: datetime) -> bool:
        day = self._home / EVENTS / f"{when.astimezone(PARIS).date().isoformat()}.jsonl"
        return any(e.get("kind") == "postmortem" and e.get("id") == id and e.get("stage") == stage for e in _jsonl(day))


def _context_of(run) -> dict:
    """How full the context of `run`'s session was when it ended: its record's context_tokens and context_window (absent: None)."""
    raw = getattr(run, "raw", None)
    raw = raw if isinstance(raw, dict) else {}
    return {"context_tokens": raw.get("context_tokens"), "context_window": raw.get("context_window")}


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


def _iso(d: datetime) -> str:
    return d.astimezone(PARIS).isoformat(timespec="seconds")
