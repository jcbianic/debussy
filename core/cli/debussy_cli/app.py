"""app: the root of the `debussy` command. It mounts a noun per brick and holds the verbs that belong to no brick.

    debussy start …       everything, until Ctrl-C or `debussy stop` (start.py)
    debussy stop          the running `debussy start`, from another terminal (start.py)
    debussy update …      check: the newer versions published; apply: the checkout brought up to date (checkout.py)
    debussy test          every check to pass before pushing (checkout.py)
    debussy session …     the Session brick (session.py)
    debussy instance …    the instance Debussy runs for: its definition and the versions (instance.py, ADR 0015)
    debussy board …       the Board brick (board.py)
    debussy card …        the Card brick (card.py)
    debussy whoami        the declared session (DEBUSSY_SESSION_ID); 2 when none is declared

Exit codes (common.py): 0 done (a held message too), 1 not found, 2 invalid, 3 refused (a hard gate, a right, a conflict with the state)."""

from __future__ import annotations

import typer

from debussy.kernel.errors import DomainError, invalid, not_found
from debussy_cli import board, card, checkout, instance, session, start, wiring
from debussy_cli.common import declared, guarded

app = typer.Typer(
    name="debussy",
    help="debussy : start, stop, update, test ; un nom par brique (session, board, card) ; l'instance.",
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
    """La session que ce processus a déclarée (DEBUSSY_SESSION_ID), telle que le registre la tient. 2 si aucune n'est déclarée, 1 si
    elle est inconnue."""
    sid = declared()
    if not sid:
        raise invalid("NO_SESSION", "aucune session déclarée (DEBUSSY_SESSION_ID n'est pas défini)")
    try:
        d = wiring.debussy().sessions.get(sid)
    except DomainError:
        raise not_found("NO_SESSION", f"{sid} : absente du registre") from None
    s = d.session
    typer.echo(f"session {s.id}\nnom {s.name}\nstatut {s.status}\npropriétaire {s.owner_name}\nrôle {s.role or '-'}\nfil {s.thread or '-'}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
