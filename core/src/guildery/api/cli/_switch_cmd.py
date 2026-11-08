"""`debussy switch …`: the Director's settings an agent may read, and he may turn (`guildery.service.improve_where`).

  improve-where [--set local|cloud]   where a new improve-* runs: on this machine, or in Claude Code's cloud (its tests then run in the
                                      session's VM; bin/land stays here). Without --set: the value in force. One setting
                                      (operating/workers.json improve_where): `local` is the way back; sessions already started stay
                                      where they are. 2 for another value, 3 for a supervisor's session.
"""
from __future__ import annotations

from typing import Annotated

import typer

from guildery.service import improve_where as where

from ._root import CliError, ctx_of, guard

switch = typer.Typer(help="Where things run: the settings the Director turns.", no_args_is_help=True)

NOT_A_SUPERVISOR_S = ("improve-where",)   # as `bin/guildery improve-where` (switches.NOT_A_SUPERVISOR_S)


@switch.command(name="improve-where")
def improve_where(
    ctx: typer.Context,
    set_: Annotated[str, typer.Option("--set", help="local | cloud: where a new improve-* runs. Omit to read the value in force.")] = "",
) -> None:
    """Where a new improve-* runs, `local` or `cloud`; prints the value in force (after --set, the new one)."""
    c = ctx_of(ctx)
    guard(c, "improve-where", "debussy switch improve-where", NOT_A_SUPERVISOR_S)
    try:
        c.out.write(where.for_tree(c.home, c.environ, set_) + "\n")
    except ValueError as e:
        raise CliError(str(e), 2) from None
