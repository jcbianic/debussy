"""start: `debussy start`, one command for everything.

    debussy start [--dev] [--build] [--no-console] [--init-only] [--gateway-port P] [--console-port P]

It creates the ledger and applies its missing migrations, installs and builds the console when needed, starts the gateway
and the console, waits until both answer, runs until Ctrl-C, then stops them; if one dies, it stops the other and exits 1.
--init-only stops after the ledger. What runs is said by `stack.py`."""

from __future__ import annotations

from dataclasses import replace
from typing import Annotated

import typer

from debussy.build import init_ledger
from debussy_cli import stack, wiring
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
    """Start everything: the ledger and its migrations, then the gateway and the console, until Ctrl-C."""
    settings = wiring.settings()
    s = stack.Site.of(settings)
    if gateway_port is not None:
        s = replace(s, gateway_port=gateway_port)
    if console_port is not None:
        s = replace(s, console_port=console_port)
    ledger = init_ledger(settings)
    typer.echo(f"ledger {ledger.path} v{ledger.version} ({ledger.what})")
    if init_only:
        return
    st = wiring.stack(s)
    try:
        if not no_console:
            st.prepare(stack.prepare_steps(s, dev=dev, build=rebuild))
        st.up(stack.commands(s, dev=dev, console=not no_console))
    except stack.StartError as e:
        typer.echo(f"START: {e}", err=True)
        raise typer.Exit(1) from None
    typer.echo(f"debussy is up: gateway {s.gateway_url}" + ("" if no_console else f", console {s.console_url}") + "  (Ctrl-C to stop)")
    try:
        died = st.wait()
    finally:
        st.down()
    if died:
        typer.echo(f"START: {died} stopped; everything is stopped (logs in {s.logs})", err=True)
        raise typer.Exit(1)
    typer.echo("stopped")
