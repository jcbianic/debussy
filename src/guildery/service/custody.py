"""custody: the task-masters' registry, runtime/supervision/tm/<instance>.json, read and written (SUP-8, design § 7, § 8.3).

    c = Custody.for_tree(code_root)          # slots=: a new instance's slot count (SUP_TM_SLOTS, 5), recorded in its file
    c.settle(journals, classes, dry=False)    # the tick, each pass: assign, release, spawn, retire (guildery.domain.custody.plan)
    c.registry()                              # Registry: every instance, the retired ones too
    c.holder("a1")                            # the instance holding the card, None when none does
    c.reassign("a1", "new", by="boardmaster") # the instance that holds it now
    c.wake_ended("tm-self-1", run, status)    # the instance's consecutive failed wakes after this one (wake=: the tick's
                                              # `wake` sub-document, written in the same write as the count)
    c.mark("tm-self-1", wake)                 # the tick's `wake` sub-document of the instance (SUP-11), written whole

One file per instance: {id, board, created_at, retired_at?, slots: [{card, assigned_at, ended_at?, outcome?}], failures,
last_failure_at?}. Its other keys (`wake`: the tick's, written by `mark`) are carried: read and written back as they are. Every write holds runtime/supervision/registry.lock and reads the registry again inside it; only the files that changed
are written. A file that is not an instance is set aside, never repaired (the Director's): the registry is the readable
instances (Registry.unreadable names the others), settle goes on with them and leaves unassigned the cards the unreadable
file may hold (custody.plan's `hidden`: a card is assigned only if its start is later than that file's last write); reassign
refuses while one is there. A plan that breaks custody's rules is refused whole: nothing written. Both are said by a
`custody.refused` event and an incident.board custody-orphan (settle's: once per distinct set of faults, kept in
runtime/supervision/custody-refused.json until a clean pass). `settle` takes the journals, not only the classes: a closed card has no class (the scan leaves it out),
and its slot must still end. At an instance's retirement, `## Retired <at>` and the table of its slots are
appended to its memo memory/log/supervision/<instance>.md, under what its sessions wrote there.

Events: custody.spawn, custody.assign, custody.release, custody.retire, custody.reassign, custody.failure, custody.refused.
"""
from __future__ import annotations

import os
from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Callable

from guildery.domain import custody
from guildery.domain.card_log import Journal
from guildery.domain.custody import CustodyRefused, Instance, Plan, Registry
from guildery.domain.supervision import CardClass
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore

TM_DIR = "runtime/supervision/tm"
LOCK = "runtime/supervision/registry.lock"
MEMO = "memory/log/supervision/{}.md"
REFUSED = "runtime/supervision/custody-refused.json"   # the faults of settle's last refusal, removed by the next clean pass


