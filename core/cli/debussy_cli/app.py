"""app: the root of the `debussy` command. It mounts a noun per brick and holds the verbs that belong to no brick.

    debussy start …       everything, until Ctrl-C or `debussy stop` (start.py)
    debussy stop          the running `debussy start`, from another terminal (start.py)
    debussy init          a new instance: short for `debussy instance init` (instance.py)
    debussy update …      check: the newer versions published; apply: the checkout brought up to date (checkout.py)
    debussy test          every check to pass before pushing (checkout.py)
    debussy session …     the Session brick (session.py)
    debussy assignment …  the Agent brick: an agent given to an owner, played by sessions (agent.py)
    debussy agent …       the agents the instance declares, one file each in its `agents/` (agent.py)
    debussy instance …    the instance Debussy runs for: its definition and the versions (instance.py, ADR 0015)
    debussy board …       the Board brick (board.py)
    debussy card …        the Card brick (card.py)
    debussy host …        the Host brick: the machine now, and its history (host.py)
    debussy journal …     the module Journal: the lines at a scope, a card's, a board's, the instance's (journal.py, ADR 0070)
    debussy run …         the Queue brick: the line of long commands (run.py)
    debussy account …     the Claude Code account the sessions run under: show, login, logout (account.py)
    debussy director …    the Director's login, which the console's door asks: password (director.py, ADR 0027)
    debussy whoami        the declared session (DEBUSSY_SESSION_ID); 2 when none is declared

Exit codes (common.py): 0 done (a held message too), 1 not found, 2 invalid, 3 refused (a hard gate, a right, a conflict with the state).
For an instance, the command first goes to the Debussy it runs on this machine: a dev instance's checkout, or the version it pins (relay.py)."""

from __future__ import annotations

import sys

import typer

from debussy.kernel.errors import DomainError, invalid, not_found
from debussy_cli import (
    account,
    agent,
    board,
    card,
    checkout,
    director,
    host,
    instance,
    journal,
    library,
    relay,
    run,
    session,
    skill,
    start,
    wiring,
)
from debussy_cli.common import declared, guarded

app = typer.Typer(
    name="debussy",
    help="debussy: start, stop, update, test; a noun per brick (session, board, card, host, run); the instance; the account; the Director.",
    no_args_is_help=True,
    add_completion=False,
    context_settings={"help_option_names": ["-h", "--help"]},
)
app.command()(start.start)
app.command()(start.stop)
app.command("init")(instance.init)
app.add_typer(checkout.update_app, name="update")
app.command("test")(checkout.run_tests)
app.add_typer(session.app, name="session")
app.add_typer(agent.app, name="assignment")
app.add_typer(agent.agents, name="agent")
app.add_typer(skill.skills, name="skills")
app.add_typer(library.app, name="library")
app.add_typer(board.app, name="board")
app.add_typer(card.app, name="card")
app.add_typer(host.app, name="host")
app.add_typer(journal.app, name="journal")
app.add_typer(run.app, name="run")
app.add_typer(instance.app, name="instance")
app.add_typer(account.app, name="account")
app.add_typer(director.app, name="director")


@app.command()
@guarded
def whoami() -> None:
    """The session this process declared (DEBUSSY_SESSION_ID), as the ledger holds it. 2 when none is declared, 1 when unknown."""
    sid = declared()
    if not sid:
        raise invalid("NO_SESSION", "no declared session (DEBUSSY_SESSION_ID is not set)")
    try:
        d = wiring.debussy().sessions.get(sid)
    except DomainError:
        raise not_found("NO_SESSION", f"{sid}: not in the ledger") from None
    s = d.session
    typer.echo(f"session {s.id}\nname {s.name}\nstatus {s.status}\nowner {s.owner_name}\nrole {s.role or '-'}\nthread {s.thread or '-'}")


def main() -> None:
    relay.handover(sys.argv[1:])
    app()


if __name__ == "__main__":
    main()
