"""guildery.domain.card_log: the rules of an orchestrated card's journal (memory/log/cards/<id>.jsonl), pure.

An orchestrated card is run by one session, its orchestrator, which talks to the Director through the card's
journal: one JSON object per line, appended, never rewritten. Each line is
`{at, from, kind, ...}`: `at` an ISO instant (Paris, to the second), `from` who wrote it (orchestrator, director,
engine, taskmaster), `kind` one of KINDS, then the fields of that kind:

- armed (engine): mode classic|orchestrated, idea (<= 4000), context ('' or a context id), screen (optional: the
  page the Director was on, 1 to 200 characters without a space), source (optional, one of SOURCES: who proposed the
  card when it is not the Director, the Board Master). The only line a new journal may start with; the last one sets
  the mode and the source. parent (optional, a card id): the mother this card was split from; a card with a parent is a child.
- say (orchestrator): type update|plan|cadrage, text (1 to 4000).
- frame (orchestrator): file, title (<= 80), questions [question id]. Puts the card to the Director's verdict.
- ask (orchestrator): id, text (<= 300), options [{id a..d, label <= 120}] (2 to 4), recommendation {option, why <= 220},
  validate (true: a request to validate the delivered change, fixed options valider/refuser), topic (optional, one of
  TOPICS: `conception` marks a question of the design phase; a validation has none).
- answer (director): verdict go|later|reframe|close|validate|refuse and/or question + option, text (<= 3000); at least
  one of verdict, question or text. A text alone (no verdict, no question) is the Director's own message: it raises nothing.
- note (taskmaster): text (1 to 600), topic flag|diagnosis|act|escalated, by (the supervisor instance that signs it),
  episode (optional). A supervisor's advice: `fold` skips it whole (`last_at` included), it answers nothing.
- child (engine): id (a card id). The mother's note that it was split into that child card (2 to MAX_CHILDREN, over time,
  before any Go). A mother is a "méta" card: it has no frame, build, ready nor proof, and it is validated once every child is closed or
  landed (`open_children`).
- phase (orchestrator): label (<= 80), display only. proof: file, note, caption (<= 300). build: worktree, branch.
  ready: nothing more. blocked: why (1 to 500).
  A proof whose file is a prototype screen of the design phase (`is_design_file`) is no proof of the delivered change.
  A new phase's label is one of PHASES (closed list, checked when the line is written, not here: an old journal's free label
  still reads and folds).
- run (engine): event start|resume|held|told|delivered (the run's life: it starts, resumes on the Director's word, waits for a
  free pool slot, is told something, delivers), run (optional, the run's id, <= 80), why (optional, <= 300).
- agent (orchestrator): role (one of AGENT_ROLES), state start|end, cost_usd (optional, >= 0), note (optional, <= 300): a sub-agent
  begins or ends.
- check (orchestrator): what tests|review, ok (true or false), text (1 to 300): the outcome of a run of the tests or of the review.
  The three timing lines (run, agent, check) change no fold result but `last_at`; guildery.domain.card_time reads them.

`Journal.children` lists the `child` lines in order; `Journal.delivered` is "has children and validated" (the mother's own end).
`Journal.validated` is the fact that the Director validated the change: raised by an answer `validate`, cleared by a `refuse`,
a `reframe`, a `go` or a new `ask` with validate=true; it stays up after `ready` (the board places the card before the orchestrator's `ready`).

`fold` reads the lines in file order into one Journal; a line that fails `entry_faults` is skipped (a reader may meet
a half-written one). `board_mode` is the mode a new idea gets: orchestrated unless "classic" is asked or the orchestrator prompt is missing.
`reframing` ('answer' | 'reframe' | '', with `reframing_at`) says the orchestrator owes a new frame: the Director answered a
question of the last frame ('answer', even one already answered) or asked to adjust (an answer with verdict reframe: 'reframe'),
and no frame has come since. A `frame` clears it, as do go, later and close (also on a line that carries a question); an answer to
another ask, a text alone, validate and refuse leave it as it was. It never moves `awaiting` nor `open_questions`.
`refusal` says why a verb is refused in a given state. No I/O, no clock: the caller passes the lines.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from . import moment
from .framing import ITEM_ID

<<<<<<< HEAD
KINDS = ("armed", "say", "frame", "ask", "answer", "phase", "proof", "build", "ready", "blocked", "note", "run", "agent", "check")
=======
KINDS = ("armed", "say", "frame", "ask", "answer", "phase", "proof", "build", "ready", "blocked", "note", "child")
>>>>>>> 0fdf6af (domain/card_log : lignes child, parent d'une fille, refus split, carte méta et open_children, parce qu'un orchestrateur doit pouvoir découper une carte trop grosse en cartes filles)
SENDERS = ("orchestrator", "director", "engine", "taskmaster")
SAY_TYPES = ("update", "plan", "cadrage")
VERDICTS = ("go", "later", "reframe", "close", "validate", "refuse")
MODES = ("classic", "orchestrated")
ORCHESTRATOR = "operating/prompts/orchestrator.md"   # the orchestrator's prompt: orchestrated cards need it installed
OPTION_IDS = ("a", "b", "c", "d")
TOPICS = ("conception",)   # the topics a question may carry: the optional design phase's
SOURCES = ("boardmaster",)   # who may have proposed a card, said on its armed line (absent: the Director's idea)
NOTE_TOPICS = ("flag", "diagnosis", "act", "escalated")   # a supervisor note: a flag, a diagnosis, a capped fix applied, an escalation
<<<<<<< HEAD
PHASES = ("cadrage", "conception", "plan", "implémentation", "revue", "preuves", "validation", "atterrissage")   # a new `phase` label: checked by the writer
RUN_EVENTS = ("start", "resume", "held", "told", "delivered")
AGENT_ROLES = ("po", "architect", "planner", "implementer", "reviewer", "prover", "designer", "other")
AGENT_STATES = ("start", "end")
CHECKS = ("tests", "review")
=======
MAX_CHILDREN = 5   # a card is split into at most this many children, over all its `child` lines
CARD_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}")   # a card id, as the card journal's ID
>>>>>>> 0fdf6af (domain/card_log : lignes child, parent d'une fille, refus split, carte méta et open_children, parce qu'un orchestrateur doit pouvoir découper une carte trop grosse en cartes filles)
_DECIDING = ("go", "later", "reframe", "close")   # the verdicts that set the card's course (the others answer a validation)


def board_mode(raw, installed: bool) -> str:
    """The mode of a new idea from the board's raw `card_mode`: orchestrated, unless "classic" or no prompt installed."""
    return "orchestrated" if installed and raw != "classic" else "classic"


