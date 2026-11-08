"""app: the root of the `debussy` command. It mounts a noun per brick and holds the verbs that belong to no brick.

    debussy start …       everything, until Ctrl-C or `debussy stop` (start.py)
    debussy stop          the running `debussy start`, from another terminal (start.py)
    debussy update …      check: the newer versions published; apply: the checkout brought up to date (checkout.py)
    debussy test          every check to pass before pushing (checkout.py)
    debussy session …     the Session brick (session.py)
    debussy instance …    the instance Debussy runs for: its definition and the versions (instance.py, ADR 0015)
    debussy board …       the Board brick (board.py)
    debussy card …        the Card brick (card.py)
    debussy whoami        the declared session (DEBUSSY_SESSION_ID); 3 when none

Exit codes (common.py): 0 done (a held message too), 1 not found or not allowed to start, 2 invalid, 3 refused by a hard gate."""

from __future__ import annotations

import typer

from debussy.kernel.errors import DomainError, refused
from debussy_cli import board, card, checkout, instance, session, start, wiring
from debussy_cli.common import declared, guarded

app = typer.Typer(
    name="debussy",
    help="debussy: start, stop, update, test; a noun per brick (session, board, card); the instance.",
    no_args_is_help=True,
    add_completion=False,
    context_settings={"help_option_names": ["-h", "--help"]},
)
app.command()(start.start)
app.command()(start.stop)
app.add_typer(checkout.update_app, name="update")
app.command()(checkout.test)
app.add_typer(session.app, name="session")
app.add_typer(board.app, name="board")
app.add_typer(card.app, name="card")
app.add_typer(instance.app, name="instance")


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
    typer.echo(f"session {s.id}\nname {s.name}\nstatus {s.status}\nowner {s.owner_name}\nrole {s.role or '-'}\nthread {s.thread or '-'}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
