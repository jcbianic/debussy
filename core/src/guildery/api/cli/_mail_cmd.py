"""`debussy mail …`: a message from one agent to another (`guildery.service.mail.Mail`). This module only parses and prints.

  send --to AGENT [--thread T] MESSAGE…   without --thread only `governor` takes a message (its mailbox, the only one read; another
                                          agent is refused, 2); with one, a department in a Director conversation (`gov-<agent>`:
                                          the governor's own, only it writes there). Prints the path written. 2 invalid, 3 refused
                                          (a cap, a supervisor's session).
"""
from __future__ import annotations

import os
from typing import Annotated, Optional

import typer

from guildery.service.mail import Mail, MailError
from guildery.service.mail_ops import Send

from ._root import CliError, ctx_of, guard

mail = typer.Typer(help="Messages between agents: the governor's mailbox, a department in a Director conversation.", no_args_is_help=True)

NOT_A_SUPERVISOR_S = ("send",)   # as `bin/guildery send` (switches.NOT_A_SUPERVISOR_S)


@mail.command()
def send(
    ctx: typer.Context,
    message: Annotated[Optional[list[str]], typer.Argument(help="What to say (words joined).")] = None,
    to: Annotated[str, typer.Option("--to", help="The agent: `governor`, or a department with --thread.")] = "",
    thread: Annotated[str, typer.Option("--thread", help="The Director conversation (or subject thread: proposal-<id>, scope-<x.y.z>).")] = "",
) -> None:
    """Drop a message in the governor's mailbox, or ask a department in a thread. Prints the path written."""
    c = ctx_of(ctx)
    guard(c, "send", "debussy mail send", NOT_A_SUPERVISOR_S)
    req = Send(to=to, message=" ".join(message or []), thread=thread)   # the rules (mail_ops.Send) before anything is read
    svc = c.service("mail") or Mail.for_tree(c.home, c.environ)
    try:
        c.out.write(svc.send(req, ppid=os.getppid(), pid=os.getpid()) + "\n")
    except MailError as e:
        raise CliError(e.reason, e.code) from None