@dataclass(frozen=True)
class Journal:
    mode: str = ""                      # classic | orchestrated ('' = no armed line: no such card)
    idea: str = ""
    context: str = ""
    armed_at: datetime | None = None
    source: str = ""                    # the armed line's source ('' = the Director's idea)
    parent: str = ""                    # the armed line's parent: the mother this card was split from ('' = not a child)
    children: tuple[str, ...] = ()      # the cards this one was split into, in order of the `child` lines (non-empty = a mother)
    verdict: str | None = None          # the last go|later|reframe|close
    verdict_at: datetime | None = None
    go_at: datetime | None = None       # the last go
    awaiting: str = ""                  # 'director' while a verdict, a question or a validation is open
    validating: bool = False            # a validation request is open
    validated: bool = False             # the Director validated the change (until a refuse, reframe, go or new validation request)
    ready: bool = False                 # the orchestrator says the change is ready (build done, nothing refused since)
    built_at: datetime | None = None    # the last build since the Go
    proofs: int = 0                     # proofs deposited since the Go
    blocked: str = ""                   # why, while the last of build/ready/blocked is blocked
    phase: str = ""
    open_questions: tuple[str, ...] = ()
    reframing: str = ""                 # 'answer' | 'reframe' while a new frame is owed since the last frame, else ''
    reframing_at: datetime | None = None   # the answer or Adjust line that started it
    last_at: datetime | None = None

    @property
    def delivered(self) -> bool:
        """A mother (it has children) whose end the Director validated."""
        return bool(self.children) and self.validated