class Custody:
    """`home`: the state (GUILDERY_HOME), `store` its files; `clock()` the aware now; `slots`: the slots of an instance spawned
    from now on (an existing one keeps its own)."""

    def __init__(self, home: Path | str, store: StateStore, *, clock: Callable[[], datetime] | None = None,
                 slots: int = custody.CAPACITY):
        self._home, self._store = Path(home), store
        self._slots = slots
        self._clock = clock or (lambda: datetime.now(PARIS))

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None) -> "Custody":
        """The service on the real adapters: the state is the GUILDERY_HOME of the tree `code_root`'s guildery.conf."""
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(code_root, env)
        state = Path(settings.get("GUILDERY_HOME") or code_root)
        return cls(state, StateStore(state), slots=slots_of(settings))

    def registry(self) -> Registry:
        """Every instance whose file reads as one, by board and number."""
        return self._read()[0]

    def holder(self, card: str) -> str | None:
        """The instance holding `card` in a live slot, None when none does."""
        return custody.holder(self.registry(), card)

    def settle(self, journals: Mapping[str, Journal], classes: Iterable[CardClass], *, dry: bool = False) -> Plan:
        """One pass of custody over the orchestrated cards (`journals`, `classes`: the scan's). `dry`: the plan, nothing written.
        An unreadable instance file is set aside (custody.plan's `hidden`: the others go on, the cards it may hold wait, its
        `orphans`), never repaired; a plan that breaks the rules is refused whole. Either is said once per distinct set of
        faults (the Plan's `faults`, else ())."""
        cards = custody.facts(journals, classes)
        skipped = [f"{cid}: context '{j.context}' is no board" for cid, j in sorted(journals.items())
                   if j.mode == "orchestrated" and cid not in cards]   # a fault, not `broken`: the other cards are still settled
        if dry:
            reg, _, bad = self._read()
            return custody.plan(reg, cards, self._clock(), hidden=self._hidden(bad), capacity=self._slots)
        with self._store.lock(LOCK):
            reg, docs, bad = self._read()
            now = self._clock()
            p = custody.plan(reg, cards, now, hidden=self._hidden(bad), capacity=self._slots)
            broken = custody.faults(p.registry)
            faults = sorted(bad + broken + skipped)
            said = self._refused(faults, now, p.orphans if not broken else ()) if faults else ()
            if broken:
                return Plan(reg, faults=said)
            if not faults:
                (self._home / REFUSED).unlink(missing_ok=True)
            self._write(p.registry, docs)
            p = replace(p, faults=said)
        for inst in p.spawned:
            self._store.log("custody.spawn", when=now, instance=inst)
        for card, inst in p.assigned:
            self._store.log("custody.assign", when=now, card=card, instance=inst)
        for card, inst, outcome in p.released:
            self._store.log("custody.release", when=now, card=card, instance=inst, outcome=outcome)
        for inst in p.retired:
            self._store.log("custody.retire", when=now, instance=inst)
            self._memo(next(i for i in p.registry.instances if i.id == inst))
        return p

    def reassign(self, card: str, to: str = "new", *, by: str) -> str:
        """Move `card` to `to` ("new" or an instance with an unused slot) at `by`'s request; the instance that holds it now.
        CustodyRefused (nothing written) when it cannot be moved."""
        with self._store.lock(LOCK):
            reg, docs, bad = self._read()
            if bad:
                raise CustodyRefused(f"the registry has a file that is no instance: {', '.join(bad)}")
            now = self._clock()
            p = custody.reassign(reg, card, to, now, capacity=self._slots)
            if refused := custody.faults(p.registry):
                raise CustodyRefused("; ".join(refused))
            self._write(p.registry, docs)
        (_, src, _), = p.released
        (_, dst), = p.assigned
        self._store.log("custody.reassign", when=now, card=card, by=by, **{"from": src, "to": dst})
        return dst

    def wake_ended(self, instance: str, run: str, status: str, *, wake: Mapping | None = None) -> int:
        """Count the end of `instance`'s wake `run` (custody.FAIL_STATUSES: one failure more; done: back to 0); its consecutive
        failures. `wake`: the tick's sub-document (as `mark`), written in the same locked write, so the count and its
        `counted` mark land together (a tick killed in between never counts one wake twice). CustodyRefused when there is no
        such instance."""
        with self._store.lock(LOCK):
            reg, docs, _ = self._read()
            inst = next((i for i in reg.instances if i.id == instance), None)
            if inst is None:
                raise CustodyRefused(f"{instance}: no such instance")
            now = self._clock()
            after = custody.wake_ended(inst, status, now)
            if wake is not None:
                after = replace(after, extra={**after.extra, "wake": dict(wake)})
            self._write(Registry((after,)), docs)
        if after.failures > inst.failures:
            self._store.log("custody.failure", when=now, instance=instance, run=run, status=status, failures=after.failures)
        return after.failures

    def mark(self, instance: str, wake: Mapping) -> None:
        """Write the tick's sub-document `wake` of `instance`'s file ({digest, seen, flagged, run, at, status, counted, day}), the
        whole of it replaced; settle and wake_ended carry it as they find it. CustodyRefused when there is no such instance."""
        with self._store.lock(LOCK):
            reg, docs, _ = self._read()
            inst = next((i for i in reg.instances if i.id == instance), None)
            if inst is None:
                raise CustodyRefused(f"{instance}: no such instance")
            after = replace(inst, extra={**inst.extra, "wake": dict(wake)})
            self._write(Registry((after,)), docs)

    # ------------------------------------------------------------------ internal

    def _read(self) -> tuple[Registry, dict[str, object], list[str]]:
        """(the instances and the unreadable files' names, {id: the file's JSON as read}, the files that are no instance)."""
        instances, docs, bad = [], {}, []
        for f in sorted((self._home / TM_DIR).glob("*.json")):
            doc = self._store.read(f)
            inst = custody.of_doc(doc)
            if inst is None or inst.id != f.stem:
                bad.append(f"{f.name}: unreadable")
                continue
            instances.append(inst)
            docs[inst.id] = doc
        instances.sort(key=lambda i: (i.board, custody.number(i.id)))
        return Registry(tuple(instances), tuple(b.split(": ", 1)[0] for b in bad)), docs, bad

    def _hidden(self, bad: list[str]) -> dict[str, datetime]:
        """{instance id: its file's last write} of the unreadable files (`bad`); a file gone meanwhile counts as written now."""
        out = {}
        for b in bad:
            name = b.split(": ", 1)[0]
            try:
                out[name.removesuffix(".json")] = datetime.fromtimestamp((self._home / TM_DIR / name).stat().st_mtime, PARIS)
            except OSError:
                out[name.removesuffix(".json")] = self._clock()
        return out

    def _refused(self, faults: list[str], now: datetime, orphans: Iterable[str]) -> tuple[str, ...]:
        """One custody.refused and one incident.board custody-orphan (the faults its detail, the cards left waiting) per
        distinct set of faults (REFUSED keeps the last one said): the same corrupt file is not logged again at every pass.
        The faults when said now, else ()."""
        last = self._store.read(self._home / REFUSED)
        if isinstance(last, dict) and last.get("faults") == faults:
            return ()
        self._store.log("custody.refused", when=now, verb="settle", faults=faults)
        self._store.log("incident.board", when=now, cause="custody-orphan", detail="; ".join(faults), cards=list(orphans))
        self._store.write(REFUSED, {"faults": faults, "at": _iso(now)})
        return tuple(faults)

    def _write(self, reg: Registry, docs: Mapping[str, object]) -> None:
        """Write the instances whose document changed."""
        for inst in reg.instances:
            doc = custody.to_doc(inst)
            if doc != docs.get(inst.id):
                self._store.write(f"{TM_DIR}/{inst.id}.json", doc)

    def _memo(self, inst: Instance) -> None:
        """Append the retirement summary under the instance's memo."""
        path = self._home / MEMO.format(inst.id)
        before = self._store.read(path)
        rows = "".join(f"| {s.card} | {_iso(s.assigned_at)} | {_iso(s.ended_at) if s.ended_at else ''} | {s.outcome or ''} |\n"
                       for s in inst.slots)
        lead = "" if not before else "\n" if before.endswith("\n") else "\n\n"
        self._store.append(path, f"{lead}## Retired {_iso(inst.retired_at)}\n\n| card | assigned | ended | outcome |\n"
                                 f"| --- | --- | --- | --- |\n{rows}")


def slots_of(settings: Settings) -> int:
    """SUP_TM_SLOTS as a whole number of at least 1, else CAPACITY (5)."""
    n = settings.number("SUP_TM_SLOTS", custody.CAPACITY)
    return n if isinstance(n, int) and n >= 1 else custody.CAPACITY


def _iso(d: datetime | None) -> str:
    return d.astimezone(PARIS).isoformat(timespec="seconds") if d else ""
