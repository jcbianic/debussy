"""session: the noun of the Session brick. Each verb parses its options, calls `Sessions`, prints the view.

    debussy session tell [--name N] [--create] [--cwd D] [--model M] [--effort E] [--role R] [--title T] [--thread T]
                         [--owner O]
                         (--prompt-file F | TEXT…)
        say TEXT to a session: it starts (a new name, with a start option or --create; no name: one is generated), resumes (at
        rest, archived or not), is queued behind a running run, or is held by a soft gate. Prints `<outcome> <name> <run n>`; held
        is exit 0, the pass delivers it. The owner defaults to the calling session, or the Director.
    debussy session show [--name N] [--steps N] [--wait S] [--runs] [--json]
        a session: its owner, requester, role, thread, runs, messages, latest steps; without --name, the declared one (like whoami)
    debussy session tree [--name N] [--links] [--json]
        the family of a session: its root and every sub-session below, one line each (status, role, title, runs, cost, ↓ messages
        from the owner ↑ messages to her); --links prints each link word for word; without --name, the declared session
    debussy session annotate [--name N] --title T [--json]
        change a session's title (empty clears it), and nothing else: for the Director, its owner and the session itself;
        without --name, the declared session. Prints `annotated <name> « <title> »`
    debussy session list [-a] [--status S] [--owner O] [--role R] [--thread T] [--limit N] [--json]
        the sessions not archived, newest first (-a: the archived ones too), then the capacity
    debussy session stop --name N [--reason R]       interrupt the live run, the reason kept on it; the session stays
    debussy session archive --name N [--reason R]    out of the default lists, its name free; still wakeable by its uuid
    debussy session sweep                            the engine's pass

`--name` also answers to `--id`: a name, a uuid, or a unique prefix of four characters or more. An owner is `director`, `external`,
`session:<name>`, `card:<id>` or `board:<id>`."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from debussy.kernel.errors import invalid, not_found, refused
from debussy.session import STATUSES, Detail, Listing, Start, Tell, Tree, TreeNode
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, declared, guarded, output

app = typer.Typer(help="Sessions: tell one (it starts, resumes or queues as needed), read, list, stop, archive.", no_args_is_help=True)

Name = Annotated[str, typer.Option("--name", "--id", help="A session: its name, its uuid, or a unique prefix of 4+ characters.")]
Reason = Annotated[str, typer.Option("--reason", help="Why; kept in the ledger.")]
OWNER = "director, external, session:<name>, card:<id> or board:<id>"


@app.command()
@guarded
def tell(
    text: Annotated[list[str] | None, typer.Argument(help="What to say (words joined); or --prompt-file.")] = None,
    name: Name = "",
    prompt_file: Annotated[Path | None, typer.Option("--prompt-file", help="Read what to say from this file.")] = None,
    create: Annotated[bool, typer.Option("--create", help="START: create the session if the name is new, with the defaults.")] = False,
    cwd: Annotated[str, typer.Option(help="START: the working directory.")] = "",
    model: Annotated[str, typer.Option(help="START: the model.")] = "",
    effort: Annotated[str, typer.Option(help="START: the effort (low, medium, high, xhigh, max).")] = "",
    role: Annotated[str, typer.Option(help="START: the role.")] = "",
    title: Annotated[str, typer.Option(help="START: what the session is for, in a few words.")] = "",
    thread: Annotated[str, typer.Option(help="START: the thread (fil) the session belongs to.")] = "",
    owner: Annotated[str, typer.Option(help=f"START: who it works for: {OWNER} (default: the calling session).")] = "",
    as_json: Json = False,
) -> None:
    """Say something to a session: it starts, resumes, is queued (a run goes) or is held (a gate)."""
    if prompt_file is not None:
        try:
            body = prompt_file.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            raise not_found("FILE", f"{prompt_file}: {e.strerror}") from None
    else:
        body = " ".join(text or [])
    fields = {"cwd": cwd, "model": model, "effort": effort, "role": role, "title": title, "thread": thread, "owner": owner}
    start = Start.model_validate(fields) if create or any(fields.values()) else None
    debussy = wiring.debussy()
    told = debussy.sessions.tell(Tell(name=name, text=body, start=start), caller_of(debussy))
    output(told, as_json, lambda t: f"{t.outcome} {t.name}" + (f" run {t.n}" if t.n else "") + (f" ({t.why})" if t.why else ""))


@app.command()
@guarded
def show(
    name: Name = "",
    steps: Annotated[int, typer.Option(min=0, help="Also the last N steps of the latest run.")] = 0,
    wait: Annotated[float | None, typer.Option(min=0, help="First wait S seconds at most for the live run to end.")] = None,
    runs: Annotated[bool, typer.Option("--runs", help="Also every run, oldest first.")] = False,
    full: Annotated[
        bool, typer.Option("--full", help="Also what its runs did: files changed, skills, connectors, context, where it works.")
    ] = False,
    as_json: Json = False,
) -> None:
    """A session: its owner, requester, role, thread, runs, messages, latest steps."""
    target = name or declared()
    if not target:
        raise refused("NO_SESSION", "no session: give --name, or declare one (DEBUSSY_SESSION_ID)")

    def text(d: Detail) -> str:
        s = d.session
        lines = [
            f"{s.name}  {s.status}  {s.id}",
            f"owner {s.owner}  requester {s.requester}  role {s.role or '-'}  thread {s.thread or '-'}",
            f"cwd {s.cwd or '-'}  model {s.model}  cost ${s.cost_usd:.4f}  pending {s.pending}",
        ]
        if s.archived:
            lines.append(f"archived {s.archived_reason}".rstrip())
        last = d.runs[-1] if d.runs else None
        lines.append(f"run {last.n} {last.status}" if last else "run -")
        if runs:
            lines += [f"run {r.n} {r.id} {r.status} {r.started_at} {r.ended_at or '-'} ${r.cost_usd or 0:g}" for r in d.runs]
        lines += [f"[{m.sender}] {m.body[:100]} ({m.state})" for m in d.messages]
        lines += [f"step {x.kind} {x.text[:100]}" for x in d.steps]
        if d.workspace:
            lines.append(f"workspace {d.workspace.repo or '-'} {d.workspace.branch or '-'}" + (" (worktree)" if d.workspace.linked else ""))
        lines += [f"changes {c.path} +{c.added} -{c.removed} (run {c.run})" for c in d.changes]
        lines += [f"skill {k.name} x{k.count} (run {', '.join(map(str, k.runs))})" for k in d.skills]
        lines += [f"connector {k.name} {k.status} x{k.calls}" for k in d.connectors]
        if d.access:
            lines.append(f"access {d.access.mode or '-'}  " + " ".join(f"{t.name}x{t.uses}" for t in d.access.tools))
        if d.context:
            lines.append(f"context {d.context.used}/{d.context.window} ({d.context.used * 100 // max(1, d.context.window)}%)")
        if last and last.stop_reason:
            lines.append(f"stopped: {last.stop_reason}")
        if last and last.result:
            lines += ["--- result", last.result.rstrip()]
        return "\n".join(lines)

    output(wiring.debussy().sessions.get(target, steps=steps, wait_s=wait, full=full), as_json, text)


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
        rows = [
            f"{s.id[:8]}  {s.name:<24} {s.status:<9} {s.owner:<16} {s.role or '-':<12} {s.thread or '-':<14}"
            f" runs {s.runs:<3} pending {s.pending:<2} ${s.cost_usd:.4f}" + ("  archived" if s.archived else "")
            for s in listing.sessions
        ]
        page = [f"-- showing {len(listing.sessions)} of {listing.total}"] if len(listing.sessions) != listing.total else []
        return "\n".join(
            [*rows, *page, f"-- {c.running}/{c.cap} en cours, {c.waiting} message(s) en attente" + (", PAUSE" if c.paused else "")]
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
def tree(
    name: Name = "",
    links: Annotated[bool, typer.Option("--links", help="Also every link in full, word for word, in order.")] = False,
    as_json: Json = False,
) -> None:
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


def _links(t: Tree, by_id: dict[str, TreeNode]) -> list[str]:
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
) -> None:
    """Change a session's title: nothing else, and it never wakes the session."""
    target = name or declared()
    if not target:
        raise refused("NO_SESSION", "no session: give --name, or declare one (DEBUSSY_SESSION_ID)")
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
    output(wiring.debussy().sessions.sweep(), as_json, lambda x: f"settled {x.settled}, delivered {x.delivered}")
