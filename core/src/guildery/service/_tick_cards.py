"""_tick_cards — the engine's chore for the orchestrated cards (step 3'' cards; private to `heartbeat`).

An orchestrated card (memory/log/cards/<id>.jsonl, guildery.service.card_journal) is run by one session, the identity `card-<id>`
(guildery.service.identities, docs/operating/session-module.md slice 1), that the tick starts in the home and keeps going. First, on
every orchestrated card, its session is closed once the card is finished (_close_finished): `abandoned` on the Director's close,
`delivered` on a validated mother card or a land.ok of improve-<id> (memory/log/events/; the catch-up of the cards landed before
the module too), the latter as a drain (what was accepted is delivered first); one line `cards: <id> closed (<reason>)` of
tick.log, and the messages a closure gives back are one escalation `card-unsent-<id>` that quotes them. Then each pass, for every
armed card of mode orchestrated whose last verdict is not a close, nor a mother card (it has child cards) the Director validated
(delivered):

  0. its session closing or closed: nothing is relayed nor resumed any more; the Director's answers past the cursor are one
     escalation `card-closed-<id>` (« carte fermée, réponse non remise ») and the cursor moves;
  1. no run of `card-<id>`: one is started (Identities.send with its charter, key `start`: the home as its cwd,
     core/prompts/orchestrator.md as its prompt with {{GUILDERY_HOME}} and {{CARD_ID}} replaced, CARD_RUN_BUDGET_USD the cap
     of the run), once the card's cumulated cost is under CARD_BUDGET_USD; a held start waits in the identity's inbox; a card of
     a context (a product card) gets core/prompts/orchestrator-context.md laid over Self's sections (no
     start at all, never the Self prompt, when the context cannot be used) and the permissions PRODUCT_DENY + the product dir
     (its charter's `context` and `permissions`), is a session of that context, and starts only if its context is
     wired, INKLYNE_DIR a folder and the delta there (else it is held, said once in the journal and tick.log);
  2. the Director's `answer` lines past the cursor (runtime/cards/<id>.engine.json `told`) are sent to the identity (awaited, key
     `answers-<n>`: a crash between the send and the cursor never relays twice), as one message that says it comes from the
     journal. The journal is the truth: a gesture is written there first, the cursor moves once the message is accepted (it
     waits in its session's queue if no resume is possible);
  3. a queue that waits with no run going is served by Identities.tend;
  4. a last run `failed` or `lost` (not over its budget), or `done` while the journal waits for nothing (no `awaiting`, no
     `ready` of a product card, no `blocked`, no `later`, no child card), is resumed with a nudge (not awaited, key `nudge-<run>`: one per run),
     CARD_AUTO_TRIES times at most, then one mail `from: cards` tells the governor; a nudge a guard holds waits in the queue and
     counts as a try when 3 delivers it (`nudged`); a `stopped` run is a deliberate gesture, resumed once only by a retry that
     names it (below);
  5. a product card `ready` AND validated by the Director: the engine pushes its branch (the last `build` line's, `<card>-<tag>-...`)
     once, never forced, and opens a DRAFT PR to the context's pr_target (`gh pr create -R INKLYNE_REPO`), recorded in
     runtime/cards/<id>.pr.json (written before the PR call: a failed call retries alone); a branch origin already has with no
     record of ours is not pushed, said once. The engine never merges;
  6. a `blocked` line, a run over its budget and a cumulated cost over CARD_BUDGET_USD are one mail each, said once.
  The mails of 4 and 5 are escalations (guildery.service._tick_escalate, SUP-14): the governor's, or one message in the Board
  Master's inbox while it holds them (SUP_BM on, SUP_BM_ACTS talk or on, not down, no PAUSE); said once whatever the route.

While `card_focus` is true in operating/workers.json (Mode présence), a Go not yet told is held: the relay stops before the first
`go` past the cursor, which stays on it, and a card with such a Go is neither started nor resumed. Every other gesture, a Go
already told and the runs it started go on; the held Go goes out when the mode is turned off.

`runtime/cards/<id>.grant.json` (a task-master's `supervise grant`): {"grants": [{usd, by, at, why}]}, a bare grant object
also read. The card's cap is CARD_BUDGET_USD plus the grants (the first MAX_GRANTS, each CARD_RUN_BUDGET_USD at most), and a grant dated after the last run's start lifts that run's
budget_exceeded; budget_said is reset once the card is under its cap again. A resume keeps its run's cap (Sessions.open).

`runtime/cards/<id>.retry` (« Relancer ») zeroes the tries and is removed (renamed to <id>.retry.taken before it is read, so
a retry a supervisor writes meanwhile is never deleted unread: it waits for the next pass): JSON {"at", "by": director|<role>, "run": <run id>},
a plain timestamp (legacy) still read. The file is writable by hand, so it is read under runtime/supervision/verbs.lock and
honoured (_retry_refusal) when `by` is tick; a supervisor's only with the `ok` line its `retry` or `stop` wrote in the action
ledger for this card and run, each line backing one retry; the Director's (or a legacy one) DIRECTOR_RETRIES a Paris day; one
not honoured is removed and logged, its tries left. A `stopped` last run is resumed once when the retry's `run` is that run; a retry
naming an older run, or none, leaves it stopped. The tick is the only writer of the state file.
A refusal of the limits (quota, a pause, the pool) is a `held`: nothing counts, the next pass tries again. The first one is
`held_since` (its instant) and `held_why` (the limits' cause: PAUSE, POOL, five-hour...) in the state, kept by the refusals
that follow and cleared by a start or a resume (the supervision's `held` class, SUP-2). Each resume is one line of the action
ledger runtime/supervision/actions.jsonl {at, by: tick, verb: resume, card, run: <the new run>}, an incident's remedy.
First, _tick_escalate.sweep: the escalations left unread in the Board Master's inbox, or whose route went back to the
governor, forwarded to him (SUP-14).
The engine also says what it does in the card's journal, `run` lines from `engine` (start, resume, held, told): a `held` once
per hold (`held_said` in the state file, cleared by the next start or resume), never one per tick. A refused or failed write is
a line of tick.log, nothing more. The `delivered` line is the card's agent's (`card <id> delivered`, which also logs land.ok), and card_time closes
« atterrissage » on the land.* events.
Skipped under --followup; while operating/NO_IMPROVE exists only the cards of a board other than the Guildery's (limits.board_of of the journal context) are driven and the sweep is skipped; a dry run prints the step's line alone.
"""
from __future__ import annotations

