"""session: the noun of the Session brick. Each verb parses its options, calls `Sessions`, prints the view.

    debussy session tell --name N [--cwd D] [--model M] [--effort E] [--thread T] [--title T] [--role R] [--create] [--fresh] (--prompt-file F | TEXT…)
        say TEXT to a session: it starts (a new name, with a start option or --create), resumes (idle), is queued behind a
        running run, or is held by a soft gate. Prints `<outcome> <name> <run n>`; held is exit 0, the pass delivers it.
    debussy session show [--name N] [--steps N] [--wait S] [--runs] [--json]
        a session: its owner, thread, runs, messages, latest steps; without --name, the declared one (like whoami)
    debussy session tree [--name N] [--links] [--json]
        the family of a session: its root and every sub-session below, one line each (status, role, title, runs, cost, ↓ messages
        from the mother ↑ messages to her); --links prints each link word for word; without --name, the declared session
    debussy session annotate [--name N] --title T [--json]
        change a session's title (empty clears it); only the title. For the Director, its owner and the session itself;
        without --name, the declared session. Prints `annotated <name> « <title> »`
    debussy session list [-a] [--status S] [--thread T] [--limit N] [--json]
        the open sessions, newest first (-a: closed ones too), then the capacity
    debussy session stop --name N [--reason R]
        kill the live run: the session stays and `tell` resumes it; a reason also closes it, and frees its name
    debussy session sweep                                      the engine's pass

`--name` also answers to `--id`: a name, a uuid, or a unique prefix of four characters or more."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from debussy.kernel.errors import invalid, not_found, refused
from debussy.session import STATUSES, Start, Stop, Tell, Tree
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, declared, guarded, output

app = typer.Typer(help="Sessions: tell one (it starts, resumes or queues as needed), read it, list them, stop one.", no_args_is_help=True)

Name = Annotated[str, typer.Option("--name", "--id", help="A session: its name, its uuid, or a unique prefix of 4+ characters.")]


@app.command()
@guarded
def tell(
    text: Annotated[list[str] | None, typer.Argument(help="What to say (words joined); or --prompt-file.")] = None,
    name: Name = "",
    prompt_file: Annotated[Path | None, typer.Option("--prompt-file", help="Read what to say from this file.")] = None,
    cwd: Annotated[str, typer.Option(help="START: the working directory (a new name only).")] = "",
    model: Annotated[str, typer.Option(help="START: the model (a new name only).")] = "",
    effort: Annotated[str, typer.Option(help="START: the effort (low, medium, high, xhigh, max; a new name only).")] = "",
    thread: Annotated[str, typer.Option(help="START: the thread (fil) the session belongs to (a new name only).")] = "",
    title: Annotated[str, typer.Option(help="START: what the session is for, in a few words (a new name only).")] = "",
    role: Annotated[str, typer.Option(help="START: the part the session plays: po, architect, implementer… (a new name only).")] = "",
    create: Annotated[bool, typer.Option("--create", help="START: create the session if the name is new, with the defaults.")] = False,
    fresh: Annotated[bool, typer.Option("--fresh", help="A new Claude session under the name of a closed one.")] = False,
    as_json: Json = False,
):
    """Say something to a session: it starts, resumes, is queued (a run goes) or is held (a gate)."""
    if prompt_file is not None:
        try:
            body = prompt_file.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            raise not_found("FILE", f"{prompt_file}: {e.strerror}") from None
    else:
        body = " ".join(text or [])
    given = create or fresh or any((cwd, model, effort, thread, title, role))
    start = Start(cwd=cwd, model=model, effort=effort, thread=thread, title=title, role=role) if given else None
    debussy = wiring.debussy()
    told = debussy.sessions.tell(Tell(name=name, text=body, start=start, fresh=fresh), caller_of(debussy))
    output(told, as_json, lambda t: f"{t.outcome} {t.name}" + (f" run {t.n}" if t.n else "") + (f" ({t.why})" if t.why else ""))


@app.command()
@guarded
def show(
    name: Name = "",
    steps: Annotated[int, typer.Option(min=0, help="Also the last N steps of the latest run.")] = 0,
    wait: Annotated[float | None, typer.Option(min=0, help="First wait S seconds at most for the live run to end.")] = None,
    runs: Annotated[bool, typer.Option("--runs", help="Also every run, oldest first.")] = False,
    as_json: Json = False,
):
    """A session: its owner, its thread, its runs, its messages, its latest steps."""
    target = name or declared()
    if not target:
        raise refused("NO_SESSION", "no session: give --name, or declare one (DEBUSSY_SESSION_ID)")

    def text(d):
        s = d.session
        lines = [
            f"{s.name}  {s.status}  {s.id}",
            f"owner {s.owner}  thread {s.thread or '-'}",
            f"cwd {s.cwd or '-'}  model {s.model}  cost ${s.cost_usd:.4f}  pending {s.pending}",
        ]
        if s.closed:
            lines.append(f"closed {s.closed_reason}")
        last = d.runs[-1] if d.runs else None
        lines.append(f"run {last.n} {last.status}" if last else "run -")
        if runs:
            lines += [
                f"run {r.n} {r.id} {r.status} {r.started_at} {r.ended_at or '-'} ${r.cost_usd or 0:g}"
                for r in d.runs[:-1] + ([last] if last else [])
            ]
        lines += [f"[{m.sender}] {m.body[:100]} ({m.state})" for m in d.messages]
        lines += [f"step {x.kind} {x.text[:100]}" for x in d.steps]
        if last and last.result:
            lines += ["--- result", last.result.rstrip()]
        return "\n".join(lines)

    output(wiring.debussy().sessions.get(target, steps=steps, wait_s=wait), as_json, text)


@app.command()
@guarded
def tree(
    name: Name = "",
    links: Annotated[bool, typer.Option("--links", help="Also every link in full, word for word, in order.")] = False,
    as_json: Json = False,
):
    """The family of a session: its root and every sub-session below, with what was said between them."""
    target = name or declared()
    if not target:
        raise refused("NO_SESSION", "no session: give --name, or declare one (DEBUSSY_SESSION_ID)")
    output(wiring.debussy().sessions.tree(target), as_json, lambda t: tree_text(t, links))


def tree_text(t: Tree, links: bool) -> str:
    """The tree as text: a line per session with guides, a summary; with `links`, every link then what was said outside them."""
    by_id = {s.id: s for s in t.sessions}
    guides = _guides([s.depth for s in t.sessions])
    names = [g + s.name for g, s in zip(guides, t.sessions, strict=True)]
    width = max(len(n) for n in names)
    rows = []
    for label, s in zip(names, t.sessions, strict=True):
        n = len(s.runs)
        counts = ""
        if s.owner in by_id:
            down = sum(m.sender == s.owner and m.session == s.id for m in t.messages)
            up = sum(m.sender == s.id and m.session == s.owner for m in t.messages)
            counts = f"  ↓{down} ↑{up}"
        title = f"« {s.title} »" if s.title else ""
        rows.append(
            f"{label:<{width}}  {s.status:<8} {s.role or '-':<12} {title:<32} {n} run{'s' if n > 1 else ''}  ${s.cost_usd:.2f}{counts}".rstrip()
        )
    runs = sum(len(s.runs) for s in t.sessions)
    live = sum(s.status in ("starting", "running") for s in t.sessions)
    rows.append(
        f"-- {len(t.sessions)} session{'s' if len(t.sessions) > 1 else ''}, {runs} run{'s' if runs > 1 else ''}, "
        f"${sum(s.cost_usd for s in t.sessions):.2f}, {live} en cours" + (", partiel (borne atteinte)" if t.partial else "")
    )
    if links:
        rows += _links(t, by_id)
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


def _links(t: Tree, by_id: dict) -> list[str]:
    """Each link in full: the messages between a session and its mother, and the results of the sub-session's runs, in order; then
    what was said outside any link (the Director, a sister, someone outside the tree), under « hors lien »."""
    linked: list[tuple[str, int, str]] = []
    outside: list[tuple[str, int, str]] = []
    for m in t.messages:
        to = by_id[m.session]
        sender = by_id.get(m.sender)
        is_link = (to.owner in by_id and m.sender == to.owner) or (sender is not None and sender.owner == m.session)
        who = f"{m.sender_name}" + (f" (run {m.sender_run})" if m.sender_run else "")
        at = f"{to.name}" + (f" (run {m.run})" if m.run else "")
        text = f"[{m.at[11:16]}] {who} → {at}" + ("  en attente" if m.state == "pending" else "") + "\n" + _indent(m.body)
        (linked if is_link else outside).append((m.at, 0, text))
    for s in t.sessions:
        if s.owner in by_id:
            for r in s.runs:
                if r.ended_at and r.result:
                    linked.append((r.ended_at, 1, f"[{r.ended_at[11:16]}] résultat {s.name} (run {r.n})\n" + _indent(r.result)))
    rows = ["", "-- liens"] if linked else []
    rows += [x[2] + "\n" for x in sorted(linked, key=lambda x: x[:2])]
    if outside:
        rows += ["-- hors lien", *[x[2] + "\n" for x in outside]]
    return rows


def _indent(text: str) -> str:
    return "\n".join("    " + line for line in text.rstrip().splitlines())


@app.command()
@guarded
def annotate(
    name: Name = "",
    title: Annotated[str | None, typer.Option("--title", help="The new title, a few words on one line (empty clears it).")] = None,
    as_json: Json = False,
):
    """Change a session's title: nothing else, and it never wakes the session."""
    target = name or declared()
    if not target:
        raise refused("NO_SESSION", "no session: give --name, or declare one (DEBUSSY_SESSION_ID)")
    if title is None:
        raise invalid("TITLE", "give --title (empty clears it)")
    debussy = wiring.debussy()
    output(debussy.sessions.annotate(target, title, caller_of(debussy)), as_json, lambda s: f"annotated {s.name} « {s.title} »")


