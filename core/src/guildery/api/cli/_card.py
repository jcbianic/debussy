"""`debussy card <id> <verb> …`: an orchestrated card's journal, the grammar of `bin/guildery card` ("same words", ADR 0013),
copied here so `bin/guildery` can go. The work is `guildery.service.card_journal.CardJournal`; it never builds a `Sessions`.

Exit 0 done; 1 no such card; 2 invalid (arguments, a schema fault, the faults printed one per line on stderr); 3 refused
(operating/NO_IMPROVE for a Guildery card, a card that is not orchestrated, a guard of its state); 4 unavailable (the disk or git
failed).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable, TextIO

from guildery.domain.card_log import MAX_CHILDREN, SAY_TYPES, TOPICS
from guildery.domain.framing import question_faults
from guildery.service.card_journal import CardJournal, CardRefused
from guildery.service.proposal_flow import FlowRefused, ProposalFlow

CARD_USAGE = """debussy card <id> <verb>             an orchestrated card's journal (memory/log/cards/<id>.jsonl), written by its orchestrator
    frame --file F.json                the card's framing (one proposal, this id): memory/log/proposals/<id>.json; prints it
    ask "text" --options a,b[,c,d] [--recommend LABEL] --why "…" [--validate | --topic conception]
                                       a question to the Director (2 to 4 options, the first recommended by default); prints
                                       its id. --validate: the request to validate the delivered change (needs a Go and a
                                       proof; --options defaults to valider,refuser; --why is optional). --topic conception: a question of the
                                       optional design phase (not with --validate)
    say update|plan|cadrage "text"|--file F    a word to the Director
    build                              the worktree .worktrees/improve-<id> (after a Go); prints it
    phase "label"                      what the orchestrator is on: one of cadrage|conception|plan|implémentation|revue|preuves|validation|atterrissage
    agent <role> start|end [--cost USD] [--note "…"]   a sub-agent call opens (start) or closes (end, with its cost and a note of 300 characters at most);
                                       role po|architect|planner|implementer|reviewer|prover|designer|other
    check tests|review ok|ko "text"    the outcome of a run of the tests or of a review round (300 characters)
    proof FILE [--note] [--caption "…"]   deposit a proof in bridge/review/ (--note: the .md improve-<id>.md that bin/land reads); prints it
    ready                              the change is ready: the tick lands it (needs a build, and the proof its framing asks)
    blocked "why"                      the orchestrator is stuck
    help "text"                        a call for help to the task-master that holds the card (1000 characters, 2 a card and a day): it
                                       reads it in its session at once and acts on the card with its verbs; it never answers in writing
    split --file F.json                cut a card too large before its Go: F is a JSON list of 2 to 5 idea texts, each armed as a child
                                       card (waits for its own Go); prints their ids; the card then asks the Director to validate
                                       once they are delivered
    thread                             the journal, one line per word (read-only: allowed under NO_IMPROVE)
