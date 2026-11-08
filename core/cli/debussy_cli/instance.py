"""instance: the instance Debussy runs for (ADR 0015; `debussy.kernel.instance`). Not a brick: it reads or writes the definition, opens
no ledger.

    debussy instance show [--json]   which Debussy runs, the instance (its id, name, version, Product, folder, icon), where its state is
    debussy instance init [--name N] [--product OWNER/NAME] [--folder D]
        a new instance in D (default: here): its debussy.toml, a pyproject.toml that pins this Debussy (unless one is there), and
        `git init` when D is not in a repository and was new or empty (a folder that holds files: only if a person says yes). What is missing is asked on a terminal; without one it is invalid (2). Never in
        Debussy's checkout (2). `debussy start` offers it where it finds no instance."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Annotated

import typer

from debussy import update
from debussy.kernel.errors import invalid
from debussy.kernel.instance import Created, about
from debussy.kernel.instance import init as define
from debussy_cli import wiring
from debussy_cli.common import Json, guarded, output

app = typer.Typer(help="The instance Debussy runs for: its definition (debussy.toml) and the versions.", no_args_is_help=True)


@app.command()
@guarded
def show(as_json: Json = False) -> None:
    """Which Debussy runs, for which instance, and where its state is."""
    s = wiring.settings()
    a = about(s.instance)
    i = a.instance
    lines = [f"debussy {a.debussy}"]
    if i is None:
        lines.append("instance - (none: no debussy.toml from here up, and DEBUSSY_INSTANCE is not set)")
    else:
        lines += [f"instance {i.id} ({i.name}) {i.version}", f"product {i.product or '-'}", f"folder {i.folder}", f"icon {i.icon or '-'}"]
    lines.append(f"state {s.runtime}")
    output(a, as_json, lambda _: "\n".join(lines))


@app.command()
@guarded
def init(
    name: Annotated[str, typer.Option(help="Its name, as the console shows it (default on a terminal: the folder's name).")] = "",
    product: Annotated[str, typer.Option(help="The Product: the repository it moves forward, owner/name.")] = "",
    folder: Annotated[Path, typer.Option(help="Where (default: here).")] = Path("."),
) -> None:
    """Create an instance: its debussy.toml, a pyproject.toml that pins this Debussy, and a git repository."""
    said(create(folder.resolve(), name, product))


def create(folder: Path, name: str = "", product: str = "") -> Created:
    """A new instance in `folder`, what is missing asked on a terminal; refused in Debussy's checkout, which holds no instance."""
    s = wiring.settings()
    if s.home is not None and folder.is_relative_to(s.home.resolve()):
        raise invalid("IN_CHECKOUT", f"{folder} is in Debussy's checkout, which holds no instance: create it in a folder of its own")
    if wiring.interactive():
        name = name or typer.prompt("Name of the instance", default=folder.name)
        product = product or typer.prompt("Product, the repository it moves forward (owner/name)")
    u, fresh = update.wire(s), not entries(folder)
    made = define(folder, name, product, debussy=u.running, upstream=u.source)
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