def is_design_file(path: str) -> bool:
    """True when `path`'s basename is a prototype screen of the design phase, `improve-<id>-proto-<screen>.<ext>` (its .txt caption too)."""
    name = str(path).replace("\\", "/").rsplit("/", 1)[-1]
    return name.startswith("improve-") and "-proto-" in name[len("improve-"):]


def _text(v, limit: int, field: str, *, empty: bool = False) -> str | None:
    if not isinstance(v, str):
        return f"{field}: not text"
    if not empty and not v.strip():
        return f"{field}: empty"
    if len(v) > limit:
        return f"{field}: {len(v)} > {limit}"
    return None


def _ask_faults(e: dict) -> list[str]:
    out = []
    if not isinstance(e.get("id"), str) or not ITEM_ID.fullmatch(e["id"]):
        out.append("id: not [a-z0-9][a-z0-9_-]{0,31}")
    out.append(_text(e.get("text"), 300, "text"))
    opts = e.get("options")
    if not isinstance(opts, list) or not 2 <= len(opts) <= 4 or not all(isinstance(o, dict) for o in opts):
        out.append("options: a list of 2 to 4 objects")
        opts = []
    ids = [o.get("id") for o in opts]
    if any(i not in OPTION_IDS for i in ids) or len(set(ids)) != len(ids):
        out.append("options: ids must be distinct, among a, b, c, d")
    out += [_text(o.get("label"), 120, f"options[{n}].label") for n, o in enumerate(opts, 1)]
    rec = e.get("recommendation")
    if not isinstance(rec, dict):
        out.append("recommendation: missing")
    else:
        if rec.get("option") not in ids:
            out.append("recommendation.option: not one of the options")
        out.append(_text(rec.get("why"), 220, "recommendation.why"))
    if not isinstance(e.get("validate"), bool):
        out.append("validate: not a boolean")
    if e.get("topic") is not None and (e["topic"] not in TOPICS or e.get("validate") is True):
        out.append(f"topic: one of {'|'.join(TOPICS)}" if e["topic"] not in TOPICS else "topic: a validation has none")
    return out


def _answer_faults(e: dict) -> list[str]:
    out = []
    if e.get("verdict") is None and e.get("question") is None and e.get("text") is None:
        return ["answer: a verdict, a question or a text"]
    if e.get("verdict") is None and e.get("question") is None:
        return [_text(e["text"], 3000, "text")] if _text(e["text"], 3000, "text") else []   # a text alone: the Director's own message
    if e.get("verdict") is not None and e["verdict"] not in VERDICTS:
        out.append(f"verdict: one of {'|'.join(VERDICTS)}")
    if e.get("question") is not None and (not isinstance(e["question"], str) or not ITEM_ID.fullmatch(e["question"])):
        out.append("question: not a question id")
    if e.get("option") is not None and not isinstance(e["option"], str):
        out.append("option: not text")
    if e.get("text") is not None:
        out.append(_text(e["text"], 3000, "text", empty=True))
    return out


