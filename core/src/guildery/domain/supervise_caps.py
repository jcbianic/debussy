"""supervise_caps: who may call each supervisor verb, on which card class, and how often (SUP-9, design § 8.2), pure.

    refusal(verb, kind=…, card_class=…, lines=…, by=…, card=…, card_board=…, episode=…, wake=…, now=…, tz=…) -> str
        why the call is refused ("" when allowed): the caller's kind (tm, boardmaster), the card's class, the card's board
        (rebase and reland on a product card: its change is a draft PR, not an improve-<id> landed by bin/land; escalate by a
        task-master whose board has no Board Master, BM_BOARDS), then the caps
    RULES[verb]           the Rule: who, the classes, the caps, the text limit, the arguments it needs
    kind_of(role)         tm for a tm-<board>-<n>, boardmaster for the Board Master, "" for any other role
    board_of(role)        the board of a tm-<board>-<n> (self for the Board Master), "" for any other role
    bm_of(board)          the Board Master's role of a board: boardmaster (self), boardmaster-<board>
    family_of(role)       whose daily cap a role spends: tm-<board> (its task-masters and dispatch-<board>), a Board Master (itself)
    day_cap(family, number)   that family's daily cap in USD (SUP_TM_DAY_USD, SUP_BM_DAY_USD, SUP_BM_<BOARD>_DAY_USD)
    spent(family, runs, lines, now=…, tz=…)   what a family spent in the Paris day of `now` (runs and ledger costs)
    settled(lines)        the ledger's lines without the pending ones a final line (same `hold`) superseded
    aside_tier(flag, agent=…, …)   fork or digest: which tier an aside takes (SUP_ASIDE_FORK and the card's last run)
    default_episode(c)    <card>:<class>:<key>, the episode a cap « per episode » counts in (SUP-2 brings its own ids)

A Rule's `by_kind` overrides its caps for one kind of caller (`Rule.of(kind)`). A cap counts the ledger's lines (runtime/supervision/actions.jsonl, as dicts) of the same verb whose result starts with « ok » or « pending » (an aside's reservation
while its turn runs, or left by a killed one; `settled` drops it once its final line, same `hold`, follows: `spent` likewise):
per episode (same card and episode), per card per day, per card for its lifetime, per caller per day (same `by`), per wake
(same `by` and `run`: a verb that targets no run stores the caller's session in `run`). A day is the Paris day of `now` (the
`tz` the service passes); a line whose `at` is no instant counts for no day. No I/O, no clock.

The table (design § 8.2; NUDGE: the classes a task-master may move, not the Director's waits, a landing, a held start, a later
or a budget):
  look           tm, bm   any live class   free
  aside          tm, bm   any live class   tm 3 per card per day (every aside on the card counts), bm 6 per day, 1000 characters
  note           tm, bm   any live class   6 per card per day, 600 characters
  nudge          tm       NUDGE            1 per episode, 1500 characters
  rebase         tm       REBASE           1 per episode: the tick's short session card-rebase-<card> rebases improve-<card> on main in
                                           its worktree (for a card the tick opens none for); refused while a run of the card goes (two sessions would write the branch)
  reland         tm       land-stuck       1 per episode, 2 per card per day: clears a landing's exit-4 marker, the tick lands again
  stop           tm       run-silent       1 per episode, 2 per card per day
  retry          tm, bm   restarts-spent   1 per episode
  grant          tm       budget           1 per card for its lifetime
  incident       tm       any live class   2 per card per day, 500 characters: an incident.card `tm-reported` in the event log, for a blockage
                                           the tick's rules do not name; the retro, the post-mortem and the Board Master's proposals read it
  escalate       tm       no card          3 per day, 1500 characters
  reply          tm       no card          6 per day, 1500 characters: an answer to the Director, only after a message of his (the service checks)
  memo           tm, bm   no card          1 per wake, 2000 characters
  reassign       bm       any live class   3 per day
  report         bm       no card          1 per wake, 1500 characters
  tell-director  tm, bm   no card          3 per day (each caller), 1500 characters: a line of the caller's outbox the console shows in its
                                           thread; a task-master's is never an answer for the Director nor a Go
  message        bm       no card          4 per day, 1500 characters: a message in a task-master's inbox (it answers by escalate)
  propose        bm       no card          2 per day, 3000 characters: an idea JSON for the self board (design § 11)
  postmortem     tm, bm   no card          1 per wake, 6000 characters: the judgment JSON of the caller's own post-mortem (SUP-17);
                                           it writes only that report, so SUP_BM_ACTS=off allows it

    proposal_faults(doc) -> [str]   what is wrong with a proposal's document {idea, cause (incidents.CAUSES), evidence (episode
        ids, at least one), expected_effect}; [] when nothing is (the verb's arguments: Done 2)
    evidence_refusal(doc, incidents, open_, now) -> str   why the evidence does not hold ("" when it does): fewer than
        EVIDENCE_MIN distinct episode ids among the incidents of the doc's cause in the last EVIDENCE_DAYS days, or an open
        Board Master card on that cause already (`open_`: open_cards' map)
    cited(doc, incidents, now) -> [str]   the doc's evidence that those incidents back, in order, once each: the ids a proposal
        keeps (an invented one never reaches the idea's text nor proposals.jsonl)
    open_cards(lines, journals, landed) -> {cause: [card]}   the proposals (memory/log/supervision/proposals.jsonl's lines)
        whose card is armed, not closed and not landed: the retro and the Board Master propose nothing more on those causes

    acts_refusal(verb, kind, flag) -> str   why SUP_BM_ACTS (`flag`) holds the Board Master's `verb` ("" when it does not; a
        task-master is never held): ACTS[flag] are the verbs it allows. off (default, and any unknown word): look, aside, memo,
        report (it reads and writes its own files); talk adds note, tell-director, message; on adds retry, reassign, propose. Its
        mutating acts stay off until SUP-14 reroutes the governor's escalations to it (one owner per act).
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, tzinfo

from . import moment
from .incidents import CAUSES, Incident
from .supervision import CardClass

TM, BM = "tm", "boardmaster"
PENDING = "pending"   # a ledger line's result while its verb's turn runs (an aside), until its final line (same `hold`) follows
NUDGE = ("blocked", "restarts-spent", "run-silent", "land-stuck", "stopped", "restarting", "moving")
REBASE = ("blocked", "restarts-spent", "land-stuck", "stopped")   # the classes with no run to wait for: the card's branch is free to rebase
_WHO = {TM: "a task-master", BM: "the Board Master"}
BM_BOARDS = ("self", "inklyne")   # the boards that have a Board Master: boardmaster (self), boardmaster-<board> (the others)


@dataclass(frozen=True)
class Rule:
    """`who`: the kinds that may call it; `classes`: the card classes it takes (None: any live class, () for a verb on no card);
    the caps (0: none); `chars`: the text's limit (0: none); `needs`: the arguments it takes (card, text, topic, run, to)."""
    who: tuple[str, ...]
    needs: tuple[str, ...]
    classes: tuple[str, ...] | None = None
    episode: int = 0
    card_day: int = 0
    card_life: int = 0
    day: int = 0
    wake: int = 0
    chars: int = 0
    by_kind: Mapping[str, Mapping[str, int]] = field(default_factory=dict)

    @property
    def card(self) -> bool:
        return "card" in self.needs

    def of(self, kind: str) -> "Rule":
        """The rule for a caller of `kind`: its caps overridden by `by_kind[kind]`, itself when it has none."""
        caps = self.by_kind.get(kind)
        return replace(self, **caps) if caps else self


