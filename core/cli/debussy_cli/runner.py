"""runner: the machine of a Director that works for a Hub, `debussy runner` (ADR 0106, card 300). The module Runners in the CLI.

debussy runner join URL [--folder F] [--fingerprint SHA256] [--login L] [--name N]
    this folder joins the Hub whose door is at URL (`https://host:port`, `[runners] listen`). The door's certificate is self-signed: its
    fingerprint is pinned here, offered to a person who confirms it, or given by `--fingerprint` (required outside a terminal, 2 otherwise).
    The Director's login and password open the door; `<folder>/runner.toml` (0600) keeps the url, the id, the token and the fingerprint.
    A second join from the same folder renews the token and keeps the runner's id.
debussy runner serve [--folder F] [--once]
    this folder takes the Hub's orders, one at a time and each once, and runs them here, until Ctrl-C; `--once` makes a single turn
debussy runner list [--json]
    on the Hub: each runner, its Director, its last beat, its protocol and why work may not go there, and the door's fingerprint

The folder defaults to `.debussy-runner` where the command is run."""

from __future__ import annotations

import os
import socket
import time
import tomllib
from pathlib import Path
from typing import Annotated, Any

import typer

from debussy.kernel.errors import DomainError, invalid, not_found
from debussy.kernel.work import Work
from debussy.runners import HubHttp, RunnerView
from debussy_cli import wiring
from debussy_cli.common import Json, guarded

app = typer.Typer(help="This machine as a runner of a Hub: join it, serve its orders; on the Hub, list the runners.", no_args_is_help=True)

Folder = Annotated[Path, typer.Option("--folder", help="Where this runner keeps its token and its work (default: ./.debussy-runner).")]
FOLDER = Path(".debussy-runner")
FILE = "runner.toml"
PAUSE = 1.0  # seconds between two turns of `serve`


def _read(folder: Path, *, needed: bool = True) -> dict[str, Any]:
    try:
        return tomllib.loads((folder / FILE).read_text())
    except OSError:
        if not needed:
            return {}
        raise not_found("RUNNER", f"{folder / FILE} n'existe pas : `debussy runner join <url>` d'abord") from None


def _write(folder: Path, url: str, id: str, token: str, fingerprint: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / FILE
    path.touch(mode=0o600)
    path.chmod(0o600)  # before the token is written, never after
    path.write_text(f'url = "{url}"\nid = "{id}"\ntoken = "{token}"\nfingerprint = "{fingerprint}"\n')


@app.command()
@guarded
def join(
    url: Annotated[str, typer.Argument(help="The Hub's door of the runners: https://host:port.")],
    folder: Folder = FOLDER,
    fingerprint: Annotated[
        str, typer.Option("--fingerprint", help="The sha256 of the door's certificate, as `debussy start` says it.")
    ] = "",
    login: Annotated[str, typer.Option("--login", help="The Director's login (asked when missing).")] = "",
    name: Annotated[str, typer.Option("--name", help="The runner's name (default: this machine's).")] = "",
) -> None:
    """Join a Hub: pin its door's fingerprint, open it with the Director's login and password, keep the token in the folder."""
    if not fingerprint:
        if not wiring.interactive():
            raise invalid(
                "FINGERPRINT", "hors d'un terminal, l'empreinte de la porte se donne par --fingerprint (celle que `debussy start` affiche)"
            )
        shown = HubHttp.fingerprint_of(url)
        typer.echo(f"the door at {url} shows the fingerprint {shown}")
        if not typer.confirm("Is it the one the Hub says?"):
            raise invalid("FINGERPRINT", "empreinte non confirmée : rien n'a été envoyé")
        fingerprint = shown
    login = login or typer.prompt("Login")
    password = typer.prompt("Password", hide_input=True)
    before = _read(folder, needed=False)
    joined = HubHttp.join(
        url,
        fingerprint,
        login=login,
        password=password,
        name=name or socket.gethostname().split(".")[0],
        id=str(before.get("id", "")),
        token=str(before.get("token", "")),
    )
    _write(folder, url, joined.id, joined.token, fingerprint.lower())
    typer.echo(f"joined {url} as runner {joined.id}; `debussy runner serve --folder {folder}` takes its orders")


@app.command("serve")
@guarded
def serve_(
    folder: Folder = FOLDER,
    once: Annotated[bool, typer.Option("--once", help="Take what waits once, then stop.")] = False,
) -> None:
    """Take the Hub's orders and run them here, until Ctrl-C."""
    import debussy.runners  # the function `serve` and the file `serve.py` share a name: reached by attribute, never imported as a file
    import debussy.session
    import debussy.worksite
    from debussy.runners import Performer

    kept = _read(folder)
    hub = HubHttp(str(kept["url"]), str(kept["fingerprint"]), str(kept["id"]), str(kept["token"]))
    work = Work.pinned(str(kept["url"]), str(kept["fingerprint"]))  # its runs reach the Hub's door by a launcher that pins it
    runtime = folder / "runs"  # the root `runtime:` of the keys, for the runs and the chantier alike
    performers: dict[str, Performer] = {
        "run": debussy.session.performer(runtime, os.environ, work),
        "site": debussy.worksite.SitePerformer(runtime),
    }
    turn = debussy.runners.serve(hub, performers, folder)
    try:
        while True:
            try:
                turn.turn()
            except (DomainError, OSError) as e:  # a cut link or a refusal is for the next turn to go past, not for the loop to die of
                if once:
                    raise
                typer.echo(f"turn failed: {getattr(e, 'why', e)}", err=True)
            if once:
                return
            time.sleep(PAUSE)
    except KeyboardInterrupt:
        typer.echo("stopped")


def _row(r: RunnerView) -> str:
    return f"{r.name or 'hub':<16} {r.director or '-':<12} beat {r.seen_at or '-':<21} protocol {r.protocol}  {r.absent or 'ready'}"


@app.command("list")
@guarded
def list_(as_json: Json = False) -> None:
    """The runners of this Hub: name, Director, last beat, protocol, why work may not go there; the door's fingerprint under them."""
    from debussy_cli import stack

    debussy = wiring.debussy()
    rows = debussy.runners.list()
    if as_json:
        typer.echo("[" + ",".join(r.model_dump_json() for r in rows) + "]")
        return
    for r in rows:
        typer.echo(_row(r))
    if (debussy.settings.runtime / stack.TLS / "cert.pem").is_file():
        typer.echo(f"door fingerprint {stack.certificate(debussy.settings.runtime)}")