import json
import re
import shlex
from datetime import datetime
from pathlib import Path

from guildery.domain import episodes, limits, moment, supervise_caps, supervision
from guildery.service import _tick_escalate
from guildery.service.card_journal import ID
from guildery.service._tick_pass import Pass, Ports
from guildery.service.identities import Charter
from guildery.service.proposal_flow import CONTEXT_ID
from guildery.service.sessions import SessionError
from guildery.service.supervision import landed_cards

STEP = "3'' cards"
CARD_AUTO_TRIES = supervision.AUTO_TRIES   # the supervision's restarts-spent class reads the same
STATE = "runtime/cards/{}.engine.json"
RETRY = "runtime/cards/{}.retry"
GRANT = "runtime/cards/{}.grant.json"
BRANCH_SLUG = re.compile(r"[a-z0-9-]+")   # what follows <card>-<tag>- in a product branch: no slash (never release/*), no dot
MAX_BRANCH = 100
DELIVERY = "runtime/cards/{}.pr.json"   # {"branch", "target", "pushed", "pr", "refused"}: the engine's delivery of a product card
PROMPT = "core/prompts/orchestrator.md"
PRODUCT_PROMPT = "core/prompts/orchestrator-context.md"   # laid over PROMPT's sections for a card of a wired context (a product card)
PRODUCT_DENY = ["Bash(git push:*)", "Bash(gh pr merge:*)", "Bash(gh pr merge --admin:*)"]   # no push, no merge: the engine delivers
MAX_GRANTS = 3   # grants a card's cap counts (the verb allows one, the rest is the Director's headroom)
DIRECTOR_RETRIES = 10   # retries a day (Paris) a card takes from the Director's « Relancer » or a legacy plain-timestamp .retry
VERBS_LOCK = "runtime/supervision/verbs.lock"   # supervise_verbs.LOCK: a verb's effect and its ledger line are written under it
_STATE_KEYS = {"told": 0, "respawns": 0, "blocked_said": "", "capped_said": False, "budget_said": False, "held_since": "", "held_why": "",
               "retry_day": "", "retries": 0, "retry_backed": "", "held_said": False,
               "nudged": "",          # the run whose nudge waits in the queue (held): its delivery is the try
               "closed": ""}          # the reason its session was closed for (_close_finished): not read again


def cards(p: Pass, x: Ports) -> None:
    if p.followup:
        return p.step(f"{STEP}: skipped (--followup)")
    if p.dry:
        return p.step(f"{STEP}: orchestrated cards' sessions started, resumed and told (not run under --dry-run)")
    held = p.switches.on("NO_IMPROVE")   # the pause holds the Guildery's board only: the other boards' cards go on
    if held and x.cards is None:
        return p.step(f"{STEP}: skipped (operating/NO_IMPROVE)")
    if not held:
        try:
            _tick_escalate.sweep(p, x, p.clock())
        except Exception as e:   # the forwarding never stops the step
            p.log(f"cards: escalation sweep failed ({type(e).__name__}: {e})")
    if x.cards is None:
        return p.step(f"{STEP}: no card journal")
    journals = x.cards.journals()
    runs = _runs(x)
    rebasing = {r[len("card-rebase-"):] for r, rs in runs.items() if r.startswith("card-rebase-") and any(s.status == "running" for s in rs[:1])}
    try:
        _close_finished(p, x, journals, rebasing)
    except Exception as e:   # the closures never stop the step
        p.log(f"cards: closing the finished cards failed ({type(e).__name__}: {e})")
    live = {cid: j for cid, j in journals.items() if j.mode == "orchestrated" and j.verdict != "close" and not (j.children and j.validated)
            and not (held and limits.board_of(j.context) == limits.GUILDERY)}
    if not live:
        return p.step(f"{STEP}: skipped (operating/NO_IMPROVE)" if held else f"{STEP}: no orchestrated card")
    template = _template(p)
    if template is None:
        p.log("cards: orchestrator.md missing")
        return p.step("cards: orchestrator.md missing")
    done: dict[str, int] = {}
    for cid, j in live.items():
        if cid in rebasing:   # its worktree is the rebase session's: card-<id> neither started, told, served nor nudged
            continue
        try:
            _card(p, x, cid, j, template, runs.get(f"card-{cid}", []), done)
        except Exception as e:   # one card never stops the others
            p.log(f"cards: {cid} failed ({type(e).__name__}: {e})")
    p.step(f"{STEP}: {len(live)} orchestrated card(s)" + "".join(f", {n} {what}" for what, n in done.items()))


