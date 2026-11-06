"""guildery.domain.framing: the rules of a card's framing, pure (proposal 2026-10-31-d8, questions 2026-11-03-d11).

A card reads in under a minute: the change a numbered spec had grown to 4.7 k characters; Debussy's template
(docs/cadrage.md) holds one line per field and 2 to 3 facts. `faults` checks one proposal against it,
`question_faults` the `questions` a card asks the Director, `card_faults` a whole framing document of an
orchestrated card (one proposal, its id the card's). bin/lib/framing_check.py is the CLI over these rules.

Limits, in characters: problem <= 300, evidence 2 to 4 lines of <= 220 each, change <= 400, expected_effect <= 200,
risk <= 250. A field missing or not text counts as faulty. `questions` (optional): 1 to 3, each
{id, text, context?, options, recommendation}: id `[a-z0-9][a-z0-9_-]{0,31}`, unique in the card; text <= 300,
context <= 300; 2 to 4 options {id, label, hint?}, option ids unique, label <= 120, hint <= 200; recommendation
{option, why}, option one of the ids, why <= 220.
"""
from __future__ import annotations

import re

LIMITS = {"problem": 300, "change": 400, "expected_effect": 200, "risk": 250}
EVIDENCE_MIN, EVIDENCE_MAX, EVIDENCE_LEN = 2, 4, 220
QUESTIONS_MAX, OPTIONS_MIN, OPTIONS_MAX = 3, 2, 4
Q_LIMITS = {"text": 300, "context": 300, "label": 120, "hint": 200, "why": 220}
ITEM_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")


def text_fault(field: str, v, limit: int) -> str | None:
    if not isinstance(v, str) or not v.strip():
        return f"{field}: missing"
    if len(v) > limit:
        return f"{field}: {len(v)} > {limit}"
    return None


def faults(proposal: dict) -> list[str]:
    """The faulty fields of one proposal, `<field>: <what>`, in card order."""
    out = []
    for field in ("problem", "evidence", "change", "expected_effect", "risk"):
        v = proposal.get(field)
        if field != "evidence":
            out.append(text_fault(field, v, LIMITS[field]))
        elif not isinstance(v, list):
            out.append("evidence: missing")
        else:
            if not EVIDENCE_MIN <= len(v) <= EVIDENCE_MAX:
                out.append(f"evidence: {len(v)} lines, {EVIDENCE_MIN} to {EVIDENCE_MAX}")
            out += [text_fault(f"evidence[{i}]", line, EVIDENCE_LEN) for i, line in enumerate(v, 1)]
    if "questions" in proposal:
        out += question_faults(proposal["questions"])
    return [f for f in out if f]


def _ids(items: list, field: str) -> list[str]:
    """The faults of the `id`s of `items` (dicts): missing, malformed, repeated."""
    out, seen = [], set()
    for i, x in enumerate(items, 1):
        v = x.get("id")
        if not isinstance(v, str) or not ITEM_ID.fullmatch(v):
            out.append(f"{field}[{i}].id: missing or not [a-z0-9][a-z0-9_-]{{0,31}}")
        elif v in seen:
            out.append(f"{field}[{i}].id: {v} twice")
        seen.add(v)
    return out