def _timing_faults(kind: str, e: dict) -> list[str]:
    """The faults of a `run`, `agent` or `check` line."""
    out = []
    if kind == "run":
        if e.get("event") not in RUN_EVENTS:
            out.append(f"event: one of {'|'.join(RUN_EVENTS)}")
        for field, limit in (("run", 80), ("why", 300)):
            if e.get(field) is not None:
                out.append(_text(e[field], limit, field))
    elif kind == "agent":
        if e.get("role") not in AGENT_ROLES:
            out.append(f"role: one of {'|'.join(AGENT_ROLES)}")
        if e.get("state") not in AGENT_STATES:
            out.append(f"state: one of {'|'.join(AGENT_STATES)}")
        if "cost_usd" in e and (isinstance(e["cost_usd"], bool) or not isinstance(e["cost_usd"], (int, float)) or not e["cost_usd"] >= 0):
            out.append("cost_usd: not a number >= 0")
        if e.get("note") is not None:
            out.append(_text(e["note"], 300, "note"))
    else:
        if e.get("what") not in CHECKS:
            out.append(f"what: one of {'|'.join(CHECKS)}")
        if not isinstance(e.get("ok"), bool):
            out.append("ok: not a boolean")
        out.append(_text(e.get("text"), 300, "text"))
    return out


def entry_faults(entry: dict) -> list[str]:
    """The faults of one journal line, `<field>: <what>`; [] when it is well formed."""
    if not isinstance(entry, dict):
        return ["entry: not an object"]
    out = []
    if not isinstance(entry.get("at"), str) or moment.parse(entry["at"]) is None:
        out.append("at: missing or not an instant")
    if entry.get("from") not in SENDERS:
        out.append(f"from: one of {'|'.join(SENDERS)}")
    kind = entry.get("kind")
    if kind not in KINDS:
        return out + [f"kind: one of {'|'.join(KINDS)}"]
    if kind == "armed":
        if entry.get("mode") not in MODES:
            out.append(f"mode: one of {'|'.join(MODES)}")
        out.append(_text(entry.get("idea"), 4000, "idea"))
        out.append(_text(entry.get("context"), 80, "context", empty=True))
        if "screen" in entry and (not isinstance(entry["screen"], str) or not re.fullmatch(r"\S{1,200}", entry["screen"])):
            out.append("screen: 1 to 200 characters, no space")
        if "source" in entry and entry["source"] not in SOURCES:
            out.append(f"source: one of {'|'.join(SOURCES)}")
        if "parent" in entry and (not isinstance(entry["parent"], str) or not CARD_ID.fullmatch(entry["parent"])):
            out.append("parent: not a card id")
    elif kind == "child":
        if not isinstance(entry.get("id"), str) or not CARD_ID.fullmatch(entry["id"]):
            out.append("id: not a card id")
    elif kind == "say":
        if entry.get("type") not in SAY_TYPES:
            out.append(f"type: one of {'|'.join(SAY_TYPES)}")
        out.append(_text(entry.get("text"), 4000, "text"))
    elif kind == "frame":
        out.append(_text(entry.get("file"), 200, "file"))
        out.append(_text(entry.get("title"), 80, "title"))
        qs = entry.get("questions")
        if not isinstance(qs, list) or not all(isinstance(q, str) for q in qs):
            out.append("questions: a list of question ids")
    elif kind == "ask":
        out += _ask_faults(entry)
    elif kind == "answer":
        out += _answer_faults(entry)
    elif kind == "phase":
        out.append(_text(entry.get("label"), 80, "label"))
    elif kind == "proof":
        out.append(_text(entry.get("file"), 200, "file"))
        if not isinstance(entry.get("note"), bool):
            out.append("note: not a boolean")
        if entry.get("caption") is not None:
            out.append(_text(entry["caption"], 300, "caption", empty=True))
    elif kind == "build":
        out.append(_text(entry.get("worktree"), 200, "worktree"))
        out.append(_text(entry.get("branch"), 200, "branch"))
    elif kind == "blocked":
        out.append(_text(entry.get("why"), 500, "why"))
    elif kind == "note":
        out.append(_text(entry.get("text"), 600, "text"))
        if entry.get("topic") not in NOTE_TOPICS:
            out.append(f"topic: one of {'|'.join(NOTE_TOPICS)}")
        out.append(_text(entry.get("by"), 80, "by"))
        if entry.get("episode") is not None:
            out.append(_text(entry["episode"], 80, "episode"))
    elif kind in ("run", "agent", "check"):
        out += _timing_faults(kind, entry)
    return [f for f in out if f]


