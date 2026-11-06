"""bin/guildery: the session control plane (ADR 0009 D26). Every session is started through here so runtime/sessions/
stays true. The arguments, the messages and the exit codes are the bash script's (bin/guildery.bash, kept for a
way back); the work is `guildery.service.sessions.Sessions`.

  ps [-a] [--workers] · spawn <role> [opts] -- <prompt…> · tell <id> -- <message…> · stop <id> · archived <id>
  logs <id> · send <agent> [--thread ID] <message…> · improve-where [local|cloud] · card-mode [classic|orchestrated] · reconcile · help
  card <id> frame|ask|say|build|phase|agent|check|proof|ready|blocked|split|thread …   an orchestrated card's journal (CARD_USAGE below)
  supervise scan [--json]   the live orchestrated cards' classes, read-only (guildery.api.cli._supervise)
  supervise wake <instance> --reason R --brief-file F   one capped session of a supervisor (Supervision.wake)
  incidents [--days N] [--json] [--list] [--cause C] [--card ID] [--board B]   the event log's incidents, aggregated or
                            listed, read-only (guildery.api.cli._incidents)
  supervise <verb> [<card>] [opts] [-- text]   a supervisor's verb from its session (SupervisorVerbs.call, SUP-9)
  postmortems [--kind tm|bm] [filters] [--json] [<id>]   the post-mortems and roll-ups, read-only (guildery.api.cli._postmortems:
                            0 done, 1 no such report, 2 invalid; SUP-17)

and, for the supervisor of a run and the cloud watcher, the internal verbs `_watch <id> <pid>`, `_finish <id> <rc>
[runner pid]`, `_reap <id> <runner pid>`, `_cloudwatch <id>`.

Exit 0 done; 1 not found, or the run did not start; 2 invalid (arguments, a refused resume, an unknown agent); 3 refused
(the caller waits and does not retry: a flag file, the quota, a full pool, a chantier queued; a send past its cap);
4 busy (a run of that session goes, a cloud session may still work that branch).

`card` has its own codes (the work is `guildery.service.card_journal.CardJournal`; it never builds a `Sessions`): 0 done;
1 no such card; 2 invalid (arguments, a schema fault, the faults printed one per line on stderr); 3 refused (operating/NO_IMPROVE,
a card that is not orchestrated, a guard of its state); 4 unavailable (the disk or git failed).

`supervise` and `incidents` (the work is `guildery.service.supervision.Supervision`): 0 done, 2 invalid arguments; `scan` and
`incidents` write nothing;
`wake` is 3 when held or refused (a flag, a cap, a running wake, a supervisor that calls), 1 when the run did not start; a
supervisor's verb (`guildery.service.supervise_verbs.SupervisorVerbs`) is 3 when refused (the caller, NO_IMPROVE, custody, the
class, a cap), 1 when its effect failed.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Iterable, Mapping, Optional, Sequence, TextIO

from guildery.domain.card_log import SAY_TYPES, TOPICS
from guildery.domain.framing import question_faults
from guildery.domain.card_log import MAX_CHILDREN
from guildery.service.card_journal import CardJournal, CardRefused
from guildery.service.proposal_flow import FlowRefused, ProposalFlow
from guildery.service.sessions import EFFORTS, SessionError, Sessions
from guildery.service.switches import caller_role, supervisor_caller, tree_settings

from . import _incidents, _postmortems, _supervise

if TYPE_CHECKING:   # imported in the `supervise` and `incidents` branches: ~50 ms off every other call (review 2 Q6)
    from guildery.service.supervise_verbs import SupervisorVerbs
    from guildery.service.supervision import Supervision

USAGE = """guildery ps [-a] [--workers]           running sessions (-a: all; --workers: chantiers only)
guildery spawn <role> [opts] -- <prompt…>
    --model scout|default|slow        AIR model role (default: operating/model-policy.json
                                       for the role, else default)
    --effort low|medium|high|xhigh|max Claude Code's --effort (default: the policy's, else
                                       the model's own: medium on sonnet and opus 5.5)
    --cwd DIR                          working dir (default: guildery home)
    --prompt-file FILE                 read prompt from FILE instead of args
    --budget USD                       per-session cap, Claude Code's --max-budget-usd
                                       (default: conf, builders BUILD_HARD_USD, empty:
                                       none; a resume keeps the previous run's, a
                                       builder's takes the current setting)
    --tools LIST                       the comma-separated tools the session may use
                                       (read,write: Claude Code's Read,Write; a Claude
                                       name passes as is; "": none); default: all
    --alert-usd USD                    past USD, alert the governor once (record
                                       budget_alert), never stop the session; replaces
                                       the cap of a non-builder session
    --force                            spawn even when ahead of weekly pace or with the
                                       5-hour window full, and a chantier without
                                       waiting for SPAWN_GAP_S nor the machine; never
                                       lifts a PAUSE, a quota hard stop, an unknown
                                       quota nor NO_BUILD
    --force-unknown                    spawn even when the quota is unknown
                                       (usage check 4; else QUOTA_UNKNOWN_ALLOW)
    --queued ENTRY                     internal (bin/tick): the start of a waiting
                                       runtime/spawn-queue/ENTRY; held again, it
                                       stays there, not queued twice
    --resume ID                        continue session ID's Claude Code session in
                                       place (its cwd, model and scope unless given;
                                       an omp record's: a new session carrying its
                                       transcript and last result);
                                       refused while a run of it is going: use tell;
                                       refused for a cloud session (exit 2): tell
    --cloud                            a builder in Claude Code's cloud: `claude
                                       --cloud` from --cwd, a checkout whose branch
                                       is on GitHub, the prompt as its first
                                       message. Never held by SPAWN_GAP_S nor the
                                       machine, no budget cap; it ends when the
                                       branch's PR has pr:ready-for-review (done),
                                       a comment starting BLOCKED on its issue (its
                                       PR without one) since the start (done), or
                                       after CLOUD_TIMEOUT_S (failed)
    --thread ID                        the Director conversation this turn serves
                                       (bin/converse): recorded, context watched
    --item KEY                         what the session works on (repeatable):
                                       pr-<n>, issue-<n>, release-<v>, ask-<key>,
                                       proposal-<id>; a --thread's subject is one
    --release V                        the release it works for (v1.3.10)
    --dept ID                          the department it acts for (roster id)
                                       Item, release and department are the
                                       session's scope, kept in its record (the
                                       ledger the console reads); --resume
                                       inherits the previous session's.
    Exit 3: refused, the caller waits and doesn't retry: operating/PAUSE (unless
    the role starts with a PAUSE_ALLOW prefix, or `thread` is listed and it is a
    conversation turn), runtime/quota.hardstop or usage check 3 (the weekly hard
    cap), usage check 4 (quota unknown; QUOTA_UNKNOWN_ALLOW, same form, or
    --force-unknown), operating/NO_BUILD for a chantier, operating/NO_IMPROVE for an
    improve-* (--force and --resume included; no Go queued), operating/RELEASE_OFF/<v>
    for a session of release <v> (the release its record carries; --force and --resume
    included; a conversation turn passes, a session with no known release too), the
    pace without --force.
    Also exit 3, a chantier queued without --force (a chantier started less than
    SPAWN_GAP_S ago, machine_saturation, or other chantiers already waiting there,
    a release-manager-* excepted): it waits in runtime/spawn-queue/ and the tick
    starts it in its turn, oldest first; don't relaunch it.
guildery tell <id> -- <message…>       the Director's message to a session: resumes
                                       it now, or when its current run ends; a
                                       cloud session gets it at once (claude -p --cloud)
guildery improve-where [local|cloud]   where a new improve-* runs: on this machine, or in Claude Code's
                                       cloud (its tests then run in the session's VM; bin/land stays here).
                                       Without argument: the value in force. One setting
                                       (operating/workers.json improve_where): `local` is the way back; sessions
                                       already started stay where they are
guildery card-mode [classic|orchestrated]  how a new idea of the Guildery's board is run: the classic
                                       chain (AIOps frames, a builder builds) or an orchestrated card (one
                                       session, its journal). Without argument: the value in force
                                       (operating/workers.json card_mode, orchestrated when absent
                                       and operating/prompts/orchestrator.md is installed, else classic)
guildery stop <id>                     stop a session (SIGTERM its group); a cloud
                                       session: its watcher only, the session goes on
                                       on claude.ai/code until archived there, which
                                       the governor's mail and stderr say, with its URL
guildery archived <id>                 a cloud session archived on claude.ai/code by
                                       the Director: its branch may be started again
guildery logs <id>                     session log / result
guildery send governor <message…>      drop a md message in the governor's mailbox
                                       (the only mailbox read; another agent
                                       without --thread is refused, exit 2)
                                       Signed `from:` the sending session's id:
                                       GUILDERY_SESSION_ID, else the nearest
                                       ancestor process's (omp's eval kernel lacks
                                       it); « director » only from outside any
                                       session
guildery send <agent> --thread ID <message…>
                                       ask <agent> in a Director conversation, as
                                       your department (from inside a session
                                       whose record is missing: its id; never
                                       « director »): a turn of <agent> answers
                                       there (refused past THREAD_AGENT_MAX agent
                                       messages since the Director's last one); its
                                       answer to the governor reaches its mailbox.
                                       Thread gov-<agent>: the governor's own with
                                       <agent>, only it writes there (GOV_THREAD_MAX
                                       a Paris day)
guildery reconcile                     mark sessions whose process died
"""
CARD_USAGE = """guildery card <id> <verb>             an orchestrated card's journal (memory/log/cards/<id>.jsonl), written by its orchestrator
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
    split --file F.json                cut a too-large card (before its Go) into 2 to 5 child cards, {"cards":[{"idea":"…"},…]}, the
                                       card's children at most 5 in all, ideas all different: each is armed as a card of its own (its own
                                       Go) and this one becomes a mother (no frame, build nor ready; it closes by `ask --validate` once
                                       every child is closed or landed); prints the children's ids, one per line
    thread                             the journal, one line per word (read-only: allowed under NO_IMPROVE)
Exit 0 done; 1 no such card; 2 invalid; 3 refused (NO_IMPROVE, a classic card, no Go yet, a closed card, a split after the Go); 4 unavailable.
"""
USAGE += CARD_USAGE + _supervise.USAGE + _incidents.USAGE + _postmortems.USAGE
_AMOUNT = re.compile(r"[0-9]+(\.[0-9]+)?")
# The raw session verbs a supervisor never calls (3): they would skip `supervise stop`'s and the wake's caps and guards, mail an
# agent, settle the records or turn a switch. Not in Sessions.open: a supervisor's `nudge` resumes a card's run through tell ->
# open from inside its session. `ps`, `logs` (read-only) and `tell` (Sessions.tell guards its sender) stay open.
_NOT_A_SUPERVISOR_S = ("spawn", "stop", "archived", "send", "reconcile", "card-mode", "improve-where")
# The runner's internal verbs: a supervisor's own runner calls them on its own run (`_own_run`: the process tree says so, not
# GUILDERY_SESSION_ID; review 2 Q3, review 3 S2.1); on any other run they would kill a card's claude (`_reap`) or settle its record and free its slot (`_finish`).
_OWN_RUN_ONLY = ("_watch", "_finish", "_reap", "_cloudwatch")
_RUN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,159}")
_HEADER = "%-8s %-10s %-9s %-7s %-8s %-19s %-16s %s"


class _Usage(Exception):
    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.code = code


def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None,
         out: TextIO | None = None, err: TextIO | None = None, sessions: Sessions | None = None,
         journal: CardJournal | None = None, supervision: Supervision | None = None, verbs: SupervisorVerbs | None = None,
         ancestors: Callable[[], Iterable[str]] | None = None, flow: ProposalFlow | None = None) -> int:
    """`home`: the tree this script is part of (its bin/); the state it works on is GUILDERY_HOME's (guildery.conf).
    `sessions`, `journal`, `supervision`, `verbs`: the services, for a test; otherwise built on the real adapters (`card` builds no
    `Sessions`); `flow`: the ProposalFlow `card <id> split` arms its children with (default: the tree's own)."""
    out, err = out or sys.stdout, err or sys.stderr
    argv = list(argv)
    verb, rest = (argv[0] if argv else ""), argv[1:]
    if verb in ("", "-h", "--help", "help"):
        out.write(USAGE)
        return 0
    if verb == "card":
        return _card(journal, rest, out, err, home, environ, flow)
    if verb in ("supervise", "incidents"):
        from guildery.service.supervise_verbs import SupervisorVerbs
        from guildery.service.supervision import Supervision
    if verb == "supervise":
        try:
            return _supervise.main(rest, out, lambda supervised: supervision or Supervision.for_tree(home, environ, supervised=supervised),
                                   err=err, by=lambda: _signer(home, os.environ if environ is None else environ),
                                   verbs=lambda: verbs or SupervisorVerbs.for_tree(home, environ))
        except _supervise.Usage as e:
            err.write(f"{e}\n")
            out.write(_supervise.USAGE)
            return 2
    if verb == "incidents":
        try:
            return _incidents.main(rest, out, lambda: supervision or Supervision.for_tree(home, environ))
        except _incidents.Usage as e:
            err.write(f"{e}\n")
            out.write(_incidents.USAGE)
            return 2
    if verb == "postmortems":
        from guildery.service.postmortems import Postmortems
        try:
            return _postmortems.main(rest, out, lambda: Postmortems.for_tree(home, environ), err=err)
        except _postmortems.Usage as e:
            err.write(f"{e}\n")
            out.write(_postmortems.USAGE)
            return 2
    if verb not in _VERBS:
        err.write(f"unknown command: {verb}\n")
        out.write(USAGE)
        return 2
    env = dict(os.environ if environ is None else environ)
    code_root = Path(home)
    if verb == "spawn" and rest[:1] in (["-h"], ["--help"]):
        out.write(USAGE)
        return 0
    if verb in _NOT_A_SUPERVISOR_S or verb in _OWN_RUN_ONLY:
        settings = tree_settings(code_root, env)
        who = supervisor_caller(code_root, env, settings, ancestors=ancestors)
        if who and verb in _OWN_RUN_ONLY and _own_run(verb, rest[:1], code_root, env, settings):
            who = ""
        if who:
            err.write(f"refusing to {verb}: {who} is a supervisor, its acts go through `bin/guildery supervise` (its caps and guards)\n")
            return 3
    try:
        svc = sessions or Sessions.for_tree(code_root, env, warn=lambda text: print(text, file=err))
        return _VERBS[verb](svc, rest, out, err, env, code_root)
    except SessionError as e:
        err.write(f"{e.reason}\n")
        return e.code
    except _Usage as e:
        err.write(f"{e}\n")
        return e.code


def _own_run(verb: str, named: list, code_root: Path, env: Mapping[str, str], settings) -> bool:
    """Whether a supervisor's internal verb names its own run (review 3, S2.1), told by the process tree, not by the
    environment the caller may forge: the run's runner (its record's pid) is this process's parent (`_watch` and `_finish`,
    which the runner starts) or this process (`_cloudwatch`, detached as the run's watcher). A cloud watcher starts before
    its record has a pid: until then the id of its environment names it."""
    rid = named[0] if named else ""
    if not _RUN_ID.fullmatch(rid):
        return False
    get = settings.get if settings is not None else (lambda key: None)
    folder = Path(get("SESSIONS") or Path(get("RUNTIME") or code_root / "runtime") / "sessions")
    try:
        rec = json.loads((folder / f"{rid}.json").read_text())
    except (OSError, ValueError):
        return False
    pid = rec.get("pid") if isinstance(rec, dict) else None
    if verb == "_cloudwatch":
        return pid == os.getpid() or (pid is None and env.get("GUILDERY_SESSION_ID") == rid)
    return isinstance(pid, int) and pid > 1 and pid == os.getppid()


def _signer(home, env) -> str:
    """Who signs a `supervise wake` in the ledger: the calling session's role (a dispatcher, an orchestrator, the governor),
    « manual » for a session id with no record, « director » only from outside any session."""
    return caller_role(home, env, tree_settings(home, env))


# ------------------------------------------------------------------ card

def _card(journal: CardJournal | None, args: list, out: TextIO, err: TextIO, home, environ, flow: ProposalFlow | None = None) -> int:
    """`card <id> <verb> …`: parse, call the CardJournal, turn a CardRefused into stderr and its code."""
    if args[:1] in (["-h"], ["--help"], ["help"]):
        out.write(CARD_USAGE)
        return 0
    try:
        if len(args) < 2:
            raise _Usage("card: <id> <verb> …")
        cid, verb, rest = args[0], args[1], args[2:]
        if verb not in _CARD_VERBS and verb != "split":
            raise _Usage(f"card: unknown verb: {verb}")
        svc = journal or CardJournal.for_tree(home, environ)
        line = _card_split(svc, cid, rest, flow or (lambda: _tree_flow(home, environ))) if verb == "split" else _CARD_VERBS[verb](svc, cid, rest, out)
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


def _tree_flow(home, environ) -> ProposalFlow:
    """The ProposalFlow on the real adapters of the tree's state (GUILDERY_HOME of its guildery.conf, else the tree itself)."""
    env = dict(os.environ if environ is None else environ)
    settings = tree_settings(Path(home), env)
    return ProposalFlow.for_tree(Path(settings.get("GUILDERY_HOME") or home), settings=settings)


def _card_split(svc: CardJournal, cid: str, args: list, flow) -> str:
    """`split --file F.json`: the ideas of the children ({"cards": [{"idea": …}, …]}, 2 to MAX_CHILDREN, all different, the mother's existing
    children counted) are checked up front, so a refusal writes nothing; then each is armed by ProposalFlow.idea(parent=). Prints the ids."""
    words, fl = _flags(args, ("--file",))
    if words or "--file" not in fl:
        raise _Usage("card: split --file F.json")
    try:
        doc = json.loads(Path(fl["--file"]).read_text())
    except (OSError, ValueError) as e:
        raise CardRefused(2, f"{fl['--file']}: not readable JSON ({e})", ("file: not readable JSON",))
    cards = doc.get("cards") if isinstance(doc, dict) else None
    if not isinstance(cards, list) or not all(isinstance(c, dict) and isinstance(c.get("idea"), str) and c["idea"].strip() for c in cards):
        raise CardRefused(2, "cards: a list of {\"idea\": text}", ("cards: a list of {\"idea\": text}",))
    ideas = [c["idea"] for c in cards]
    if not 2 <= len(ideas) <= MAX_CHILDREN:
        raise CardRefused(2, f"cards: 2 to {MAX_CHILDREN} cards, not {len(ideas)}", (f"cards: 2 to {MAX_CHILDREN} cards, not {len(ideas)}",))
    if len({" ".join(i.split()) for i in ideas}) < len(ideas):
        raise CardRefused(2, "cards: two ideas are the same", ("cards: two ideas are the same",))
    svc.thread(cid)   # unknown (1), a classic card (3): refused before anything
    have = len(svc.journals()[cid].children)
    if have + len(ideas) > MAX_CHILDREN:
        raise CardRefused(3, f"{have} cartes filles déjà : au plus {MAX_CHILDREN} en tout, pas {have + len(ideas)}")
    flow = flow() if callable(flow) else flow
    ids = []
    try:
        for idea in ideas:
            ids.append(flow.idea(idea, parent=cid))
    except FlowRefused as e:
        raise CardRefused({"invalid": 2, "conflict": 3, "unavailable": 4}.get(e.kind, 2), str(e), (str(e),) if e.kind == "invalid" else ())
    return "\n".join(ids)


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


# ------------------------------------------------------------------ ps, logs

def _num(x) -> str:
    """A number as jq's tostring prints it."""
    if x is None:
        return "0"
    if isinstance(x, float) and x == int(x):
        return str(int(x))
    return str(x)


def _cell(x) -> str:
    return "" if x is None else str(x)


def _ps(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    every = workers = False
    for a in args:
        if a == "-a":
            every = True
        elif a == "--workers":
            workers = True
        else:
            raise _Usage(f"unknown option: {a}")
    out.write(_HEADER % ("ID", "ROLE", "STATUS", "MODEL", "COST", "STARTED", "SCOPE", "TITLE") + "\n")
    for line in svc.ps(every=every, workers=workers):
        out.write(line + "\n")
    return 0


def _logs(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if not args:
        raise _Usage("id required", 1)
    o = svc.output(args[0], steps=0, settle=False)
    out.write(json.dumps(o.session.raw, indent=2, ensure_ascii=False) + "\n")
    tail = svc.control.stderr_tail(o.session.id)
    if tail:
        out.write("--- stderr\n" + tail + "\n")
    return 0


# ------------------------------------------------------------------ spawn

def _spawn(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if not args:
        raise _Usage("role required", 1)
    role, args = args[0], args[1:]
    if role.startswith("-"):
        raise _Usage("refusing to spawn: role must not start with '-'")
    o: dict = dict(model="", effort="", cwd="", pfile="", budget=None, alert=None, tools=None, force=False, force_unknown=False,
                   resume="", thread="", release="", dept="", queued="", cloud=False)
    items: list = []
    replay: list = []   # the options a queued start replays (bin/tick, bin/spawn-drain)

    def value(i: int) -> str:
        if i + 1 >= len(args):
            raise _Usage(f"{args[i]}: value required", 1)
        return args[i + 1]
    i = 0
    while i < len(args):
        a = args[i]
        step = 2
        if a == "--model":
            o["model"] = value(i); replay += [a, o["model"]]
        elif a == "--effort":
            v = value(i)
            if v not in EFFORTS:
                raise _Usage(f"unknown effort: {v}")
            o["effort"] = v; replay += [a, v]
        elif a == "--cwd":
            v = value(i); o["cwd"] = v; replay += [a, v if v.startswith("/") else f"{os.getcwd()}/{v}"]
        elif a == "--prompt-file":
            o["pfile"] = value(i)
        elif a == "--budget":
            v = value(i)
            try:
                o["budget"] = float(v)
            except ValueError:
                raise _Usage(f"invalid --budget: {v}") from None
            replay += [a, v]
        elif a == "--tools":
            o["tools"] = value(i); replay += [a, o["tools"]]
        elif a == "--alert-usd":
            v = value(i)
            if not _AMOUNT.fullmatch(v):
                raise _Usage(f"invalid --alert-usd: {v}")
            o["alert"] = float(v); replay += [a, v]
        elif a == "--force":
            o["force"] = True; step = 1
        elif a == "--force-unknown":
            o["force_unknown"] = True; replay += [a]; step = 1
        elif a == "--resume":
            o["resume"] = svc.output(value(i), steps=0, settle=False).session.id; replay += [a, o["resume"]]
        elif a == "--thread":
            o["thread"] = value(i); replay += [a, o["thread"]]
        elif a == "--item":
            items.append(value(i)); replay += [a, items[-1]]
        elif a == "--release":
            v = value(i); o["release"] = v.removeprefix("release/"); replay += [a, v]
        elif a == "--dept":
            o["dept"] = value(i); replay += [a, o["dept"]]
        elif a == "--queued":
            o["queued"] = value(i)
        elif a == "--cloud":
            o["cloud"] = True; replay += [a]; step = 1
        elif a == "--":
            i += 1
            break
        else:
            raise _Usage(f"unknown option: {a}")
        i += step
    words = args[i:] if i <= len(args) else []
    if o["pfile"]:
        try:
            prompt = Path(o["pfile"]).read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            raise _Usage(f"{o['pfile']}: {e.strerror}", 1) from None
    else:
        prompt = " ".join(words)
    _refresh_quota(code_root, env)
    s = svc.open(role, prompt, cwd=o["cwd"], model=o["model"], effort=o["effort"], budget_usd=o["budget"], alert_usd=o["alert"],
                 tools=o["tools"], thread=o["thread"], items=tuple(items), release=o["release"], dept=o["dept"], resume=o["resume"],
                 force=o["force"], force_unknown=o["force_unknown"], cloud=o["cloud"], queued=o["queued"], replay=tuple(replay))
    out.write(s.id + "\n")
    return 0


def _refresh_quota(code_root: Path, env: Mapping[str, str]) -> None:
    """`bin/usage` reads the quota, and fetches it when its cache is stale (what `usage check` did for the bash spawn)."""
    try:
        subprocess.run([str(code_root / "bin/usage"), "--json"], capture_output=True, stdin=subprocess.DEVNULL, timeout=60, env=dict(env))
    except (OSError, subprocess.SubprocessError):
        pass


# ------------------------------------------------------------------ the other verbs

def _tell(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if not args:
        raise _Usage("id required", 1)
    msg_args = args[1:]
    if msg_args[:1] == ["--"]:
        msg_args = msg_args[1:]
    t = svc.tell(args[0], " ".join(msg_args))
    out.write(f"{t.outcome} {t.run if t.outcome == 'resumed' else t.session}\n")
    return 0


def _stop(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if not args:
        raise _Usage("id required", 1)
    out.write(f"stopped {svc.stop(args[0]).id}\n")
    return 0


def _card_mode(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if len(args) > 1:
        raise _Usage("card-mode [classic|orchestrated]", 1)
    out.write(svc.control.card_mode(args[0] if args else "") + "\n")
    return 0


def _improve_where(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if len(args) > 1:
        raise _Usage("improve-where [local|cloud]", 1)
    out.write(svc.control.improve_where(args[0] if args else "") + "\n")
    return 0


def _archived(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if not args:
        raise _Usage("id required", 1)
    out.write(f"archived {svc.control.archived(args[0])}\n")
    return 0


def _send(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    if not args:
        raise _Usage("agent required", 1)
    to, rest = args[0], args[1:]
    thread = ""
    if rest[:1] == ["--thread"]:
        if len(rest) < 2:
            raise _Usage("thread id required", 1)
        thread, rest = rest[1], rest[2:]
    out.write(svc.control.send(to, " ".join(rest), thread=thread, ppid=os.getppid(), pid=os.getpid()) + "\n")
    return 0


def _reconcile(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    for sid in svc.reconcile():
        out.write(f"lost {sid}\n")
    return 0


def _watch(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    svc.control.watch(args[0], int(args[1]))
    return 0


def _finish(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    svc.control.finish(args[0], int(args[1]), int(args[2]) if len(args) > 2 else 0)
    return 0


def _reap(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    svc.control.reap(args[0], int(args[1]))
    return 0


def _cloudwatch(svc: Sessions, args: list, out: TextIO, err: TextIO, env, code_root) -> int:
    svc.control.cloudwatch(args[0])
    return 0


_VERBS: dict[str, Callable] = {
    "ps": _ps, "spawn": _spawn, "tell": _tell, "stop": _stop, "logs": _logs, "send": _send, "reconcile": _reconcile,
    "archived": _archived, "improve-where": _improve_where, "card-mode": _card_mode, "_watch": _watch, "_reap": _reap, "_finish": _finish, "_cloudwatch": _cloudwatch,
}