def _close_finished(p: Pass, x: Ports, journals: dict, rebasing: frozenset | set = frozenset()) -> None:
    """The session of every orchestrated card that is finished is closed: `abandoned` on the Director's close (at once: its run
    stopped), `delivered` on a validated mother card or a land.ok of improve-<id> (a drain: what was accepted is delivered first,
    then the pass that finds it idle closes it). Once closed, the state file says so (`closed`) and the card is not read again.
    A card in `rebasing` (its `card-rebase-<id>` runs in its worktree) may be declared closing, but its drain is not served
    (no tend: card-<id> is not resumed beside the rebase session) until that run ends; `card-rebase-<id>` itself is never closed
    here."""
    if x.identities is None:
        return
    orch = {cid: j for cid, j in journals.items() if j.mode == "orchestrated"}
    due: dict[str, tuple[str, str]] = {}
    for cid, j in orch.items():
        if j.verdict == "close":
            due[cid] = ("abandoned", "verdict close du Directeur")
        elif j.children and j.validated:
            due[cid] = ("delivered", "carte mère validée")
    built = {cid: j.built_at for cid, j in orch.items() if cid not in due and j.built_at is not None}
    if built:
        since = min(built.values()).astimezone(moment.PARIS).date().isoformat()
        for cid in sorted(landed_cards(p.home, set(built), since)):
            due[cid] = ("delivered", f"card {cid} delivered")
    for cid, (reason, note) in sorted(due.items()):
        st = _state(p, cid)
        if st["closed"]:
            continue
        name = f"card-{cid}"
        try:
            view = x.identities.read(name)
            if view.state == "open":
                done = x.identities.close(name, reason, by="tick", note=note, drain=reason == "delivered")
                state = done.state
                if done.unsent:
                    _mail(p, x, cid, "card-unsent", f"carte {cid} : sa session {name} est fermée ({reason}) ; messages non remis, rendus :\n"
                          + "\n".join(f"- {m.at} · {m.sender} : {m.text}" for m in done.unsent))
            elif view.state == "closing":
                if cid in rebasing:   # the drain would resume card-<id> in the rebase session's worktree: the next pass
                    continue
                state = "closed" if any(c.what == "closed" for c in x.identities.tend(name)) else "closing"
                reason = view.closure.reason if view.closure else reason
            else:
                state, reason = "closed", view.closure.reason if view.closure else reason
        except SessionError as e:
            if e.code != 1:
                p.log(f"cards: {cid} close of {name} failed ({e.code}): {e.reason}")
            continue
        if state == "closed":
            st["closed"] = reason
            p.write(p.home / STATE.format(cid), st)
            p.log(f"cards: {cid} closed ({reason})")


def _template(p: Pass) -> str | None:
    try:
        return (p.home / PROMPT).read_text()
    except OSError:
        return None


def _runs(x: Ports) -> dict[str, list]:
    """The runs of the card-* roles, newest first, by role."""
    out: dict[str, list] = {}
    for s in x.sessions.list(settle=False):
        if s.role.startswith("card-"):
            out.setdefault(s.role, []).append(s)
    return out


def _state(p: Pass, cid: str) -> dict:
    doc = p.store.read(p.home / STATE.format(cid))
    doc = doc if isinstance(doc, dict) else {}
    return {k: doc.get(k, v) if isinstance(doc.get(k, v), type(v)) else v for k, v in _STATE_KEYS.items()}


def _card(p: Pass, x: Ports, cid: str, j, template: str, runs: list, done: dict[str, int]) -> None:
    role = f"card-{cid}"
    st = _state(p, cid)
    before = json.dumps(st, sort_keys=True)
    retry = p.home / RETRY.format(cid)
    named = None   # the run a « Relancer » names: the only way a stopped run is resumed
    taken = retry.with_name(retry.name + ".taken")   # renamed before it is read: a retry written meanwhile waits for the next pass
    if retry.exists() and not p.dry:
        with p.store.lock(p.home / VERBS_LOCK):   # a supervisor's retry and its ledger line are written under it: both or none
            retry.replace(taken)
            try:
                doc = json.loads(p.store.read(taken))
            except ValueError:   # the legacy plain timestamp
                doc = None
            doc = doc if isinstance(doc, dict) else {}
            why = _retry_refusal(p, cid, doc, st)
            p.remove(taken)
        if why:
            p.log(f"cards: {cid} retry by {doc.get('by') or 'director'} ignored: {why}")
        else:
            st["respawns"], st["capped_said"] = 0, False
            named = str(doc["run"]) if doc.get("run") else None
    try:
        _deliver(p, x, cid, j)
    except Exception as e:   # a delivery that fails never stops the card's session
        p.log(f"cards: {cid} delivery failed ({type(e).__name__}: {e})")
    try:
        _drive(p, x, cid, j, template, runs, st, role, done, named)
    finally:
        if json.dumps(st, sort_keys=True) != before:
            p.write(p.home / STATE.format(cid), st)


