"""bin/guildery supervise <verb>: the supervision of the orchestrated cards (SUP-1: `scan`, read-only; SUP-7: `wake`).

  supervise scan [--json]   one row per live orchestrated card (a landed one, class closed, is not listed):
      <card>  <class>[ !]  run <id> <status> · activité 3 min · outil Bash 12 min · sous-agents 1 · attente 41 min (q2)
      `!`: the class needs a supervisor's judgment; the parts with nothing to say are left out. No card: « aucune carte
      orchestrée ». --json: [{card, class, key, since, judgment, run, status, activity_age_s, tool, tool_age_s,
      subagents_live, awaiting, wait_age_s}] (instants in UTC « Z », ages in seconds, null when unknown).
  supervise wake <instance> --reason R --brief-file F
      one capped turn of tm-<board>-<n> (its one session, resumed) or boardmaster (a fresh session) (Supervision.wake: the guards and the caps are there, whoever calls),
      F being the « Cards in custody » of its brief. The ledger's `by`: the dispatcher's session that calls (dispatch-*),
      else director. Exit 0 opened or fed to a resident (the run's id on stdout), 3 held or refused (the cause and why on stderr), 1 the run did
      not start, 2 invalid.
  supervise deliver <tm>
      the messages in a task-master's inbox shown to it now, in its session (Supervision.wake(deliver=True): one wake of reason
      `inbox (n)`, every gate of wake holds; the console's gateway calls it after posting the Director's message). Exit 0
      opened (the run's id on stdout), 3 held (SUP_WAKE not on, not a live task-master, empty inbox, a cap, a wake running),
      1 the run did not start, 2 invalid. Held is no failure: the tick wakes the instance at its next pass anyway.
  supervise <verb> [<card>] [--topic T] [--run R] [--to X] [-- text…]
      a supervisor's verb (look, aside, note, nudge, rebase, stop, retry, reland, grant, incident, escalate, reply, memo, reassign, report, tell-director,
      message, propose, postmortem; the Board Master's held by SUP_BM_ACTS, but postmortem),
      SupervisorVerbs.call: the caller is GUILDERY_SESSION_ID's session, the guards and the caps hold there. Exit 0 done (its
      text on stdout), 3 refused (why on stderr, one `refused` line of the ledger), 2 invalid, 1 failed.
Exit 0 done, 2 usage. `scan` writes nothing (guildery.service.supervision).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Callable, TextIO

from guildery.domain.moment import z

if TYPE_CHECKING:   # imported where they are called: every other bin/guildery verb starts without them (review 2 Q6)
    from guildery.service.supervise_verbs import SupervisorVerbs
    from guildery.service.supervision import Scan, Supervision

USAGE = """guildery supervise scan [--json]       the live orchestrated cards: class (! = a supervisor's judgment), run, activity,
                                       tool in flight, live sub-agents, the Director's wait; read-only
guildery supervise wake <instance> --reason R --brief-file F
                                       one capped session of a task-master or the Board Master (0 opened, 3 held)
guildery supervise deliver <tm>        the messages of a task-master's inbox shown to it now (0 opened, 3 held: the tick does it then)
guildery supervise <verb> [<card>] [--topic T] [--run R] [--to X] [-- text…]
                                       a supervisor's verb, from its session (0 done, 3 refused: a cap, the class, custody)
""" + "\n".join(f"    {v:<14} {r}" for v, r in (
    ("look", "<card>                             free"),
    ("aside", "<card> -- question                 3 per card per day (Board Master 6 per day), SUP_ASIDE_USD each: the answer on stdout"),
    ("note", "<card> --topic flag|diagnosis|act|escalated -- text   6 per card per day"),
    ("nudge", "<card> -- text                     1 per episode (costs a run)"),
    ("rebase", "<card>                             1 per episode (costs a run)"),
    ("stop", "<card> --run <id>                  1 per episode, 2 per card per day, class run-silent"),
    ("retry", "<card>                             1 per episode, class restarts-spent"),
    ("reland", "<card>                             1 per episode, class land-stuck"),
    ("grant", "<card> -- why                      1 per card lifetime, class budget"),
    ("incident", "<card> -- text                     2 per card per day, 500 characters: an incident.card tm-reported in the event log"),
    ("escalate", "-- text                            3 per day (to the Board Master)"),
    ("reply", "-- text                            6 per day, 1500 characters: your answer to a message of the Director's"),
    ("memo", "-- text                            1 per wake, 2000 characters at most"),
    ("reassign", "<card> --to new|<tm>               Board Master, 3 per day"),
    ("report", "-- text                            Board Master, 1 per wake, 1500 characters at most"),
    ("tell-director", "-- text                            3 per day (a task-master's, the Board Master's), 1500 characters"),
    ("message", "--to <tm> -- text                  Board Master, 4 per day (to a task-master's inbox; it answers by escalate)"),
    ("propose", "-- {idea, cause, evidence, expected_effect}   Board Master, 2 per day: >= 2 incident episodes of the cause in 7 days"),
    ("postmortem", "-- {worked, worked_less, lessons, suggestions}   1 per wake: your own post-mortem's judgment (a retired task-master; "
                   "the Board Master: the roll-up waiting)"))) + "\n"
_OPTS = {"--topic": "topic", "--run": "run", "--to": "to"}


class Usage(Exception):
    pass


def main(args: list, out: TextIO, make: Callable[[bool], Supervision], *, err: TextIO | None = None,
         by: Callable[[], str] = lambda: "director", verbs: Callable[[], SupervisorVerbs] | None = None) -> int:
    """`make(supervised)` builds the service (only once the arguments are valid; supervised for a wake, whose runs settle
    themselves); `by()` who signs a wake; `verbs()` the supervisor's verbs. Usage raises `Usage` (exit 2 for the caller)."""
    from guildery.service.supervise_verbs import VERBS
    if args[:1] == ["wake"]:
        return _wake(args[1:], out, err, make, by)
    if args[:1] == ["deliver"]:
        return _deliver(args[1:], out, err, make, by)
    if verbs is not None and args[:1] and args[0] in VERBS:
        return _verb(args, out, err, verbs)
    if args[:1] != ["scan"] or any(a != "--json" for a in args[1:]):
        raise Usage("supervise: scan [--json] | wake <instance> --reason R --brief-file F | deliver <tm> | <verb> [<card>] [options] [-- text]")
    rows = [s for s in make(False).scan() if s.card_class.cls != "closed"]
    if "--json" in args:
        out.write(json.dumps([_doc(s) for s in rows], ensure_ascii=False) + "\n")
    elif not rows:
        out.write("aucune carte orchestrée\n")
    else:
        out.writelines(_line(s) + "\n" for s in rows)
    return 0


def _wake(args: list, out: TextIO, err: TextIO | None, make: Callable[[bool], Supervision], by: Callable[[], str]) -> int:
    usage = "supervise: wake <instance> --reason R --brief-file F"
    if len(args) != 5 or args[0].startswith("-"):
        raise Usage(usage)
    opts = dict(zip(args[1::2], args[2::2]))
    if set(opts) != {"--reason", "--brief-file"} or not opts["--reason"].strip():
        raise Usage(usage)
    try:
        brief = Path(opts["--brief-file"]).read_text(errors="replace")
    except OSError as e:
        raise Usage(f"supervise wake: brief file unreadable: {e}") from None
    try:
        w = make(True).wake(args[0], opts["--reason"], brief, by=by())
    except ValueError as e:
        raise Usage(f"supervise wake: {e}") from None
    if w.status in ("opened", "fed"):
        out.write(f"{w.run}\n")
        return 0
    if err is not None:
        err.write(f"supervise wake {args[0]}: {w.status} ({w.cause}): {w.reason}\n")
    return 3 if w.status in ("held", "refused") else 1


def _deliver(args: list, out: TextIO, err: TextIO | None, make: Callable[[bool], Supervision], by: Callable[[], str]) -> int:
    if len(args) != 1 or args[0].startswith("-"):
        raise Usage("supervise: deliver <tm>")
    try:
        w = make(True).wake(args[0], by=by(), deliver=True)
    except ValueError as e:
        raise Usage(f"supervise deliver: {e}") from None
    if w.status == "opened":
        out.write(f"{w.run}\n")
        return 0
    if err is not None:
        err.write(f"supervise deliver {args[0]}: {w.status} ({w.cause}): {w.reason}\n")
    return 3 if w.status in ("held", "refused") else 1


def _verb(args: list, out: TextIO, err: TextIO | None, verbs: Callable[[], SupervisorVerbs]) -> int:
    """`<verb> [<card>] [--topic T] [--run R] [--to X] [-- text…]` -> Call; Done's code, out and reason."""
    head, text = (args[:args.index("--")], " ".join(args[args.index("--") + 1:])) if "--" in args else (args, "")
    verb, rest, fields = head[0], head[1:], {}
    if rest and not rest[0].startswith("-"):
        fields["card"], rest = rest[0], rest[1:]
    if len(rest) % 2 or any(k not in _OPTS for k in rest[::2]) or len(set(rest[::2])) != len(rest[::2]):
        raise Usage(f"supervise {verb}: [<card>] [--topic T] [--run R] [--to X] [-- text…]")
    fields.update({_OPTS[k]: v for k, v in zip(rest[::2], rest[1::2])})
    from guildery.service.supervise_verbs import Call
    done = verbs().call(Call(verb, text=text, **fields))
    if done.out:
        out.write(done.out)
    if done.reason and err is not None:
        err.write(f"supervise {verb}: {done.reason}\n" if not done.reason.startswith(verb) else f"supervise {done.reason}\n")
    return done.code


def _age(s: Scan, at: datetime | None) -> int | None:
    return max(0, int((s.at - at).total_seconds())) if at else None


def _doc(s: Scan) -> dict:
    c, g = s.card_class, s.signals
    return {"card": c.card, "class": c.cls, "key": c.key, "since": z(c.since) if c.since else None, "judgment": c.judgment,
            "run": g.run_id or None, "status": g.run_status or None, "activity_age_s": _age(s, g.activity_at),
            "tool": g.in_flight.name if g.in_flight else None, "tool_age_s": _age(s, g.in_flight.since) if g.in_flight else None,
            "subagents_live": g.subagents_live, "awaiting": g.wait_item or None, "wait_age_s": _age(s, g.wait_since)}


def _min(seconds: int) -> str:
    return f"{seconds // 60} min"


def _line(s: Scan) -> str:
    d = _doc(s)
    parts = [f"run {d['run']} {d['status']}" if d["run"] else "pas de run"]
    if d["activity_age_s"] is not None:
        parts.append(f"activité {_min(d['activity_age_s'])}")
    if d["tool"]:
        parts.append(f"outil {d['tool']} {_min(d['tool_age_s'])}")
    if d["subagents_live"]:
        parts.append(f"sous-agents {d['subagents_live']}")
    if d["wait_age_s"] is not None:
        parts.append(f"attente {_min(d['wait_age_s'])}" + (f" ({d['awaiting']})" if d["awaiting"] else ""))
    return f"{d['card']}  {d['class']}{' !' if d['judgment'] else ''}  " + " · ".join(parts)