RULES = {
    "look": Rule((TM, BM), ("card",)),
    "aside": Rule((TM, BM), ("card", "text"), chars=1000, by_kind={TM: {"card_day": 3}, BM: {"day": 6}}),
    "note": Rule((TM, BM), ("card", "text", "topic"), card_day=6, chars=600),
    "nudge": Rule((TM,), ("card", "text"), NUDGE, episode=1, chars=1500),
    "rebase": Rule((TM,), ("card",), REBASE, episode=1),
    "reland": Rule((TM,), ("card",), ("land-stuck",), episode=1, card_day=2),
    "stop": Rule((TM,), ("card", "run"), ("run-silent",), episode=1, card_day=2),
    "retry": Rule((TM, BM), ("card",), ("restarts-spent",), episode=1),
    "grant": Rule((TM,), ("card", "text"), ("budget",), card_life=1),
    "incident": Rule((TM,), ("card", "text"), card_day=2, chars=500),
    "escalate": Rule((TM,), ("text",), (), day=3, chars=1500),
    "reply": Rule((TM,), ("text",), (), day=6, chars=1500),
    "memo": Rule((TM, BM), ("text",), (), wake=1, chars=2000),
    "reassign": Rule((BM,), ("card", "to"), day=3),
    "report": Rule((BM,), ("text",), (), wake=1, chars=1500),
    "tell-director": Rule((TM, BM), ("text",), (), day=3, chars=1500),
    "message": Rule((BM,), ("to", "text"), (), day=4, chars=1500),
    "propose": Rule((BM,), ("text",), (), day=2, chars=3000),
    "postmortem": Rule((TM, BM), ("text",), (), wake=1, chars=6000),
}
EVIDENCE_MIN = 2      # incident episodes of the same cause a proposal cites
EVIDENCE_DAYS = 7
_OFF = ("look", "aside", "memo", "report", "postmortem")
_TALK = _OFF + ("note", "tell-director", "message")
ACTS = {"off": _OFF, "talk": _TALK, "on": _TALK + ("retry", "reassign", "propose")}


