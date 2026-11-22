"""account: the Account brick in the CLI, the Claude Code account Debussy's sessions run under (`debussy.account`): Claude Code
keeps the account, these verbs ask it; Debussy keeps the quota's history.

debussy account show [--json]   logged in or not, how, who, on which plan; 1 when Claude Code does not answer
debussy account login
    on a terminal: the address where to sign in, then the code that page gives (Enter alone when the browser of this machine has
    finished the sign-in). 2 without a terminal or for a code Claude Code refuses, 3 from a session
debussy account logout          3 while a session runs, or from a session
debussy account expect --email E | --none
    the account this instance expects Claude Code to be logged in to (kept in the ledger): `show`, `quota` and the console warn
    when it is logged in to another; `--none`: expect none. 2 for an email that is not one, or both or neither option; 3 from a
    session
debussy account quota [--fresh] [--json]
    the quota as Debussy last read it, a run's reading or the probe's, and its age; a stale one (30 min) is read again first by the
    probe, a tiny run of Claude Code, at most once per 30 min; `--fresh`: the probe reads it now
debussy account pace [--mode burn|target] [--kind five_hour|seven_day]
    the pace asked of the quota (kept in the ledger): without option, the setting; with one, it is set (the window stays when --kind is
    missing). 2 for a value out of the list, 3 from a session
debussy account quota-history [--period 24h|7d|30d] [--json]
    the quota over the period, as the engine's pass kept it: a line per point of each window (`…` where it started again)"""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.account import PERIODS, Account, Expected, Pacing, Quota, QuotaHistory
from debussy.kernel.errors import invalid
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(help="The Claude Code account the sessions run under: see it, log in, log out, expect one.", no_args_is_help=True)


@app.command()
@guarded
def show(as_json: Json = False) -> None:
    """The Claude Code account: logged in or not, how, who, on which plan."""
    output(wiring.debussy().account.show(), as_json, said)


@app.command()
@guarded
def login() -> None:
    """Log Claude Code in: the address where to sign in, then the code its page gives."""
    if not wiring.interactive():
        raise invalid(
            "NO_TERMINAL", "se connecter demande une personne : lancez-le sur un terminal, ou depuis la page Compte de la console"
        )
    d = wiring.debussy()
    caller = caller_of(d)
    started = d.account.login(caller)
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
def expect(
    email: Annotated[str | None, typer.Option("--email", help="The email of the account this instance expects.")] = None,
    none: Annotated[bool, typer.Option("--none", help="Expect no account: no warning.")] = False,
) -> None:
    """Set the account this instance expects Claude Code to be logged in to: a warning when it is logged in to another."""
    if (email is not None) == none:
        raise invalid("EXPECT", "donnez --email ou --none, l'un des deux")
    d = wiring.debussy()
    typer.echo(said(d.account.expect(email or "", caller_of(d))))


@app.command()
@guarded
def quota(
    fresh: Annotated[bool, typer.Option("--fresh", help="Have the probe read it now (it spends a little of the quota).")] = False,
    as_json: Json = False,
) -> None:
    """The account's quota: each window's share used, the share an even pace would have used by now (its target) and whether it is
    above or below it, when it resets, and how old the reading is."""
    output(wiring.debussy().account.probe(force=fresh), as_json, quota_said)


@app.command()
@guarded
def pace(
    mode: Annotated[str | None, typer.Option(help="The mode: burn or target.")] = None,
    kind: Annotated[str | None, typer.Option(help="The window it follows: five_hour or seven_day (kept when omitted).")] = None,
) -> None:
    """Show the pace asked of the quota; with an option, set it (the window stays when --kind is missing)."""
    d = wiring.debussy()
    if mode is None and kind is None:
        typer.echo(pacing_said(d.account.quota().pacing))
        return
    caller = caller_of(d)
    now = d.account.quota().pacing
    typer.echo(pacing_said(d.account.set_pace(mode or now.mode, kind or now.kind, caller).pacing))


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
            f"{w.kind} {round(w.used * 100)}% {w.level} ({w.status or '-'})"
            + (f" target {round(w.target * 100)}% {w.pace}" if w.target is not None else "")
            + f" resets {w.resets_at or '-'}"
            + (" (reset since)" if w.reset else "")
            for w in r.windows
        ]
        by = f"the session {r.session_name}" if r.source == "run" else "the probe"
        lines.append(f"level {q.level}")
        lines.append(f"read {r.seen_at} by {by}" + ("" if q.fresh else " (stale)"))
    lines += [f"probe failed {q.probed_at}: {q.problem}"] if q.problem else []
    return "\n".join([*lines, pacing_said(q.pacing), *expected_said(q.expected)])


def pacing_said(p: Pacing) -> str:
    return f"pacing {p.mode} {p.kind}"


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
    return "\n".join([*lines, *expected_said(a.expected)])


def expected_said(e: Expected) -> list[str]:
    if not e.email:
        return []
    if e.differs:
        return [f"expected {e.email}, but Claude Code was seen logged in to {e.seen} ({e.seen_at})"]
    return [f"expected {e.email}"]
