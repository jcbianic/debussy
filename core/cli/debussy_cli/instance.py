"""instance: the instance Debussy runs for (ADR 0015; `debussy.instance`). Not a brick: `show` and `init` open no ledger.

debussy instance show [--json]   which Debussy runs (its version; from a checkout, its commit), the instance (its id, name,
                                 version, `dev` for a dev instance, Product, folder, icon, the shortcuts it chooses), where its
                                 state is
debussy instance init [--name N] [--product OWNER/NAME] [--folder D] [--dev]
    a new instance in D (default: here): its debussy.toml, a pyproject.toml that pins this Debussy (unless one is there): its
    published version, or with --dev (asked on a terminal when Debussy runs from a checkout) the checkout itself, a dev instance
    (`dev = true` in its debussy.toml) that `git pull` there updates, and whose updates are the commits of the checkout's branch; and
    `git init` when D is not in a repository and was new or empty (a folder that holds files: only if a person says yes). What is missing is asked on a terminal; without one it is invalid (2). Never in
    Debussy's checkout (2). `debussy start` offers it where it finds no instance.
debussy instance restart
    ask the `debussy start` that runs to restart (the gateway and the console), for it to read the definition again: 1 when nothing
    runs, 2 while the definition does not read, 3 from a session other than the instance's. What the instance's
    session runs once it has changed `debussy.toml`; the console's page Instance asks it too."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Annotated

import typer

from debussy.instance import Created, about
from debussy.instance import create as define
from debussy.kernel.errors import invalid, not_found
from debussy_cli import stack, wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(help="The instance Debussy runs for: its definition (debussy.toml) and the versions.", no_args_is_help=True)


@app.command()
@guarded
def show(as_json: Json = False) -> None:
    """Which Debussy runs, for which instance, and where its state is."""
    s = wiring.settings()
    a = about(s.instance, s.home)
    i = a.instance
    lines = [f"debussy {a.debussy}" + (f" (commit {a.commit})" if a.commit else "")]
    if i is None:
        lines.append("instance - (none: no debussy.toml from here up, and DEBUSSY_INSTANCE is not set)")
    else:
        lines += [
            f"instance {i.id} ({i.name}) {i.version}" + (" dev" if i.dev else ""),
            f"product {i.product or '-'}",
            f"folder {i.folder}",
            f"icon {i.icon or '-'}",
            "shortcuts " + (", ".join(f"{c}={'|'.join(k) or 'none'}" for c, k in i.shortcuts.items()) or "- (the console's own)"),
        ]
    lines.append(f"state {s.runtime}")
    output(a, as_json, lambda _: "\n".join(lines))


@app.command()
@guarded
def init(
    name: Annotated[str, typer.Option(help="Its name, as the console shows it (default on a terminal: the folder's name).")] = "",
    product: Annotated[str, typer.Option(help="The Product: the repository it moves forward, owner/name.")] = "",
    folder: Annotated[Path, typer.Option(help="Where (default: here).")] = Path("."),
    dev: Annotated[
        bool, typer.Option("--dev", help="A dev instance: run Debussy from this checkout (no tag; `git pull` updates it).")
    ] = False,
) -> None:
    """Create an instance: its debussy.toml, a pyproject.toml that pins this Debussy, and a git repository."""
    said(create(folder.resolve(), name, product, dev=dev or None))


def create(folder: Path, name: str = "", product: str = "", *, dev: bool | None = None) -> Created:
    """A new instance in `folder`, what is missing asked on a terminal; refused in Debussy's checkout, which holds no instance.
    `dev`: pin the checkout Debussy runs from rather than its published version (None: asked on a terminal, from a checkout only)."""
    s = wiring.settings()
    if s.home is not None and folder.is_relative_to(s.home.resolve()):
        raise invalid("IN_CHECKOUT", f"{folder} is in Debussy's checkout, which holds no instance: create it in a folder of its own")
    if dev and s.home is None:
        raise not_found("NO_CHECKOUT", "this Debussy is installed, not checked out: a dev instance runs from a checkout")
    if wiring.interactive():
        name = name or typer.prompt("Name of the instance", default=folder.name)
        product = product or typer.prompt("Product, the repository it moves forward (owner/name)")
        if dev is None and s.home is not None:
            dev = typer.confirm(
                f"Run Debussy from this checkout ({s.home})? A dev instance: `git pull` there updates it, no tag", default=False
            )
    fresh = not entries(folder)
    made = define(folder, name, product, s, dev=bool(dev))
    in_repo = subprocess.run(["git", "-C", str(folder), "rev-parse", "--git-dir"], capture_output=True, check=False).returncode == 0
    ask = f"{folder} holds files already: make it a git repository?"
    if not in_repo and (fresh or (wiring.interactive() and typer.confirm(ask, default=False))):
        subprocess.run(["git", "init", "-q", str(folder)], check=True)
        made.files.append(".git")
    return made


def entries(folder: Path) -> int:
    """How many entries a folder holds (0 when it does not exist)."""
    return sum(1 for _ in folder.iterdir()) if folder.is_dir() else 0


def said(made: Created) -> None:
    i = made.instance
    typer.echo(f"instance {i.id} ({i.name}) created in {i.folder}: {', '.join(made.files)}; product {i.product}")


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
