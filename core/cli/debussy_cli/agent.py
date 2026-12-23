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
    debussy agent edit --id ID [--persona WORD | --no-persona] [--add-skill NAME…] [--remove-skill NAME…] [--json]
        the Director changes an agent: the persona that plays it, or none (one line of `cast.toml`, never the agent's file nor a
        persona's), the skills installed on it (written in its file; one a library offers is pulled first, a name no library holds is
        refused (1), nothing written). Refused (3) when another agent plays the persona, and inside a session
    debussy agent personas [--json]
        the personas of the instance: the word `--persona` takes, the name, and the agent that plays it
    debussy agent show --name ID [--json]
        an agent: who it presents itself as, its instructions, its permissions, its assignments with their version, its versions
    debussy agent connectors [--name SERVER] [--json]
        the MCP servers of the instance: state, the agents that name them, calls (ok/ko over 30 days), last run, variables absent (by
        name, never a value) and, apart, the connectors the runs saw; with --name, one server's definition, a line per agent and one per tool (the runs
        before the detail on one line)
    debussy agent assignments --name ID [--among own|given|received] [--limit N] [--offset N] [--json]
        a page of an agent's assignments (own), of the delegations they gave (given) or of its own that are delegations (received),
        newest first, each with the version of the agent it was born of (0 for given: another agent's); the total
    debussy agent delegate --to ID [--brief B] [--name N] [--title T] [--cwd D] [--json] TEXT…
        from a session of an assignment: ask any agent declared for a piece of work, a delegation its
        assignment owns; refused (3) for an unknown agent or one already in the chain of owners. Prints `<outcome> <name> run <n>`
    debussy agent documents --name ID [--path P] [--json]
        the documents an agent keeps (`owns`, ADR 0068): the paths and the Markdown files under them; with --path, one document's text
    debussy agent costs --name ID [--since DAY] [--until DAY] [--all] [--version N] [--json]
        what a session of an agent costs: mean, median, p90, histogram and the days' series, by default over the last 30 days;
        its own cost and its delegations' (by agent delegated to: how many, cost, mean, share);
        how many runs its resolved assignments took: mean, median and a bar per number of runs
    debussy agent learn --name ID [--among version|last|all] [--last N] [--json]
        the Director asks an agent to learn from its assignments: what it opens, and where it is followed, is learning.py's
    debussy agent talk --id ID [--steward] [--conversation N] [--new] [--json] TEXT…
        the Director says something to any agent declared, in one of its conversations (by default the newest not archived), which
        acts in the instance's repository with its own tools; prints `<outcome> <name> run <n>`. With --steward, to the instance's
        steward ABOUT the agent (not to the agent), in one of the threads `agent-<id>`, `agent-<id>.2`… (by default the newest not
        archived); a new thread is told the agent's fiche. The steward edits nothing: an evolution decided there is asked of the
        instance, in a request, not edited there
    debussy agent merge --id SRC --into DST [--yes] [--json]
        the Director's: the agent SRC goes under DST, its assignments and sessions with it, its file
        deleted; the id SRC stays in the registry. Without --yes, only the plan (exit 2); not undone

An assignment is its name or its key (`--name assignment:3`). It is spoken to through the brick of its owner, which makes it born when it has
to."""

from __future__ import annotations

import json
from typing import Annotated, Any

import typer

from debussy.agent import (
    AgentAssignments,
    AgentConnectors,
    AgentCosts,
    AgentCreated,
    AgentDetail,
    AgentEdit,
    AgentEdited,
    AgentListing,
    AgentMerge,
    AssignmentDetail,
    AssignmentListing,
    AssignmentView,
    ConnectorCatalogue,
    ConnectorPage,
    Conversation,
    Delegation,
    NewAgent,
    TeamDocuments,
)
from debussy.documents import DocumentList
from debussy.kernel.errors import DomainError, invalid
from debussy_cli import learning, skill, wiring
from debussy_cli.common import Json, caller_of, guarded, named, output, titled

agents = typer.Typer(help="Agents: who the instance declares, one file each in its `agents/`. List them, read one.", no_args_is_help=True)
agents.add_typer(skill.agent_skill, name="skill")
agents.command("learn")(learning.learn)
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
                + (f"  as {titled(r.name, r.title)}" if r.name else f"  as {r.title}" if r.title else "")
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
        f"{m.sessions} session(s)"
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
    """Merge an agent into another: its assignments and sessions go under --into, its file is deleted.
    Not undone: without --yes it shows the plan and stops. The Director's: a session is refused."""
    debussy = wiring.debussy()
    if not id or not into:
        raise invalid("MISSING", "indiquez l'agent à fusionner (--id) et celui qui le garde (--into)")
    plan = debussy.assignments.merge(id, into, caller_of(debussy), apply=yes)
    output(plan, as_json, merge_text)
    if not yes:
        raise invalid("YES", f"fusionner {id} dans {into} est sans retour : relancez avec --yes")


@agents.command("edit")
@guarded
def edit_agent(
    id: AgentId = "",
    persona: Annotated[str, typer.Option("--persona", help="The word of the persona that plays it (`agent personas`).")] = "",
    no_persona: Annotated[bool, typer.Option("--no-persona", help="No persona: the agent is shown by its title.")] = False,
    add: Annotated[list[str], typer.Option("--add-skill", help="A skill to install on it; repeat it for several.")] = [],  # noqa: B006
    remove: Annotated[list[str], typer.Option("--remove-skill", help="A skill to uninstall; repeat it for several.")] = [],  # noqa: B006
    connect: Annotated[
        list[str], typer.Option("--connect", help="An MCP server to attach (`agent connectors`); repeat it for several.")
    ] = [],  # noqa: B006
    disconnect: Annotated[list[str], typer.Option("--disconnect", help="An MCP server to detach.")] = [],  # noqa: B006
    strict: Annotated[
        bool,
        typer.Option(
            "--strict",
            help="Confirm that an agent with no key mcp goes strict: it loses the account's connectors. Alone, it writes `mcp = []`: none.",
        ),
    ] = False,
    account: Annotated[
        bool, typer.Option("--account", help="Remove its key mcp: its sessions get the account's connectors again.")
    ] = False,
    add_hook: Annotated[list[str], typer.Option("--add-hook", help="A hook to name on it (`hooks.toml`); repeat it for several.")] = [],  # noqa: B006
    remove_hook: Annotated[list[str], typer.Option("--remove-hook", help="A hook to remove from it.")] = [],  # noqa: B006
    as_json: Json = False,
) -> None:
    """Change an agent (`Assignments.edit`): the persona that plays it (one line of `cast.toml`), the skills installed on it (its file's
    `skills`), its MCP servers (`mcp`: attach, detach, `--account` for the account's again). An agent with no key goes strict on its first
    `--connect`, which is refused (3) with what it keeps and loses until `--strict` confirms; `--strict` alone prints the same plan and writes
    `mcp = []` (no connector), and writes nothing on an agent that has a key. Its hooks (`hooks`: `--add-hook`, `--remove-hook`, one `hooks.toml` defines) go the same way. A server `mcp.toml` does not define, a hook `hooks.toml` does not define, or one
    the key does not hold, is 1; a combination that makes no sense is 2. The next mission takes it, one under way keeps its own.
    Refused (3) when another agent plays that persona (it is named), and for a session; 1 for an unknown persona or a skill no library holds."""
    debussy = wiring.debussy()
    if persona and no_persona:
        raise invalid("PERSONA", "une persona (--persona <mot>) ou aucune (--no-persona), pas les deux")
    if not id.strip() or not (
        persona or no_persona or add or remove or connect or disconnect or strict or account or add_hook or remove_hook
    ):
        raise invalid(
            "EDIT",
            "donnez l'agent (--id) et ce qui change : --persona, --no-persona, --add-skill, --remove-skill, --connect, --disconnect, --strict, --account, --add-hook, --remove-hook",
        )
    req = AgentEdit(
        install=add,
        uninstall=remove,
        connect=connect,
        disconnect=disconnect,
        strict=strict,
        account=account,
        hook=add_hook,
        unhook=remove_hook,
    )
    if persona or no_persona:
        req.persona = persona
    if strict and not (connect or disconnect or account) and (plan := debussy.assignments.strict_plan(id, [])):
        typer.echo(strict_text(id, plan, confirmed=True), err=True)  # None: the agent has a key, or its harness reads no connector
    try:
        done = debussy.assignments.edit(id, req, caller_of(debussy))
    except DomainError as e:
        if e.code == "STRICT":
            typer.echo(strict_text(id, debussy.assignments.strict_plan(id, connect)), err=True)
        raise
    output(
        done,
        as_json,
        lambda e: edit_text(
            e, req.persona is not None, bool(req.connect or req.disconnect or req.strict or req.account), bool(req.hook or req.unhook)
        ),
    )
    if (req.hook or req.unhook) and done.agent.hooks_unheld:
        typer.echo(f"{id}: hooks not held by {done.agent.harness}", err=True)
    for name, why in done.uncallable.items():
        typer.echo(f"{id}: {name} not callable: {skill.REASONS[why].format(name=name)}", err=True)


def edit_text(e: AgentEdited, cast: bool, servers: bool = False, hooks: bool = False) -> str:
    """What an edit says: who plays the agent when it was cast, its skills when they changed, its MCP key and its hooks when they were touched."""
    v = e.agent
    lines = [f"{v.id} « {v.shown} »" + (f" plays {v.persona}" if v.persona else " has no persona")] if cast else []
    if e.skills is not None:
        lines.append(f"{v.id}: " + (", ".join(e.skills) or "no skill"))
    if servers:
        key = "no key, the account's connectors" if v.mcp is None else f"mcp {', '.join(v.mcp) or 'none'}"
        lines += [f"{v.id}: {key}", "takes effect at the next mission"]
    if hooks:
        lines += [
            f"{v.id}: " + (f"hooks {', '.join(h.name for h in v.hooks)}" if v.hooks else "no hook"),
            "takes effect at the next mission",
        ]
    return "\n".join(lines)


def strict_text(id: str, plan: Any, confirmed: bool = False) -> str:
    """What the passage to strict of `id` keeps and loses, and how to confirm it (`confirmed`: `--strict` alone, which writes `mcp = []`)."""
    if plan is None:
        return f"{id} goes strict: confirm with --strict"
    kept = [f"{k.server} ({k.ok + k.ko} calls{', called' if k.called else ''})" for k in plan.keeps if k.kept]
    lost = [f"{x.server} ({x.ok + x.ko} calls{', to define in mcp.toml' if x.to_define else ''})" for x in plan.loses]
    return "\n".join(
        [
            f"{id} has no key mcp: its sessions get the account's {plan.account} connectors. "
            + ("Strict alone gives it none." if confirmed else "Attaching one makes it strict."),
            "keeps: " + (", ".join(kept) or "none"),
            f"loses: {', '.join(lost) or 'none called'}" + (f"; {plan.never_called} never called" if plan.never_called else ""),
            *([] if confirmed else ["confirm with --strict"]),
        ]
    )


@agents.command("personas")
@guarded
def personas_agent(as_json: Json = False) -> None:
    """The personas of the instance, each with the word `agent edit --persona` takes and the agent that plays it, if any."""
    found = wiring.debussy().library.personas.list()
    if as_json:
        typer.echo(json.dumps([p.model_dump() for p in found], indent=2, ensure_ascii=False))
        return
    lines = [f"{p.word}  « {p.name} »" + (f"  played by {p.agent_name} ({p.agent})" if p.agent else "") for p in found]
    typer.echo("\n".join(lines) or "no persona")


@agents.command("connectors")
@guarded
def connectors(name: Annotated[str, typer.Option("--name", help="A server: the one to detail.")] = "", as_json: Json = False) -> None:
    """The instance's MCP servers with their state, the agents that name them and their absent variables (names only); with --name, one server."""

    def row(e: Any) -> str:
        names = ", ".join(sorted({u.agent for u in e.uses})) or "-"
        lost = [v.name for v in e.variables if not v.present]
        last = f"  last {e.session_name} #{e.n} {e.at}" if e.n else ""
        mark = "! " if e.fix else "  "
        kind = f"  {e.kind}" if e.kind == "remote" else ""
        return f"{mark}{e.server}{kind}  {e.state}  {names}  {e.ok} ok {e.ko} ko{last}" + (f"  missing: {', '.join(lost)}" if lost else "")

    def text(c: ConnectorCatalogue) -> str:
        lines = [f"Connectors: {c.to_fix} to fix" if c.to_fix else "Connectors:", *(row(e) for e in c.entries)]
        if c.unreadable:
            lines.append(f"! {c.unreadable}")
        if c.seen:
            lines.append("Seen in the runs:")
            lines += [f"  {s.server}  {s.source}  {s.ok} ok {s.ko} ko  {', '.join(a.id for a in s.agents)}" for s in c.seen]
        return "\n".join(lines)

    def page(p: ConnectorPage) -> str:
        e = p.entry
        lines = [f"{e.server}  {e.state}" + ("" if e.defined else "  (not defined)")]
        if p.url:
            lines.append(f"remote {p.transport} {p.url}")
            lines += [f"header {h}  {template}" for h, template in p.headers.items()]
        elif e.defined:
            lines.append(f"command {' '.join([p.command, *p.args])}")
        lines += [f"{v.name}  {'present' if v.present else 'absent'}" for v in e.variables]
        for u in e.uses:
            last = f"  last {u.session_name} #{u.n} {u.at}" if u.n else ""
            lines.append(f"agent {u.agent}  {u.mode}  {u.state}{f' ({u.status})' if u.status else ''}  {u.ok} ok {u.ko} ko{last}")
        use = p.usage
        if use.since:
            lines.append(f"tools since {use.since[:10]}")
        lines += [
            f"tool {t.tool}  {t.ok} ok {t.ko} ko  {', '.join(a.id for a in t.agents)}" + (f"  last {t.last}" if t.last else "")
            for t in use.tools
        ]
        if use.before_ok or use.before_ko:
            lines.append(
                f"before {use.since[:10]}, no detail: {use.before_ok} ok {use.before_ko} ko"
                if use.since
                else f"no detail yet: {use.before_ok} ok {use.before_ko} ko"
            )
        if p.unreadable:
            lines.append(f"! {p.unreadable}")
        return "\n".join(lines)

    if name.strip():
        output(wiring.debussy().assignments.connector(name.strip()), as_json, page)
    else:
        output(wiring.debussy().assignments.connectors(), as_json, text)


@agents.command("show")
@guarded
def show_agent(name: AgentId = "", as_json: Json = False) -> None:
    """An agent: who it presents itself as, its model and effort, its permissions, its department,
    and the posts it holds (where), its personality and instructions,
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
            "MCP: " + ("(account)" if a.mcp is None else ", ".join(a.mcp) or "none") + (f"  ! {a.mcp_problem}" if a.mcp_problem else ""),
            *[f"  ! {x}" for x in (a.error,) if x],
            *_hooks(a),
            *[f"post {p.said()}  on {p.scope_name} ({p.scope})" for p in d.posts],
            *[x for x in (a.personality.strip(), a.instructions) if x],
        ]
        lines += _connectors(d.connectors)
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
        return "\n".join(lines)

    output(debussy.assignments.agent(name.strip()), as_json, text)


def _hooks(a: Any) -> list[str]:
    """The lines of the hooks an agent names in `agent show` (ADR 0118): one per hook, then why a launch of it is refused and that its harness
    holds none. Nothing for an agent that names none."""
    return [
        *[f"hook {h.name}  {h.event}  {h.matcher}  {h.command}" if h.event else f"hook {h.name}  (not defined)" for h in a.hooks],
        *([f"  ! {a.hooks_problem}"] if a.hooks_problem else []),
        *([f"  ! hooks not held by {a.harness}"] if a.hooks_unheld else []),
    ]


def _connectors(c: AgentConnectors) -> list[str]:
    """The block « Connectors » of `agent show`: the state of each server worst first, the leaks, and, for an agent with no key, what its
    runs saw of the account's. Nothing when there is nothing to say."""
    if not (c.lines or c.leaks or c.seen):
        return []

    def row(x: Any, mark: str = "") -> str:
        last = f"  last {x.session_name} #{x.n} {x.at}" if x.n else ""
        return f"  {mark}{x.server}  {x.state}{f' ({x.status})' if x.status and x.status != x.state else ''}  {x.ok} ok {x.ko} ko{last}"

    head = f"Connectors: {c.problems} to fix" if c.problems else "Connectors:"
    lines = [head, *[row(x, "! " if x.state in ("failed", "undefined") else "") for x in c.lines], *[row(x, "! ") for x in c.leaks]]
    if c.declared is None and c.seen:
        lines.append(f"  the account's: {c.seen} seen, {len(c.idle)} never called")
        if c.suggested:
            lines.append(
                f"  could name: mcp = [{', '.join(repr(n) for n in c.suggested)}]"
                + (f"  to define: {', '.join(c.to_define)}" if c.to_define else "")
            )
    return lines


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
    told = debussy.assignments.tell(req, caller_of(debussy))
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
        u = s.usual
        lines.append(
            f"usual  ${u.low:.2f} to ${u.high:.2f}  over {u.n} sessions"
            if u.low is not None and u.high is not None
            else f"usual  insufficient history ({u.n}/{u.need})"
        )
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
    owner: Annotated[
        str, typer.Option("--owner", help="Without --name: whose team to show (`<kind>:<ref>`); a session's own by default.")
    ] = "",
    as_json: Json = False,
) -> None:
    """The documents an agent keeps (`owns`, ADR 0068): each path it keeps with its mode (shared: the others read it; strict: they do not)
    and the Markdown files under it. With --path, one document's text. The Director edits a document from the agent's page, not from here.
    Without --name: what the agents of a team keep and you must not write, by agent (a session's own team, or --owner's)."""
    debussy = wiring.debussy()
    if not name.strip():
        who = caller_of(debussy)
        seen = debussy.assignments.team_documents(owner, who)

        def team_text(t: TeamDocuments) -> str:
            shown = f"{t.owner_name} ({t.owner})" if t.owner_name != t.owner else t.owner
            if not t.keepers:
                return f"no document kept by the team of {shown}"
            lines = [f"Documents kept by the team of {shown}: do not write them."]
            for k in t.keepers:
                lines.append(f"{k.agent_name} ({k.agent})")
                lines += [f"  {p.path}" + ("  strict" if p.mode == "strict" else "") for p in k.kept]
            return "\n".join([*lines, 'To change one: debussy agent delegate --to <id> "<what you ask and why>"'])

        output(seen, as_json, team_text)
        return
    if owner.strip():
        raise invalid("OWNER", "--owner picks a team: give it without --name")
    docs = debussy.documents
    if path.strip():
        output(docs.read(name.strip(), path.strip()), as_json, lambda r: r.text)
        return

    def text(listing: DocumentList) -> str:
        lines = [f"{o.path}  {o.mode}" + ("" if o.present else f"  ! {o.where}") for o in listing.owns]
        lines += [f"  {e.path}  {e.size} B  {e.modified}" for e in listing.documents]
        return "\n".join(lines) if lines else "this agent keeps no document"

    output(docs.listing(name.strip()), as_json, text)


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
    who, words = caller_of(debussy), " ".join(text or [])
    told = (
        debussy.instance.discuss(name.strip(), words, who, conversation=conversation, new=new)
        if steward
        else debussy.assignments.tell(Conversation(agent=name.strip(), text=words, conversation=conversation, new=new), who)
    )
    output(told, as_json, lambda t: f"{t.outcome} {t.name}" + (f" run {t.n}" if t.n else "") + (f" ({t.why})" if t.why else ""))
