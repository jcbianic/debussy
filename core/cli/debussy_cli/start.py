"""start: `debussy start`, one command for everything, and `debussy stop`, its Ctrl-C from another terminal.

    debussy start [--dev] [--build] [--no-console] [--init-only] [--gateway-port P] [--console-port P]
    debussy stop

`start` creates the ledger and applies its missing migrations, installs and builds the console when needed, starts the gateway
and the console, waits until both answer, runs until Ctrl-C (or `debussy stop`), then stops them; if one dies, it stops the other
and exits 1. It starts for an instance: where it finds none, it offers to create one here (`debussy instance init`), on a terminal
only, and never in Debussy's checkout; in a folder that holds files, the answer it assumes is no. It says first which Debussy runs,
for which instance. --init-only stops after the ledger. An installed Debussy builds its console in the instance's
state (`stack.stage_console`). A second `start` on the same runtime is refused. What runs is said by `stack.py`."""

from __future__ import annotations

import signal
from dataclasses import replace
from pathlib import Path
from types import FrameType
from typing import Annotated

import typer

from debussy.build import init_ledger
from debussy.kernel.instance import debussy_version
from debussy.kernel.settings import Settings
from debussy_cli import instance, stack, wiring
from debussy_cli.common import guarded


@guarded
def start(
    dev: Annotated[bool, typer.Option("--dev", help="Run the console in dev mode (hot reload) instead of its build.")] = False,
    rebuild: Annotated[bool, typer.Option("--build", help="Build the console even if a build for this gateway address exists.")] = False,
    no_console: Annotated[bool, typer.Option("--no-console", help="The gateway only.")] = False,
    init_only: Annotated[bool, typer.Option("--init-only", help="Create the ledger, apply its migrations, and stop.")] = False,
    gateway_port: Annotated[int | None, typer.Option(help="The gateway's port (default: DEBUSSY_GATEWAY_PORT, 3151).")] = None,
    console_port: Annotated[int | None, typer.Option(help="The console's port (default: DEBUSSY_CONSOLE_PORT, 3150).")] = None,
) -> None:
    """Start everything: the ledger and its migrations, then the gateway and the console, until Ctrl-C or `debussy stop`."""
    settings = wiring.settings()
    if settings.instance is None:
        settings = _an_instance(settings)
    s = stack.Site.of(settings)
    if gateway_port is not None:
        s = replace(s, gateway_port=gateway_port)
    if console_port is not None:
        s = replace(s, console_port=console_port)
    if (pid := stack.running(s)) is not None:
        typer.echo(f"START: debussy is already up (pid {pid}); `debussy stop` stops it", err=True)
        raise typer.Exit(1)
    i = settings.instance
    runs = f"debussy {debussy_version()}" + (f" (checkout {settings.home})" if settings.home else "")
    typer.echo(f"{runs} for {i.id} ({i.folder})" if i else runs)
    ledger = init_ledger(settings)
    typer.echo(f"ledger {ledger.path} v{ledger.version} ({ledger.what})")
    if init_only:
        return
    previous = signal.signal(signal.SIGTERM, _as_ctrl_c)  # `debussy stop` (and systemd) stop it as Ctrl-C does
    try:
        _serve(s, wiring.stack(s), dev=dev, rebuild=rebuild, console=not no_console)
    finally:
        signal.signal(signal.SIGTERM, previous)


def _an_instance(settings: Settings) -> Settings:
    """Debussy starts for an instance: where none is found, a person is offered to create one here; without a terminal, or in
    Debussy's checkout (which holds none), it does not start (1)."""
    here = Path.cwd().resolve()
    if not wiring.interactive():
        typer.echo(
            f"START: no instance in {here} (no debussy.toml from here up, DEBUSSY_INSTANCE not set): start in an instance's folder, or create one with `debussy instance init`",
            err=True,
        )
        raise typer.Exit(1)
    if settings.home is not None and here.is_relative_to(settings.home.resolve()):
        typer.echo(
            "START: no instance here, and Debussy's checkout holds none: `debussy instance init --folder <a folder of its own>`, then start there",
            err=True,
        )
        raise typer.Exit(1)
    n = instance.entries(here)
    ask = (
        f"No instance in {here}, which holds {n} entries already. Create one here anyway?"
        if n
        else f"No instance in {here}. Create one here?"
    )
    if not typer.confirm(ask, default=not n):
        raise typer.Exit(1)
    made = instance.create(here)
    instance.said(made)
    return Settings.from_env({**settings.env, "DEBUSSY_INSTANCE": str(made.instance.folder)}, cwd=here)


def _serve(s: stack.Site, st: stack.Stack, *, dev: bool, rebuild: bool, console: bool) -> None:
    try:
        if console:
            if dev and s.home is None:
                raise stack.StartError("--dev runs the console from Debussy's checkout, and this Debussy is installed")
            if stack.stage_console(s):
                typer.echo(f"console: the sources of debussy {debussy_version()} laid out in {s.console_dir}")
            st.run(stack.prepare_steps(s, dev=dev, build=rebuild))
        st.up(stack.commands(s, dev=dev, console=console))
    except stack.StartError as e:
        typer.echo(f"START: {e}", err=True)
        raise typer.Exit(1) from None
    stack.mark_up(s)
    typer.echo(f"debussy is up: gateway {s.gateway_url}" + (f", console {s.console_url}" if console else "") + "  (Ctrl-C to stop)")
    try:
        died = st.wait()
    finally:
        st.down()
        stack.mark_down(s)
    if died:
        typer.echo(f"START: {died} stopped; everything is stopped (logs in {s.logs})", err=True)
        raise typer.Exit(1)
    typer.echo("stopped")


def _as_ctrl_c(signum: int, frame: FrameType | None) -> None:
    raise KeyboardInterrupt


@guarded
def stop() -> None:
    """Stop the `debussy start` that is up, as Ctrl-C would: the gateway and the console with it. Nothing up is not an error."""
    s = stack.Site.of(wiring.settings())
    try:
        pid = stack.stop(s)
    except stack.StartError as e:
        typer.echo(f"STOP: {e}", err=True)
        raise typer.Exit(1) from None
    typer.echo("debussy is not running" if pid is None else f"stopped (pid {pid})")
