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
debussy instance init [--name N] [--product OWNER/NAME] [--folder D] [--language fr|en] [--dev] [--library|--no-library]
    a new instance in D (default: here): its debussy.toml (`language`, the console's for a browser that chose none: fr by default, 2 for another), a pyproject.toml that pins this Debussy (unless one is there): its
    published version, or with --dev (asked on a terminal when Debussy runs from a checkout) the checkout itself, pinned by path,
    with no tag. It writes files, and the default library's copy, steward, persona and cast line; it never migrates the ledger. Making D a git repository is yours. What is missing is asked on a
    terminal (the name, the Product, the language, then a confirmation: plug the default library and pull its instance steward, yes
    unless `--no-library`); without one it is invalid (2). Never in
    Debussy's checkout (2). `debussy start` offers it where it finds no instance. The last line it says gives the console's address
    and `debussy instance setup` (ADR 0117 D2)
debussy instance rename NAME
    the instance's new name, the label the console shows, written in `debussy.toml` (comments kept); its `id`, which names its state, stays.
    The console reads it again at `debussy instance restart`
debussy instance agents list|pull|diff|check
    the agent templates Debussy carries and the instance pulls into its agents/ (instance_agents.py)
    the avatars a plugged library offers, pulled into its avatars/ (instance_avatars.py)
debussy instance personas list|pull|upgrade|keep
    the personas a plugged library offers, pulled with their avatar, replaced or kept when their source moved; `cast.toml` is never touched
    (instance_personas.py)
debussy instance setup [--json] [--equip]
    where the instance stands in its setup (ADR 0117): the seven steps (product, library, steward, proposal, board, agents, card), `[x]` or `[ ]`,
    each with its proof, then the next one and the console's address; it changes nothing and exits 0, but with `--equip`, which first does what
    `init` does of the default library (its copy, the steward, its persona, the cast's line: each step skipped when done), for a library
    that did not answer; the Director's alone (3)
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
debussy instance align [--json]
    the instance's root brought up to its remote, then what it says taken up (ADR 0064 D5, card 331): refused (3, `ALIGN_BLOCKED`, each cause
    named) when the root is not on the default branch, holds a commit the remote lacks, a tracked file modified or an untracked file in
    `boards/`, `agents/` or a `*.toml` of the root; else fetched and fast-forwarded, never merged. Then what `reload` does and says; the files
    that do not read are named with why, left as they were (2). When the pin moved: with a `debussy start` that runs, the update is asked of
    it and followed to `switching` (the switch runs the gateway again, so never beyond), exit 1 if a step fails; with none, the ledger is kept
    and the packages synced here. Open to the Director and to a session (the lander)
debussy instance publish [--json]
    what waits in the draft (the instance's boards, written by the Director, a session or the engine: one commit a gesture, `instance show` says
    how many wait) published (ADR 0063 D3 amended, card 331): pushed, opened as a pull request (the open one is taken up), merged as a squash,
    then the root aligned as `align` does. The Director's alone (3). Refused (3): `NOTHING_TO_PUBLISH`, `NO_DRAFT` (the instance keeps none:
    its definition is written in place), `CONFLICT` (the draft stays, its resolution is an agent's work), `DRAFT_BUSY`; the merge is kept when
    the alignment is refused after it
debussy instance restart
    ask the `debussy start` that runs to restart (the gateway and the console), for it to read the definition again: 1 when nothing
    runs, 2 while the definition does not read, 3 from a session other than the instance's. What the instance's
    session runs once it has changed `debussy.toml`; the console's page Instance asks it too."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from time import monotonic, sleep
from typing import TYPE_CHECKING, Annotated, Literal

import typer

from debussy.instance import (
    DEFAULT_LIBRARY,
    Aligned,
    Created,
    CurtainView,
    Equipped,
    InstanceRepository,
    Reloaded,
    Setup,
    Shortcuts,
    chosen_shortcuts,
)
from debussy.instance import create as define
from debussy.kernel.settings import Settings
from debussy_cli import checkout, instance_agents, instance_avatars, instance_personas, preflight, stack, wiring
from debussy_cli.common import Json, caller_of, guarded, output
from debussy_cli.instance_agents import commands

if TYPE_CHECKING:
    from debussy.build import Debussy

app = typer.Typer(help="The instance Debussy runs for: its definition (debussy.toml) and the versions.", no_args_is_help=True)
app.add_typer(instance_agents.app, name="agents")
app.add_typer(instance_avatars.app, name="avatars")
app.add_typer(instance_personas.app, name="personas")


@app.command()
@guarded
def show(as_json: Json = False) -> None:
    """Which Debussy runs, for which instance, in which mode, and where its state is."""
    s = wiring.settings()
    d = wiring.debussy(s)
    a = d.instance.about()
    i = a.instance
    lines = [f"debussy {a.debussy}" + (f" (commit {a.commit})" if a.commit else "")]
    if i is None:
        lines.append("instance - (none: no debussy.toml from here up, and DEBUSSY_INSTANCE is not set)")
    else:
        lines += [
            f"instance {i.id} ({i.name}) {i.version}",
            f"product {i.product or '-'}",
            f"folder {i.folder}",
            *([] if as_json else [_repository(d.instance.repository())]),  # --json is About: it starts no git
            f"icon {i.icon or '-'}",
            f"language {i.language}",
            _shortcuts(chosen_shortcuts(i)),
        ]
    if discordant := d.runtime.about().discordant:
        lines.append(f"discordant {', '.join(discordant)} (not on the tag of debussy-cli: `debussy update apply` moves them together)")
    if (waiting := d.instance.draft()).armed:
        lines.append(f"draft {waiting.count} waiting" + (": " + "; ".join(waiting.subjects) if waiting.subjects else ""))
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
    language: Annotated[str, typer.Option(help="The console's language for a browser that chose none: fr (default) or en.")] = "",
    dev: Annotated[bool, typer.Option("--dev", help="Pin this checkout by path, with no tag.")] = False,
    library: Annotated[
        bool | None,
        typer.Option(
            "--library/--no-library", help=f"Plug {DEFAULT_LIBRARY} and pull its instance steward (asked on a terminal, yes by default)."
        ),
    ] = None,
) -> None:
    """Create an instance: its debussy.toml, a pyproject.toml that pins this Debussy, and the default library with its steward."""
    made = create(folder.resolve(), name, product, dev=dev or None, language=language, library=library)
    s = Settings.from_env({**wiring.settings().env, "DEBUSSY_INSTANCE": str(made.instance.folder)})
    try:
        # to the end: Claude Code reachable, the Director's login set (asked for on a terminal); else the instance is made, and says what is left
        preflight.ensure(s)
    finally:
        typer.echo(f"next: `debussy start`, then open {stack.Site.of(s).console_url}; `debussy instance setup` says what is left")


