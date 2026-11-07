"""supervise_verbs: what a supervisor's session may do to a card, `bin/guildery supervise <verb>` (SUP-9, design § 4, § 8.2).

    verbs = SupervisorVerbs.for_tree(code_root)          # the caller is GUILDERY_SESSION_ID's session
    verbs.call(Call("look", card="a1"))                  # Done(code, out, reason)

`call` is the one entry point: every guard holds inside it, whoever calls, in this order:
  1. the arguments (each verb's `needs`, its text limit, a valid card id): Done 2, nothing written;
  2. the caller: a task-master's (tm-<board>-<n>) or the Board Master's session (switches.supervisor_caller), never a
     dispatcher, another session or none;
  3. the verb is one of its kind's (guildery.domain.supervise_caps.RULES), and SUP_BM_ACTS allows it to the Board Master
     (supervise_caps.acts_refusal: off look, aside, memo, report; talk adds note, tell-director, message; on all);
  4. operating/NO_IMPROVE holds every verb;
  5. a card verb's card is live: in Supervision.scan(), class not closed;
  6. a task-master holds it in custody (Custody.holder); the Board Master holds every card of the self board only (a product
     card, Scan.board not self, is held by its task-master alone);
  7. the card's class, 8. the caps (supervise_caps.refusal over the ledger, the Paris day, the card's board: no rebase or reland on
     a product card, no escalate by a board without a Board Master; `message` to such a board's task-master is refused);
  9. the effect, then one line of the ledger `ok …` (Supervision.act: by the instance, the verb, the card, its run or, for a verb
     on no card, the caller's session, the episode). A resident's session is one wake per turn: `<session>#<turn>`, from
     wakes/<instance>.json, for the « per wake » caps and the ledger's run.
Steps 2 to 8 refuse with Done 3 and one ledger line `refused: <why>`, and write nothing else (a log is allowed under NO_IMPROVE).
The caps are read and the line written under runtime/supervision/verbs.lock, so two calls never both pass a cap. The check of
an aside's day's cap and its reservation also hold runtime/supervision/wake.lock (taken inside verbs.lock, never the other
way: a wake holds wake.lock alone), so an aside and a wake at once never both pass the family's cap. An aside's turn (up to
SUP_ASIDE_TIMEOUT_S) runs outside them: under the locks a `pending` line reserves SUP_ASIDE_USD (supervise_caps counts it
in both caps), after the turn its final line (same `hold` id) supersedes it; a turn killed meanwhile leaves the reservation counted.

The episode a cap « per episode » counts in comes from `episode(card_class)`: supervise_caps.default_episode, `<card>:<class>:<key>`
(for_tree passes no other).

Verbs: look (class, run, tool in flight, engine and land state, the run's last 40 steps); aside (a side question on a digest of
the card: the look's text with the run's last 60 steps and the journal's tail, one no-tools turn of the scout model capped at
SUP_ASIDE_USD through SideAsk, or, SUP_ASIDE_FORK idle or live, a fork of the run's own session, supervise_caps.aside_tier; the answer to the caller and to memory/log/supervision/asides.jsonl {at, by, card, run, q, a,
tier, cost_usd}, never through Sessions.tell nor the journal; its cost in the ledger's line, a failed turn's too); note (a journal line `note` from
taskmaster, CardJournal.record, signed by the journal); memo (replaces memory/log/supervision/<instance>.md); escalate (a
message in the Board Master's inbox, Supervision.post); nudge (Sessions.tell to the card's last run, sender taskmaster: a
resume, it costs a run) and rebase (the tick's own short session card-rebase-<card>, opened by the verb on the card's worktree with _tick_land's text and budget, refused while a run of the card goes); retry (runtime/cards/<id>.retry {at, by, run}: the tick
zeroes the tries and resumes the run it names); stop (under the card's lock, the named run still the last and running:
Sessions.stop and a .retry naming it, the tick resumes it once); reland (clears runtime/land/improve-<id> when it holds an exit 4,
under the card's lock: the tick lands again, nothing runs); grant (CARD_RUN_BUDGET_USD more in
runtime/cards/<id>.grant.json, its why the text). The Board Master's: reassign (Custody.reassign), report
(runtime/supervision/board.json report and report_at; board-inklyne.json for boardmaster-inklyne, which holds the Inklyne cards only as boardmaster holds the self ones), tell-director (a line of its outbox, Supervision.reply), message (a file
of a live task-master's inbox from boardmaster, Supervision.post: it wakes it), propose (an idea JSON {idea, cause, evidence,
expected_effect} for the self board, SUP-13: refused under PAUSE, its evidence >= 2 incident episodes of the cause in 7 days and
no open Board Master card on it, supervise_caps.evidence_refusal; only the ids those incidents back kept, supervise_caps.cited; dropped through the `ideas` port, ProposalFlow.idea on the
orchestrated path with source boardmaster; one line of memory/log/supervision/proposals.jsonl).
SUP-17: postmortem (both kinds, 1 per wake, passes SUP_BM_ACTS=off: it writes only the caller's own report): the judgment JSON
of a task-master's own retired instance's post-mortem, or the Board Master's of the oldest roll-up waiting at `facts`
(Postmortems.judge: kept where its evidence holds, once); a retired instance's `memo` is refused, so the `## Retired` table
custody appended to its memo is never replaced.
"""
from __future__ import annotations

