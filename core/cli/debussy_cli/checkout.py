"""checkout: what acts on the checkout itself rather than on a running Debussy.

    debussy update check   the versions of Debussy published above the one that runs (`debussy.instance`, ADR 0015), or, for a
                           dev instance, the commits of the checkout's branch it does not hold yet; the gateway answers the same
                           (`GET /instance/update`)
    debussy update apply   the code (`git pull --ff-only` in Debussy's checkout), the Python packages (`uv sync` of the project
                           whose environment runs Debussy: the checkout's `core/`, `--locked`, or a dev instance's folder), the
                           console's dependencies and its build. While Debussy is up, it asks the `debussy start` that runs
                           (`<runtime>/UPDATE`, as the console's « Mettre à jour » does): that one stops the gateway and the console,
                           pulls and syncs, and runs again on the new code, which builds the console and migrates the ledger.
    debussy update         short for `debussy update apply`
    debussy test     every check to pass before pushing, in order, the first failure stops the rest: ruff (lint, format),
                     lint-imports, mypy, pytest with its coverage floor, then the console's lint, tests, types and its end-to-end run.

`apply` and `test` print what they run as it runs; a failure exits 1. `update_steps` and `checks` are pure: they say what runs."""

from __future__ import annotations

import sys
from pathlib import Path

import typer

from debussy.instance import UpdateCheck
from debussy_cli import stack, wiring
from debussy_cli.common import Json, caller_of, guarded, output
from debussy_cli.stack import Command, Site


def a_checkout(s: Site, verb: str) -> Path:
    """Debussy's checkout, which `update apply` and `test` act on; an installed Debussy has none (it is updated by its pin)."""
    if s.home is None:
        typer.echo(f"{verb}: this Debussy is installed, not checked out: it has no checkout to act on", err=True)
        raise typer.Exit(1)
    return s.home


def sync_step(s: Site) -> Command:
    """The Python packages of the project whose environment runs Debussy (its `.venv`): the checkout's `core/`, as its lockfile pins
    them, or a dev instance's folder, whose lockfile follows the checkout it pins."""
    project = Path(sys.prefix).parent
    if s.home is not None and project == s.home / "core":
        return Command("sync", ("uv", "sync", "--locked"), project)
    return Command("sync", ("uv", "sync"), project)


def pull_steps(s: Site) -> list[Command]:
    """The code and its packages: what `debussy start` runs before it runs again on the new code."""
    return [Command("pull", ("git", "pull", "--ff-only"), a_checkout(s, "UPDATE")), sync_step(s)]


def update_steps(s: Site) -> list[Command]:
    return [*pull_steps(s), stack.install_step(s), stack.build_step(s)]


def checks(s: Site) -> list[Command]:
    core, console = a_checkout(s, "TEST") / "core", s.console_dir
    first = [] if (console / "node_modules").is_dir() else [stack.install_step(s)]
    return [
        *first,
        Command("ruff", ("uv", "run", "ruff", "check"), core),
        Command("format", ("uv", "run", "ruff", "format", "--check"), core),
        Command("imports", ("uv", "run", "lint-imports"), core),
        Command("mypy", ("uv", "run", "mypy"), core),
        Command("pytest", ("uv", "run", "pytest", "--cov"), core),
        Command("lint", ("pnpm", "lint"), console),
        Command("test", ("pnpm", "test"), console),
        Command("typecheck", ("pnpm", "typecheck"), console),  # generates the gateway's types first
        Command("e2e", ("pnpm", "e2e"), console),
    ]


update_app = typer.Typer(
    help="Debussy's updates: check (the versions published above the running one), apply (this checkout brought up to date).",
    invoke_without_command=True,
)


@update_app.callback()
def update(ctx: typer.Context) -> None:
    """Debussy's updates; alone, `apply`."""
    if ctx.invoked_subcommand is None:
        apply()


@update_app.command()
@guarded
def check(as_json: Json = False) -> None:
    """The versions of Debussy published above the one that runs."""
    output(wiring.debussy().instance.check(), as_json, said)


def said(c: UpdateCheck) -> str:
    unit = "commit" if c.by == "commit" else "version"
    if c.latest is None:
        state = "nothing published yet"
    elif c.up_to_date:
        state = f"up to date (latest {c.latest})"
    else:
        state = f"{len(c.behind)} {unit}{'s' if len(c.behind) > 1 else ''} behind: {', '.join(c.behind)} (latest {c.latest})"
    return f"debussy {c.running}" + (" (checkout, dev)" if c.by == "commit" else "") + f"\n{state}\nsource {c.source}"


@update_app.command()
@guarded
def apply() -> None:
    """Bring this checkout up to date: the code, the Python packages, the console's dependencies and its build."""
    s = Site.of(wiring.settings())
    if (pid := stack.running(s)) is not None:
        d = wiring.debussy()
        asked = d.instance.update(caller_of(d))
        typer.echo(f"update asked ({asked.asked_at}): the debussy start that runs (pid {pid}) pulls, syncs and restarts on the new code")
        return
    _run("UPDATE", s, update_steps(s))
    typer.echo("up to date; `debussy start` applies the ledger's migrations")


@guarded
def test() -> None:
    """Run every check to pass before pushing (lint, imports, types, tests, the console's, end to end); the first failure stops."""
    s = Site.of(wiring.settings())
    steps = checks(s)
    _run("TEST", s, steps)
    typer.echo(f"all {len(steps)} checks passed")


def _run(verb: str, s: Site, steps: list[Command]) -> None:
    try:
        wiring.stack(s).run(steps, logged=False)
    except stack.StartError as e:
        typer.echo(f"{verb}: {e}", err=True)
        raise typer.Exit(1) from None