def create(
    folder: Path, name: str = "", product: str = "", *, dev: bool | None = None, language: str = "", library: bool | None = None
) -> Created:
    """A new instance in `folder`, what is missing asked on a terminal (its name, its Product, its language, whether to pin the checkout, whether to
    plug the default library in); the rules are the instance module's. It is said, then equipped when the library is plugged (`equip`).
    `dev`: pin the checkout Debussy runs from rather than its published version (None: asked on a terminal, from a checkout only).
    `library`: None asks on a terminal, and is yes elsewhere."""
    s = wiring.settings()
    if wiring.interactive():
        name = name or typer.prompt("Name of the instance", default=folder.name)
        product = product or typer.prompt("Product, the repository it moves forward (owner/name)")
        language = language or typer.prompt("Language of the console (fr or en)", default="fr")
        if dev is None and s.home is not None:
            dev = typer.confirm(f"Pin this checkout ({s.home}) by path, with no tag?", default=False)
        if library is None:
            library = typer.confirm(f"Plug {DEFAULT_LIBRARY} and pull its instance steward?", default=True)
    plug = library is not False
    made = define(folder, name, product, s, dev=bool(dev), language=language or "fr", library=plug)
    said(made)
    if plug:
        equip(Settings.from_env({**s.env, "DEBUSSY_INSTANCE": str(made.instance.folder)}))
    return made


def said(made: Created) -> None:
    i = made.instance
    typer.echo(f"instance {i.id} ({i.name}) created in {i.folder}: {', '.join(made.files)}; product {i.product}")


def equipped(s: Settings) -> Equipped:
    """What the default library gives the instance `s` names (`Keeper.equip`), on the registry as any opener finds it: it is never migrated nor
    claimed here (only `debussy start` does), and a ledger behind this code is refused as everywhere."""
    d = wiring.debussy(s)
    d.assignments.cited(commands())  # what the CLI has: the agent's screen checks the commands it cites against it
    return d.instance.equip(caller_of(d))


def equip(s: Settings) -> None:
    """Equip the instance and say it: the steps done, or the one left and why (the init goes on, `debussy instance setup --equip` does the rest)."""
    got = equipped(s)
    if got.left:
        typer.echo(f"equip: {got.left} left ({got.why}); `debussy instance setup --equip` does it again")
    else:
        typer.echo(f"equipped: {', '.join(got.done)}")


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


