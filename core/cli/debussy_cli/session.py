"""session: the noun of the Session brick. Each verb parses its options, calls `Sessions`, prints the view.

    debussy session tell [--name N] [--create] [--cwd D] [--model M] [--effort E] [--role R] [--title T] [--thread T]
                         [--owner O] [--runner R] [--file F]…
                         (--prompt-file F | TEXT…)
        say TEXT to a session: it starts (a new name, with a start option or --create; no name: one is generated), resumes (at
        rest, archived or not), is queued behind a running run, or is held by a soft barrier. Prints `<outcome> <name> <run n>`; held
        is exit 0, the pass delivers it. --runner R: START at the runner named R (`debussy runner list`), the Hub's when none. --file attaches a file (repeat it): the session reads it at its path. The owner defaults to the calling session, or the Director.
    debussy session show [--name N] [--steps N] [--wait S] [--runs] [--json]
        a session: its owner, requester, role, thread, runs, how full its context was at its last run's end, messages, latest
        steps; without --name, the declared one (like whoami)
    debussy session trace [--name N] [--json]
        what its runs did: where it works, the files changed, the skills, the connectors, the tools, how full the context is, and
        each run's tools; without --name, the declared session
    debussy session transcript [--name N] [--run n] [--json]
        the whole of what its runs said and did, run by run: the messages it read, what it said, each call with its input and its output
        in full, its result. Every value is printed as it is (no JSON escaping, no indentation), so that grep finds it; --run n: that
        run alone; --json: the `Verbatim` view; a run whose stream is gone says so; without --name, the declared session
    debussy session trail [--name N] [--limit N] [--json]
        the acts on a session, newest first (at, who, verb, how it went, run, detail): every act, a refusal too; at most --limit
        lines (default 50, 0: all); without --name, the declared session
    debussy session tree [--name N] [--links] [--json]
        the family of a session: its root and every sub-session below, one line each (status, role, title, runs, cost, ↓ messages
        from the owner ↑ messages to her); --links prints each link word for word (the brick makes them); without --name, the
        declared session
    debussy session costs --owner O… [--json]
        what the sessions these owners hold cost, with every session below them, by model and by family (opus, sonnet, haiku,
        other); a model the run did not say is the one its session asked for, marked ~
    debussy session annotate [--name N] --title T [--json]
        change a session's title (empty clears it), and nothing else: for the Director, its owner and the session itself;
        without --name, the declared session. Prints `annotated <name> « <title> »`
    debussy session list [-a] [--status S] [--owner O] [--role R] [--thread T] [--limit N] [--json]
        the sessions not archived, newest first (-a: the archived ones too), then the capacity
    debussy session ceilings [--cap N | --reset-cap] [--budget USD [--period day|week|month] | --no-budget] [--runner R] [--json]
        the cap on the runs at once on this machine, and where it comes from (ledger, env, default), and the budget; with --cap N (1 to 99)
        the Director sets it, the next decision reads it with no restart; --reset-cap hands it back to DEBUSSY_CAP, else 4. --budget USD
        holds what would start once the runs started over a sliding day (default), week or month cost that much (--period); --no-budget
        lifts it. A session reads them, never sets them. --runner R: those of the runner R (its Director sets them; any Director the Hub's, the default)
    debussy session stop --name N [--reason R]       interrupt the live run, the reason kept on it; the session stays
    debussy session archive --name N [--reason R]    out of the default lists, its name free; still wakeable by its uuid
    debussy session sweep                            the engine's pass

`--name` also answers to `--id`: a name, a uuid, or a unique prefix of four characters or more. An owner is `director`, `external`,
`session:<name>`, or `<kind>:<ref>` for something of another brick, which Session keeps as it is given."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

import typer

from debussy.kernel.errors import invalid, not_found
from debussy.session import (
    STATUSES,
    Attachment,
    CostByModel,
    Detail,
    Listing,
    SetCeilings,
    Start,
    Tell,
    Trace,
    TrailLine,
    Tree,
    TreeNode,
    Verbatim,
)
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, declared, guarded, output, read_text

app = typer.Typer(help="Sessions: tell one (it starts, resumes or queues as needed), read, list, stop, archive.", no_args_is_help=True)

Name = Annotated[str, typer.Option("--name", "--id", help="A session: its name, its uuid, or a unique prefix of 4+ characters.")]
Reason = Annotated[str, typer.Option("--reason", help="Why; kept in the ledger.")]
OWNER = "director, external, session:<name>, or <kind>:<ref> of another brick"


def _context_line(c: Any) -> str:
    """How full the context is, in one line: `context used/window (share%) level`, or `used/- unknown` when the window is unknown."""
    if c.share is None:
        return f"context {c.used}/- unknown"
    return f"context {c.used}/{c.window} ({round(c.share * 100)}%) {c.level}"


def _bytes_of(path: Path) -> bytes:
    if not path.is_file():
        raise not_found("FILE", f"pas de fichier {path}")
    return path.read_bytes()


def _runner_named(debussy: Any, name: str) -> str:
    """The id of the live runner called `name`: not found when none, invalid when two Directors each have one."""
    ids = [r.id for r in debussy.runners.list() if r.name == name and r.id and not r.retired_at]
    if not ids:
        raise not_found("RUNNER", f"pas d'atelier nommé {name!r} (`debussy runner list`)")
    if len(ids) > 1:
        raise invalid("RUNNER", f"plusieurs ateliers se nomment {name!r} : le nom d'un atelier doit être unique")
    return str(ids[0])


@app.command()
@guarded
def tell(
    text: Annotated[list[str] | None, typer.Argument(help="What to say (words joined); or --prompt-file.")] = None,
    name: Name = "",
    prompt_file: Annotated[Path | None, typer.Option("--prompt-file", help="Read what to say from this file.")] = None,
    create: Annotated[
        bool,
        typer.Option(
            "--create",
            help="START: create the session if the name is new, with the defaults (refused to a session that works for another brick: it delegates).",
        ),
    ] = False,
    cwd: Annotated[str, typer.Option(help="START: the working directory.")] = "",
    model: Annotated[str, typer.Option(help="START: the model.")] = "",
    effort: Annotated[str, typer.Option(help="START: the effort (low, medium, high, xhigh, max).")] = "",
    role: Annotated[str, typer.Option(help="START: the role.")] = "",
    title: Annotated[str, typer.Option(help="START: what the session is for, in a few words.")] = "",
    thread: Annotated[str, typer.Option(help="START: the thread (fil) the session belongs to.")] = "",
    owner: Annotated[str, typer.Option(help=f"START: who it works for: {OWNER} (default: the calling session).")] = "",
    runner: Annotated[str, typer.Option("--runner", help="START: the runner it works at, by its name (default: the Hub).")] = "",
    file: Annotated[
        list[Path] | None, typer.Option("--file", help="Attach a file (repeat for several); the session reads it at its path.")
    ] = None,
    as_json: Json = False,
) -> None:
    """Say something to a session: it starts, resumes, is queued (a run goes) or is held (a barrier)."""
    body = read_text(prompt_file) if prompt_file is not None else " ".join(text or [])
    debussy = wiring.debussy()
    fields = {
        "cwd": cwd,
        "model": model,
        "effort": effort,
        "role": role,
        "title": title,
        "thread": thread,
        "owner": owner,
        "runner": _runner_named(debussy, runner) if runner else "",
    }
    start = Start.model_validate(fields) if create or any(fields.values()) else None
    files = [Attachment(name=f.name, data=_bytes_of(f)) for f in file or []]
    told = debussy.sessions.tell(Tell(name=name, text=body, start=start, files=files), caller_of(debussy))
    output(told, as_json, lambda t: f"{t.outcome} {t.name}" + (f" run {t.n}" if t.n else "") + (f" ({t.why})" if t.why else ""))


@app.command()
@guarded
def show(
    name: Name = "",
    steps: Annotated[int, typer.Option(min=0, help="Also the last N steps of the latest run.")] = 0,
    wait: Annotated[float | None, typer.Option(min=0, help="First wait S seconds at most for the live run to end.")] = None,
    runs: Annotated[bool, typer.Option("--runs", help="Also every run, oldest first.")] = False,
    as_json: Json = False,
) -> None:
    """A session: its owner, requester, role, thread, runs, its context at its last run's end, messages, latest steps."""
    target = name or declared()
    if not target:
        raise invalid("NO_SESSION", "no session: give --name, or declare one (DEBUSSY_SESSION_ID)")

    def text(d: Detail) -> str:
        s = d.session
        lines = [
            f"{s.name}  {s.status}  {s.id}",
            f"owner {s.owner_name}  requester {s.requester_name}  role {s.role or '-'}  thread {s.thread or '-'}",
            f"cwd {s.cwd or '-'}  model {s.model}  cost ${s.cost_usd:.4f}  pending {s.pending}",
        ]
        if s.archived:
            lines.append(f"archived {s.archived_reason}".rstrip())
        last = d.runs[-1] if d.runs else None
        lines.append(f"run {last.n} {last.status}" if last else "run -")
        if c := s.context:
            lines.append(_context_line(c))
        if runs:
            lines += [
                f"run {r.n} {r.id} {r.status} {r.started_at} {r.ended_at or '-'} ${r.cost_usd or 0:g} debussy {r.debussy or 'unknown'}"
                + "".join(f" {'~' if m.estimated else ''}{m.model} ${m.cost_usd:g}" for m in r.models)
                for r in d.runs
            ]
        lines += [f"[{m.sender_name}] {m.body[:100]} ({m.state})" for m in d.messages]
        lines += [f"step {x.kind} {x.text[:100]}" for x in d.steps]
        if last and last.stop_reason:
            lines.append(f"stopped: {last.stop_reason}")
        if last and last.result:
            lines += ["--- result", last.result.rstrip()]
        return "\n".join(lines)

    output(wiring.debussy().sessions.get(target, steps=steps, wait_s=wait), as_json, text)