def acts_refusal(verb: str, kind: str, flag: str) -> str:
    """Why SUP_BM_ACTS=`flag` holds the Board Master's `verb`, "" when it may (the module's doc)."""
    if kind != BM:
        return ""
    flag = flag if flag in ACTS else "off"
    if verb in ACTS[flag]:
        return ""
    need = next((f for f in ("talk", "on") if verb in ACTS[f]), "on")
    return f"{verb}: held by SUP_BM_ACTS={flag} (the Board Master's {verb} needs {need}; its acts stay off until SUP-14)"


def bm_of(board: str) -> str:
    """The Board Master's role of `board`: boardmaster for self, boardmaster-<board> for another."""
    return BM if board == "self" else f"{BM}-{board}"


def kind_of(role: str) -> str:
    """tm for a task-master's role (tm-<board>-<n>), boardmaster for a Board Master's (boardmaster, boardmaster-<board> of
    BM_BOARDS), "" for any other."""
    if role in map(bm_of, BM_BOARDS):
        return BM
    if role.startswith("tm-") and role.count("-") >= 2:
        return TM
    return ""


def board_of(role: str) -> str:
    """The board of a task-master's role (tm-<board>-<n>) or a Board Master's (boardmaster: self), "" for any other."""
    if kind_of(role) == BM:
        return role.removeprefix(BM).removeprefix("-") or "self"
    return role[3:].rsplit("-", 1)[0] if kind_of(role) == TM else ""


def family_of(role: str) -> str:
    """Whose daily cap a role spends: tm-<board>-<n> and dispatch-<board> -> tm-<board>, a Board Master -> itself, else ""."""
    if kind_of(role) == BM:
        return role
    if role.startswith("dispatch-") and len(role) > len("dispatch-"):
        return "tm-" + role[len("dispatch-"):]
    if role.startswith("tm-") and role.count("-") >= 2:
        return role.rsplit("-", 1)[0]
    return ""


def day_cap(family: str, number: Callable[[str, float], float]) -> float:
    """The daily cap of `family` in USD: SUP_TM_DAY_USD for a tm-<board>, SUP_BM_DAY_USD for boardmaster, SUP_BM_<BOARD>_DAY_USD
    for boardmaster-<board> (the Board Master's when unset); `number(key, default)` reads the settings."""
    if kind_of(family) != BM:
        return number("SUP_TM_DAY_USD", 0)
    board = board_of(family)
    return number("SUP_BM_DAY_USD", 0) if board == "self" else number(f"SUP_BM_{board.upper()}_DAY_USD", number("SUP_BM_DAY_USD", 0))