WAIT = 900.0  # the most seconds `align` follows an update it asked: preparing it builds the next console aside, which takes minutes
POLL = 2.0


@app.command()
@guarded
def align(as_json: Json = False) -> None:
    """Bring the instance's root up to its remote (a fast-forward alone), then take up what it says: the definition reloaded, or the pin followed."""
    s = wiring.settings()
    d = wiring.debussy(s)
    done = d.instance.align(caller_of(d), follower(d, stack.Site.of(s)))
    output(done, as_json, aligned)
    if done.invalid:
        raise typer.Exit(2)


def follower(d: Debussy, site: stack.Site) -> Callable[[str], Literal["asked", "moved"]]:
    """What an alignment does for a pin that moved: asks the `debussy start` that runs for the update and follows it to the switch, or
    keeps the ledger and syncs the packages here."""

    def follow(version: str) -> Literal["asked", "moved"]:
        if stack.running(site) is not None:  # the loop of the `debussy start` that runs takes the update, as for the console's button
            d.runtime.update(version, agreed=True)
            _follow_to_the_switch(d)
            return "asked"
        try:
            d.runtime.follow(lambda: checkout._run("ALIGN", site, [checkout.sync_step(site)]))
        except typer.Exit:  # the pin is the merge's and stays: Debussy keeps its version
            typer.echo(
                f"ALIGN: the pull request is merged and the root aligned, but the packages did not sync; {checkout.way_out()}", err=True
            )
            raise
        return "moved"

    return follow


@app.command()
@guarded
def publish(as_json: Json = False) -> None:
    """Publish what waits in the draft: pushed, opened as a pull request, merged as a squash, then the root aligned (as `align` does)."""
    s = wiring.settings()
    d = wiring.debussy(s)
    done = d.instance.publish(caller_of(d), follower(d, stack.Site.of(s)))
    output(done, as_json, lambda p: f"published {p.title}: {p.url}\n{aligned(p.aligned)}")
    if done.aligned.invalid:
        raise typer.Exit(2)


def _follow_to_the_switch(d) -> None:  # type: ignore[no-untyped-def]
    """The update asked, followed to `switching` and no further: the switch runs the gateway again, and an answer after it would be lost
    (a lander's `/cli`). A step that fails, or too long a wait, is exit 1."""
    deadline = monotonic() + WAIT
    while True:
        phase = d.runtime.phase()
        if phase.state == "failed" or phase.why:  # a step failed: the cycle stays going until the start that runs settles it
            typer.echo(f"ALIGN: the update to {phase.target} failed: {phase.why}; {checkout.way_out()}", err=True)
            raise typer.Exit(1)
        if phase.stage == "switching" or phase.state == "done":
            return
        if monotonic() > deadline:
            typer.echo(
                f"ALIGN: the update to {phase.target} is still {phase.stage or phase.state} after {WAIT:.0f} s: it goes on, look at `debussy instance show`",
                err=True,
            )
            raise typer.Exit(1)
        sleep(POLL)


def aligned(a: Aligned) -> str:
    """What an alignment did, one line each."""
    lines = [
        f"root already on {a.end[:9]}, the remote's"
        if a.start == a.end
        else f"root {a.start[:9]} -> {a.end[:9]}: {len(a.changed)} file(s) changed"
    ]
    lines += [f"untracked, not the definition's: {f}" for f in a.left]
    if a.following:
        lines.append(
            f"pin of debussy {a.pin_before or '-'} -> {a.pin_after}: "
            + (
                "update asked of the debussy start that runs, followed to switching (it switches and restarts on the new version)"
                if a.following == "asked"
                else "ledger kept, packages synced; `debussy start` builds its console"
            )
        )
    if a.reloaded is not None:
        lines.append(reloaded(a.reloaded))
    lines += [f"invalid, left as it was: {f}" for f in a.invalid]
    return "\n".join(lines)


@app.command()
@guarded
def setup(
    as_json: Json = False,
    equip_: Annotated[bool, typer.Option("--equip", help="First do what `init` does of the default library, again.")] = False,
) -> None:
    """Where the instance stands in its setup: seven steps, each with its proof, the next one and the console's address. It says and exits 0
    whatever it finds, and changes nothing but with `--equip` (the default library's steps again, ADR 0117)."""
    s = wiring.settings()
    if equip_:
        equip(s)
    found = wiring.debussy().instance.setup()
    url = stack.Site.of(s).console_url

    def say(v: Setup) -> str:
        rows = [f"[{'x' if x.done else ' '}] {x.id:<9} {x.detail}".rstrip() for x in v.steps]
        return "\n".join([*rows, f"next {v.next or '-'}", f"console {url}"])

    output(found, as_json, say)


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
