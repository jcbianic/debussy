"""account: the Account brick in the CLI, the account of the CLI of agent Debussy's sessions run under (`debussy.account`): Claude Code
keeps its account, these verbs ask it; Mistral Vibe's is a key kept in the instance's folder; Debussy keeps the quota's history. The
verbs of the account take `--harness` (claude, vibe; default: the instance's main account, the first the brick is wired on).

debussy account show [--json]   logged in or not, how, who, on which plan; 1 when Claude Code does not answer. Mistral Vibe: a key or
                                not, its last four characters, its plan when Vibe has cached it; who is not said
debussy account login
    on a terminal: the address where to sign in, then the code that page gives (Enter alone when the browser of this machine has
    finished the sign-in). 2 without a terminal or for a code Claude Code refuses, 3 from a session. Mistral Vibe: the console's
    `vibe --setup` takes the terminal (browser sign-in), its key kept in the instance's folder in mode 0600: 2 when none was kept, 3
    from a session. With --key: the console's address, then the key it makes, asked for without being shown, tried by a small run and
    kept: 2 for a key Vibe refuses (nothing kept)
debussy account login --mcp SERVER
    the login of an MCP server of `mcp.toml` that has a url (or of a connector of the account, `claude.ai Gmail`): the address where to sign
    in, then the redirect address its page leads to (copied whole; a connector of the account: Enter once authorized). The server is
    declared to Claude Code in a folder of the runtime no agent works in, with its name, url and headers as mcp.toml says them: a server
    renamed or whose url or headers changed needs this login again. 1 for a server mcp.toml does not define, 2 for one that starts a
    command, without a terminal or for an address Claude Code refuses, 3 from a session
debussy account logout          Mistral Vibe: the key is taken out, not revoked at Mistral. 3 while a session of that harness runs, or from a session
debussy account check [--json]  the account tried by the smallest run of its CLI (it spends a little), kept nowhere: `ok`, or why not,
                                and 1
debussy account expect --email E | --none
    the account this instance expects Claude Code to be logged in to (kept in the ledger): `show`, `quota` and the console warn
    when it is logged in to another; `--none`: expect none. 2 for an email that is not one, or both or neither option; 3 from a
    session
debussy account quota [--harness vibe] [--fresh] [--json]
    the quota as Debussy last read it, a run's reading or the probe's, and its age; a stale one (30 min) is read again first by the
    probe, a tiny run of Claude Code, at most once per 30 min; `--fresh`: the probe reads it now
    (Mistral Vibe: a GET to Mistral, no run, free)
debussy account pace [--mode burn|target] [--kind five_hour|seven_day]
    the pace asked of the quota (kept in the ledger): without option, the setting; with one, it is set (the window stays when --kind is
    missing). 2 for a value out of the list, 3 from a session
debussy account quota-history [--period 24h|7d|30d] [--json]
    the quota over the period, as the engine's pass kept it: a line per point of each window (`…` where it started again)"""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.account import Account, AccountCheck, Expected, KeyAccount, Pacing, Quota, QuotaHistory
from debussy.kernel.errors import invalid
from debussy.kernel.period import PERIODS
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(help="The Claude Code account the sessions run under: see it, log in, log out, expect one.", no_args_is_help=True)


KEY_PLANS = {"chat": "subscription", "api": "API"}  # Vibe's `plan_type`, in words; an unknown one is said as Vibe wrote it

Harness = Annotated[
    str,
    typer.Option(
        "--harness", help="Whose account, by its harness: claude (Claude Code), vibe (Mistral Vibe). Default: the instance's main one."
    ),
]


@app.command()
@guarded
def show(as_json: Json = False, harness: Harness = "") -> None:
    """The account: logged in or not, how, who, on which plan (Mistral Vibe: a key or not, its last four characters)."""
    output(wiring.debussy().account.show(harness), as_json, said)


@app.command()
@guarded
def check(as_json: Json = False, harness: Harness = "") -> None:
    """Try the account with the smallest run of its CLI: it keeps nothing. 1 when it does not answer."""
    checked = wiring.debussy().account.check(harness)
    output(checked, as_json, checked_said)
    if not checked.ok:
        raise typer.Exit(1)


