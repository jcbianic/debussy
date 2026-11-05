"""supervision_board: what the console's Supervision panel reads, one overview of the supervisors (SUP-12, design § 8.6).

    board = SupervisionBoard.for_tree(code_root)
    board.overview()    # a dict, datetimes as aware datetimes: the caller (the gateway) puts it on the wire

Read-only: nothing is written, no session settled (the records as they stand). Its own service so that Supervision keeps its
seven verbs and Custody its writer's methods: it reads the registry through Custody.registry() and the files those two write.

  at           the instant of the read: every age is the reader's to compute from it (no age is served)
  mode         SUP_WAKE (guildery.domain.supervision_board.mode); paused: NO_IMPROVE, else PAUSE, else None
  instances    the registry (runtime/supervision/tm/<id>.json), retired ones included: failures, down, slots
  down         the live instances down (2 failed wakes in a row), then the Board Master when it is
  board_master state (absent while operating/prompts/boardmaster.md is missing), failures (runtime/supervision/boardmaster.json)
"""
from __future__ import annotations

import os
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping

from guildery.domain import moment, supervision_board as rules
from guildery.domain.custody import Instance
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.custody import Custody
from guildery.service.sessions import Session, Sessions
from guildery.service.supervision import ROLE_PROMPTS, SUP, WAKES
from guildery.service.switches import Switches

BOARD_MASTER = SUP + "/boardmaster.json"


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
        switches = Switches(self._home, self._settings)
        paused = next((f for f in ("NO_IMPROVE", "PAUSE") if switches.on(f)), None)
        instances = [self._instance(i) for i in self._custody.registry().instances]
        bm = self._board_master()
        down = [i["id"] for i in instances if i["down"]] + (["boardmaster"] if bm["state"] == "down" else [])
        return {"at": now, "mode": rules.mode(self._settings.get("SUP_WAKE")), "paused": paused, "down": down,
                "instances": instances, "board_master": bm}

    # ------------------------------------------------------------------ parts

    def _instance(self, inst: Instance) -> dict:
        return {"id": inst.id, "board": inst.board, "created_at": inst.created_at, "retired_at": inst.retired_at,
                "failures": inst.failures, "last_failure_at": inst.last_failure_at,
                "down": inst.retired_at is None and rules.down(inst.failures),
                "slots": [{"card": s.card, "assigned_at": s.assigned_at, "ended_at": s.ended_at, "outcome": s.outcome}
                          for s in inst.slots]}

    def _board_master(self) -> dict:
        doc = self._doc(BOARD_MASTER)
        failures = doc.get("failures") if isinstance(doc.get("failures"), int) and not isinstance(doc.get("failures"), bool) else 0
        running = self._wake_run("boardmaster")
        return {"state": rules.board_master_state(prompt=(self._home / ROLE_PROMPTS["boardmaster"]).is_file(), failures=failures,
                                                  running=running is not None and running.running),
                "failures": failures}

    def _wake_run(self, role: str) -> Session | None:
        """The session record the role's last wake names (runtime/supervision/wakes/<role>.json), None without one."""
        run = self._doc(WAKES.format(role)).get("run")
        if not isinstance(run, str) or not run:
            return None
        return next((s for s in self._runs() if s.id == run), None)

    def _doc(self, rel: str) -> dict:
        doc = self._store.read(self._home / rel)
        return doc if isinstance(doc, dict) else {}


def _when(v) -> datetime | None:
    return moment.parse(v) if isinstance(v, str) and v else None
