"""_tick_supervise — the supervision of the orchestrated cards (step 3''' supervise, right after `cards`; private to `heartbeat`).

SUP-2 (design § 6, § 12). Each pass, every live orchestrated card is classified (Supervision.scan: its run's files, never a
journal line) and its episodes move (guildery.domain.episodes.step): one opens when the class enters an incident cause, and
when it closes the tick writes ONE incident.card v2 in the event log (memory/log/events/<day>.jsonl), its remedies the card's
lines of the action ledger runtime/supervision/actions.jsonl within the episode. Never one incident per tick.

  runtime/supervision/cards/<id>.json   {class, key, since, episodes: {<cause>: episode}}: the tick is its only writer, and
                                        writes it only when it changes; a card that closed, landed or left the scan has its
                                        episodes closed (outcome `closed`) and its file removed
  dedup                                 an episode already in the log (Supervision.incidents of the last 2 days) is not
                                        written again: a tick killed between the write and the state replays into nothing

Dry first: the states and the incidents are written, no supervisor is woken (SUP-3 on). Skipped under --followup, while
operating/NO_IMPROVE exists and while operating/PAUSE does. A dry run prints `act: log incident.card <id>` per incident it
would write (and the state's write or removal) and writes nothing.
"""
from __future__ import annotations

import json
from pathlib import Path

from guildery.domain import episodes
from guildery.domain.supervision import Thresholds
from guildery.service._tick_pass import Pass, Ports

STEP = "3''' supervise"
CARDS = "runtime/supervision/cards"
DEDUP_DAYS = 2


def supervise(p: Pass, x: Ports) -> None:
    if p.followup:
        return p.step(f"{STEP}: skipped (--followup)")
    if p.switches.on("NO_IMPROVE"):
        return p.step(f"{STEP}: skipped (operating/NO_IMPROVE)")
    if p.switches.on("PAUSE"):
        return p.step(f"{STEP}: skipped (operating/PAUSE)")
    sup = x.supervision
    scans = {s.card_class.card: s for s in sup.scan()} if sup is not None else {}
    kept = {f.stem for f in _glob(p.home / CARDS)}
    if not scans and not kept:
        return p.step(f"{STEP}: no orchestrated card")
    now = p.clock()
    th = Thresholds.of(p.settings.number)
    seen = _Seen(p, sup)
    written = 0
    for cid in sorted(set(scans) | kept):
        try:
            written += _card(p, cid, scans.get(cid), th, now, seen)
        except Exception as e:   # one card never stops the others
            p.log(f"supervise: {cid} failed ({type(e).__name__}: {e})")
    if x.custody is not None and x.cards is not None:
        try:
            x.custody.settle(x.cards.journals(), [s.card_class for s in scans.values()], dry=p.dry)
        except Exception as e:   # custody never stops the step
            p.log(f"supervise: custody failed ({type(e).__name__}: {e})")
    p.step(f"{STEP}: {len(scans)} orchestrated card(s), {written} incident(s), wake {_mode(p)}")


def _mode(p: Pass) -> str:
    """SUP_WAKE: off (default, and any unknown word), dry or on."""
    m = (p.settings.get("SUP_WAKE") or "off").strip()
    return m if m in ("off", "dry", "on") else "off"


class _Seen:
    """What the closing episodes need, read once and only if one closes: the action ledger, the episodes already logged."""

    def __init__(self, p: Pass, sup):
        self._p, self._sup = p, sup
        self._actions: list[dict] | None = None
        self._logged: set[str] | None = None

    def actions(self) -> list[dict]:
        if self._actions is None:
            self._actions = []
            try:
                text = (self._p.home / episodes.ACTIONS).read_text(errors="replace")
            except OSError:
                text = ""
            for line in text.splitlines():
                try:
                    a = json.loads(line)
                except ValueError:
                    continue
                if isinstance(a, dict):
                    self._actions.append(a)
        return self._actions

    def logged(self) -> set[str]:
        if self._logged is None:
            self._logged = {i.episode for i in self._sup.incidents(DEDUP_DAYS) if i.episode} if self._sup is not None else set()
        return self._logged


def _card(p: Pass, cid: str, scan, th: Thresholds, now, seen: _Seen) -> int:
    """One card's episodes moved, its incidents written, its state kept: the number of incidents written."""
    path = p.home / CARDS / f"{cid}.json"
    prev = p.store.read(path)
    prev = prev if isinstance(prev, dict) else {}
    c, sig = (scan.card_class, scan.signals) if scan is not None else (None, None)
    open_, ended = episodes.step(episodes.load(prev.get("episodes")), c, sig, th, now)
    n = 0
    for e in ended:
        doc = episodes.incident(e, seen.actions())
        if doc["episode"] in seen.logged():
            continue
        seen.logged().add(doc["episode"])
        if p.dry:
            p.act("log", "incident.card", cid)
        else:
            p.store.log("incident.card", when=now, **doc)
        n += 1
    if c is None or c.cls == "closed":
        if path.exists():
            p.remove(path)
        return n
    state = {"class": c.cls, "key": c.key, "since": c.since.isoformat() if c.since else None, "episodes": episodes.dump(open_)}
    if state != prev:
        p.write(path, state)
    return n


def _glob(d: Path) -> list[Path]:
    try:
        return sorted(d.glob("*.json"))
    except OSError:
        return []