import json
import math
import os
import re
import tempfile
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping

from guildery.domain import episodes, supervise_caps
from guildery.domain.card_log import NOTE_TOPICS
from guildery.domain.custody import CustodyRefused
from guildery.domain.moment import PARIS
from guildery.domain.supervision import CardClass
from guildery.repository.settings import Settings
from guildery.repository.side_ask import Answer, Ask, ClaudeAsk, SideAsk
from guildery.repository.state_store import StateStore
from guildery.service import _tick_land
from guildery.service._tick_cards import GRANT, RETRY, VERBS_LOCK
from guildery.service.card_journal import ID, CardJournal, CardRefused
from guildery.service.custody import Custody, slots_of
from guildery.service.postmortems import DIR as PM_DIR, PostmortemRefused, Postmortems
from guildery.service.proposal_flow import FlowRefused, ProposalFlow
from guildery.service.sessions import Session, SessionError, Sessions
from guildery.service.supervision import (ACTIONS, ASIDES, ENGINE, LAND, MEMO, PROPOSALS, SUP, WAKE_LOCK, WAKES, Scan, Supervision,
                                          board_report, landed_cards, proposals, run_usd)
from guildery.service.switches import Switches, supervisor_caller

LOCK = VERBS_LOCK   # runtime/supervision/verbs.lock: the tick reads a .retry under it too
CARD_LOCK = "runtime/cards/{}.lock"   # the card's lock, card_journal's
STEPS = 40
VERBS = tuple(supervise_caps.RULES)   # the verbs of `call`
_INSTANCE = re.compile(r"tm-[a-z0-9]+-[0-9]+")
IDEA = """{idea}

Cause : {cause} — épisodes d'incident : {episodes}.
Effet attendu : {effect}
(Proposée par le Board Master, supervise propose.)"""
FORK_FRAME = """[A side question from {who}, a supervisor of this card. This is a separate, lightweight fork of your conversation: \
you have NO tools, nothing you write here joins your run, and only {who} reads it. Answer only from what you already know from \
the conversation, in a few sentences.]

"""
ASIDE_STEPS = 60      # the run's steps in an aside's digest
JOURNAL_TAIL = 20     # the journal's lines in an aside's digest
ASIDE_FRAME = """You are a separate, lightweight side agent answering one question of {who}, a supervisor of the Guildery's \
orchestrated cards, about one card. You have NO tools and no access to the run: answer only from the digest below (the card's \
state, its run's last steps, its journal's tail). Be brief, a few sentences; say plainly when the digest does not tell. Your \
answer goes to {who} alone, never to the run or the Director.
"""


@dataclass(frozen=True)
class Call:
    """One verb and its arguments (the ones it does not take stay empty)."""
    verb: str
    card: str = ""
    text: str = ""
    run: str = ""
    topic: str = ""
    to: str = ""


@dataclass(frozen=True)
class Done:
    """code: 0 done (`out` the text for the caller), 2 invalid, 3 refused (`reason` why), 1 failed."""
    code: int
    out: str = ""
    reason: str = ""


class _Refused(Exception):
    def __init__(self, reason: str, code: int = 3):
        super().__init__(reason)
        self.reason, self.code = reason, code


class _Failed(Exception):
    """The effect failed after spending: the ledger's `failed` line keeps its cost."""

    def __init__(self, reason: str, cost: float | None = None):
        super().__init__(reason)
        self.reason, self.cost = reason, cost