def _retry_refusal(p: Pass, cid: str, doc: dict, st: dict) -> str:
    """Why the .retry `doc` is not honoured, "" when it is (review 3 S1.4: the file is writable by hand, by a supervisor too). A
    supervisor's (tm-<board>-<n>, boardmaster) needs the `ok` line its `retry` or `stop` wrote in the action ledger for this card and
    run, one not backing an earlier retry (`retry_backed`); any other (the Director's, the tick's own `by: tick`, a legacy plain
    timestamp) counts DIRECTOR_RETRIES a Paris day (`retry_day`, `retries`)."""
    by = str(doc.get("by") or "")
    if supervise_caps.kind_of(by):
        run, backed = str(doc.get("run") or ""), moment.parse(st["retry_backed"]) if st["retry_backed"] else None
        for line in str(p.store.read(p.home / episodes.ACTIONS) or "").splitlines():
            try:
                a = json.loads(line)
            except ValueError:
                continue
            at = moment.parse(a.get("at")) if isinstance(a, dict) and isinstance(a.get("at"), str) else None
            if (at is None or a.get("by") != by or a.get("verb") not in ("retry", "stop") or a.get("card") != cid
                    or str(a.get("run") or "") != run or str(a.get("result") or "").split(" ", 1)[0] != "ok"
                    or (backed is not None and at <= backed)):
                continue
            st["retry_backed"] = a["at"]
            return ""
        return f"no ok retry or stop of {by} on {run or 'no run'} in the action ledger"
    day = p.clock().astimezone(moment.PARIS).date().isoformat()
    if st["retry_day"] != day:
        st["retry_day"], st["retries"] = day, 0
    if st["retries"] >= DIRECTOR_RETRIES:
        return f"{DIRECTOR_RETRIES} retries already today"
    st["retries"] += 1
    return ""