def question_faults(qs) -> list[str]:
    """The faults of a card's `questions` (see the module's doc); [] when well formed. The gateway serves only a well-formed list."""
    if not isinstance(qs, list) or not 1 <= len(qs) <= QUESTIONS_MAX or not all(isinstance(q, dict) for q in qs):
        return [f"questions: a list of 1 to {QUESTIONS_MAX} objects"]
    out = _ids(qs, "questions")
    for i, q in enumerate(qs, 1):
        f = f"questions[{i}]"
        out.append(text_fault(f"{f}.text", q.get("text"), Q_LIMITS["text"]))
        if q.get("context") is not None:
            out.append(text_fault(f"{f}.context", q["context"], Q_LIMITS["context"]))
        opts = q.get("options")
        if not isinstance(opts, list) or not OPTIONS_MIN <= len(opts) <= OPTIONS_MAX or not all(isinstance(o, dict) for o in opts):
            out.append(f"{f}.options: a list of {OPTIONS_MIN} to {OPTIONS_MAX} objects")
            opts = []
        out += _ids(opts, f"{f}.options")
        for j, o in enumerate(opts, 1):
            out.append(text_fault(f"{f}.options[{j}].label", o.get("label"), Q_LIMITS["label"]))
            if o.get("hint") is not None:
                out.append(text_fault(f"{f}.options[{j}].hint", o["hint"], Q_LIMITS["hint"]))
        rec = q.get("recommendation")
        if not isinstance(rec, dict):
            out.append(f"{f}.recommendation: missing")
            continue
        if rec.get("option") not in {o.get("id") for o in opts}:
            out.append(f"{f}.recommendation.option: not one of the options")
        out.append(text_fault(f"{f}.recommendation.why", rec.get("why"), Q_LIMITS["why"]))
    return [x for x in out if x]


ON_ICE = ("bin/console", "bridge/console/")   # the console v1, on ice (AGENTS.md): no card changes it
KINDS = ("process", "ux")
SIZES = ("S", "M", "L")
TITLE_MAX = 80
SCOPE = re.compile(r"instance|core|module:[A-Za-z0-9][A-Za-z0-9_-]*")


def on_ice(path: str) -> bool:
    """True for a file of the console v1 (bin/console, bridge/console/...); bin/console2 is the live console, not on ice."""
    return path == "bin/console" or path.startswith("bridge/console/")


def _str_list(v) -> bool:
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def card_faults(doc, card_id: str, theme_ids: set[str], *, context: str = "", proof_ids: set[str] | None = None) -> list[str]:
    """The faults of the framing document of an orchestrated card, `<field>: <what>`; [] when valid. `proposals` holds exactly
    one proposal, whose id is the card's; then the fields every card carries, `questions` and the text limits (`faults`).
    A card armed for a `context` (a product, not a Guildery self-improvement) needs no theme nor scope; `proof_ids`, when given,
    are the only proof types its `proof.types` may name."""
    props = doc.get("proposals") if isinstance(doc, dict) else None
    if not isinstance(props, list) or len(props) != 1 or not isinstance(props[0], dict):
        return ["proposals: exactly one proposal"]
    p = props[0]
    out = []
    if p.get("id") != card_id:
        out.append(f"id: not {card_id}")
    if p.get("kind") not in KINDS:
        out.append(f"kind: one of {'|'.join(KINDS)}")
    out.append(text_fault("title", p.get("title"), TITLE_MAX))
    files = p.get("files")
    if not _str_list(files) or not files:
        out.append("files: a non-empty list of paths")
    else:
        out += [f"files[{i}]: {f} is on ice (console v1)" for i, f in enumerate(files, 1) if on_ice(f)]
    if p.get("size") not in SIZES:
        out.append(f"size: one of {'|'.join(SIZES)}")
    if not context:
        if p.get("theme") not in theme_ids:
            out.append("theme: not a known theme")
        scope = p.get("scope")
        if not isinstance(scope, str) or not SCOPE.fullmatch(scope):
            out.append("scope: instance, core or module:<id>")
    proof = p.get("proof")
    if proof is not None and not (isinstance(proof, dict) and _str_list(proof.get("types")) and _str_list(proof.get("screens"))):
        out.append("proof: {types: [str], screens: [str]}")
    elif proof is not None and proof_ids is not None:
        out += [f"proof.types: {t} is not a proof of this context" for t in proof["types"] if t not in proof_ids]
    if "design" in p and not isinstance(p["design"], bool):
        out.append("design: a boolean")
    if "minimal" in p and not isinstance(p["minimal"], bool):
        out.append("minimal: a boolean")
    return [f for f in out if f] + faults(p)