class SupervisorVerbs:
    """`home`: the state (GUILDERY_HOME); `supervision` its scan and ledger, `cards` its journals, `sessions` its runs, `custody` the
    task-masters' registry; `clock()` the aware now; `environ` the caller's (GUILDERY_SESSION_ID); `episode(card_class)` the
    episode of a card's class; `asker` the side questions of `aside` (default: ClaudeAsk, the `claude` of PATH); `ideas(text)`
    the port `propose` drops its idea through, the card's id back, ValueError when refused (for_tree: ProposalFlow.idea on
    the orchestrated path, source boardmaster)."""

    def __init__(self, home: Path | str, store: StateStore, settings: Settings, supervision: Supervision, cards: CardJournal,
                 sessions: Sessions, custody: Custody, *, clock: Callable[[], datetime] | None = None,
                 environ: Mapping[str, str] | None = None, episode: Callable[[CardClass], str] = supervise_caps.default_episode,
                 asker: SideAsk | None = None, ideas: Callable[[str], str] | None = None):
        self._home, self._store, self._settings = Path(home), store, settings
        self._ideas = ideas
        self._sup, self._cards, self._sessions, self._custody = supervision, cards, sessions, custody
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._environ = dict(environ or {})
        self._episode = episode
        self._asker = asker or ClaudeAsk(_prices(settings))

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None) -> "SupervisorVerbs":
        """The service on the real adapters: guildery.conf of the tree `code_root`, its GUILDERY_HOME the state, the caller's
        `environ` (default: this process's) for every service, its Sessions supervised (a resume it starts settles itself)."""
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(code_root, env)
        state = Path(settings.get("GUILDERY_HOME") or code_root)
        store = StateStore(state)
        cards = CardJournal.for_tree(code_root, env)
        sessions = Sessions.for_tree(code_root, env, supervised=True)
        def ideas(text: str) -> str:
            try:
                return ProposalFlow.for_tree(state, store, settings).idea(text, mode="orchestrated", source="boardmaster")
            except FlowRefused as e:
                raise ValueError(str(e)) from e
        return cls(state, store, settings, Supervision(state, store, settings, cards, sessions, environ=env), cards, sessions,
                   Custody(state, store, slots=slots_of(settings)), environ=env, ideas=ideas)

    def call(self, c: Call) -> Done:
        """The verb `c`, its guards first (the module's doc): Done 0, 2 invalid, 3 refused (one ledger line), 1 failed."""
        rule = supervise_caps.RULES.get(c.verb)
        if rule is None:
            return Done(2, reason=f"unknown verb: {c.verb}")
        if fault := _faults(c, rule):
            return Done(2, reason=fault)
        who = supervisor_caller(self._home, self._environ, self._settings)
        kind = supervise_caps.kind_of(who)
        wake = self._environ.get("GUILDERY_SESSION_ID") or ""
        doc = self._store.read(self._home / WAKES.format(who)) if wake and who else None
        if isinstance(doc, dict) and doc.get("run") == wake and doc.get("resident") is True and isinstance(doc.get("turn"), int):
            wake = f"{wake}#{doc['turn']}"   # a resident's "wake" is its turn: the per-wake caps count per turn
        by = who or "not-a-supervisor"
        ctx = {"card": c.card, "run": c.run or ("" if rule.card else wake)}
        if not kind:
            return self._refuse(by, c, ctx, f"{by}: only a task-master's or the Board Master's session calls a supervisor verb")
        if kind not in rule.who:
            return self._refuse(by, c, ctx, supervise_caps.refusal(c.verb, kind=kind, now=self._clock(), tz=PARIS))
        if held := supervise_caps.acts_refusal(c.verb, kind, (self._settings.get("SUP_BM_ACTS") or "off").strip()):
            return self._refuse(by, c, ctx, held)
        switches = Switches(self._home, self._settings)
        if switches.on("NO_IMPROVE"):
            return self._refuse(by, c, ctx, switches.refusal("NO_IMPROVE"))
        scan = None
        if rule.card:
            scan = next((s for s in self._sup.scan() if s.card_class.card == c.card and s.card_class.cls != "closed"), None)
            if scan is None:
                return self._refuse(by, c, ctx, f"{c.card}: no live orchestrated card")
            ctx.update(run=c.run or scan.signals.run_id, episode=self._episode(scan.card_class))
            holder = self._custody.holder(c.card) if kind == supervise_caps.TM else (who if scan.board == supervise_caps.board_of(who) else None)
            if holder != who:
                return self._refuse(by, c, ctx, f"{c.card}: not in {who}'s custody ({holder or 'no one'} holds it)")
        effect = lambda: getattr(self, "_" + c.verb.replace("-", "_"))(c, who, scan)   # noqa: E731
        with self._store.lock(self._home / LOCK):
            why = supervise_caps.refusal(c.verb, kind=kind, card_class=scan.card_class.cls if scan else "", lines=self._ledger(),
                                         by=who, card=c.card, episode=ctx.get("episode", ""), wake=wake, now=self._clock(), tz=PARIS,
                                         card_board=scan.board if scan else "")
            if why:
                return self._refuse(by, c, ctx, why)
            if c.verb != "aside":
                return self._effect(by, c, ctx, effect)
            with self._store.lock(self._home / WAKE_LOCK):   # the wakes' gate too (always verbs.lock, then wake.lock)
                if why := self._aside_cap(who):
                    return self._refuse(by, c, ctx, why)
                hold = self._reserve(by, ctx)
        return self._effect(by, c, ctx, effect, hold)   # the turn, the verbs' lock released: its reservation stands for it

    def _effect(self, by: str, c: Call, ctx: dict, effect: Callable[[], tuple[str, str, float | None]], hold: dict | None = None) -> Done:
        """`effect` run, then its line of the ledger: `ok …`, `failed: …` (Done 1) or a refusal (Done 3). With `hold` (an aside's
        reservation), the line carries its id and a failure's unknown cost is the reserved one."""
        try:
            out, said, cost = effect()
        except _Refused as e:
            if e.code != 3:
                return Done(e.code, reason=e.reason)
            return self._refuse(by, c, ctx, e.reason)
        except _Failed as e:
            self._line(by, c.verb, ctx, e.cost, f"failed: {e.reason}", hold)
            return Done(1, reason=e.reason)
        except OSError as e:
            self._line(by, c.verb, ctx, hold["cost_usd"] if hold else None, f"failed: {e}", hold)
            return Done(1, reason=f"{c.verb}: {e}")
        self._line(by, c.verb, ctx, cost, "ok" + (f" {said}" if said else ""), hold)
        return Done(0, out)

    # ------------------------------------------------------------------ the verbs: (text for the caller, what the ledger says)

    def _look(self, c: Call, who: str, scan: Scan) -> tuple[str, str, float | None]:
        return self._card_text(scan, STEPS), "", None

    def _aside(self, c: Call, who: str, scan: Scan) -> tuple[str, str, float | None]:
        """A side question, capped at SUP_ASIDE_USD, through SideAsk (no tools, no session kept). The tier: the fork of the
        card's last run's session (supervise_caps.aside_tier: SUP_ASIDE_FORK idle or live, a Claude Code run whose session,
        transcript and folder are there, its context within the budget), on its model in its folder; else the digest of the
        card (its state, its run's last ASIDE_STEPS steps, its journal's tail) on the scout model. A fork that fails having
        spent nothing (no cost said, not a timeout) falls back once to the digest. The answer goes to the caller and to
        memory/log/supervision/asides.jsonl; never to the run, its session or the card's journal. A turn that fails is
        _Failed with its cost (SUP_ASIDE_USD when unknown), nothing kept. Run outside the verbs' lock, its reservation written
        first (`call`); the fork and its fallback share SUP_ASIDE_TIMEOUT_S (100 s), under a supervisor's Bash tool's 120 s."""
        usd = self._settings.number("SUP_ASIDE_USD", 0.5)
        sessions = self._sessions.list(settle=False)
        q = c.text.strip()
        deadline = time.monotonic() + self._settings.number("SUP_ASIDE_TIMEOUT_S", 100)
        run = next((s for s in sessions if s.id == scan.signals.run_id), None) if scan.signals.run_id else None
        tier, a = "digest", None
        if run is not None and self._fork_tier(run, usd) == "fork":
            tier = "fork"
            a = self._asker.ask(Ask(FORK_FRAME.format(who=who) + q + "\n", run.model, usd, run.cwd, resume=run.session,
                                    timeout_s=deadline - time.monotonic()))
            if a.code not in (0, 124) and not a.cost_usd:
                tier, a = "digest", None
                if deadline - time.monotonic() < 1:
                    a = Answer(124)
        if a is None:
            with tempfile.TemporaryDirectory(prefix="guildery-aside-") as private:   # 0700, removed after: never shared /tmp
                a = self._asker.ask(Ask(self._digest(c.card, scan, who, q), self._settings.get("MODEL_scout") or "claude-haiku-4-5",
                                        usd, private, timeout_s=deadline - time.monotonic()))
        if a.code != 0:
            why = "timeout" if a.code == 124 else "claude not found" if a.code == 127 else "budget spent" if a.capped else f"exit {a.code}"
            raise _Failed(f"aside: {why}{': ' + ' '.join(a.text.split())[:200] if a.text.strip() else ''}",
                          usd if a.cost_usd is None else a.cost_usd)
        cost = a.cost_usd if a.cost_usd is not None else usd
        line = {"at": self._clock().astimezone(PARIS).isoformat(timespec="seconds"), "by": who, "card": c.card,
                "run": scan.signals.run_id, "q": q, "a": a.text.strip(), "tier": tier, "cost_usd": cost}
        self._store.append(self._home / ASIDES, json.dumps(line, ensure_ascii=False) + "\n")
        return a.text.strip() + "\n", tier, cost

    def _fork_tier(self, run: Session, usd: float) -> str:
        """supervise_caps.aside_tier of `run`: SUP_ASIDE_FORK, its record, and MODEL_PRICES' input price of its model."""
        prices = _prices(self._settings)
        price = prices.get(run.model) or prices.get(re.sub(r"-\d{8}$", "", run.model)) or prices.get("*") or {}
        price_in = price.get("in") if isinstance(price, dict) and isinstance(price.get("in"), (int, float)) else None
        tokens = run.raw.get("context_tokens")
        return supervise_caps.aside_tier(
            self._settings.get("SUP_ASIDE_FORK") or "off", agent=run.agent, session=run.session,
            transcript=bool(run.transcript) and Path(run.transcript).is_file(), cwd=bool(run.cwd) and Path(run.cwd).is_dir(),
            running=run.running, context_tokens=tokens if isinstance(tokens, int) and not isinstance(tokens, bool) else None,
            price_in=price_in, budget_usd=usd)

    def _digest(self, card: str, scan: Scan, who: str, question: str) -> str:
        try:
            entries = self._cards.thread(card)[-JOURNAL_TAIL:]
        except CardRefused:
            entries = []
        journal = [f"- {e.get('at', '')} {e.get('from', '')} {e.get('kind', '')}: "
                   f"{' '.join(str(e.get('text') or e.get('verdict') or e.get('state') or '').split())[:300]}" for e in entries]
        return (ASIDE_FRAME.format(who=who) + "\n## The card\n" + self._card_text(scan, ASIDE_STEPS)
                + f"\n## Its journal, last {JOURNAL_TAIL} lines\n" + ("\n".join(journal) or "(empty)")
                + f"\n\n## The question of {who}\n{question}\n")

    def _card_text(self, scan: Scan, steps: int) -> str:
        """What `look` prints: the class, the run, its activity, the engine and land state, the run's last `steps` steps."""
        k, g = scan.card_class, scan.signals

        def age(t: datetime | None) -> str:
            return f"{max(0, int((scan.at - t).total_seconds())) // 60} min" if t else "-"

        engine = self._store.read(self._home / ENGINE.format(k.card))
        engine = engine if isinstance(engine, dict) else {}
        rows = [f"{k.card} · {k.cls}{' (judgment)' if k.judgment else ''} · key {k.key or '-'} · since {age(k.since)}",
                f"run {g.run_id} {g.run_status}" if g.run_id else "no run",
                f"activity {age(g.activity_at)} · tool in flight {g.in_flight.name + ' ' + age(g.in_flight.since) if g.in_flight else '-'}"
                f" · live sub-agents {g.subagents_live}",
                f"engine: respawns {engine.get('respawns', 0)} · budget_said {bool(engine.get('budget_said'))}"
                f" · held_since {engine.get('held_since') or '-'}",
                f"land: {'refused ' + str(g.land_refusal[0]) + ', tries ' + str(g.land_refusal[1]) + ', ' + age(g.land_since) if g.land_refusal else '-'}",
                f"awaiting the Director: {g.wait_item + ' · ' + age(g.wait_since) if g.wait_since else '-'}"]
        if g.run_id:
            try:
                found = self._sessions.output(g.run_id, steps=steps, settle=False).steps
            except SessionError:
                found = ()
            rows.append(f"last {steps} steps:")
            rows += [f"- {s.at or ''} {s.kind}: {' '.join(str(s.text).split())[:300]}" for s in found] or ["(none)"]
        return "\n".join(rows) + "\n"

    def _note(self, c: Call, who: str, scan: Scan) -> tuple[str, str, float | None]:
        try:
            line = self._cards.record(c.card, "note", "taskmaster", text=c.text.strip(), topic=c.topic,
                                      episode=self._episode(scan.card_class))
        except CardRefused as e:
            raise _Refused(f"note: {e}", e.code if e.code in (2, 3) else 1) from e
        return f"note {c.card} ({c.topic}) {line['at']}\n", c.topic, None

    def _memo(self, c: Call, who: str, scan: None) -> tuple[str, str, float | None]:
        if supervise_caps.kind_of(who) == supervise_caps.TM and self._retired(who):
            raise _Refused(f"memo: {who} is retired: its memo ends with its `## Retired` table; judge your report with "
                           "`supervise postmortem`")
        self._store.write(self._home / MEMO.format(who), c.text.strip() + "\n")
        return f"memo {MEMO.format(who)}\n", "", None

    def _retired(self, who: str) -> bool:
        inst = next((i for i in self._custody.registry().instances if i.id == who), None)
        return inst is not None and inst.retired_at is not None

    def _postmortem(self, c: Call, who: str, scan: None) -> tuple[str, str, float | None]:
        """The caller's own post-mortem judged (the module's doc)."""
        pm = Postmortems(self._home, self._store, self._settings, journals=self._cards.journals,
                         runs=lambda: self._sessions.list(settle=False), clock=self._clock)
        if who == supervise_caps.BM:
            waiting = sorted((d for d in pm.list(kind="bm") if d.get("status") == "facts"), key=lambda d: str(d.get("facts_at") or ""))
            if not waiting:
                raise _Refused("postmortem: no roll-up waits for the Board Master's judgment")
            id = str(waiting[0]["id"])
        else:
            if not self._retired(who):
                raise _Refused(f"postmortem: {who} is not retired: its report comes once its cards all ended")
            id = who
        try:
            doc = pm.judge(id, c.text, by=who, run=self._environ.get("GUILDERY_SESSION_ID") or "")
        except PostmortemRefused as e:
            raise _Refused(f"postmortem: {e}") from None
        dropped = "".join(f"dropped: {f}\n" for f in doc.get("dropped") or [])
        return f"postmortem {id} judged ({PM_DIR}/{id}.md)\n{dropped}", id, None

    def _escalate(self, c: Call, who: str, scan: None) -> tuple[str, str, float | None]:
        path = self._sup.post(supervise_caps.bm_of(supervise_caps.board_of(who)), c.text.strip(), sender=who)
        mode = (self._settings.get("SUP_BM") or "off").strip()
        if mode != "on":   # its inbox waits unread: the task-master must know its note on the card is the only signal
            return (f"escalated to the Board Master's inbox ({path.name}), but the Board Master is off (SUP_BM={mode}): nobody reads "
                    "it now; your `--topic escalated` note on the card is the only signal\n"), path.name, None
        return f"escalated to the Board Master ({path.name})\n", path.name, None

    def _nudge(self, c: Call, who: str, scan: Scan, text: str = "") -> tuple[str, str, float | None]:
        """A message to the card's last run from taskmaster (Sessions.tell): a resume when none goes, else it waits. Told or
        queued after a held resume (the message is written first), it is done; an invalid tell (2) is refused."""
        run = scan.signals.run_id
        if not run:
            raise _Refused(f"{c.verb}: {c.card} has no run to tell")
        try:
            told = self._sessions.tell(run, text or c.text.strip(), sender="taskmaster")
        except SessionError as e:
            if e.code == 2 or e.cause == "CLOSED":   # a closed session (docs/operating/session-module.md § 10): nothing was written
                raise _Refused(f"{c.verb}: {e.reason}") from e
            return f"{c.verb} {c.card}: queued for {run} ({e.reason})\n", "queued", None
        return f"{c.verb} {c.card}: {told.outcome}{' as ' + told.run if told.run else ''}\n", told.outcome, None

    def _rebase(self, c: Call, who: str, scan: Scan) -> tuple[str, str, float | None]:
        """The tick's own short session card-rebase-<card> (guildery.service._tick_land: its text, its budget, `ops`), opened on the
        card's worktree (.worktrees/improve-<card>) for a card the tick does not open one for: a card that is blocked, out of resumes
        or stopped, or whose automatic tries are spent. It rebases the branch on main, settles the conflicts, runs the fast tests
        and commits; the tick lands the branch once its head changed, and leaves card-<card> alone while it runs. Refused while a
        run of the card goes (two sessions would write the branch), while a card-rebase-<card> does, and when the card has no
        worktree; a start the limits hold is refused (the cap is not spent)."""
        sig, role = scan.signals, f"card-rebase-{c.card}"
        tree = self._home / ".worktrees" / f"improve-{c.card}"
        if sig.run_status == "running":
            raise _Refused(f"rebase: card-{c.card} has a run going ({sig.run_id}): two sessions would write improve-{c.card}; "
                           "`nudge` it, or wait for its end")
        if any(s.running and s.role == role for s in self._sessions.list(settle=False)):
            raise _Refused(f"rebase: {role} is already running")
        if not tree.is_dir():
            raise _Refused(f"rebase: {c.card} has no worktree (.worktrees/improve-{c.card}) to rebase")
        try:
            run = self._sessions.open(role, _tick_land.REBASE, cwd=str(tree), dept="ops", budget_usd=_tick_land.REBASE_USD)
        except SessionError as e:
            if e.code == 3:
                raise _Refused(f"rebase: {e.reason}") from e
            raise _Failed(f"rebase: {e.reason}") from e
        return f"rebase {c.card}: {role} started as {run.id} on .worktrees/improve-{c.card}\n", run.id, None

    def _retry(self, c: Call, who: str, scan: Scan) -> tuple[str, str, float | None]:
        """runtime/cards/<id>.retry {at, by, run}, under the card's lock like `stop`: the tick zeroes the card's tries and resumes
        its last run (it renames the file before reading it, so a retry written meanwhile waits for its next pass)."""
        with self._store.lock(self._home / CARD_LOCK.format(c.card)):
            self._store.write(self._home / RETRY.format(c.card), self._retry_doc(who, scan.signals.run_id))
        return f"retry {c.card}: the tick resumes {scan.signals.run_id} at its next pass\n", "", None

    def _reland(self, c: Call, who: str, scan: Scan) -> tuple[str, str, float | None]:
        """Under the card's lock, clears runtime/land/improve-<id> when it holds an exit 4: the tick lands it again, nothing runs here."""
        mark = self._home / LAND.format(c.card)
        with self._store.lock(self._home / CARD_LOCK.format(c.card)):
            code = (mark.read_text().split() or [""])[0] if mark.exists() else ""
            if code != "4":
                raise _Refused(f"reland: {c.card}'s landing was not refused with exit 4 ({code or 'no marker'})")
            mark.unlink(missing_ok=True)
        return f"reland {c.card}: the tick tries bin/land improve-{c.card} again at its next pass\n", f"was {code}", None

    def _stop(self, c: Call, who: str, scan: Scan) -> tuple[str, str, float | None]:
        """Under the card's lock (card_journal's): the runs read again (settled), the newest of card-<id> must be `c.run` and
        running; then Sessions.stop and a .retry naming it, so the tick resumes it once. A run the tick started after the scan
        is the newest: the one named is then refused, never the new one stopped."""
        with self._store.lock(self._home / CARD_LOCK.format(c.card)):
            last = next((s for s in self._sessions.list() if s.role == f"card-{c.card}"), None)
            if last is None or last.id != c.run:
                raise _Refused(f"stop: {c.run} is no longer the last run of card-{c.card} ({last.id if last else 'none'} is)")
            if not last.running:
                raise _Refused(f"stop: {c.run} is not running ({last.status})")
            self._sessions.stop(c.run)
            self._store.write(self._home / RETRY.format(c.card), self._retry_doc(who, c.run))
        return f"stop {c.card}: {c.run} stopped, the tick resumes it once at its next pass\n", "", None

    def _grant(self, c: Call, who: str, scan: Scan) -> tuple[str, str, float | None]:
        """One run's budget more for the card, CARD_RUN_BUDGET_USD, appended to runtime/cards/<id>.grant.json under the card's
        lock (a bare grant object of the Director's kept as the first): the tick's cap is CARD_BUDGET_USD plus the grants."""
        usd = self._settings.number("CARD_RUN_BUDGET_USD", 20)
        path = self._home / GRANT.format(c.card)
        with self._store.lock(self._home / CARD_LOCK.format(c.card)):
            doc = self._store.read(path)
            grants = doc.get("grants") if isinstance(doc, dict) and "grants" in doc else [doc] if isinstance(doc, dict) else []
            grants = [g for g in grants if isinstance(g, dict)] if isinstance(grants, list) else []
            at = self._clock().astimezone(PARIS).isoformat(timespec="seconds")
            self._store.write(path, {"grants": [*grants, {"usd": usd, "by": who, "at": at, "why": c.text.strip()}]})
        return f"grant {c.card}: {usd:g} $ more, the tick lifts its budget at its next pass\n", f"{usd:g} $", None

    def _incident(self, c: Call, who: str, scan: Scan) -> tuple[str, str, float | None]:
        """An incident.card v2 of cause `tm-reported` in the event log (domain/incidents): the text its detail, the card's step, the
        instance its `detected_by`, no remedy, no outcome, an instant and not a span. Its episode `<card>:tm-reported:<UTC stamp>`."""
        now = self._clock()
        at = now.astimezone(PARIS).isoformat(timespec="seconds")
        episode = f"{c.card}:tm-reported:{now.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%S')}"
        board = who.split("-")[1] if who.startswith("tm-") else "self"
        self._store.log("incident.card", when=now, v=2, episode=episode, board=board, card=c.card, cause="tm-reported",
                        detail=c.text.strip(), step=episodes.step_id(scan.signals, now), since=at, until=at, duration_s=0,
                        detected_by=who, remedies=[], outcome=None)
        return f"incident {c.card} ({episode})\n", episode, None

    def _reassign(self, c: Call, who: str, scan: Scan) -> tuple[str, str, float | None]:
        try:
            dst = self._custody.reassign(c.card, c.to, by=who)
        except CustodyRefused as e:
            raise _Refused(f"reassign: {e}") from e
        return f"reassign {c.card}: held by {dst}\n", f"to {dst}", None

    def _report(self, c: Call, who: str, scan: None) -> tuple[str, str, float | None]:
        """The Board Master's report and report_at in its board file (board_report: board.json, board-inklyne.json), its other keys kept."""
        path = self._home / board_report(who)
        doc = self._store.read(path)
        doc = doc if isinstance(doc, dict) else {}
        self._store.write(path, {**doc, "report": c.text.strip(), "report_at": self._clock().astimezone(PARIS).isoformat(timespec="seconds")})
        return f"report {board_report(who)}\n", "", None

    def _reply(self, c: Call, who: str, scan: None) -> tuple[str, str, float | None]:
        """A task-master's answer to the Director: a line of its outbox, only after a message of his newer than its last reply."""
        try:
            self._sup.reply(who, c.text.strip(), answering=True)
        except ValueError as e:
            raise _Refused(str(e)) from e
        return f"answered the Director (runtime/supervision/outbox/{who}.jsonl)\n", "", None

    def _tell_director(self, c: Call, who: str, scan: None) -> tuple[str, str, float | None]:
        self._sup.reply(who, c.text.strip())
        return f"told the Director (runtime/supervision/outbox/{who}.jsonl)\n", "", None

    def _propose(self, c: Call, who: str, scan: None) -> tuple[str, str, float | None]:
        """An idea for the self board (design § 11): refused under PAUSE, when its evidence does not hold
        (supervise_caps.evidence_refusal: >= 2 episodes of its cause in 7 days, no open Board Master card on it) or when the
        port refuses it; else dropped through `ideas` and one line {at, card, cause, episodes, title} of proposals.jsonl."""
        switches = Switches(self._home, self._settings)
        if switches.on("PAUSE"):
            raise _Refused(switches.refusal("PAUSE"))
        doc = json.loads(c.text)
        lines = proposals(self._home)
        landed = landed_cards(self._home, {d["card"] for d in lines}, min((str(d.get("at") or "")[:10] for d in lines), default=""))
        open_ = supervise_caps.open_cards(lines, self._cards.journals(), landed)
        incidents = list(self._sup.incidents(supervise_caps.EVIDENCE_DAYS))
        if why := supervise_caps.evidence_refusal(doc, incidents, open_, self._clock()):
            raise _Refused(why)
        if self._ideas is None:
            raise _Failed("propose: no idea port")
        episodes = supervise_caps.cited(doc, incidents, self._clock())
        text = IDEA.format(idea=doc["idea"].strip(), cause=doc["cause"], episodes=", ".join(episodes),
                           effect=" ".join(doc["expected_effect"].split()))
        try:
            card = self._ideas(text)
        except ValueError as e:
            raise _Refused(f"propose: {e}") from e
        title = doc["idea"].strip().split("\n")[0][:90]
        line = {"at": self._clock().astimezone(PARIS).isoformat(timespec="seconds"), "card": card, "cause": doc["cause"],
                "episodes": episodes, "title": title}
        self._store.append(self._home / PROPOSALS, json.dumps(line, ensure_ascii=False) + "\n")
        return f"proposed {card} ({doc['cause']})\n", card, None

    def _message(self, c: Call, who: str, scan: None) -> tuple[str, str, float | None]:
        """A message in the task-master's inbox (Supervision.post, from boardmaster): it wakes it; it answers by escalate."""
        live = {i.id for i in self._custody.registry().instances if i.retired_at is None}
        if c.to not in live:
            raise _Refused(f"message: {c.to} is no live task-master ({', '.join(sorted(live)) or 'none'})")
        if supervise_caps.board_of(c.to) != supervise_caps.board_of(who):
            raise _Refused(f"message: {c.to} is of board {supervise_caps.board_of(c.to)}, not {who}'s ({supervise_caps.board_of(who)}): not its to talk to")
        path = self._sup.post(c.to, c.text.strip(), sender=who)
        return f"told {c.to} ({path.name})\n", path.name, None

    # ------------------------------------------------------------------ internal

    def _aside_cap(self, who: str) -> str:
        """Why the caller's family cannot pay an aside (SUP_ASIDE_USD) today, "" when it can: its runs and the ledger's costs,
        a pending aside's reservation included (supervise_caps.spent)."""
        usd = self._settings.number("SUP_ASIDE_USD", 0.5)
        family = supervise_caps.family_of(who)
        cap = supervise_caps.day_cap(family, self._settings.number)
        runs = ((r.role, r.started_at, run_usd(self._sessions, r)) for r in self._sessions.list(settle=False))
        spent = supervise_caps.spent(family, runs, self._ledger(), now=self._clock(), tz=PARIS)
        if spent + usd > cap:
            return f"aside: {family} spent {spent:g}/{cap:g} $ today, an aside of {usd:g} $ would pass the cap"
        return ""

    def _reserve(self, by: str, ctx: dict) -> dict:
        """An aside's reservation, written under the verbs' lock before its turn: a `pending` line costing SUP_ASIDE_USD, which
        both caps count until the turn's final line (same `hold`) supersedes it; a turn killed meanwhile leaves it counted."""
        hold = {"hold": uuid.uuid4().hex[:12], "cost_usd": self._settings.number("SUP_ASIDE_USD", 0.5)}
        self._line(by, "aside", ctx, hold["cost_usd"], supervise_caps.PENDING, hold)
        return hold

    def _line(self, by: str, verb: str, ctx: dict, cost: float | None, result: str, hold: dict | None) -> None:
        """One ledger line: Supervision.act, or with `hold` the same line plus its `hold` id (under the ledger's lock), its cost
        the reservation's unless `cost` is a finite number >= 0 (> 0 for an answered turn)."""
        if hold is None:
            self._sup.act(by, verb, **ctx, cost_usd=cost, result=result)
            return
        line: dict = {"at": self._clock().astimezone(PARIS).isoformat(timespec="seconds"), "by": by, "verb": verb}
        line.update({k: v for k, v in ctx.items() if v})
        known = isinstance(cost, (int, float)) and not isinstance(cost, bool) and math.isfinite(cost) and cost >= 0
        if not known or (cost == 0 and result.startswith("ok")):   # unknown, nan or a free answer: the reservation stands
            cost = hold["cost_usd"]
        line.update(cost_usd=cost, result=result, hold=hold["hold"])
        with self._store.lock(self._home / SUP / "actions.lock"):
            self._store.append(self._home / ACTIONS, json.dumps(line, ensure_ascii=False) + "\n")

    def _retry_doc(self, who: str, run: str) -> dict:
        return {"at": self._clock().astimezone(PARIS).isoformat(timespec="seconds"), "by": who, "run": run}

    def _refuse(self, by: str, c: Call, ctx: dict, why: str) -> Done:
        self._sup.act(by, c.verb, **ctx, result=f"refused: {why}")
        return Done(3, reason=why)

    def _ledger(self) -> list[dict]:
        try:
            text = (self._home / ACTIONS).read_text(errors="replace")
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