Exit 0 done; 1 no such card; 2 invalid; 3 refused (NO_IMPROVE for a Guildery card, no Go yet, a closed card); 4 unavailable.
"""
_AMOUNT = re.compile(r"[0-9]+(\.[0-9]+)?")


class _Usage(Exception):
    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.code = code


def main(args: list, out: TextIO, err: TextIO, home, environ, journal: CardJournal | None = None) -> int:
    """`card <id> <verb> …` (the words after `card`): parse, call the CardJournal, turn a CardRefused into stderr and its code."""
    return _card(journal, args, out, err, home, environ)


def _card(journal: CardJournal | None, args: list, out: TextIO, err: TextIO, home, environ) -> int:
    """`card <id> <verb> …`: parse, call the CardJournal, turn a CardRefused into stderr and its code."""
    if args[:1] in (["-h"], ["--help"], ["help"]):
        out.write(CARD_USAGE)
        return 0
    try:
        if len(args) < 2:
            raise _Usage("card: <id> <verb> …")
        cid, verb, rest = args[0], args[1], args[2:]
        verbs = _CARD_VERBS | {"split": lambda *a: _card_split(*a, home=home, environ=environ),
                               "help": lambda *a: _card_help(*a, home=home, environ=environ)}
        if verb not in verbs:
            raise _Usage(f"card: unknown verb: {verb}")
        svc = journal or CardJournal.for_tree(home, environ)
        line = verbs[verb](svc, cid, rest, out)
        if line:
            out.write(line + "\n")
        return 0
    except _Usage as e:
        err.write(f"{e}\n")
        out.write(CARD_USAGE)
        return e.code
    except CardRefused as e:
        err.write("".join(f"{x}\n" for x in e.lines) if e.lines else f"{e}\n")
        return e.code


def _flags(args: list, valued: tuple[str, ...], plain: tuple[str, ...] = ()) -> tuple[list[str], dict]:
    """(the positional words, the flags): `valued` take the next word, `plain` are booleans; any other `--x` is a usage error."""
    words, flags, i = [], {}, 0
    while i < len(args):
        a = args[i]
        if a in valued:
            if i + 1 >= len(args):
                raise _Usage(f"card: {a} needs a value")
            flags[a], i = args[i + 1], i + 1
        elif a in plain:
            flags[a] = True
        elif a.startswith("--"):
            raise _Usage(f"card: unknown option: {a}")
        else:
            words.append(a)
        i += 1
    return words, flags


def _card_frame(svc: CardJournal, cid: str, args: list, out: TextIO) -> str:
    words, fl = _flags(args, ("--file",))
    if words or "--file" not in fl:
        raise _Usage("card: frame --file F.json")
    try:
        doc = json.loads(Path(fl["--file"]).read_text())
    except (OSError, ValueError) as e:
        raise CardRefused(2, f"{fl['--file']}: not readable JSON ({e})", ("file: not readable JSON",))
    return str(svc.frame(cid, doc))


def _card_ask(svc: CardJournal, cid: str, args: list, out: TextIO) -> str:
    words, fl = _flags(args, ("--options", "--recommend", "--why", "--topic"), ("--validate",))
    if len(words) != 1:
        raise _Usage('card: ask "text" --options a,b[,c,d] --why "…"')
    validate = bool(fl.get("--validate"))
    labels = [x.strip() for x in fl.get("--options", "valider,refuser" if validate else "").split(",") if x.strip()]
    if not 2 <= len(labels) <= 4:
        raise CardRefused(2, "options: 2 to 4", ("options: a list of 2 to 4 objects",))
    pick = fl.get("--recommend", labels[0])
    if pick not in labels:
        raise CardRefused(2, "recommend: not one of the options", ("recommendation.option: not one of the options",))
    why = fl.get("--why") or ("preuve déposée : le changement attend ton regard" if validate else "")
    options = [{"id": "abcd"[n], "label": label} for n, label in enumerate(labels)]
    rec = {"option": options[labels.index(pick)]["id"], "why": why}
    if faults := question_faults([{"id": "q1", "text": words[0], "options": options, "recommendation": rec}]):
        raise CardRefused(2, "invalid question", tuple(faults))
    if "--topic" in fl and (fl["--topic"] not in TOPICS or validate):
        raise CardRefused(2, "invalid topic", (f"topic: one of {'|'.join(TOPICS)}" if fl["--topic"] not in TOPICS else "topic: a validation has none",))
    extra = {"topic": fl["--topic"]} if "--topic" in fl else {}
    return svc.record(cid, "ask", text=words[0], options=options, recommendation=rec, validate=validate, **extra)["id"]


def _card_say(svc: CardJournal, cid: str, args: list, out: TextIO) -> str:
    words, fl = _flags(args, ("--file",))
    if not words or words[0] not in SAY_TYPES:
        raise _Usage(f"card: say {'|'.join(SAY_TYPES)} \"text\" | --file F")
    try:
        text = Path(fl["--file"]).read_text() if "--file" in fl else " ".join(words[1:])
    except OSError as e:
        raise CardRefused(2, f"{fl['--file']}: not readable ({e})", ("file: not readable",))
    svc.record(cid, "say", type=words[0], text=text)
    return ""


def _card_build(svc: CardJournal, cid: str, args: list, out: TextIO) -> str:
    if args:
        raise _Usage("card: build takes no argument")
    return str(svc.build(cid))


def _card_proof(svc: CardJournal, cid: str, args: list, out: TextIO) -> str:
    words, fl = _flags(args, ("--caption",), ("--note",))
    if len(words) != 1:
        raise _Usage('card: proof FILE [--note] [--caption "…"]')
    return str(svc.proof(cid, words[0], note=bool(fl.get("--note")), caption=fl.get("--caption", "")))


def _card_one(kind: str, field: str | None):
    """The verbs that write one line: `phase "label"`, `blocked "why"` (the words joined into `field`), `ready` (none)."""
    def verb(svc: CardJournal, cid: str, args: list, out: TextIO) -> str:
        if field is None:
            if args:
                raise _Usage(f"card: {kind} takes no argument")
            svc.record(cid, kind)
        else:
            if not args:
                raise _Usage(f'card: {kind} "{field}"')
            svc.record(cid, kind, **{field: " ".join(args)})
        return ""
    return verb


def _card_agent(svc: CardJournal, cid: str, args: list, out: TextIO) -> str:
    words, fl = _flags(args, ("--cost", "--note"))
    if len(words) != 2:
        raise _Usage('card: agent <role> start|end [--cost USD] [--note "…"]')
    extra = {}
    if "--cost" in fl:
        if not _AMOUNT.fullmatch(fl["--cost"]):
            raise CardRefused(2, "invalid cost", ("cost_usd: a number >= 0",))
        extra["cost_usd"] = float(fl["--cost"])
    if "--note" in fl:
        extra["note"] = fl["--note"]
    svc.record(cid, "agent", role=words[0], state=words[1], **extra)
    return ""


def _card_check(svc: CardJournal, cid: str, args: list, out: TextIO) -> str:
    if len(args) < 3 or args[1] not in ("ok", "ko"):
        raise _Usage('card: check tests|review ok|ko "text"')
    svc.record(cid, "check", what=args[0], ok=args[1] == "ok", text=" ".join(args[2:]))
    return ""


def _card_split(svc: CardJournal, cid: str, args: list, out: TextIO, *, home, environ) -> str:
    words, fl = _flags(args, ("--file",))
    if words or "--file" not in fl:
        raise _Usage("card: split --file F.json")
    try:
        ideas = json.loads(Path(fl["--file"]).read_text())
    except (OSError, ValueError) as e:
        raise CardRefused(2, f"{fl['--file']}: not readable JSON ({e})", ("file: not readable JSON",))
    if not isinstance(ideas, list) or not 2 <= len(ideas) <= 5 or not all(isinstance(x, str) for x in ideas):
        raise CardRefused(2, "a list of 2 to 5 idea texts", ("file: a JSON list of 2 to 5 idea texts",))
    norm = [" ".join(x.split()) for x in ideas]
    if not all(norm) or len(set(norm)) < len(norm):
        raise CardRefused(2, "each idea must be non-blank and distinct", ("file: ideas non-blank and distinct",))
    svc.thread(cid)   # no such card (1), not orchestrated (3), before anything is armed
    mother = svc.journals()[cid]
    if mother.validating or len(mother.children) + len(ideas) > MAX_CHILDREN:
        raise CardRefused(3, f"already split: a validation is pending, or more than {MAX_CHILDREN} children")
    flow = ProposalFlow.for_tree(home, environ=environ)
    try:
        ids = [flow.idea(x, parent=cid) for x in ideas]
    except FlowRefused as e:
        raise CardRefused({"conflict": 3, "unavailable": 4}.get(e.kind, 2), str(e)) from e
    svc.record(cid, "ask", text=f"Cette carte est découpée en {len(ids)} sous-cartes : valide-la quand elles seront toutes livrées ou fermées (rien à faire avant).", validate=True,
               options=[{"id": "a", "label": "valider"}, {"id": "b", "label": "refuser"}], recommendation={"option": "a", "why": "à valider une fois les sous-cartes livrées ou fermées"})
    return "\n".join(ids)


def _card_help(svc: CardJournal, cid: str, args: list, out: TextIO, *, home, environ) -> str:
    words, fl = _flags(args, ())
    if len(words) != 1:
        raise _Usage('card: help "text"')
    from guildery.service.card_help import CardHelp
    return CardHelp.for_tree(home, environ).ask(cid, words[0])


def _card_thread(svc: CardJournal, cid: str, args: list, out: TextIO) -> str:
    if args:
        raise _Usage("card: thread takes no argument")
    return "\n".join(f"{e['at']} {e['from']} {e['kind']} {_gist(e)}".rstrip() for e in svc.thread(cid))


def _gist(e: dict) -> str:
    """One line of what a journal entry says."""
    k = e["kind"]
    if k == "armed":
        text = f"{e['mode']} (depuis {e['screen']}) {e['idea']}" if e.get("screen") else f"{e['mode']} {e['idea']}"
    elif k == "say":
        text = f"[{e['type']}] {e['text']}"
    elif k == "frame":
        text = e["title"] + (f" (questions {', '.join(e['questions'])})" if e["questions"] else "")
    elif k == "ask":
        mark = " (validation)" if e["validate"] else f" ({e['topic']})" if e.get("topic") else ""
        text = f"{e['id']}{mark} {e['text']}"
    elif k == "answer":
        text = " ".join(str(e[x]) for x in ("verdict", "question", "option", "text") if e.get(x))
    elif k == "phase":
        text = e["label"]
    elif k == "agent":
        text = " ".join(str(x) for x in (e["role"], e["state"], e.get("cost_usd"), e.get("note")) if x is not None and x != "")
    elif k == "check":
        text = f"{e['what']} {'ok' if e['ok'] else 'ko'} {e['text']}"
    elif k == "proof":
        text = e["file"]
    elif k == "build":
        text = e["branch"]
    elif k == "blocked":
        text = e["why"]
    elif k == "note":
        text = f"[{e['topic']}] {e['text']}"
    else:
        text = ""
    return " ".join(text.split())[:200]


_CARD_VERBS: dict[str, Callable] = {
    "frame": _card_frame, "ask": _card_ask, "say": _card_say, "build": _card_build, "phase": _card_one("phase", "label"),
    "agent": _card_agent, "check": _card_check,
    "proof": _card_proof, "ready": _card_one("ready", None), "blocked": _card_one("blocked", "why"), "thread": _card_thread,
}