def spent(family: str, runs: Iterable[tuple[str, str, float]], lines: Iterable[dict], *, now: datetime, tz: tzinfo) -> float:
    """What `family` spent in the day (in `tz`) of `now`: its runs started that day, each (role, started_at, usd: the budget of a
    running one, the cost of an ended one), and the ledger's numeric cost_usd of its members' lines that day; to the cent."""
    day = now.astimezone(tz).date()

    def today(at: str) -> bool:
        t = moment.parse(at) if at else None
        return t is not None and t.astimezone(tz).date() == day

    total = sum(usd or 0.0 for role, at, usd in runs if family_of(role) == family and today(at))
    for line in settled(lines):
        cost = line.get("cost_usd")
        if (isinstance(cost, (int, float)) and not isinstance(cost, bool) and family_of(str(line.get("by") or "")) == family
                and today(str(line.get("at") or ""))):
            total += cost
    return round(total, 2)


def settled(lines: Iterable[dict]) -> list[dict]:
    """The ledger's lines, a `pending` line (a reservation: an aside in its turn, or killed in it) dropped once a line with its
    `hold` follows it (the turn's final line, ok or failed, its real cost)."""
    lines = list(lines)
    final = {l.get("hold") for l in lines if l.get("hold") and not str(l.get("result") or "").startswith(PENDING)}
    return [l for l in lines if not (str(l.get("result") or "").startswith(PENDING) and l.get("hold") in final)]


def aside_tier(flag: str, *, agent: str, session: str, transcript: bool, cwd: bool, running: bool,
               context_tokens: int | None, price_in: float | None, budget_usd: float) -> str:
    """« fork » (tier 3: `--resume <session> --fork-session`, the run's whole context) or « digest » (tier 2). The fork only
    when SUP_ASIDE_FORK (`flag`) is idle or live; the run is Claude Code's (`agent` claude: not omp, not a cloud session); its
    session, its transcript and its folder are there (--resume finds a transcript through the cwd: a removed worktree, no fork);
    it is not running, unless `flag` is live; and re-reading its context (`context_tokens` at `price_in` $ per million input
    tokens, both known) stays within `budget_usd` (--max-budget-usd is checked after the turn, not before)."""
    if flag not in ("idle", "live") or agent != "claude" or not session or not transcript or not cwd:
        return "digest"
    if running and flag != "live":
        return "digest"
    if context_tokens is None or price_in is None or context_tokens * price_in / 1e6 > budget_usd:
        return "digest"
    return "fork"


def default_episode(c: CardClass) -> str:
    """The episode a cap « per episode » counts in: the card, its class and the key of that class (a new run, a new episode)."""
    return f"{c.card}:{c.cls}:{c.key}"