def _drive(p: Pass, x: Ports, cid: str, j, template: str, runs: list, st: dict, role: str, done: dict[str, int],
           named: str | None = None) -> None:
    last = runs[0] if runs else None
    answers = _answers(x, cid)
    view = None
    if not st["closed"] and x.identities is not None:
        try:
            view = x.identities.read(role)
        except SessionError as e:
            if e.code != 1:
                raise
    closed = st["closed"] or (view.closure.reason if view is not None and view.state != "open" and view.closure else "")
    if closed:   # a finished card: its session takes nothing any more; what the Director wrote since is said, never lost
        if view is not None and view.state == "closing" and any(c.what == "closed" for c in x.identities.tend(role)):
            st["closed"] = closed   # its drain is over (the landing's last turn)
            p.log(f"cards: {cid} closed ({closed})")
        if len(answers) > st["told"]:
            _mail(p, x, cid, "card-closed", f"carte {cid} fermée ({closed}) : réponse non remise : {_gist(answers[st['told']:])}. "
                  "Sa session ne reprend plus ; ouvrir une nouvelle carte si un travail reste à faire.")
            st["told"] = len(answers)
        return
    doc = p.store.read(p.home / "operating/workers.json")
    focus = isinstance(doc, dict) and doc.get("card_focus") is True
    upto = next((i for i in range(st["told"], len(answers)) if answers[i].get("verdict") == "go"), len(answers)) if focus else len(answers)
    held = upto < len(answers)   # a Go is waiting for the mode to be turned off
    if j.blocked:
        _blocked(p, cid, st, last, x)
    cost = sum(r.cost_usd or 0 for r in runs)
    grants = _grants(p, cid)
    cap = p.settings.number("CARD_BUDGET_USD", 60) + sum(usd for usd, _ in grants)
    over = last is not None and bool(last.budget_exceeded) and not _granted_since(grants, last)
    if over or cost >= cap:
        if not st["budget_said"]:
            what = f"son dernier run ({last.id}) a dépassé son plafond de {last.budget_exceeded} $" if over else f"{cost:.2f} $ cumulés pour un plafond de {cap:g} $"
            _mail(p, x, cid, "card-budget", f"carte {cid} : {what}. Plus aucun run n'est démarré. Le governor peut `tell {last.id if last else role}` s'il veut la relancer.")
            st["budget_said"] = True
        return
    st["budget_said"] = False
    if last is None:
        if held:
            done["held"] = done.get("held", 0) + 1
            return
        n = _spawn(p, x, cid, j, template, role, st)
        if n:
            st["told"] = len(answers)
            done["started"] = done.get("started", 0) + 1
        return
    acted = False
    if upto > st["told"]:
        acted = True
        try:
            r = x.identities.send(role, _relay(cid, answers[st["told"]:upto], str(p.home)), sender="engine", awaited=True,
                                  key=f"answers-{upto}")
            if r.duplicate:   # accepted by a pass that crashed before its cursor: never relayed twice
                p.log(f"cards: {cid} answers up to {upto} already told ({r.outcome})")
            else:
                p.log(f"cards: {cid} {upto - st['told']} answer(s) told to {last.id} ({r.outcome})")
                _say(p, x, cid, "told", run=last.id, why=_gist(answers[st["told"]:upto]))
            if r.outcome == "resumed":
                _say(p, x, cid, "resume", run=r.run, why="réponse du Directeur")
                st["held_said"] = False
            if r.outcome == "held":
                _held(p, x, cid, st, r.cause, r.reason)
            st["told"] = upto
            done["told"] = done.get("told", 0) + 1
        except SessionError as e:   # the message is written before any resume: unless it was invalid (2), it waits
            if e.code != 2:
                _say(p, x, cid, "told", run=last.id, why=_gist(answers[st["told"]:upto]))
                st["told"] = upto
            if e.code == 3:
                _held(p, x, cid, st, e.cause, e.reason)
            p.log(f"cards: {cid} tell to {last.id} {'held' if e.code == 3 else 'failed'} ({e.code}): {e.reason}")
    if acted:
        return
    if not last.running and view is not None and view.pending:
        try:
            changes = x.identities.tend(role)
        except SessionError as e:
            return p.log(f"cards: {cid} deliver failed: {e.reason}")
        for c in changes:
            if c.what == "delivered":
                done["delivered"] = done.get("delivered", 0) + 1
                if st["nudged"] == last.id:   # the nudge a guard held: its delivery is the try
                    _resumed(p, x, cid, st, last, c.run, done)
            elif c.what == "held":
                _held(p, x, cid, st, c.cause, c.reason)
                p.log(f"cards: {cid} deliver held: {c.reason}")
        return
    if last.running or (last.status == "stopped" and named != last.id):
        return
    # A product card that is ready waits for the PR the engine opens and the Director merges; any other ready card waits for
    # nobody but its own agent, who merges the change and says `delivered`: a run that ended before then is nudged.
    waits = j.awaiting or (j.ready and j.context) or j.blocked or j.verdict == "later" or j.children
    if last.status == "done" and waits:
        return
    if held:
        done["held"] = done.get("held", 0) + 1
        return
    if last.status not in ("failed", "lost", "done", "stopped"):
        return
    if st["respawns"] >= CARD_AUTO_TRIES:
        if not st["capped_said"]:
            _mail(p, x, cid, "card-capped", f"carte {cid} : sa session {role} (dernier run {last.id}, {last.status}) s'est arrêtée {CARD_AUTO_TRIES} fois "
                  f"de suite sans que le journal attende quoi que ce soit ; le moteur ne la relance plus. `tell {last.id}` pour la reprendre.")
            st["capped_said"] = True
        return
    try:
        s = x.identities.send(role, _nudge(cid, last, j.ready), sender="engine", awaited=False, key=f"nudge-{last.id}")
    except SessionError as e:
        if e.code == 3:
            _held(p, x, cid, st, e.cause, e.reason)
            return p.log(f"cards: {cid} resume held: {e.reason}")
        st["respawns"] += 1
        return p.log(f"cards: {cid} resume of {last.id} failed ({e.code}): {e.reason}")
    if s.outcome == "held":   # the nudge waits in the queue: 3 delivers it once the guard lifts, and that is the try
        st["nudged"] = last.id
        _held(p, x, cid, st, s.cause, s.reason)
        return p.log(f"cards: {cid} resume held: {s.reason}")
    if s.outcome != "resumed":
        return p.log(f"cards: {cid} nudge of {last.id} {s.outcome}")
    _resumed(p, x, cid, st, last, s.run, done)


def _resumed(p: Pass, x: Ports, cid: str, st: dict, last, run: str, done: dict[str, int]) -> None:
    """A nudge delivered: one try, one line of the action ledger, the `resume` line of the journal."""
    st["held_since"], st["held_why"], st["nudged"] = "", "", ""
    st["respawns"] += 1   # counted first: a ledger line that fails never lets the next pass resume past CARD_AUTO_TRIES
    try:
        p.store.append(p.home / episodes.ACTIONS, episodes.action(p.clock(), "tick", "resume", cid, run=run or None))
    except OSError as e:
        p.log(f"cards: {cid} resume not in the action ledger ({e})")
    st["held_said"] = False
    _say(p, x, cid, "resume", run=run, why=f"reprise {st['respawns']}/{CARD_AUTO_TRIES}")
    done["resumed"] = done.get("resumed", 0) + 1
    p.log(f"cards: {cid} resumed after {last.id} ({last.status}), try {st['respawns']}/{CARD_AUTO_TRIES}")