@app.command()
@guarded
def trace(name: Name = "", as_json: Json = False) -> None:
    """What a session's runs did: where it works, files changed, skills, connectors, tools, context, and each run's tools."""
    target = name or declared()
    if not target:
        raise invalid("NO_SESSION", "no session: give --name, or declare one (DEBUSSY_SESSION_ID)")

    def text(t: Trace) -> str:
        lines = [f"cwd {t.cwd or '-'}"]
        lines += [f"run {r.n} " + (", ".join(s.tool.name for s in r.steps if s.tool) or "-") for r in t.runs]
        lines += [f"changes {c.path} +{c.added} -{c.removed} (run {c.run})" for c in t.changes]
        lines += [f"skill {k.name} x{k.count} (run {', '.join(map(str, k.runs))})" for k in t.skills]
        lines += [f"connector {k.name} {k.status} x{k.calls}" for k in t.connectors]
        if t.access:
            lines.append(f"access {t.access.mode or '-'}  " + " ".join(f"{x.name}x{x.uses}" for x in t.access.tools))
        if t.context:
            lines.append(_context_line(t.context))
        return "\n".join(lines)

    output(wiring.debussy().sessions.trace(target), as_json, text)


@app.command()
@guarded
def transcript(
    name: Name = "",
    run: Annotated[int | None, typer.Option("--run", min=1, help="Only the run of this number.")] = None,
    as_json: Json = False,
) -> None:
    """What a session's runs said and did, whole: each run's messages, words, calls (input and output in full) and result."""
    target = name or declared()
    if not target:
        raise invalid("NO_SESSION", "no session: give --name, or declare one (DEBUSSY_SESSION_ID)")

    def text(v: Verbatim) -> str:
        lines: list[str] = []
        for r in v.runs:
            lines.append(f"=== run {r.n} {r.id}")
            if not r.read:
                lines.append("(stream missing: what the run said and did could not be read back)")
            lines += [f"--- told [{m.sender_name}]\n{m.body}" for m in r.told]
            for x in r.steps:
                if x.tool is None:
                    lines.append(f"--- step {x.i} say\n{x.say}")
                    continue
                lines.append(f"--- step {x.i} {x.tool.name}{'' if x.tool.ok else ' (failed)'}")
                lines += [
                    f"--- input {k}\n{val if isinstance(val, str) else json.dumps(val, ensure_ascii=False)}"
                    for k, val in x.tool.input.items()
                ]
                lines.append(f"--- output\n{x.tool.output}")
            if r.result:
                lines.append(f"--- result\n{r.result}")
        return "\n".join(lines)

    output(wiring.debussy().sessions.verbatim(target, run), as_json, text)


