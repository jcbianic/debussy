"""account: the Claude Code account Debussy's sessions run under (`debussy.account`). Not a brick: Claude Code keeps the account,
these verbs ask it.

debussy account show [--json]   logged in or not, how, who, on which plan; 1 when Claude Code does not answer
debussy account login [--console]
    on a terminal: the address where to sign in, then the code that page gives (Enter alone when the browser of this machine has
    finished the sign-in); `--console`: the Anthropic Console (billed by API usage) rather than a Claude subscription. 2 without a
    terminal or for a code Claude Code refuses, 3 from a session
debussy account logout          3 while a session runs, or from a session
debussy account quota [--fresh] [--json]
    the quota as Debussy last read it, a run's reading or the probe's, and its age; a stale one (30 min) is read again first by the
    probe, a tiny run of Claude Code, at most once per 30 min; `--fresh`: the probe reads it now"""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.account import Account, Quota
from debussy.kernel.errors import invalid
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(help="The Claude Code account the sessions run under: see it, log in, log out.", no_args_is_help=True)


@app.command()
@guarded
def show(as_json: Json = False) -> None:
    """The Claude Code account: logged in or not, how, who, on which plan."""
    output(wiring.debussy().account.show(), as_json, said)


@app.command()
@guarded
def login(
    console: Annotated[
        bool, typer.Option("--console", help="The Anthropic Console (billed by API usage) rather than a Claude subscription.")
    ] = False,
) -> None:
    """Log Claude Code in: the address where to sign in, then the code its page gives."""
    if not wiring.interactive():
        raise invalid(
            "NO_TERMINAL", "se connecter demande une personne : lancez-le sur un terminal, ou depuis la page Compte de la console"
        )
    d = wiring.debussy()
    caller = caller_of(d)
    started = d.account.login("console" if console else "claudeai", caller)
    typer.echo(f"Sign in at this address:\n\n  {started.url}\n")
    code = typer.prompt("The code the page gives (Enter alone if the browser finished the sign-in)", default="", show_default=False)
    typer.echo(said(d.account.code(code, caller)))


@app.command()
@guarded
def logout() -> None:
    """Log Claude Code out (refused while a session runs)."""
    d = wiring.debussy()
    typer.echo(said(d.account.logout(caller_of(d))))


@app.command()
@guarded
def quota(
    fresh: Annotated[bool, typer.Option("--fresh", help="Have the probe read it now (it spends a little of the quota).")] = False,
    as_json: Json = False,
) -> None:
    """The account's quota: each window's share used and when it resets, and how old the reading is."""
    output(wiring.debussy().account.probe(force=fresh), as_json, quota_said)


def quota_said(q: Quota) -> str:
    r = q.reading
    if r is None:
        lines = ["quota - (never read: no run reported it, and the probe did not)"]
    else:
        lines = [
            f"{w.kind} {round(w.used * 100)}% ({w.status or '-'}) resets {w.resets_at or '-'}" + (" (reset since)" if w.reset else "")
            for w in r.windows
        ]
        by = f"the session {r.session_name}" if r.source == "run" else "the probe"
        lines.append(f"read {r.seen_at} by {by}" + ("" if q.fresh else " (stale)"))
    lines += [f"probe failed {q.probed_at}: {q.problem}"] if q.problem else []
    return "\n".join(lines)


def said(a: Account) -> str:
    if not a.logged_in:
        lines = ["logged out", f"method {a.method or '-'}"]
    else:
        lines = [
            f"logged in {a.email or '-'}",
            f"organization {a.organization or '-'}",
            f"plan {a.plan or '-'}",
            f"method {a.method or '-'} ({a.provider or '-'})",
        ]
        lines += [f"expires {a.expires_at}"] if a.expires_at else []
    lines += [f"login under way {a.login.url}"] if a.login else []
    return "\n".join(lines)