def _spawn(p: Pass, x: Ports, cid: str, j, template: str, role: str, st: dict) -> bool:
    extra = {}
    if j.context:   # a product card: the prompt is overlaid by the context's sibling, the session may not push nor merge and sees the product dir
        product = _product(p, j.context)
        if isinstance(product, str):   # held, said once (journal and tick.log) until it starts
            if not st["held_said"]:
                p.log(f"cards: {cid} not started: {product}")
            _held(p, x, cid, st, "CONTEXT", product)
            return False
        extra = {"permissions": product, "context": j.context}
    prompt = _prompt(p, cid, j, template)
    if prompt is None:   # a context the prompt cannot be built for: never the Self prompt in its place (_prompt said why)
        return False
    charter = Charter(cwd=str(p.home), items=(f"proposal-{cid}",), run_budget_usd=p.settings.number("CARD_RUN_BUDGET_USD", 20),
                      board=limits.board_of(j.context), **extra)
    try:
        sent = x.identities.send(role, prompt, sender="engine", charter=charter, key="start")
    except SessionError as e:
        if e.code == 3:
            _held(p, x, cid, st, e.cause, e.reason)
        p.log(f"cards: {cid} {'held' if e.code == 3 else 'not started'} ({e.code}): {e.reason}")
        return False
    if sent.outcome != "started":   # held: the start waits in the identity's inbox, the next pass tries again
        _held(p, x, cid, st, sent.cause or "held", sent.reason or sent.outcome)
        p.log(f"cards: {cid} held ({sent.cause or sent.outcome}): {sent.reason}")
        return False
    st["held_since"], st["held_why"] = "", ""
    p.log(f"cards: {cid} session {role} started ({sent.run})")
    st["held_said"] = False
    _say(p, x, cid, "start", run=sent.run)
    return True


def _say(p: Pass, x: Ports, cid: str, event: str, **fields) -> bool:
    """One `run` line from the engine in the card's journal; a refusal or any failure of the write is a line of tick.log."""
    fields = {k: str(v).strip()[:300] for k, v in fields.items() if v}
    try:
        x.cards.record(cid, "run", "engine", event=event, **fields)
        return True
    except Exception as e:   # the journal never stops the drive nor the other cards
        p.log(f"cards: {cid} run line {event} not written ({type(e).__name__}: {e})")
        return False


def _wired(p: Pass, ctx: str) -> tuple[str, str, str] | str:
    """(the product dir, the PR target, the branch tag) of the wired context `ctx`, or why it is not usable."""
    conf = p.store.read(Path(p.settings.get("INSTANCE_DIR") or p.home) / "contexts" / f"{ctx}.json") if ID.fullmatch(ctx) else None
    br = conf.get("branches") if isinstance(conf, dict) else None
    target, tag = (br.get("pr_target"), br.get("tag")) if isinstance(br, dict) else (None, None)
    if not isinstance(conf, dict) or conf.get("status") != "wired" or not isinstance(target, str) or not target:
        return f"context {ctx} is not wired (status wired and branches.pr_target)"
    checkout = p.settings.get("INKLYNE_DIR")
    if not checkout:
        return f"INKLYNE_DIR is empty (context {ctx})"
    if not Path(checkout).is_dir():
        return f"INKLYNE_DIR ({checkout}) is not a folder (context {ctx})"
    return checkout, target, tag if isinstance(tag, str) else ""


def _product(p: Pass, ctx: str) -> dict | str:
    """The session's permissions for a card of context `ctx`, or why it does not start."""
    if isinstance(w := _wired(p, ctx), str):
        return w
    return {"deny": list(PRODUCT_DENY), "additionalDirectories": [w[0]]}


def _deliver(p: Pass, x: Ports, cid: str, j) -> None:
    """A product card ready and validated: push its branch once and open the draft PR (see the module's 5)."""
    if not (j.context and j.ready and j.validated and not isinstance(w := _wired(p, j.context), str)):
        return
    checkout, target, tag = w
    path = p.home / DELIVERY.format(cid)
    doc = p.store.read(path)
    doc = doc if isinstance(doc, dict) else {}
    if doc.get("pr"):
        return
    builds = [e for e in x.cards.thread(cid) if e.get("kind") == "build"]
    branch = builds[-1].get("branch") if builds else None
    if not (isinstance(branch, str) and tag and branch.startswith(f"{cid}-{tag}-") and len(branch) <= MAX_BRANCH and BRANCH_SLUG.fullmatch(branch[len(cid) + len(tag) + 2:])):
        return p.log(f"cards: {cid} branch {str(branch)[:120]!r} refused: not of shape {cid}-{tag}-<slug> (a-z, 0-9, -, {MAX_BRANCH} characters at most)")
    if not doc.get("pushed"):
        if f"refs/heads/{branch}" in x.inklyne.read("ls-remote", "--heads", "origin", branch).replace("\t", " ").split():
            if doc.get("refused") != branch:
                p.log(f"cards: {cid} not pushed: origin already has {branch} and no record says we pushed it")
                _mail(p, x, cid, "card-delivery", f"carte {cid} : origin a déjà la branche {branch} et rien n'indique que le moteur l'a poussée ; "
                      "ni push ni PR. Le Directeur la retire ou la relie à la carte.")
                p.write(path, {"refused": branch})
            return
        if (why := x.inklyne.push(branch, branch, expect=None)) is not None:
            return p.log(f"cards: {cid} push of {branch} refused: {why}")
        p.log(f"cards: {cid} branch {branch} pushed")
        doc = {"branch": branch, "target": target, "pushed": True, "at": p.iso()}
        p.write(path, doc)   # before the PR call: a failed call retries the PR alone
    head = next((l.strip() for l in (j.idea or "").splitlines() if l.strip()), cid)
    frames = [e.get("title") for e in x.cards.thread(cid) if e.get("kind") == "frame" and e.get("title")]
    code, out = x.run(["gh", "pr", "create", "-R", p.settings.get("INKLYNE_REPO") or "", "--draft", "--base", target, "--head", branch,
                       "--title", f"{frames[-1] if frames else head}", "--body",
                       f"Carte {cid} du Guildery, validée par le Directeur. PR en brouillon : la fusion reste manuelle."], None)
    url = (out or "").strip().splitlines()[-1:] or [""]
    if code or not url[0].startswith("http"):
        return p.log(f"cards: {cid} draft PR for {branch} failed ({code}): {(out or '').strip()[:200]}")
    p.write(path, doc | {"pr": url[0]})
    p.log(f"cards: {cid} draft PR {url[0]} opened for {branch}")