@app.command()
@guarded
def trail(
    name: Name = "", limit: Annotated[int, typer.Option(min=0, help="At most N lines (0: all).")] = 50, as_json: Json = False
) -> None:
    """The acts on a session, newest first: when, who declared it, the verb, how it went, the run, a detail."""
    target = name or declared()
    if not target:
        raise invalid("NO_SESSION", "no session: give --name, or declare one (DEBUSSY_SESSION_ID)")
    lines = wiring.debussy().sessions.trail(target, limit)

    def text(lines: list[TrailLine]) -> str:
        return "\n".join(
            f"{x.at} {x.actor_name} {x.verb} {x.outcome}" + (f" run {x.run[:8]}" if x.run else "") + (f" {x.detail}" if x.detail else "")
            for x in lines
        )

    typer.echo(json.dumps([x.model_dump() for x in lines], indent=2) if as_json else text(lines))


@app.command("list")
@guarded
def list_(
    every: Annotated[bool, typer.Option("-a", "--all", help="Archived sessions too.")] = False,
    status: Annotated[str, typer.Option(help="Only this status: " + "|".join(STATUSES) + ", or a group: ongoing|ended.")] = "",
    owner: Annotated[str, typer.Option(help=f"Only this owner: {OWNER}.")] = "",
    role: Annotated[str, typer.Option(help="Only this role.")] = "",
    thread: Annotated[str, typer.Option(help="Only this thread.")] = "",
    query: Annotated[
        str, typer.Option("--query", "-q", help="Only the sessions whose name, id, folder, role, thread or owner contains this text.")
    ] = "",
    limit: Annotated[int, typer.Option(min=0, help="At most N sessions (0: all).")] = 0,
    offset: Annotated[int, typer.Option(min=0, help="Skip the first N sessions.")] = 0,
    as_json: Json = False,
) -> None:
    """The sessions not archived, newest first, with the capacity."""

    def text(listing: Listing) -> str:
        c = listing.capacity
        budget = (  # what the runs of its period cost against it, when one is set
            f", budget ${c.spent:.2f}/${c.budget_usd:.2f} ({c.period})" + (" HELD" if c.budget_held else "")
            if c.budget_usd is not None
            else ""
        )
        rows = [
            f"{s.id[:8]}  {s.name:<24} {s.status:<9} {s.owner_name:<16} {s.role or '-':<12} {s.thread or '-':<14}"
            f" runs {s.runs:<3} pending {s.pending:<2} ${s.cost_usd:.4f}" + ("  archived" if s.archived else "")
            for s in listing.sessions
        ]
        page = [f"-- showing {len(listing.sessions)} of {listing.total}"] if len(listing.sessions) != listing.total else []
        return "\n".join(
            [
                *rows,
                *page,
                f"-- {c.running}/{c.cap} running, {c.waiting} message(s) waiting" + (", PAUSE" if c.paused else "") + budget,
            ]
        )

    sessions = wiring.debussy().sessions
    output(
        sessions.list(
            status=status, owner=owner, role=role, thread=thread, archived=None if every else False, query=query, limit=limit, offset=offset
        ),
        as_json,
        text,
    )