def _prices(settings: Settings) -> dict:
    """MODEL_PRICES, {} when it is not a JSON object (an aside then has its cost from the CLI alone)."""
    try:
        prices = json.loads(settings.get("MODEL_PRICES") or "{}")
    except ValueError:
        return {}
    return prices if isinstance(prices, dict) else {}


def _faults(c: Call, rule: supervise_caps.Rule) -> str:
    """What is wrong with the arguments of `c`, "" when nothing is."""
    given = {k for k in ("card", "text", "run", "topic", "to") if getattr(c, k).strip()}
    if missing := [k for k in rule.needs if k not in given]:
        return f"{c.verb}: missing {', '.join(missing)}"
    if extra := sorted(given - set(rule.needs)):
        return f"{c.verb}: takes no {', '.join(extra)}"
    if c.topic and c.topic not in NOTE_TOPICS:
        return f"{c.verb}: topic one of {'|'.join(NOTE_TOPICS)}"
    if c.to and c.verb == "message" and not _INSTANCE.fullmatch(c.to):
        return f"{c.verb}: --to tm-<board>-<n>"
    if c.to and c.to != "new" and not _INSTANCE.fullmatch(c.to):
        return f"{c.verb}: --to new or tm-<board>-<n>"
    if c.card and not ID.fullmatch(c.card):
        return f"{c.verb}: invalid card id {c.card!r}"
    if rule.chars and len(c.text.strip()) > rule.chars:
        return f"{c.verb}: {len(c.text.strip())} characters, {rule.chars} at most"
    if c.verb == "postmortem":
        try:
            json.loads(c.text)
        except ValueError as e:
            return f"{c.verb}: the judgment is no JSON ({e})"
    if c.verb == "propose":
        try:
            doc = json.loads(c.text)
        except ValueError:
            doc = None
        if faults := supervise_caps.proposal_faults(doc):
            return f"{c.verb}: {'; '.join(faults)}"
    return ""