def _held(p: Pass, x: Ports, cid: str, st: dict, cause: str, reason: str) -> None:
    """A refusal of the limits: held since the first one (kept), its cause; said in the card's journal once, on the transition
    (`held_said` is cleared by the next start or resume)."""
    if not st["held_since"]:
        st["held_since"], st["held_why"] = p.iso(), cause or "held"
    if not st["held_said"]:
        st["held_said"] = _say(p, x, cid, "held", why=reason)


def _grants(p: Pass, cid: str) -> list[tuple[float, datetime | None]]:
    """The card's grants, (usd, when): runtime/cards/<id>.grant.json {"grants": [{usd, by, at, why}]}, a bare grant object
    also read; an unreadable file, or a grant whose usd is no positive number, counts for nothing. The file is writable by
    hand: each grant counts CARD_RUN_BUDGET_USD at most and only the first MAX_GRANTS count (review 3 S1.3)."""
    doc = p.store.read(p.home / GRANT.format(cid))
    items = doc.get("grants") if isinstance(doc, dict) and "grants" in doc else [doc]
    ceiling = p.settings.number("CARD_RUN_BUDGET_USD", 20)
    out = []
    for g in items if isinstance(items, list) else []:
        usd = g.get("usd") if isinstance(g, dict) else None
        if isinstance(usd, (int, float)) and not isinstance(usd, bool) and usd > 0 and len(out) < MAX_GRANTS:
            out.append((min(float(usd), ceiling), moment.parse(g["at"]) if isinstance(g.get("at"), str) else None))
    return out


def _granted_since(grants: list[tuple[float, datetime | None]], run) -> bool:
    """Whether a grant is dated after `run` started: it lifts that run's budget_exceeded."""
    start = moment.parse(run.started_at) if run.started_at else None
    return start is not None and any(at is not None and at > start for _, at in grants)


def _gist(answers: list[dict]) -> str:
    """What was relayed, in a few words: the verdict, question and option, or the text of each answer."""
    out = []
    for a in answers:
        a = a if isinstance(a, dict) else {}
        out.append(" ".join(str(a[k]) for k in ("verdict", "question", "option") if a.get(k)) + (f" « {a['text']} »" if a.get("text") else ""))
    return " ; ".join(w.strip() for w in out if w.strip()) or "réponse vide"


def _answers(x: Ports, cid: str) -> list[dict]:
    try:
        return [e for e in x.cards.thread(cid) if e.get("kind") == "answer" and e.get("from") == "director"]
    except Exception:   # a card that is no longer orchestrated or readable: no gesture to deliver
        return []


def _blocked(p: Pass, cid: str, st: dict, last, x: Ports) -> None:
    try:
        lines = [e for e in x.cards.thread(cid) if e.get("kind") == "blocked"]
    except Exception:
        return
    if not lines or str(lines[-1].get("at", "")) <= st["blocked_said"]:
        return
    e = lines[-1]
    _mail(p, x, cid, "card-blocked", f"carte {cid} bloquée ({e.get('at')}) : {e.get('why')}. Session card-{cid}, run {last.id if last else '(aucun)'} : "
          f"`tell {last.id if last else 'card-' + cid}` pour la débloquer.")
    st["blocked_said"] = str(e.get("at"))


def _mail(p: Pass, x: Ports, cid: str, slug: str, text: str) -> None:
    """One `from: cards` escalation: the governor's mail, or the Board Master's inbox while it holds them (_tick_escalate)."""
    to = _tick_escalate.escalate(p, x, slug, f"{slug}-{cid}", cid, f"---\nfrom: cards\ncard: {cid}\nat: {p.iso()}\n---\n[@cards] {text}\n")
    p.log(f"cards: {cid} {slug}, told to the {to}")


def _prompt(p: Pass, cid: str, j, template: str) -> str | None:
    """The orchestrator's prompt: Self's `template` as is without a context; with one, overlaid by the context's sibling
    prompt. None, after one `cards: <id> context <ctx> not usable (<why>)` line, when the context cannot be used."""
    head = next((l.strip() for l in (j.idea or "").splitlines() if l.strip()), "")
    if j.context:
        template, why = _context_prompt(p, j.context, template)
        if template is None:
            p.log(f"cards: {cid} context {j.context} not usable ({why})")
            return None
    body = template.replace("{{GUILDERY_HOME}}", str(p.home)).replace("{{CARD_ID}}", cid)
    return f"card-{cid} · orchestrateur de la carte {cid} : {head}\n\n{body}"