def refusal(verb: str, *, kind: str, card_class: str = "", lines: Iterable[dict] = (), by: str = "", card: str = "",
            episode: str = "", wake: str = "", now: datetime, tz: tzinfo, card_board: str = "") -> str:
    """Why `by` (of `kind`) may not call `verb` now on `card` (class `card_class`, of board `card_board`, in `episode`), "" when it may."""
    rule = RULES.get(verb)
    if rule is None:
        return f"{verb}: unknown verb"
    if kind not in rule.who:
        return f"{verb}: {' or '.join(_WHO[k] for k in rule.who)}'s verb, not {_WHO.get(kind, repr(kind))}'s"
    if verb in ("rebase", "reland") and card_board not in ("", "self"):
        return f"{verb}: a {card_board} card is a product card (a draft PR, no improve-<id>, no bin/land)"
    if verb == "escalate" and kind == TM and board_of(by) not in BM_BOARDS:
        return f"{verb}: no Board Master for board {board_of(by)} yet"
    rule = rule.of(kind)
    if rule.card and rule.classes is not None and card_class not in rule.classes:
        return f"{verb}: the card is {card_class}, not {' | '.join(rule.classes)}"
    day = now.astimezone(tz).date()

    def today(line: dict) -> bool:
        t = moment.parse(line.get("at")) if line.get("at") else None
        return t is not None and t.astimezone(tz).date() == day

    done = [l for l in settled(lines) if l.get("verb") == verb and str(l.get("result") or "").startswith(("ok", PENDING))]
    on_card = [l for l in done if l.get("card") == card]
    mine = [l for l in done if l.get("by") == by]
    caps = ((rule.episode, [l for l in on_card if l.get("episode") == episode], f"{rule.episode} per episode ({episode})"),
            (rule.card_day, [l for l in on_card if today(l)], f"{rule.card_day} per card per day"),
            (rule.card_life, on_card, f"{rule.card_life} per card for its lifetime"),
            (rule.day, [l for l in mine if today(l)], f"{rule.day} per day"),
            (rule.wake, [l for l in mine if l.get("run") == wake], f"{rule.wake} per wake"))
    for cap, counted, what in caps:
        if cap and len(counted) >= cap:
            return f"{verb}: cap spent, {what}"
    return ""


def proposal_faults(doc) -> list[str]:
    """What is wrong with a proposal's document (the module's doc), [] when nothing is."""
    if not isinstance(doc, Mapping):
        return ["proposal: a JSON object {idea, cause, evidence, expected_effect}"]
    out = []
    for key in ("idea", "cause", "evidence", "expected_effect"):
        v = doc.get(key)
        if key == "cause":
            if v not in CAUSES:
                out.append("cause: not an incident cause")
        elif key == "evidence":
            if not isinstance(v, list) or not v or not all(isinstance(e, str) and e.strip() for e in v):
                out.append("evidence: a list of episode ids")
        elif not isinstance(v, str):
            out.append(f"{key}: not text")
        elif not v.strip():
            out.append(f"{key}: empty")
    return out


def cited(doc: Mapping, incidents: Iterable[Incident], now: datetime) -> list[str]:
    """The episode ids of `doc`'s evidence that are incidents of its cause in the last EVIDENCE_DAYS days, in the doc's order,
    once each: what a proposal keeps (an id it cites but no incident backs is dropped)."""
    cause = doc["cause"]
    since = now.timestamp() - EVIDENCE_DAYS * 86400
    known = {i.episode for i in incidents if i.episode and i.cause == cause and i.at is not None and i.at.timestamp() >= since}
    return [e for e in dict.fromkeys(doc["evidence"]) if e in known]


def evidence_refusal(doc: Mapping, incidents: Iterable[Incident], open_: Mapping[str, list[str]], now: datetime) -> str:
    """Why the proposal `doc`'s evidence does not hold, "" when it does (the module's doc)."""
    cause = doc["cause"]
    n = len(cited(doc, incidents, now))
    if n < EVIDENCE_MIN:
        return (f"propose: {n} of the episodes cited {'is an incident' if n == 1 else 'are incidents'} of cause {cause} in the last "
                f"{EVIDENCE_DAYS} days, {EVIDENCE_MIN} at least")
    if open_.get(cause):
        return f"propose: an open Board Master card on {cause} already ({', '.join(open_[cause])})"
    return ""


def open_cards(lines: Iterable[Mapping], journals: Mapping, landed: Iterable[str] = ()) -> dict[str, list[str]]:
    """{cause: [card]} of the proposals whose card is armed, not closed and not landed."""
    landed = set(landed)
    out: dict[str, list[str]] = {}
    for line in lines:
        card, cause = line.get("card"), line.get("cause")
        j = journals.get(card) if isinstance(card, str) else None
        if j is None or not j.mode or j.verdict == "close" or card in landed or not isinstance(cause, str):
            continue
        out.setdefault(cause, [])
        if card not in out[cause]:
            out[cause].append(card)
    return out
