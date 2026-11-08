"""app: the root of the `debussy` command. It mounts a noun per brick and holds the two verbs that belong to no brick.

    debussy session …     the Session brick (session.py)
    debussy start …       everything, until Ctrl-C (start.py)
    debussy whoami        the declared session (DEBUSSY_SESSION_ID); 3 when none

Exit codes (common.py): 0 done (a held message too), 1 not found or not allowed to start, 2 invalid, 3 refused by a hard gate."""

from __future__ import annotations

import typer

from debussy.kernel.errors import DomainError, refused
from debussy_cli import session, start, wiring
from debussy_cli.common import declared, guarded

app = typer.Typer(
    name="debussy",
    help="debussy: a noun per brick (session), and start.",
    no_args_is_help=True,
    add_completion=False,
    context_settings={"help_option_names": ["-h", "--help"]},
)
app.add_typer(session.app, name="session")
app.command()(start.start)


@app.command()
@guarded
def whoami() -> None:
    """The session this process declared (DEBUSSY_SESSION_ID), as the ledger holds it. 3 when none."""
    sid = declared()
    if not sid:
        raise refused("NO_SESSION", "no declared session (DEBUSSY_SESSION_ID is not set)")
    try:
        d = wiring.debussy().sessions.get(sid)
    except DomainError:
        raise refused("NO_SESSION", f"{sid}: not in the ledger") from None
    s = d.session
    typer.echo(f"session {s.id}\nname {s.name}\nstatus {s.status}\nowner {s.owner}\nrole {s.role or '-'}\nthread {s.thread or '-'}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