@app.command()
@guarded
def ceilings(
    cap: Annotated[int | None, typer.Option("--cap", help="Set the cap on the runs at once (1 to 99).")] = None,
    reset_cap: Annotated[bool, typer.Option("--reset-cap", help="Hand the cap back to DEBUSSY_CAP, else 4.")] = False,
    budget: Annotated[float | None, typer.Option("--budget", help="Set the budget, in dollars, over --period (day when none).")] = None,
    period: Annotated[str | None, typer.Option("--period", help="The sliding window of the budget: day, week or month.")] = None,
    no_budget: Annotated[bool, typer.Option("--no-budget", help="Lift the budget.")] = False,
    runner: Annotated[str, typer.Option("--runner", help="The runner whose ceilings (its id): the Hub's when none.")] = "",
    as_json: Json = False,
) -> None:
    """The ceilings on this machine's runs (the cap, the budget); with an option, the Director sets them."""
    debussy = wiring.debussy()
    sessions = debussy.sessions
    shown = (
        sessions.set_ceilings(
            SetCeilings(cap=cap, reset_cap=reset_cap, budget_usd=budget, period=period, no_budget=no_budget, runner=runner),
            caller_of(debussy),
        )
        if any((cap is not None, reset_cap, budget is not None, period is not None, no_budget))
        else sessions.ceilings(runner)
    )
    output(
        shown,
        as_json,
        lambda c: (
            f"cap {c.cap} ({c.cap_source}), from {c.cap_min} to {c.cap_max}"
            + (f"; budget ${c.spent:.2f} of ${c.budget_usd:.2f} over {c.period}" if c.budget_usd is not None else "; no budget")
        ),
    )


