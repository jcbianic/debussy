"""agent: the noun of the Agent brick. Each verb parses its options, calls `Assignments`, prints the view.

    debussy assignment list [--owner O] [--role R] [-a] [--limit N] [--offset N] [--json]
        the assignments not archived, newest first (-a: the archived ones too): a role held for an owner, played by sessions
    debussy assignment show --name N [--json]
        an assignment: its role, its owner, who asked for it, its current session and all its sessions, what they cost
    debussy agent list [--json]
        every agent declared, by the core and by the instance's `agents/`, or played: who declares it, its assignments and their cost
    debussy agent create --name N [--json]
        an agent born by its name: the system emits its id and writes `agents/<id>.toml` with its persona's name alone (not committed);
        none is typed, two agents may bear the same name. Prints `created <id> « <name> »`: the id is what every other command asks for
    debussy agent cast --id ID (--persona WORD | --none) [--json]
        the Director has a persona play an agent, or none (`--none`): one line of `cast.toml`, never the agent's file nor a persona's.
        Refused (3) when another agent plays the persona, and inside a session
    debussy agent personas [--json]
        the personas of the instance: the word `--persona` takes, the name, and the agent that plays it
    debussy agent show --name ID [--json]
        an agent: who it presents itself as, its instructions, its permissions, its assignments with their version, its versions,
        its learnings and what they proposed
    debussy agent assignments --name ID [--among own|given|received] [--limit N] [--offset N] [--json]
        a page of an agent's assignments (own), of the delegations they gave (given) or of its own that are delegations (received),
        newest first, each with the version of the agent it was born of (0 for given: another agent's); the total
    debussy agent delegate --to ID [--brief B] [--name N] [--title T] [--cwd D] [--json] TEXT…
        from a session of an assignment: ask any agent declared for a piece of work, a delegation its
        assignment owns; refused (3) for an unknown agent or one already in the chain of owners. Prints `<outcome> <name> run <n>`
    debussy agent documents --name ID [--path P] [--json]
        the documents an agent keeps (`owns`, ADR 0068): the paths and the Markdown files under them; with --path, one document's text
    debussy agent compare --name ID [--json]
        the agents of each post it holds compared on the post's assignments, by agent and by version, always with their number
    debussy agent costs --name ID [--since DAY] [--until DAY] [--all] [--version N] [--json]
        what a session of an agent costs: mean, median, p90, histogram and the days' series, by default over the last 30 days;
        its own cost and its delegations' (by agent delegated to: how many, cost, mean, share);
        how many runs its resolved assignments took: mean, median and a bar per number of runs
    debussy agent learn --name ID [--among version|last|all] [--last N] [--json]
        the Director asks an agent to learn from its assignments: a learning born, an assignment of `hr` that reads them
    debussy agent talk --id ID [--steward] [--conversation N] [--new] [--json] TEXT…
        the Director says something to any agent declared, in one of its conversations (by default the newest not archived), which
        acts in the instance's repository with its own tools; prints `<outcome> <name> run <n>`. With --steward, to the instance's
        steward ABOUT the agent (not to the agent), in one of the threads `agent-<id>`, `agent-<id>.2`… (by default the newest not
        archived); a new thread is told the agent's fiche. The steward edits nothing: an evolution decided there is asked of the
        instance, in a request, not edited there
    debussy agent merge --id SRC --into DST [--yes] [--json]
        the Director's: the agent SRC goes under DST, its assignments, sessions, decided proposals and learnings with it, its file
        deleted; the id SRC stays in the registry. Without --yes, only the plan (exit 2); not undone
    debussy agent propose --file PATH|- --why TEXT [--json]
        inside a learning: the file of the agent it studies, whole, as it would be, and why; kept for the Director to decide
    debussy agent accept|refuse --name ID --proposal N [--json]
        the Director's decision on a proposal: accepted, `agents/<id>.toml` is written in the instance's repository (to commit)

An assignment is its name or its key (`--name assignment:3`). It is spoken to through the brick of its owner, which makes it born when it has
to."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Annotated, Literal

import typer

from debussy.agent import (
    AgentAssignments,
    AgentComparisons,
    AgentCosts,
    AgentCreated,
    AgentDetail,
    AgentListing,
    AgentMerge,
    AgentProposal,
    AssignmentDetail,
    AssignmentListing,
    AssignmentView,
    Delegation,
    DocumentList,
    Learning,
    NewAgent,
    Tallied,
)
from debussy.kernel.errors import invalid
from debussy_cli import skill, wiring
from debussy_cli.common import Json, caller_of, duration, guarded, named, output, read_text

agents = typer.Typer(help="Agents: who the instance declares, one file each in its `agents/`. List them, read one.", no_args_is_help=True)
agents.add_typer(skill.agent_skill, name="skill")
app = typer.Typer(help="Assignments: a role held for an owner, played by sessions. List them, read one.", no_args_is_help=True)

Name = Annotated[str, typer.Option("--name", "--id", help="An assignment: its name, or its key (assignment:3).")]
AgentId = Annotated[str, typer.Option("--name", "--id", help="An agent: its id, the name of its file in `agents/` (lead).")]
NOBODY = "declared by nobody: neither the core nor the instance (its file is gone, or it is declared elsewhere)"


def line(a: AssignmentView, what: str = "") -> str:
    """An assignment on a line; `what`: the column after its name, its role unless said (an agent's page says its version there)."""
    session = f"{a.current.name} {a.current.status}" if a.current else "no session"
    return f"{a.key:<9} {a.name:<20} {what or named(a.role, a.role_name):<18} for {a.owner_name:<16} {session}  ${a.cost_usd:.2f}" + (
        "  archived" if a.archived else ""
    )


@app.command("list")
@guarded
def list_(
    owner: Annotated[
        str, typer.Option(help="Only the assignments of this owner: director, assignment:3, or <kind>:<ref> of a brick above.")
    ] = "",
    role: Annotated[str, typer.Option(help="Only this role.")] = "",
    every: Annotated[bool, typer.Option("-a", "--all", help="Archived assignments too.")] = False,
    limit: Annotated[int, typer.Option(min=0, help="At most N assignments (0: all).")] = 0,
    offset: Annotated[int, typer.Option(min=0, help="Skip the first N assignments.")] = 0,
    as_json: Json = False,
) -> None:
    """The assignments not archived, newest first: each with its role, its owner, its current session and what its sessions cost."""

    def text(listing: AssignmentListing) -> str:
        return "\n".join([*(line(a) for a in listing.assignments), f"-- {len(listing.assignments)} of {listing.total} assignment(s)"])

    listing = wiring.debussy().assignments.list(owner=owner, role=role, archived=None if every else False, limit=limit, offset=offset)
    output(listing, as_json, text)


@app.command()
@guarded
def show(name: Name = "", as_json: Json = False) -> None:
    """An assignment: its role, its owner, who asked for it, its current session and all its sessions, what they cost; how many times
    it changed session at its threshold, and why each former one was archived."""
    if not name.strip():
        raise invalid("NAME", "donnez une affectation : --name <nom> ou --name assignment:<id>")

    def text(d: AssignmentDetail) -> str:
        a = d.assignment
        lines = [
            f"{a.key}  {a.name}" + (f"  « {a.title} »" if a.title else "") + ("  archived" if a.archived else ""),
            f"role {named(a.role, a.role_name)}  for {a.owner_name}  asked by {a.requester_name}  born {a.born_at}",
            f"model {a.model or '-'}  effort {a.effort or '-'}  in {a.cwd or '-'}  cost ${a.cost_usd:.2f}",
            (f"current session {a.current.name} {a.current.status}" + _changed(a.sessions))
            if a.current
            else "no session yet: its first message starts one",
        ]
        lines += [f"session {s.name} {s.status}  ${s.cost_usd:.2f}" + _archived(s.archived, s.archived_reason) for s in d.sessions]
        return "\n".join(lines)

    output(wiring.debussy().assignments.get(name), as_json, text)


def _changed(sessions: int) -> str:
    """How many times an assignment changed session at its threshold (ADR 0042, D5): one session each time."""
    if sessions < 2:
        return ""
    nth = {2: "2nd", 3: "3rd"}.get(sessions, f"{sessions}th")
    return f"  its {nth} session: it changed session {sessions - 1} time(s) at its threshold"


def _archived(archived: bool, reason: str) -> str:
    return (f"  archived: {reason}" if reason else "  archived") if archived else ""


@agents.command("list")
@guarded
def list_agents(as_json: Json = False) -> None:
    """Every agent declared, by the core and by the instance's `agents/`: who declares it, its model and effort, how many assignments
    have it and what they cost, its department. A file that does not read, or one in the former `roles/`, is listed with why."""

    def text(listing: AgentListing) -> str:
        lines = []
        for r in listing.agents:
            lines.append(
                f"{r.id:<20} {'+'.join(r.declared_by) or '-':<14} model {r.model or '-':<8} effort {r.effort or '-':<7}"
                f" {r.assignments} assignment(s)  ${r.cost_usd:.2f}"
                + (f"  as {r.name}" if r.name else "")
                + (f"  in {r.department}" if r.department else "")
                + (f"  keeps {', '.join(o.path + ('' if o.mode == 'shared' else ' (strict)') for o in r.owns)}" if r.owns else "")
            )
            lines += [f"  ! {x}" for x in (r.error,) if x]
        return "\n".join(lines) if lines else "no agent declared"

    output(wiring.debussy().assignments.agents(), as_json, text)


@agents.command("create")
@guarded
def create_agent(
    name: Annotated[str, typer.Option("--name", help="Its name, the persona's: the system emits its id.")],
    as_json: Json = False,
) -> None:
    """Create an agent by its name: its id is emitted and its file written in the instance's `agents/` (to commit)."""
    debussy = wiring.debussy()
    made: AgentCreated = debussy.assignments.create(NewAgent(name=name), caller_of(debussy))
    output(made, as_json, lambda a: f"created {a.id} « {a.name} »")


def merge_text(m: AgentMerge) -> str:
    head = "merged" if m.applied else "would merge"
    lines = [
        f"{head} {m.source} « {m.source_name} » into {m.into} « {m.into_name} »: {len(m.assignments)} assignment(s), "
        f"{m.sessions} session(s), {m.proposals} proposal(s)"
    ]
    lines += [f"  put aside: {line(a)}" for a in m.retired]
    lines += [f"  moves as it is: {line(a)}" for a in m.open]
    lines.append(f"  file of {m.source}: {'deleted' if m.file_deleted else 'none to delete'}")
    return "\n".join(lines)


@agents.command("merge")
@guarded
def merge_agent(
    id: AgentId = "",
    into: Annotated[str, typer.Option("--into", help="The agent that keeps the history: its id.")] = "",
    yes: Annotated[bool, typer.Option("--yes", help="Merge for good: without it, only show the plan.")] = False,
    as_json: Json = False,
) -> None:
    """Merge an agent into another: its assignments, sessions, decided proposals and learnings go under --into, its file is deleted.
    Not undone: without --yes it shows the plan and stops. The Director's: a session is refused."""
    debussy = wiring.debussy()
    if not id or not into:
        raise invalid("MISSING", "indiquez l'agent à fusionner (--id) et celui qui le garde (--into)")
    plan = debussy.assignments.merge(id, into, caller_of(debussy), apply=yes)
    output(plan, as_json, merge_text)
    if not yes:
        raise invalid("YES", f"fusionner {id} dans {into} est sans retour : relancez avec --yes")


@agents.command("cast")
@guarded
def cast_agent(
    id: AgentId = "",
    persona: Annotated[str, typer.Option("--persona", help="The word of the persona that plays it (`agent personas`).")] = "",
    none: Annotated[bool, typer.Option("--none", help="No persona: the agent is shown by its title.")] = False,
    as_json: Json = False,
) -> None:
    """Have a persona play an agent, or none: one line of `cast.toml` is written, never the agent's file nor a persona's. The next launch
    and every display take it. Refused (3) when another agent plays that persona (it is named), and for a session; 1 for an unknown persona."""
    debussy = wiring.debussy()
    if not id.strip() or bool(persona) == none:
        raise invalid("PERSONA", "donnez l'agent (--id) et une persona (--persona <mot>) ou aucune (--none)")
    view = debussy.assignments.cast(id, persona, caller_of(debussy))
    output(view, as_json, lambda v: f"{v.id} « {v.shown} »" + (f" plays {v.persona}" if v.persona else " has no persona"))


@agents.command("personas")
@guarded
def personas_agent(as_json: Json = False) -> None:
    """The personas of the instance, each with the word `agent cast --persona` takes and the agent that plays it, if any."""
    found = wiring.debussy().assignments.personas.list()
    if as_json:
        typer.echo(json.dumps([p.model_dump() for p in found], indent=2, ensure_ascii=False))
        return
    lines = [f"{p.word}  « {p.name} »" + (f"  played by {p.agent_name} ({p.agent})" if p.agent else "") for p in found]
    typer.echo("\n".join(lines) or "no persona")


@agents.command("show")
@guarded
def show_agent(name: AgentId = "", as_json: Json = False) -> None:
    """An agent: who it presents itself as, its model and effort, its permissions, its department,
    and the posts it holds (where, its weight and its share of their assignments), its personality and instructions,
    then its assignments
    (archived ones too), each with the version of the agent it was born of, its versions, each with its assignments and their cost, and
    its delegations: those its assignments gave (delegated to), those it received (delegated by). Each list shows its 20 most
    recent with its total, and says how to read the others (`agent assignments`); --json carries no assignment nor delegation, only their counts.
    An agent nobody declares is read by its assignments, and said so."""
    if not name.strip():
        raise invalid("AGENT", "donnez un agent : --name <id>")

    debussy = wiring.debussy()

    def text(d: AgentDetail) -> str:
        a = d.agent
        declared = f"declared by {'+'.join(a.declared_by)}" if a.declared_by else NOBODY
        lines = [
            f"{a.id}" + (f"  as {a.name}" if a.name else "") + f"  {declared}",
            f"model {a.model or '-'}  effort {a.effort or '-'}  face {a.face or '-'}",
            f"skills {', '.join(a.skills) or '-'}  tools {', '.join(a.allowed_tools) or 'all'}  never {', '.join(a.disallowed_tools) or '-'}",
            f"department {a.department or '-'}",
            f"{a.assignments} assignment(s)  ${a.cost_usd:.2f}",
            *[f"  ! {x}" for x in (a.error,) if x],
            *[f"post {p.post}  on {p.scope_name} ({p.scope})  weight {p.weight}  {p.share} %" for p in d.posts],
            *[x for x in (a.personality.strip(), a.instructions) if x],
        ]
        lines += [f"skill {skill.usage_line(u)}" for u in debussy.assignments.skill_usage(a.id) if u.installed or u.calls]
        own = debussy.assignments.agent_assignments(a.id, "own", limit=SHOWN)
        lines += [line(x, f"v{x.version}") for x in own.assignments]
        lines += _more(len(own.assignments), own.total, "assignment(s)", a.id, "own")
        given = debussy.assignments.agent_assignments(a.id, "given", limit=SHOWN)
        lines += [f"delegated to {named(x.role, x.role_name)}  " + line(x) for x in given.assignments]
        lines += _more(len(given.assignments), given.total, "delegated to", a.id, "given")
        received = debussy.assignments.agent_assignments(a.id, "received", limit=SHOWN)
        lines += [f"delegated by {x.owner_name}  " + line(x) for x in received.assignments]
        lines += _more(len(received.assignments), received.total, "delegated by", a.id, "received")
        lines += [
            f"version {v.number}" + ("  declared" if v.declared else "") + f"  {v.assignments} assignment(s)  ${v.cost_usd:.2f}"
            f"  since {v.since}  {v.fingerprint}"
            for v in d.versions
        ]
        lines += [line(x, "learning") for x in d.learnings]
        lines += [proposal(p) for p in d.proposals]
        return "\n".join(lines)

    output(debussy.assignments.agent(name.strip()), as_json, text)


SHOWN = 20  # the assignments of each list `agent show` prints: the most recent, `agent assignments` pages the others


def _more(shown: int, total: int, what: str, id: str, among: str) -> list[str]:
    """The line that says how many of a list are not shown and how to read them; none when all are."""
    return (
        [f"  ... {total - shown} more {what}: debussy agent assignments --name {id} --among {among} --offset {shown}"]
        if total > shown
        else []
    )


@agents.command("assignments")
@guarded
def assignments_agent(
    name: AgentId = "",
    among: Annotated[
        str,
        typer.Option(help="Which: own (those that play it), given (the delegations they gave), received (its own that are delegations)."),
    ] = "own",
    limit: Annotated[int, typer.Option(min=0, max=200, help="How many (0: all).")] = 50,
    offset: Annotated[int, typer.Option(min=0, help="How many to skip, from the newest.")] = 0,
    as_json: Json = False,
) -> None:
    """A page of an agent's assignments, newest first, each with its current session, its cost and the version of the agent it was born
    of (0 among the delegations it gave: that is another agent's); then how many there are in all."""
    if not name.strip():
        raise invalid("AGENT", "donnez un agent : --name <id>")

    def text(p: AgentAssignments) -> str:
        lines = [
            (f"delegated to {named(x.role, x.role_name)}  " if among == "given" else f"v{x.version}  " if among != "own" else "") + line(x)
            for x in p.assignments
        ]
        return "\n".join([*lines, f"{offset + len(p.assignments)} of {p.total}" if p.total else "none"])

    output(wiring.debussy().assignments.agent_assignments(name.strip(), among, limit, offset), as_json, text)


@agents.command()
@guarded
def delegate(
    text: Annotated[list[str] | None, typer.Argument(help="What to ask (words joined), told after the brief.")] = None,
    to: Annotated[
        str, typer.Option("--to", help="The agent asked: its id, any agent declared that is not already in your chain of owners.")
    ] = "",
    brief: Annotated[str, typer.Option(help="What the delegation works on, told first to its first session.")] = "",
    name: Annotated[str, typer.Option(help="The delegation's name, to speak to it again (default: one is given).")] = "",
    title: Annotated[str, typer.Option(help="What its sessions are for, in a few words.")] = "",
    cwd: Annotated[str, typer.Option(help="The folder its sessions work in, an absolute path (default: yours).")] = "",
    as_json: Json = False,
) -> None:
    """Delegate a piece of work, from the session of an assignment (DEBUSSY_SESSION_ID): any agent declared is given it, as an
    assignment your own owns; its first session is told the brief, then the text, and works in --cwd, else in your folder. Again with the same
    --name, the same delegation is told. Refused (3) to an unknown agent, to an agent already in your chain of owners (yourself
    included), and outside the session of an assignment."""
    debussy = wiring.debussy()
    req = Delegation(to=to, text=" ".join(text or []), brief=brief, name=name, title=title, cwd=cwd)
    told = debussy.assignments.delegate(req, caller_of(debussy))
    output(told, as_json, lambda t: f"{t.outcome} {t.name}" + (f" run {t.n}" if t.n else "") + (f" ({t.why})" if t.why else ""))


@agents.command("costs")
@guarded
def costs_agent(
    name: AgentId = "",
    since: Annotated[str, typer.Option(help="The first day (YYYY-MM-DD) of the window; by default 30 days before --until.")] = "",
    until: Annotated[str, typer.Option(help="The last day (YYYY-MM-DD) of the window; by default today.")] = "",
    every: Annotated[bool, typer.Option("--all", help="From its first session, whatever --since.")] = False,
    version: Annotated[int | None, typer.Option(min=1, help="Only the assignments born of this version of the agent (agent show).")] = None,
    as_json: Json = False,
) -> None:
    """What a session of an agent costs, a session alone counted whole on the day it started, in a window of days: how many, the mean,
    the median and the p90 of their cost, the histogram of it (each bar from-to, how many) and the cost day by day; then what its own
    sessions cost and what its delegations cost (the tree of each, by agent delegated to: how many, the cost, the mean, the share of
    what the agent cost in all); last, how many runs its assignments take to be resolved (a whole assignment's, from its first message to its
    end: the mean, the median and a bar per number of runs, over those resolved; those not resolved and those under way counted apart)."""
    if not name.strip():
        raise invalid("AGENT", "donnez un agent : --name <id>")

    def text(c: AgentCosts) -> str:
        s = c.sessions
        window = f"{c.since or 'the first session'} to {c.until}" + (f"  version {c.version}" if c.version else "")
        lines = [f"{c.agent}  {s.count} session(s), {window}", f"mean ${s.mean_usd:.2f}  median ${s.median_usd:.2f}  p90 ${s.p90_usd:.2f}"]
        lines.append(f"own ${c.own_usd:.2f}  delegated ${c.delegated_usd:.2f}")
        lines += [
            f"  to {x.agent}  {x.count} delegation(s)  ${x.cost_usd:.2f}  mean ${x.mean_usd:.2f}  {x.share:.0%}" for x in c.delegations
        ]
        r = c.runs
        lines.append(
            f"runs to solve: {r.resolved} resolved, mean {r.mean:g}  median {r.median:g}  ({r.unresolved} unresolved, {r.under_way} under way)"
        )
        lines += [f"  {p.runs} run(s)  {p.count}" for p in r.histogram]
        lines += [f"  ${b.low:.2f} to ${b.high:.2f}  {b.count}" for b in s.histogram]
        return "\n".join([*lines, *[f"{x.day}  {x.sessions} session(s)  ${x.cost_usd:.2f}" for x in c.series if x.sessions]])

    asked = wiring.debussy().assignments.costs(name, "" if every else since or None, until or None, version)
    output(asked, as_json, text)


@agents.command("documents")
@guarded
def agent_documents(
    name: AgentId = "",
    path: Annotated[str, typer.Option("--path", help="One document: `repo:<path>.md` or `instance:<path>.md`.")] = "",
    as_json: Json = False,
) -> None:
    """The documents an agent keeps (`owns`, ADR 0068): each path it keeps with its mode (shared: the others read it; strict: they do not)
    and the Markdown files under it. With --path, one document's text. The Director edits a document from the agent's page, not from here."""
    if not name.strip():
        raise invalid("AGENT", "donnez un agent : --name <id>")
    docs = wiring.debussy().assignments.documents
    if path.strip():
        output(docs.read(name.strip(), path.strip()), as_json, lambda r: r.text)
        return

    def text(listing: DocumentList) -> str:
        lines = [f"{o.path}  {o.mode}" + ("" if o.present else f"  ! {o.where}") for o in listing.owns]
        lines += [f"  {e.path}  {e.size} B  {e.modified}" for e in listing.documents]
        return "\n".join(lines) if lines else "this agent keeps no document"

    output(docs.listing(name.strip()), as_json, text)


@agents.command("compare")
@guarded
def compare_agent(name: AgentId = "", as_json: Json = False) -> None:
    """The agents of each post an agent holds compared on the post's assignments (ADR 0042, D9): for each agent, then each of its
    versions, how many assignments, how many finished and how (their outcomes), and over the finished ones the mean of their cost (their
    tree's, delegations included), of their duration (the time a run of their tree went) and of the Director's interventions. A post
    it no longer holds is not compared; an agent the post no longer holds, whose assignments are there, has a weight of 0."""
    if not name.strip():
        raise invalid("AGENT", "donnez un agent : --name <id>")

    def tallied(x: Tallied) -> str:
        how = ", ".join(f"{o} {n}" for o, n in x.outcomes.items())
        done = f"{x.finished} finished" + (f" ({how})" if how else "")
        means = f"  mean ${x.cost_usd:.2f}  {duration(x.work_s)}  {x.interventions:g} intervention(s)" if x.finished else ""
        return f"{x.assignments} assignment(s), {done}{means}"

    def text(c: AgentComparisons) -> str:
        lines = []
        for p in c.posts:
            lines.append(f"{p.post}  on {p.scope_name} ({p.scope})")
            for a in p.agents:
                lines.append(f"  {a.agent}" + (f" as {a.name}" if a.name else "") + f"  weight {a.weight}  {a.share} %  {tallied(a)}")
                lines += [f"    v{v.number}  {tallied(v)}" for v in a.versions]
        return "\n".join(lines) if lines else "no post to compare: it holds none whose work is compared"

    output(wiring.debussy().assignments.compared(name.strip()), as_json, text)


DECIDED = {"": "waiting for the Director", "accepted": "accepted", "refused": "refused"}


def proposal(p: AgentProposal) -> str:
    """A proposal on a line: by which learning, what it changes of the agent's version, the Director's decision; then why."""
    makes = f"a new version: {', '.join(p.changes)}" if p.version else "the same version"
    return f"proposal {p.id}  by {p.assignment_name} ({p.assignment})  {p.proposed_at}  {makes}  {DECIDED[p.decision]}" + "".join(
        f"\n  {x}" for x in (f"! {p.error}" if p.error else "", *p.why.splitlines()) if x
    )


@agents.command("learn")
@guarded
def learn(
    name: AgentId = "",
    among: Annotated[
        Literal["version", "last", "all"],
        typer.Option(help="Which assignments it reads: those born of its version now, the last ones (--last), or all."),
    ] = "version",
    last: Annotated[int, typer.Option(min=1, max=100, help="How many of the last ones.")] = 5,
    as_json: Json = False,
) -> None:
    """Ask an agent to learn from its assignments (ADR 0042, D8): a learning is born, an assignment of `hr` owned by the agent, which
    reads the assignments chosen and proposes a new version of its file for the Director to accept or refuse. The Director's act:
    refused inside a session."""
    if not name.strip():
        raise invalid("AGENT", "donnez un agent : --name <id>")
    debussy = wiring.debussy()
    told = debussy.assignments.learn(name.strip(), Learning(among=among, last=last), caller_of(debussy))
    output(told, as_json, lambda t: f"learning {t.name} {t.outcome}")


@agents.command("talk")
@guarded
def talk(
    text: Annotated[list[str] | None, typer.Argument(help="What to say (words joined).")] = None,
    name: AgentId = "",
    conversation: Annotated[str, typer.Option("--conversation", help="The conversation to speak in, by its name (archived or not).")] = "",
    new: Annotated[bool, typer.Option("--new", help="Begin another conversation with the agent (or another thread about it).")] = False,
    steward: Annotated[bool, typer.Option("--steward", help="Speak to the instance's steward about the agent, not to the agent.")] = False,
    as_json: Json = False,
) -> None:
    """Say something to an agent, in one of its conversations (by default the newest not archived; the first message opens it): it
    acts in the instance's repository with its own tools. With --steward, to the instance's steward about the agent, in one of its
    threads (the first message opens it, told the agent's fiche): the steward edits nothing, what you decide is asked of the instance,
    in a request. The Director's act: refused inside a session."""
    if not name.strip():
        raise invalid("AGENT", "donnez un agent : --id <id>")
    debussy = wiring.debussy()
    say = debussy.instance.discuss if steward else debussy.assignments.converse
    told = say(name.strip(), " ".join(text or []), caller_of(debussy), conversation=conversation, new=new)
    output(told, as_json, lambda t: f"{t.outcome} {t.name}" + (f" run {t.n}" if t.n else "") + (f" ({t.why})" if t.why else ""))


@agents.command("propose")
@guarded
def propose(
    file: Annotated[str, typer.Option(help="The agent's file as it would be, whole: a path, or - to read it on stdin.")] = "",
    why: Annotated[str, typer.Option(help="What it changes and why, citing the assignments each lesson comes from.")] = "",
    as_json: Json = False,
) -> None:
    """Inside a learning: propose the file of the agent it studies (`agents/<id>.toml`), whole, as it would be, and why. Kept and shown
    on the agent's page against its file now, saying whether it makes a new version; refused when it does not read as an agent."""
    if not file:
        raise invalid("FILE", "donnez le fichier proposé : --file <chemin>, ou --file - pour le lire sur l'entrée")
    text = sys.stdin.read() if file == "-" else read_text(Path(file))
    debussy = wiring.debussy()
    output(debussy.assignments.propose(text, why, caller_of(debussy)), as_json, proposal)


Proposal = Annotated[int, typer.Option("--proposal", help="The proposal, by its number (`debussy agent show` lists them).")]


def _decide(name: str, number: int, accept: bool, as_json: bool) -> None:
    if not name.strip() or not number:
        raise invalid("PROPOSAL", "donnez un agent et une proposition : --name <id> --proposal <n>")
    debussy = wiring.debussy()
    output(debussy.assignments.decide(name.strip(), number, accept, caller_of(debussy)), as_json, proposal)


@agents.command("accept")
@guarded
def accept(name: AgentId = "", number: Proposal = 0, as_json: Json = False) -> None:
    """Accept a proposal (ADR 0042, D8): its file is written as `agents/<id>.toml` in the instance's repository, which commits it; the
    agent's next assignment is born of it. The Director's act: refused inside a session, and when the file changed since it was
    proposed."""
    _decide(name, number, True, as_json)


@agents.command("refuse")
@guarded
def refuse(name: AgentId = "", number: Proposal = 0, as_json: Json = False) -> None:
    """Refuse a proposal: nothing is written. The Director's act."""
    _decide(name, number, False, as_json)