def fold(entries: Iterable[dict]) -> Journal:
    """The journal's state from its lines, in file order; invalid lines are ignored."""
    mode = idea = context = source = parent = ""
    children: list[str] = []
    armed_at = verdict_at = go_at = last_at = None
    verdict = None
    go_i = refused_i = -1                 # position of the last go, of the last refuse or reframe
    verdict_pending = False               # a frame waits for a go|reframe|close
    frame_qs: list[str] = []              # the open questions of the last frame
    frame_ids: tuple[str, ...] = ()       # all the questions of the last frame, answered or not
    reframing, reframing_at = "", None    # see Journal
    asks: list[str] = []                  # the open asks (not validations)
    validating = validated = False
    last_work: tuple[str, int] | None = None   # (kind, position) of the last build|ready|blocked
    why = phase = ""
    last_build: tuple[int, datetime] | None = None
    proof_at: list[int] = []
    for i, e in enumerate(entries):
        if entry_faults(e):
            continue
        at, kind = moment.parse(e["at"]), e["kind"]
        if kind == "note":   # a supervisor's advice: no state of the card moves, not even last_at
            continue
        last_at = at
        if kind == "armed":
            mode, idea, context, armed_at, source = e["mode"], e["idea"], e["context"], at, e.get("source") or ""
            parent = e.get("parent") or ""
        elif kind == "child":
            if e["id"] not in children:
                children.append(e["id"])
            verdict_pending, frame_qs, reframing, reframing_at, validating, validated = False, [], "", None, False, False
        elif kind == "frame":
            verdict_pending, frame_qs, frame_ids = True, [q for q in e["questions"]], tuple(e["questions"])
            reframing, reframing_at = "", None
        elif kind == "ask":
            if e["validate"]:
                validating, validated = True, False
            else:
                asks.append(e["id"])
        elif kind == "answer":
            v, q = e.get("verdict"), e.get("question")
            if q is not None:
                frame_qs = [x for x in frame_qs if x != q]
                asks = [x for x in asks if x != q]
            if v in ("go", "later", "close"):
                reframing, reframing_at = "", None
            elif v == "reframe":
                reframing, reframing_at = "reframe", at
            elif v is None and q in frame_ids:
                reframing, reframing_at = "answer", at
            if v in _DECIDING:
                verdict, verdict_at = v, at
                if v == "go":
                    go_at, go_i, validated = at, i, False
                if v in ("go", "reframe", "close"):
                    verdict_pending, frame_qs = False, []
                if v == "reframe":
                    refused_i, validated = i, False
            elif v in ("validate", "refuse"):
                validating, validated = False, v == "validate"
                if v == "refuse":
                    refused_i = i
        elif kind == "phase":
            phase = e["label"]
        elif kind == "proof":
            if not is_design_file(e["file"]):
                proof_at.append(i)
        elif kind == "build":
            last_work, last_build = ("build", i), (i, at)
        elif kind == "ready":
            last_work = ("ready", i)
        elif kind == "blocked":
            last_work, why = ("blocked", i), e["why"]
    if mode == "":
        return Journal()
    open_qs = tuple(frame_qs + asks)
    ready = bool(last_work and last_work[0] == "ready" and last_work[1] > go_i and last_work[1] > refused_i and go_i >= 0)
    return Journal(
        mode=mode, idea=idea, context=context, armed_at=armed_at, source=source, parent=parent, children=tuple(children), verdict=verdict, verdict_at=verdict_at, go_at=go_at,
        awaiting="director" if verdict_pending or open_qs or validating else "", validating=validating, validated=validated, ready=ready,
        built_at=last_build[1] if last_build and last_build[0] > go_i >= 0 else None,
        proofs=sum(1 for p in proof_at if p > go_i) if go_i >= 0 else 0,
        blocked=why if last_work and last_work[0] == "blocked" else "", phase=phase, open_questions=open_qs,
        reframing=reframing, reframing_at=reframing_at, last_at=last_at)