@app.command()
@guarded
def costs(
    owner: Annotated[list[str] | None, typer.Option("--owner", help="An owner (`<kind>:<ref>`); repeat it.")] = None,
    as_json: Json = False,
) -> None:
    """What the sessions these owners hold cost, with those below them, by model and by family."""
    if not owner:
        raise invalid("NO_OWNER", "no owner: give --owner")
    output(wiring.debussy().sessions.by_model(owner), as_json, costs_text)


def costs_text(c: CostByModel) -> str:
    lines = [f"total ${c.total_usd:.2f}"]
    lines += [f"{f.family} ${f.cost_usd:.2f}" + (" (estimated)" if f.estimated else "") for f in c.families]
    lines += [f"  {'~' if m.estimated else ''}{m.model} ${m.cost_usd:.2f}" for m in c.models]
    return "\n".join(lines)


@app.command()
@guarded
def tree(
    name: Name = "",
    links: Annotated[bool, typer.Option("--links", help="Also every link in full, word for word, in order.")] = False,
    as_json: Json = False,
) -> None:
    """The family of a session: its root and every sub-session below, with what was said between them."""
    target = name or declared()
    if not target:
        raise invalid("NO_SESSION", "no session: give --name, or declare one (DEBUSSY_SESSION_ID)")
    output(wiring.debussy().sessions.tree(target), as_json, lambda t: tree_text(t, links))


def tree_text(t: Tree, links: bool) -> str:
    """The tree as text: a line per session with guides, a summary; with `links`, every link then what was said outside them."""
    guides = _guides([s.depth for s in t.sessions])
    names = [g + s.name for g, s in zip(guides, t.sessions, strict=True)]
    width = max(len(n) for n in names)
    rows = []
    for label, s in zip(names, t.sessions, strict=True):
        n = len(s.runs)
        counts = f"  ↓{t.links[s.link].down} ↑{t.links[s.link].up}" if s.link is not None else ""
        title = f"« {s.title} »" if s.title else ""
        rows.append(
            f"{label:<{width}}  {s.status:<8} {s.role or '-':<12} {title:<32} {n} run{'s' if n > 1 else ''}  ${s.cost_usd:.2f} (tree ${s.tree_cost_usd:.2f}){counts}".rstrip()
        )
    c = t.counts
    rows.append(
        f"-- {c.sessions} session{'s' if c.sessions > 1 else ''}, {c.runs} run{'s' if c.runs > 1 else ''}, "
        f"${c.cost_usd:.2f}, {c.running} running" + (", partial (bound reached)" if t.partial else "")
    )
    if links:
        rows += _links(t)
    return "\n".join(rows)