@app.command("list")
@guarded
def list_(
    every: Annotated[bool, typer.Option("-a", "--all", help="Closed sessions too.")] = False,
    status: Annotated[str, typer.Option(help="Only this status: " + "|".join(STATUSES) + ".")] = "",
    thread: Annotated[str, typer.Option(help="Only this thread.")] = "",
    limit: Annotated[int, typer.Option(min=0, help="At most N sessions (0: all).")] = 0,
    as_json: Json = False,
):
    """The open sessions, newest first, with the capacity."""

    def text(listing):
        c = listing.capacity
        rows = [
            f"{s.id[:8]}  {s.name:<24} {s.status:<9} {s.owner:<10} {s.thread or '-':<14} runs {s.runs:<3} pending {s.pending:<2} ${s.cost_usd:.4f}"
            for s in listing.sessions
        ]
        return "\n".join([*rows, f"-- {c.running}/{c.cap} en cours, {c.waiting} message(s) en attente" + (", PAUSE" if c.paused else "")])

    listing = wiring.debussy().sessions.list(status=status, thread=thread, closed=None if every else False)
    if limit:
        listing = listing.model_copy(update={"sessions": listing.sessions[:limit]})
    output(listing, as_json, text)


@app.command()
@guarded
def stop(
    name: Name = "",
    reason: Annotated[str, typer.Option("--reason", help="Why; it also closes the session and frees its name.")] = "",
    as_json: Json = False,
):
    """Kill the live run of a session; it stays resumable unless a reason closes it."""
    if not name:
        raise invalid("NAME", "give --name")
    debussy = wiring.debussy()
    output(
        debussy.sessions.stop(name, caller_of(debussy), Stop(reason=reason).reason),
        as_json,
        lambda x: f"stopped {x.name}" + (f" (run {x.killed})" if x.killed else "") + (" closed" if x.closed else ""),
    )


@app.command()
@guarded
def sweep(as_json: Json = False):
    """The engine's pass: settle the runs whose process ended, deliver what waits."""
    output(wiring.debussy().sessions.sweep(), as_json, lambda x: f"settled {x.settled}, delivered {x.delivered}")
