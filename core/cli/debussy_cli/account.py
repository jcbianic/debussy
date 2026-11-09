"""account: the Account brick in the CLI, the Claude Code account Debussy's sessions run under (`debussy.account`): Claude Code
keeps the account, these verbs ask it; Debussy keeps the quota's history.

debussy account show [--json]   logged in or not, how, who, on which plan; 1 when Claude Code does not answer
debussy account login [--console]
    on a terminal: the address where to sign in, then the code that page gives (Enter alone when the browser of this machine has
    finished the sign-in); `--console`: the Anthropic Console (billed by API usage) rather than a Claude subscription. 2 without a
    terminal or for a code Claude Code refuses, 3 from a session
debussy account logout          3 while a session runs, or from a session
debussy account quota [--fresh] [--json]
    the quota as Debussy last read it, a run's reading or the probe's, and its age; a stale one (30 min) is read again first by the
    probe, a tiny run of Claude Code, at most once per 30 min; `--fresh`: the probe reads it now
debussy account quota-history [--period 24h|7d|30d] [--json]
    the quota over the period, as the engine's pass kept it: a line per point of each window (`…` where it started again)"""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.account import PERIODS, Account, Quota, QuotaHistory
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


@app.command("quota-history")
@guarded
def quota_history(
    period: Annotated[str, typer.Option(help=f"The period: {', '.join(PERIODS)}.")] = "24h",
    as_json: Json = False,
) -> None:
    """The quota over the period, each window's share used: at most a point every 5 min (24h), 30 min (7d), an hour (30d), the
    newest reading of each. `…`: the window started again since the point before."""
    output(wiring.debussy().account.history(period), as_json, history_said)


def history_said(h: QuotaHistory) -> str:
    if not h.series:
        return f"{h.period}: no reading kept yet"
    step = f"{h.step // 60} min" if h.step < 3600 else "hour"
    lines = [f"{h.period}: a point per {step} at most, since {h.since}"]
    for s in h.series:
        lines += [s.kind, *(f"{'…' if p.restarted else ' '} {p.at} {round(p.used * 100):>3}%" for p in s.points)]
    return "\n".join(lines)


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