def _guides(depths: list[int]) -> list[str]:
    """The tree guides (`├─ `, `└─ `, `│  `) before each name, from the depth-first list of depths."""
    out = []
    for i, d in enumerate(depths):
        if d == 0:
            out.append("")
            continue
        prefix = ""
        for level in range(1, d):  # does the ancestor at this level have a later sibling?
            later = next((x for x in depths[i + 1 :] if x <= level), None)
            prefix += "│  " if later == level else "   "
        last = next((x for x in depths[i + 1 :] if x <= d), None) != d
        out.append(prefix + ("└─ " if last else "├─ "))
    return out


def _links(t: Tree) -> list[str]:
    """Each link word for word, as the brick made them (its messages both ways and the sub-session's results, in order), then what
    was said outside any link (the Director, a sister, someone outside the tree), under « outside any link »."""
    by_id: dict[str, TreeNode] = {s.id: s for s in t.sessions}
    said = {m.id: m for m in t.messages}

    def message(m_id: int) -> str:
        m = said[m_id]
        who = m.sender_name + (f" (run {m.sender_run})" if m.sender_run else "")
        to = by_id[m.session].name + (f" (run {m.run})" if m.run else "")
        return f"[{m.at[11:16]}] {who} → {to}" + ("  pending" if m.state == "pending" else "") + "\n" + _indent(m.body) + "\n"

    rows = []
    for link in t.links:
        sub = by_id[link.session]
        results = f", {link.results} result{'s' if link.results > 1 else ''}" if link.results else ""
        rows += ["", f"-- link {by_id[link.owner].name} ⇄ {sub.name}  ↓{link.down} ↑{link.up}{results}"]
        for step in link.steps:
            if step.message is not None:
                rows.append(message(step.message))
            else:
                [run] = [r for r in sub.runs if r.n == step.run]
                rows.append(f"[{step.at[11:16]}] result {sub.name} (run {run.n})\n" + _indent(run.result) + "\n")
    outside = [message(m.id) for m in t.messages if m.link is None]
    if outside:
        rows += ["", "-- outside any link", *outside]
    return rows


def _indent(text: str) -> str:
    return "\n".join("    " + line for line in text.rstrip().splitlines())


@app.command()
@guarded
def annotate(
    name: Name = "",
    title: Annotated[str | None, typer.Option("--title", help="The new title, a few words on one line (empty clears it).")] = None,
    as_json: Json = False,
) -> None:
    """Change a session's title: nothing else, and it never wakes the session."""
    target = name or declared()
    if not target:
        raise invalid("NO_SESSION", "no session: give --name, or declare one (DEBUSSY_SESSION_ID)")
    if title is None:
        raise invalid("TITLE", "give --title (empty clears it)")
    debussy = wiring.debussy()
    output(debussy.sessions.annotate(target, title, caller_of(debussy)), as_json, lambda s: f"annotated {s.name} « {s.title} »")


@app.command()
@guarded
def stop(name: Name = "", reason: Reason = "", as_json: Json = False) -> None:
    """Interrupt the live run of a session; it stays, and a message wakes it."""
    if not name:
        raise invalid("NAME", "give --name")
    debussy = wiring.debussy()
    stopped = debussy.sessions.stop(name, caller_of(debussy), reason)
    output(stopped, as_json, lambda x: f"stopped {x.name}" + (f" (run {x.killed})" if x.killed else ""))


@app.command()
@guarded
def archive(name: Name = "", reason: Reason = "", as_json: Json = False) -> None:
    """Take a session out of the default lists and free its name; a message to its uuid still wakes it."""
    if not name:
        raise invalid("NAME", "give --name")
    debussy = wiring.debussy()
    output(debussy.sessions.archive(name, caller_of(debussy), reason), as_json, lambda x: f"archived {x.name} ({x.session})")


@app.command()
@guarded
def sweep(as_json: Json = False) -> None:
    """The engine's pass: settle the runs whose process ended, deliver what waits."""
    d = wiring.debussy()
    output(d.sessions.sweep(d.ranking()), as_json, lambda x: f"settled {x.settled}, delivered {x.delivered}")
