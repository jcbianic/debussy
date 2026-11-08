"""checkout: what acts on the checkout itself rather than on a running Debussy.

    debussy update   the code (`git pull --ff-only`), the Python packages (`uv sync --locked`), the console's dependencies and its
                     build; refused while Debussy is up. The next `debussy start` applies the ledger's new migrations.
    debussy test     every check to pass before pushing, in order, the first failure stops the rest: ruff (lint, format),
                     lint-imports, mypy, pytest with its coverage floor, then the console's lint, tests, types and its end-to-end run.

Both print what they run as it runs; a failure exits 1. `update_steps` and `checks` are pure: they say what runs."""

from __future__ import annotations

import typer

from debussy_cli import stack, wiring
from debussy_cli.common import guarded
from debussy_cli.stack import Command, Site


def update_steps(s: Site) -> list[Command]:
    return [
        Command("pull", ("git", "pull", "--ff-only"), s.home),
        Command("sync", ("uv", "sync", "--locked"), s.home / "core"),
        stack.install_step(s),
        stack.build_step(s),
    ]


def checks(s: Site) -> list[Command]:
    core, console = s.home / "core", s.console_dir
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
        Command("typecheck", ("pnpm", "exec", "nuxt", "typecheck"), console),
        Command("e2e", ("pnpm", "e2e"), console),
    ]


@guarded
def update() -> None:
    """Bring this checkout up to date: the code, the Python packages, the console's dependencies and its build."""
    s = Site.of(wiring.settings())
    if (pid := stack.running(s)) is not None:
        typer.echo(f"UPDATE: debussy is up (pid {pid}); `debussy stop` first", err=True)
        raise typer.Exit(1)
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