def refusal(j: Journal, verb: str, *, proof_needed: bool = False, proof_there: bool = False, question: str = "",
            open_children: int = 0) -> str | None:
    """Why `verb` (frame, ask, validate, say, phase, proof, build, ready, blocked, thread, answer, note, split) is refused on a card in state `j`, else None.
    `answer` is the Director's reply: refused on a closed card, or when the `question` given is not open any more.
    `ask` is the plain question, `validate` the request to validate (ask --validate). `proof_needed` and `proof_there`: the
    card's framing asks for a delivered proof, and bridge/review/improve-<id>.md exists.
    `split` (a `child` line) is refused after a Go, on a child (it has a parent), and when MAX_CHILDREN children exist.
    A mother (it has children) takes no frame, build, ready nor proof; it validates (`validate`) with no Go and no proof
    once `open_children`, the number of its children neither closed nor landed, is 0."""
    if not j.mode:
        return "carte inconnue"
    if j.mode != "orchestrated":
        return f"carte en mode {j.mode} : pas d'orchestrateur"
    if verb in ("say", "phase", "blocked", "thread"):
        return None
    went = j.verdict == "go"
    if j.verdict == "close":
        return "carte fermée"
    if verb == "note":
        return None
    if verb == "answer":
        return "question déjà répondue ou inconnue" if question and question not in j.open_questions else None
    if verb == "split":
        if j.parent:
            return f"carte fille de {j.parent} : elle ne se découpe pas"
        if went:
            return "déjà tranchée : le Go est donné, la carte ne se découpe plus"
        return f"déjà {len(j.children)} cartes filles : au plus {MAX_CHILDREN}" if len(j.children) >= MAX_CHILDREN else None
    if j.children and verb in ("frame", "build", "ready", "proof"):
        return "carte méta : découpée en cartes filles, ni cadrage, ni build, ni preuve"
    if j.children and verb == "validate":
        return f"{open_children} carte(s) fille(s) encore ouverte(s)" if open_children > 0 else None
    if verb == "frame":
        return "déjà tranchée : le Go est donné, le cadrage ne bouge plus" if went else None
    if verb == "ask":
        return None
    if not went:
        return "pas de Go dans le journal"
    if verb == "validate":
        return None if j.proofs else "pas de preuve déposée depuis le Go"
    if verb == "proof":
        return None
    if verb == "build":
        return None
    if verb == "ready":
        if j.built_at is None:
            return "pas de build depuis le Go"
        if proof_needed and not proof_there:
            return "preuve manquante"
        return None
    return f"verbe inconnu : {verb}"


def question_id(entries: Iterable[dict]) -> str:
    """The first free `q<n>`: not an `ask` id nor a question of a `frame` of the journal (an id is never reused)."""
    used = set()
    for e in entries:
        if isinstance(e, dict) and e.get("kind") == "ask" and isinstance(e.get("id"), str):
            used.add(e["id"])
        if isinstance(e, dict) and e.get("kind") == "frame" and isinstance(e.get("questions"), list):
            used.update(q for q in e["questions"] if isinstance(q, str))
    n = 1
    while f"q{n}" in used:
        n += 1
    return f"q{n}"


def open_children(j: Journal, journals, landed) -> tuple[str, ...]:
    """The children of mother `j` still open, in order: those with a journal (`journals`, card id -> Journal) that is neither closed nor
    landed (`landed`, the ids of cards whose change is on main). A child with no journal is ignored."""
    return tuple(c for c in j.children if journals.get(c) is not None and journals[c].mode
                 and journals[c].verdict != "close" and c not in landed)
