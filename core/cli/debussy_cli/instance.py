"""instance: the instance Debussy runs for (ADR 0015; `debussy.instance`). Not a brick: `show` and `init` open no ledger.

debussy instance show [--json]   which Debussy runs, the instance (its id, name, version, `dev` for a dev instance, Product, folder,
                                 icon), where its state is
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

app = typer.Typer(help="L'instance pour laquelle Debussy tourne : sa définition (debussy.toml) et les versions.", no_args_is_help=True)


@app.command()
@guarded
def show(as_json: Json = False) -> None:
    """Quel Debussy tourne, pour quelle instance, et où est son état."""
    s = wiring.settings()
    a = about(s.instance)
    i = a.instance
    lines = [f"debussy {a.debussy}"]
    if i is None:
        lines.append("instance - (aucune : pas de debussy.toml d'ici vers le haut, et DEBUSSY_INSTANCE n'est pas défini)")
    else:
        lines += [
            f"instance {i.id} ({i.name}) {i.version}" + (" dev" if i.dev else ""),
            f"product {i.product or '-'}",
            f"dossier {i.folder}",
            f"icône {i.icon or '-'}",
        ]
    lines.append(f"état {s.runtime}")
    output(a, as_json, lambda _: "\n".join(lines))


@app.command()
@guarded
def init(
    name: Annotated[str, typer.Option(help="Son nom, tel que la console le montre (par défaut sur un terminal : le nom du dossier).")] = "",
    product: Annotated[str, typer.Option(help="Le Product : le dépôt qu'elle fait avancer, owner/name.")] = "",
    folder: Annotated[Path, typer.Option(help="Où (par défaut : ici).")] = Path("."),
    dev: Annotated[
        bool,
        typer.Option("--dev", help="Une instance de dev : faire tourner Debussy depuis ce checkout (sans tag ; `git pull` le met à jour)."),
    ] = False,
) -> None:
    """Créer une instance : son debussy.toml, un pyproject.toml qui épingle ce Debussy, et un dépôt git."""
    said(create(folder.resolve(), name, product, dev=dev or None))


def create(folder: Path, name: str = "", product: str = "", *, dev: bool | None = None) -> Created:
    """A new instance in `folder`, what is missing asked on a terminal; refused in Debussy's checkout, which holds no instance.
    `dev`: pin the checkout Debussy runs from rather than its published version (None: asked on a terminal, from a checkout only)."""
    s = wiring.settings()
    if s.home is not None and folder.is_relative_to(s.home.resolve()):
        raise invalid(
            "IN_CHECKOUT", f"{folder} est dans le checkout de Debussy, qui ne tient aucune instance : créez-la dans un dossier à elle"
        )
    if dev and s.home is None:
        raise not_found("NO_CHECKOUT", "ce Debussy est installé, pas tiré d'un checkout : une instance de dev tourne depuis un checkout")
    if wiring.interactive():
        name = name or typer.prompt("Nom de l'instance", default=folder.name)
        product = product or typer.prompt("Product, le dépôt qu'elle fait avancer (owner/name)")
        if dev is None and s.home is not None:
            dev = typer.confirm(
                f"Faire tourner Debussy depuis ce checkout ({s.home}) ? Une instance de dev : `git pull` là-bas la met à jour, sans tag",
                default=False,
            )
    fresh = not entries(folder)
    made = define(folder, name, product, s, dev=bool(dev))
    in_repo = subprocess.run(["git", "-C", str(folder), "rev-parse", "--git-dir"], capture_output=True, check=False).returncode == 0
    ask = f"{folder} contient déjà des fichiers : en faire un dépôt git ?"
    if not in_repo and (fresh or (wiring.interactive() and typer.confirm(ask, default=False))):
        subprocess.run(["git", "init", "-q", str(folder)], check=True)
        made.files.append(".git")
    return made


def entries(folder: Path) -> int:
    """How many entries a folder holds (0 when it does not exist)."""
    return sum(1 for _ in folder.iterdir()) if folder.is_dir() else 0


def said(made: Created) -> None:
    i = made.instance
    typer.echo(f"instance {i.id} ({i.name}) créée dans {i.folder} : {', '.join(made.files)} ; product {i.product}")


@app.command()
@guarded
def restart() -> None:
    """Redémarrer le Debussy qui tourne pour cette instance (sa passerelle et sa console), pour qu'il relise la définition."""
    if stack.running(stack.Site.of(wiring.settings())) is None:
        typer.echo("RESTART: debussy ne tourne pas ici ; `debussy start` le démarre", err=True)
        raise typer.Exit(1)
    d = wiring.debussy()
    asked = d.instance.restart(caller_of(d))
    typer.echo(f"redémarrage demandé à {asked.asked_at} : la passerelle et la console reviennent dans quelques secondes")