def _context_prompt(p: Pass, ctx: str, template: str) -> tuple[str | None, str]:
    """(the template overlaid by orchestrator-context.md, "") or (None, why): the context's raw file under INSTANCE_DIR (as
    Sessions reads a board) must name a `test` command and a `branches.from`, and the sibling prompt must exist and fit the template."""
    file = Path(p.settings.get("INSTANCE_DIR") or p.home) / "contexts" / f"{ctx}.json"
    if not CONTEXT_ID.match(ctx) or ctx == "self":
        return None, f"not a context id: {ctx}"
    try:
        doc = json.loads(file.read_text())
    except (OSError, ValueError) as e:
        return None, f"no readable contexts/{ctx}.json ({type(e).__name__})"
    test = doc.get("test") if isinstance(doc, dict) else None
    if not (isinstance(test, list) and test and all(isinstance(a, str) and a for a in test)):
        return None, f"contexts/{ctx}.json: test is not a non-empty list of strings"
    base = doc.get("branches", {}).get("from") if isinstance(doc.get("branches"), dict) else None
    if not (isinstance(base, str) and base):
        return None, f"contexts/{ctx}.json: branches.from is not a non-empty string"
    try:
        sibling = (p.home / PRODUCT_PROMPT).read_text()
    except OSError:
        return None, f"{PRODUCT_PROMPT} missing"
    merged = _overlay(template, sibling)
    if merged is None:
        return None, f"{PRODUCT_PROMPT} has a section the orchestrator prompt does not"
    return _render(merged, ctx, doc), ""


def _render(text: str, ctx: str, doc: dict) -> str:
    """`text` with the sibling's placeholders filled from the context's raw file: label, repository, clone (only an absolute
    path, else « clone non configuré »), branches, prepare and test as shell lines, never and protected paths as bullets."""
    def sub(key: str, name: str):
        v = doc.get(key)
        return v.get(name) if isinstance(v, dict) else None
    def word(v, default: str = "non configuré") -> str:
        return v if isinstance(v, str) and v else default
    def argv(v) -> str:
        return shlex.join(v) if isinstance(v, list) and v and all(isinstance(a, str) for a in v) else "(none)"
    def bullets(v) -> str:
        return "\n".join(f"- {x}" for x in v if isinstance(x, str) and x) if isinstance(v, list) and v else "- (none)"
    clone, base = sub("repo", "clone"), word(sub("branches", "from"))
    values = {"CONTEXT": ctx, "LABEL": word(doc.get("label"), ctx), "REPO": word(sub("repo", "github")),
              "CLONE": clone if isinstance(clone, str) and clone.startswith("/") else "clone non configuré", "BASE": base,
              "PR_TARGET": word(sub("branches", "pr_target"), base), "PREPARE": argv(doc.get("prepare")), "TEST": argv(doc.get("test")),
              "NEVER": bullets(doc.get("never")), "PROTECTED": bullets(doc.get("protected_paths"))}
    return re.sub(r"\{\{(" + "|".join(values) + r")\}\}", lambda m: values[m.group(1)], text)


def _overlay(base: str, sibling: str) -> str | None:
    """`base` with the sibling's preamble and the sections it numbers (`## <N>.`) in place of the same-numbered ones; None
    when the sibling has a section number `base` lacks."""
    cut = re.compile(r"(?m)^(?=## \d+\.)")
    have, mine = cut.split(base), cut.split(sibling)
    number = lambda part: int(re.match(r"## (\d+)\.", part).group(1))
    swap = {number(part): part for part in mine[1:]}
    if not swap.keys() <= {number(part) for part in have[1:]}:
        return None
    return mine[0] + "".join(swap.get(number(part), part) for part in have[1:])


def _relay(cid: str, answers: list[dict], home: str = "") -> str:
    """The message of the engine's relay: what the Director answered in the card's journal, one line per answer. Told with
    sender `engine`, so Sessions.tell's header says it is a relay; only the Director's `answer` lines are relayed, never a
    supervisor's `note`."""
    out = [f"Read from the journal of card {cid} (not typed in this session): the Director answered there."]
    for a in answers:
        a = a if isinstance(a, dict) else {}
        what = []
        if a.get("verdict"):
            what.append(f"verdict {a['verdict']}")
        if a.get("question"):
            what.append(f"question {a['question']}" + (f", option {a['option']}" if a.get("option") else ""))
        if a.get("text"):
            what.append(f"text: {a['text']}")
        out.append(f"- {a.get('at', '')} · " + (" · ".join(what) or "(empty answer)"))
    out.append(f"Run `{home + '/' if home else ''}bin/guildery card {cid} thread` first.")
    return "\n".join(out)


def _nudge(cid: str, run, ready: bool = False) -> str:
    why = run.raw.get("lost_cause") or (run.result or "").strip().splitlines()[:1] or ""
    why = why if isinstance(why, str) else (why[0][:160] if why else "")
    return (f"Relance du moteur : ta session précédente s'est arrêtée ({run.status}{' ; ' + why if why else ''}). "
            + (f"Ta carte est prête : fusionne sa branche là où elle va (rebase sur main, tests), puis `card {cid} delivered <réf>`. "
               if ready else "") + f"Lis `card {cid} thread` et reprends.")
