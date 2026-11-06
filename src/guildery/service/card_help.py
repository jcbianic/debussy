"""card_help: an orchestrator's call for help to the task-master that holds its card (SUP-18), `bin/guildery card <id> help "text"`.

The orchestrator of a card is stuck in a way its own verbs do not settle (a refusal it cannot read, a land message it does not
understand, a worktree it fears is broken): it tells the task-master in charge, which answers by acting on the card (its verbs), never
by writing back. One verb:

  ask(card, text) -> str   the text in the holder's inbox from `card-<id>` (Supervision.post; the task-master reads it as advice
                           asked for, never as the Director's word), then shown to it now (Supervision.wake with deliver=True: its
                           session is resumed with it; every gate of a wake holds, so a held one waits for the tick's next pass).

Refused (CardRefused 3) while operating/NO_IMPROVE holds, when the caller is not the card's own orchestrator session (`card-<id>`),
when the card is in no custody, and past CAP calls a card and Paris day; 2 for a text that is empty or over CHARS; 1 for a card that
does not exist. One line of the action ledger per call (`by` card-<id>, verb help): the cap counts those.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping

from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.card_journal import CardJournal, CardRefused
from guildery.service.custody import Custody, slots_of
from guildery.service.sessions import Sessions
from guildery.service.supervision import ACTIONS, Supervision
from guildery.service.switches import Switches, caller_role

CHARS = 1000
CAP = 2   # calls a card and a Paris day


class CardHelp:
    """`home` the state, `supervision` the inbox, the wake and the ledger (supervised: the wake it opens settles itself), `cards`
    the journals, `custody` who holds a card; `environ` the caller's (GUILDERY_SESSION_ID)."""

    def __init__(self, home: Path | str, store: StateStore, settings: Settings, supervision: Supervision, cards: CardJournal,
                 custody: Custody, *, clock: Callable[[], datetime] | None = None, environ: Mapping[str, str] | None = None):
        self._home, self._store, self._settings = Path(home), store, settings
        self._sup, self._cards, self._custody = supervision, cards, custody
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._environ = dict(environ or {})

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None) -> "CardHelp":
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(code_root, env)
        state = Path(settings.get("GUILDERY_HOME") or code_root)
        store = StateStore(state)
        cards = CardJournal.for_tree(code_root, env)
        sessions = Sessions.for_tree(code_root, env, supervised=True)
        return cls(state, store, settings, Supervision(state, store, settings, cards, sessions, environ=env), cards,
                   Custody(state, store, slots=slots_of(settings)), environ=env)

    def ask(self, card: str, text: str) -> str:
        text = text.strip()
        if not text:
            raise CardRefused(2, "help: a text", ("text: empty",))
        if len(text) > CHARS:
            raise CardRefused(2, f"help: {len(text)} characters, {CHARS} at most", (f"text: {CHARS} characters at most",))
        self._cards.thread(card)   # 2 a bad id, 1 no such card, 3 not orchestrated
        who = caller_role(self._home, self._environ, self._settings)
        if who != f"card-{card}":
            raise CardRefused(3, f"help: only the orchestrator of {card} (card-{card}) calls for help ({who or 'no session'} called)")
        switches = Switches(self._home, self._settings)
        if switches.on("NO_IMPROVE"):
            raise CardRefused(3, switches.refusal("NO_IMPROVE"))
        journal = self._cards.journals().get(card)
        if journal is None or journal.verdict == "close":
            raise CardRefused(3, f"help: {card} is closed")
        holder = self._custody.holder(card)
        if holder is None:
            raise CardRefused(3, f"help: {card} is in no task-master's custody")
        if self._today(who, card) >= CAP:
            raise CardRefused(3, f"help: {CAP} calls a card and a day, spent: the task-master has them; wait for it")
        self._sup.post(holder, text, sender=who)
        self._sup.act(who, "help", card=card, result=f"ok {holder}")
        try:
            woke = self._sup.wake(holder, by=who, deliver=True)
        except Exception as e:   # the message is in the inbox: the tick shows it
            return f"{holder} told; it will read it at the tick's next pass ({type(e).__name__})"
        if woke.status == "opened":
            return f"{holder} told, and its session resumed with it ({woke.run})"
        return f"{holder} told; it reads it at the tick's next pass ({woke.cause or woke.status})"

    def _today(self, who: str, card: str) -> int:
        """The calls of `who` on `card` in the Paris day of now (the ledger's `help` lines that went ok)."""
        day = self._clock().astimezone(PARIS).date().isoformat()
        p = self._home / ACTIONS
        n = 0
        for line in (p.read_text(errors="replace").splitlines() if p.is_file() else []):
            try:
                a = json.loads(line)
            except ValueError:
                continue
            if isinstance(a, dict) and a.get("verb") == "help" and a.get("by") == who and a.get("card") == card \
                    and str(a.get("result") or "").startswith("ok") and str(a.get("at") or "")[:10] == day:
                n += 1
        return n
