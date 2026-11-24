"""timing: the relevé in the CLI, `debussy timing`, for the agent that optimises (card 162). The only file of the CLI, with `app.py`, that
imports `debussy.timing`.

debussy timing top [--json] [--from T --to T | --since 1h]    where the time goes: a row per route, by total time
debussy timing compare [--json] --before A..B --after C..D    what a change gained: two windows side by side, a verdict per name"""

from __future__ import annotations

import datetime
import json
import re
from typing import Annotated

import typer

from debussy import timing
from debussy.kernel.clock import instant
from debussy.kernel.errors import invalid
from debussy_cli import wiring
from debussy_cli.common import Json, guarded

app = typer.Typer(help="Where the time of the instance goes: the gateway's routes, read by the agent that optimises.", no_args_is_help=True)

UNITS = {"m": 60, "h": 3600, "d": 86400}


def since(text: str) -> datetime.timedelta:
    """`30m`, `1h`, `2d`: a duration, or an invalid request."""
    found = re.fullmatch(r"(\d+)([mhd])", text)
    if not found:
        raise invalid("SINCE", f"{text}: a duration is a number and a unit, `30m`, `1h` or `2d`")
    return datetime.timedelta(seconds=int(found[1]) * UNITS[found[2]])


def stamp(text: str, option: str) -> datetime.datetime:
    try:
        return instant(text)
    except ValueError:
        raise invalid("TIME", f"{option} {text}: not a time; write it as 2026-11-24T14:00:00Z") from None


@app.command()
@guarded
def top(
    as_json: Json = False,
    start: Annotated[str | None, typer.Option("--from", help="Start of the window (ISO 8601, UTC without an offset).")] = None,
    end: Annotated[str | None, typer.Option("--to", help="End of the window; default now.")] = None,
    since_: Annotated[str | None, typer.Option("--since", help="The window is now minus this long, to now: `30m`, `1h`, `2d`.")] = None,
) -> None:
    """Where the time goes: the names that took the most, by total time, over a window (default `--since 1h`).

    The window is `--from T --to T`, or `--since 1h`, which is `--from now-1h --to now`; a bound counts to the minute. Nothing needs
    switching on: the gateway records every request it serves.

    `--json` prints one document, schema 1:

    - `schema` 1; `from`, `to` the window actually read; `resolution` `minute`, or `hour` when the window touches a day that was compacted
      (days older than yesterday are kept by the hour, and the window is rounded out to whole hours); `truncated` null, or the hour at
      which a day reached its 10 MB cap and stopped being written (what follows is missing); `versions` the Debussy versions (`version@commit`)
      the window holds, and `mixed_versions` true when there are several: compare nothing across them.
    - `rows`, one per name, the longest `total_s` first. `kind` is `route`, `step` or `command`, or `timing`, the relevé's own cost.
      `name` is `METHOD /route/{template}` for a route, `(none)` for a request that matched no route.
    - `calls`; `total_s` the sum of their durations; `mean_ms`; `p50_ms` and `p95_ms`, the upper bound of the histogram case they fall in
      (14 cases whose upper bounds grow by a factor of about 2.03, from 1 ms
      to 10 s; the last case also takes anything longer); `max_ms`, exact; `errors`, the requests that answered 500 or more or raised.
    - `wait_share`, `held_share`, `outside_share`: the parts of `total_s` spent waiting for the ledger's lock, holding it, and outside it;
      they add up to 1. `held` is SQL and Python run under the lock together. A GET reads apart (ADR 0095): its `held` is near zero by
      construction and its SQL time falls in `outside`. `null` for a command.
    - `statements_per_call` the SQL statements a call runs, `where` the file and function of the code (`debussy_gateway/card.py::show`),
      `versions` those of the row, `slowest` the path and duration of the slowest call (`{"path", "ms"}`). `statements_per_call`, `where`
      and `slowest` are `null` when not known (yet).

    Without `--json`, the same as a table (`null` is `-`)."""
    if since_ and (start or end):
        raise invalid("WINDOW", "--since takes no --from or --to")
    now = datetime.datetime.now(datetime.UTC)
    if start or end:
        lo = stamp(start, "--from") if start else now - since("1h")
        hi = stamp(end, "--to") if end else now
    else:
        lo, hi = now - since(since_ or "1h"), now
    report = timing.top(wiring.settings().runtime / "timings", start=lo, end=hi)
    typer.echo(json.dumps(report, indent=2) if as_json else timing.render(report))


def span(text: str, option: str) -> tuple[datetime.datetime, datetime.datetime]:
    lo, dots, hi = text.partition("..")
    if not dots:
        raise invalid("WINDOW", f"{option} {text}: a window is two times, `2026-11-24T10:00:00Z..2026-11-24T11:00:00Z`")
    return stamp(lo, option), stamp(hi, option)


@app.command()
@guarded
def compare(
    before: Annotated[str, typer.Option("--before", help="The window before the change, `START..END` (ISO 8601, UTC).")],
    after: Annotated[str, typer.Option("--after", help="The window after the change, `START..END`.")],
    as_json: Json = False,
) -> None:
    """What a change gained: two windows read alike, set side by side, a verdict per name.

    Both windows are read as `top` reads one, so a window on a compacted day is rounded out to whole hours. The "after" exists only once
    the version that carries the change runs on the instance and has served requests: wait for it, then compare.

    `--json` prints one document, schema 1:

    - `schema` 1; `rule` the rule of the verdict, printed here as it is applied: better if mean ratio <= 0.8, worse if >= 1.25, same
      otherwise; thin if n < 30 on either side.
    - `before` and `after`, each the window as read: `from`, `to` (rounded out to hours when `resolution` is `hour`, `minute`
      otherwise), `versions` the Debussy versions (`version@commit`) it holds, `mixed_versions` true when there are several: a window
      that spans an update compares nothing, narrow it.
    - `rows`, one per (`kind`, `name`) found on either side, the most total time first. `n_before` and `n_after` the calls on each side
      (0 when absent); `mean_ratio` the mean duration after over the mean before, `null` when a side is absent or unusable;
      `p95_before_ms` and `p95_after_ms` the upper bound of the histogram case of the 95th percentile, `null` for an absent side;
      `statements_per_call_before` and `statements_per_call_after` the SQL statements a call runs, `null` when not known.
    - `verdict`: `better`, `worse` or `same` by the rule; `thin` when either side has fewer than 30 calls or the name is on one side
      only, and `thin` wins over the others: do not conclude from it.

    Without `--json`, the same as a table (`null` is `-`)."""
    report = timing.compare(wiring.settings().runtime / "timings", before=span(before, "--before"), after=span(after, "--after"))
    typer.echo(json.dumps(report, indent=2) if as_json else timing.render(report))
