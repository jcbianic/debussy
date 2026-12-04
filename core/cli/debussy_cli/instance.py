"""instance: the instance Debussy runs for (ADR 0015; `debussy.instance`). Not a brick.

debussy instance show [--json]   which Debussy runs (its version; from a checkout, its commit), the instance (its id, name,
                                 version, Product, folder, where the folder stands against the branch it follows (`repository`, read locally, nothing
                                 fetched), icon, language, the console's
                                 shortcuts it chooses, read now, or why they do not read), where its state is, and the Claude Code folder it runs
                                 its sessions under (its own account, ADR 0020)
debussy instance curtain [--json]
                                 the scene of the waiting screen the instance declares (`[instance] curtain`), checked as the console
                                 gets it: its file, its layers and its weight, or `no curtain: the lake` (0); the reason, with the
                                 line, when the file is refused (2)
debussy instance init [--name N] [--product OWNER/NAME] [--folder D] [--language fr|en] [--dev]
    a new instance in D (default: here): its debussy.toml (`language`, the console's for a browser that chose none: fr by default, 2 for another), a pyproject.toml that pins this Debussy (unless one is there): its
    published version, or with --dev (asked on a terminal when Debussy runs from a checkout) the checkout itself, pinned by path,
    with no tag. It writes files only: making D a git repository is yours. What is missing is asked on a
    terminal; without one it is invalid (2). Never in
    Debussy's checkout (2). `debussy start` offers it where it finds no instance.
debussy instance rename NAME
    the instance's new name, the label the console shows, written in `debussy.toml` (comments kept); its `id`, which names its state, stays.
    The console reads it again at `debussy instance restart`
debussy instance agents list|pull|diff|check
    the agent templates Debussy carries and the instance pulls into its agents/ (instance_agents.py)
    the avatars a plugged library offers, pulled into its avatars/ (instance_avatars.py)
debussy instance personas list|pull|upgrade|keep
    the personas a plugged library offers, pulled with their avatar, replaced or kept when their source moved; `cast.toml` is never touched
    (instance_personas.py)
debussy instance personas migrate [--json]
    the agents written before the distribution moved to `personas/` and `cast.toml`, without loss and run again with no change (instance_personas.py)
debussy instance reload [--json]
    what needs no restart, done now and said: the boards' folder synced (registered, adopted, as `debussy board sync` and the engine's
    pass every few seconds do), the agents' files read again (each valid, invalid with why, new or changed against the version
    Debussy has: the next assignment takes the file as it is), the boards that do not read (their file invalid: the board stays on
    its active definition, an invalid definition never replaces it), the `[instance]` fields `name`, `version`, `icon` and `language` of
    `debussy.toml` applied at once (said, running and defined), and, last, what it says that only `debussy
    instance restart` applies (`id`, `product`, `channel`, `[ports]`, `steward`: the fields, running and defined; the definition
    itself unreadable is said). Breaks nothing, asks nothing of a running Debussy; 0 even when something is invalid, which it reports
debussy instance orphans [--json]
    the references that lead nowhere, one line each (`boards/<id>.toml  for = "steward:meta"`): in the boards' files, in `[[groups]]`,
    `[instance] steward`, `[archive] agent`, `[priority] boards` and the cast. Says, corrects nothing; 0 even when it finds some
debussy instance restart
    ask the `debussy start` that runs to restart (the gateway and the console), for it to read the definition again: 1 when nothing
    runs, 2 while the definition does not read, 3 from a session other than the instance's. What the instance's
    session runs once it has changed `debussy.toml`; the console's page Instance asks it too."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from debussy.instance import Created, CurtainView, InstanceRepository, Reloaded, Shortcuts, chosen_shortcuts
from debussy.instance import create as define
from debussy.kernel.settings import Settings
from debussy_cli import instance_agents, instance_avatars, instance_personas, preflight, stack, wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(help="The instance Debussy runs for: its definition (debussy.toml) and the versions.", no_args_is_help=True)
app.add_typer(instance_agents.app, name="agents")
app.add_typer(instance_avatars.app, name="avatars")
app.add_typer(instance_personas.app, name="personas")


@app.command()
@guarded
def show(as_json: Json = False) -> None:
    """Which Debussy runs, for which instance, in which mode, and where its state is."""
    s = wiring.settings()
    k = wiring.debussy(s).instance
    a = k.about()
    i = a.instance
    lines = [f"debussy {a.debussy}" + (f" (commit {a.commit})" if a.commit else "")]
    if i is None:
        lines.append("instance - (none: no debussy.toml from here up, and DEBUSSY_INSTANCE is not set)")
    else:
        lines += [
            f"instance {i.id} ({i.name}) {i.version}",
            f"product {i.product or '-'}",
            f"folder {i.folder}",
            *([] if as_json else [_repository(k.repository())]),  # --json is About: it starts no git
            f"icon {i.icon or '-'}",
            f"language {i.language}",
            _shortcuts(chosen_shortcuts(i)),
            *[f"to migrate: {f.text}" for f in i.former],
        ]
    lines += [f"extension {e.name} {e.state}" + (f" ({e.why})" if e.why else "") for e in a.extensions]
    lines.append(f"state {s.runtime}")
    lines.append(f"claude {a.claude_dir or '-'}")
    lines.append(f"vibe {a.vibe_dir or '-'}")
    output(a, as_json, lambda _: "\n".join(lines))


def _repository(r: InstanceRepository) -> str:
    """Where the folder stands against the branch it follows, as the console reads it (a local reading: nothing is fetched)."""
    if r.state == "none":
        return "repository - (not a git repository)"
    if r.state == "detached":
        return f"repository - (detached HEAD at {r.commit})"
    if r.state == "untracked":
        return f"repository {r.commit} ({r.branch}): no upstream"
    where = f"repository {r.commit} ({r.branch} → {r.upstream})"
    if r.state == "gone":
        return f"{where}: upstream gone"
    terms = [
        f"{r.behind} to pull" if r.behind else "",
        f"{r.ahead} not pushed" if r.ahead else "",
        f"{r.modified} modified" if r.modified else "",
    ]
    return f"{where}: {', '.join(t for t in terms if t) or 'up to date'}"


def _shortcuts(s: Shortcuts) -> str:
    """The console's shortcuts the instance chooses, read now (they apply without a restart), or why its tables do not read."""
    if s.problem:
        return f"shortcuts unreadable ({s.problem}): the console keeps its own"
    return "shortcuts " + (", ".join(f"{c}={'|'.join(k) or 'none'}" for c, k in s.chosen.items()) or "- (the console's own)")