@app.command()
@guarded
def login(
    harness: Harness = "",
    key: Annotated[
        bool, typer.Option("--key", help="Mistral Vibe: paste a key made on the console instead of signing in with Vibe.")
    ] = False,
    mcp: Annotated[
        str,
        typer.Option(
            "--mcp",
            metavar="SERVER",
            help="Log in to an MCP server instead: one of mcp.toml (a url), or a connector of the account (`claude.ai Gmail`).",
        ),
    ] = "",
) -> None:
    """Log in: the address where to sign in, then the code its page gives. Mistral Vibe: its own `vibe --setup` takes the terminal (the
    browser, then the key kept in the instance's folder); with --key, paste a key made on the console instead."""
    if not wiring.interactive():
        raise invalid(
            "NO_TERMINAL", "se connecter demande une personne : lancez-le sur un terminal, ou depuis la page Compte de la console"
        )
    d = wiring.debussy()
    caller = caller_of(d)
    if mcp:
        if key or harness:
            raise invalid("MCP", "--mcp se connecte à un serveur MCP : il ne va pas avec --key ni --harness")
        started = d.account.connect(mcp, caller)
        typer.echo(f"Sign in at this address:\n\n  {started.url}\n")
        if started.wants == "redirect":
            secret = typer.prompt("The address the page then led to (http://localhost…, copied whole)")
        else:
            secret = typer.prompt("Enter once you have authorized it there", default="", show_default=False)
        d.account.code(secret, caller, mcp=mcp)
        typer.echo(f"{mcp}: logged in" if started.wants == "redirect" else f"{mcp}: authorized, available at the next session")
        return
    account = d.account.show(harness)
    if key and not isinstance(account, KeyAccount):
        raise invalid("KEY", "--key est pour un compte qui se connecte par une clé : --harness vibe")
    if account.setup and not key:
        typer.echo(said(d.account.setup(caller, harness)))
        return
    started = d.account.login(caller, harness)
    if started.wants == "key":
        typer.echo(f"Make a key at this address:\n\n  {started.url}\n")
        secret = typer.prompt("The key (not shown)", hide_input=True)
    else:
        typer.echo(f"Sign in at this address:\n\n  {started.url}\n")
        secret = typer.prompt("The code the page gives (Enter alone if the browser finished the sign-in)", default="", show_default=False)
    typer.echo(said(d.account.code(secret, caller, harness)))


@app.command()
@guarded
def logout(harness: Harness = "") -> None:
    """Log out (refused while a session of that harness runs; Mistral Vibe: the key is taken out of the instance's folder)."""
    d = wiring.debussy()
    account = d.account.logout(caller_of(d), harness)
    typer.echo(said(account))
    if isinstance(account, KeyAccount):
        typer.echo(
            "The key is removed from this instance's folder; it is not revoked at its provider: revoke it on its console if it must die."
        )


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
    fresh: Annotated[
        bool,
        typer.Option(
            "--fresh", help="Read it now (Claude Code: its probe spends a little of the quota; Mistral Vibe: free, a GET to Mistral)."
        ),
    ] = False,
    harness: Harness = "",
    as_json: Json = False,
) -> None:
    """The account's quota: each window's share used, the share an even pace would have used by now (its target) and whether it is
    above or below it, when it resets, and how old the reading is."""
    output(wiring.debussy().account.probe(force=fresh, harness=harness), as_json, quota_said)


@app.command()
@guarded
def pace(
    mode: Annotated[str | None, typer.Option(help="The mode: burn or target.")] = None,
    kind: Annotated[str | None, typer.Option(help="The window it follows: five_hour or seven_day (kept when omitted).")] = None,
) -> None:
    """Show the pace asked of the quota; with an option, set it (the window stays when --kind is missing)."""
    d = wiring.debussy()
    if mode is None and kind is None:
        typer.echo(pacing_said(d.account.quota().pacing or Pacing()))
        return
    caller = caller_of(d)
    now = d.account.quota().pacing or Pacing()  # Claude's has one
    typer.echo(pacing_said(d.account.set_pace(mode or now.mode, kind or now.kind, caller).pacing or Pacing()))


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


BLANKS = {"billed": "billed by use: no allowance", "denied": "usage not readable: the key may not see it (see_org_inference_usage)"}


def quota_said(q: Quota) -> str:
    r = q.reading
    if r is None:
        lines = ["quota - (never read: no run reported it, and the probe did not)"]
    else:
        lines = [BLANKS[r.blank]] if r.blank else []
        lines += [
            f"{w.kind} {round(w.used * 100)}% {w.level} ({w.status or '-'})"
            + (f" target {round(w.target * 100)}% {w.pace}" if w.target is not None else "")
            + f" resets {w.resets_at or '-'}"
            + (" (reset since)" if w.reset else "")
            for w in r.windows
        ]
        by = {"run": f"the session {r.session_name}", "probe": "the probe", "provider": "Mistral"}[r.source]
        lines.append(f"level {q.level}")
        lines.append(f"read {r.seen_at} by {by}" + ("" if q.fresh else " (stale)"))
    lines += [f"probe failed {q.probed_at}: {q.problem}"] if q.problem else []
    return "\n".join([*lines, *([pacing_said(q.pacing)] if q.pacing else []), *expected_said(q.expected)])


def pacing_said(p: Pacing) -> str:
    return f"pacing {p.mode} {p.kind}"


def checked_said(c: AccountCheck) -> str:
    return "\n".join([said(c.account), "ok" if c.ok else f"not ok: {c.why}"])


def said(a: Account) -> str:
    if isinstance(a, KeyAccount):
        lines = ["logged out"]
        if a.logged_in:
            plan = KEY_PLANS.get(a.plan, a.plan) or "unknown until Vibe has run"
            lines = [f"logged in with a key ending in {a.hint or '-'} ({a.source or '-'})", f"plan {plan}"]
        return "\n".join([*lines, *([f"login under way {a.login.url}"] if a.login else [])])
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