@app.command()
@guarded
def curtain(as_json: Json = False) -> None:
    """The scene of the instance's waiting screen, checked as the console gets it; the reason when it is refused."""
    c = wiring.debussy().instance.curtain()
    output(c, as_json, _curtain)


def _curtain(c: CurtainView) -> str:
    if c.scene is None:
        return "no curtain: the lake"
    return f"{c.file}: {c.layers} layers, {c.bytes} bytes"


@app.command()
@guarded
def init(
    name: Annotated[str, typer.Option(help="Its name, as the console shows it (default on a terminal: the folder's name).")] = "",
    product: Annotated[str, typer.Option(help="The Product: the repository it moves forward, owner/name.")] = "",
    folder: Annotated[Path, typer.Option(help="Where (default: here).")] = Path("."),
    language: Annotated[str, typer.Option(help="The console's language for a browser that chose none: fr or en.")] = "fr",
    dev: Annotated[bool, typer.Option("--dev", help="Pin this checkout by path, with no tag.")] = False,
) -> None:
    """Create an instance: its debussy.toml and a pyproject.toml that pins this Debussy."""
    made = create(folder.resolve(), name, product, dev=dev or None, language=language)
    said(made)
    # to the end: Claude Code reachable, the Director's login set (asked for on a terminal); else the instance is made, and says what is left
    preflight.ensure(Settings.from_env({**wiring.settings().env, "DEBUSSY_INSTANCE": str(made.instance.folder)}))


def create(folder: Path, name: str = "", product: str = "", *, dev: bool | None = None, language: str = "fr") -> Created:
    """A new instance in `folder`, what is missing asked on a terminal (its name, its Product, whether to pin the checkout); the rules are the instance module's.
    `dev`: pin the checkout Debussy runs from rather than its published version (None: asked on a terminal, from a checkout only)."""
    s = wiring.settings()
    if wiring.interactive():
        name = name or typer.prompt("Name of the instance", default=folder.name)
        product = product or typer.prompt("Product, the repository it moves forward (owner/name)")
        if dev is None and s.home is not None:
            dev = typer.confirm(f"Pin this checkout ({s.home}) by path, with no tag?", default=False)
    made = define(folder, name, product, s, dev=bool(dev), language=language)
    return made


def said(made: Created) -> None:
    i = made.instance
    typer.echo(f"instance {i.id} ({i.name}) created in {i.folder}: {', '.join(made.files)}; product {i.product}")
    typer.echo("no board yet (Debussy emits a board's id): once started, make the first with `debussy board create --name <its name>`")


@app.command()
@guarded
def rename(name: Annotated[str, typer.Argument(help="Its new name, as the console shows it.")]) -> None:
    """Give the instance a new name (its `id`, which names its state, stays); `debussy instance restart` for the console to show it."""
    i = wiring.debussy().instance.set_name(name)
    typer.echo(f"instance {i.id} is now named « {i.name} »: `debussy instance restart` for the console to show it")


@app.command()
@guarded
def reload(as_json: Json = False) -> None:
    """Take up what needs no restart (the boards, the agents' files), and say what still does."""
    output(wiring.debussy().instance.reload(), as_json, reloaded)


def reloaded(r: Reloaded) -> str:
    """What a reload did and found, one line each, ending on what still waits for a restart."""
    s = r.synced
    lines = [f"boards: registered {', '.join(s.registered) or '-'}; adopted {', '.join(s.adopted) or '-'}"]
    lines += [f"  {b.id}: {b.state} ({b.why})" for b in r.boards]
    lines += [f"agent {a.id}: {a.state}" + (f" ({a.why})" if a.why else "") for a in r.agents] or ["agents: none declared"]
    shown = "; ".join
    if r.applied:
        lines.append("applied from debussy.toml: " + shown(f"{c.field} {c.running or '-'} -> {c.defined or '-'}" for c in r.applied))
    if r.problem:
        lines.append(f"restart: debussy.toml does not read ({r.problem}); fix it first, the running definition stays")
    elif r.restart:
        lines.append(
            "restart needed for debussy.toml: " + "; ".join(f"{c.field} {c.running or '-'} -> {c.defined or '-'}" for c in r.restart)
        )
    else:
        lines.append("restart: not needed, debussy.toml is the running definition")
    return "\n".join(lines)


@app.command()
@guarded
def orphans(as_json: Json = False) -> None:
    """List the references that lead nowhere: a board of post for a board that is gone, a post, a recruit, the steward or the archivist
    naming an agent nobody declares, a group or the priority naming an absent board, a cast line whose agent is gone. It says, corrects
    nothing, and exits 0 even when it finds some. An extension's own references are not checked: the core names none (ADR 0057)."""
    found = wiring.debussy().instance.orphans()
    if as_json:
        typer.echo(json.dumps([o.model_dump() for o in found], indent=2))
    else:
        typer.echo("\n".join(f'{o.file}  {o.key} = "{o.target}"' for o in found) or "no orphan reference")


@app.command()
@guarded
def restart() -> None:
    """Restart the Debussy that runs for this instance (its gateway and its console), for it to read the definition again."""
    if stack.running(stack.Site.of(wiring.settings())) is None:
        typer.echo("RESTART: debussy is not running here; `debussy start` starts it", err=True)
        raise typer.Exit(1)
    d = wiring.debussy()
    asked = d.instance.restart(caller_of(d))
    typer.echo(f"restart asked at {asked.asked_at}: the gateway and the console come back in a few seconds")
