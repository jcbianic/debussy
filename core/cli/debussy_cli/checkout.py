"""checkout: what acts on the checkout itself rather than on a running Debussy.

    debussy update check   the versions of Debussy published above the one that runs (`debussy.instance`, ADR 0015), or, for a
                           dev instance, the commits of the checkout's branch it does not hold yet; the gateway answers the same
                           (`GET /instance/update`)
    debussy update apply [--version V]
                           the code (`git pull --ff-only` in Debussy's checkout), the Python packages (`uv sync` of the project
                           whose environment runs Debussy: the checkout's `core/`, `--locked`, or the instance's folder), the
                           console's dependencies and its build; installed, the instance's pin moved to `--version` of its channel
                           (default: the newest), the ledger copied first (ADR 0064 D4, D6). While Debussy is up, it asks the
                           `debussy start` that runs (`<runtime>/UPDATE`, as the console's « Mettre à jour » does): that one prepares
                           the new code and builds the next console aside while it runs, then stops a second or so, switches, runs
                           again on the new code and, installed, commits and pushes the pin. Installed and not running, the pin is
                           moved and the packages synced here, then pushed.
    debussy update         short for `debussy update apply`
    debussy test     the steps to pass before pushing, in order, the first failure stops the rest, in the tree of the repository it is run in.
                     The steps are the caller's board's (`[[test]]` in `boards/<id>.toml`: a session of a board's cards, or `--board ID`), else
                     Debussy's own in a checkout of Debussy: ruff (lint, format), lint-imports, mypy, pytest with its coverage floor, then the
                     console's lint, tests, types and its end-to-end run. A light step runs here; a heavy one is a job of the queue
                     (`debussy run`), one per step, waited for here, in line when this runs under a job. `--list` says what would run and runs
                     nothing; `--detach` queues one job for the whole suite and prints its id (`debussy run wait --id N`). When every step
                     passed in the session of a card, its tree is measured: one line `measured` in the card's journal, which this prints;
                     a measure that cannot be taken is said on stderr, and the tests still pass (ADR 0070). A step may write a report of
                     named numbers (`Step.report`, Debussy's own last step does): its file is erased before the steps, its text goes to the
                     measure as it is, and a failing report step is said and fails nothing. Each step is timed (a light one here, a heavy one from its job's start
                     to its end, the wait in line left out) and the durations go to the measure beside the report's numbers.
                     `--fast` runs the fast track, Debussy's own under a minute: pytest without its slow tests (`-m 'not slow'`) nor its
                     coverage floor, no console types, no end-to-end run, no report, and nothing measured; a board's own steps have no fast
                     track, `--fast` runs them all and says so.
                     Run from a checkout of Debussy (not by an installed one), it runs Debussy's own steps, never a board's, on a runtime of its
                     own (a temporary one, `instance=None`, removed at the end): the instance's ledger is neither opened nor migrated and no
                     job is written in it. Nothing is measured, said on stderr, and `--detach` is refused (INVALID, exit 2): the instance's
                     `debussy test --detach` detaches and measures (ADR 0075).

`apply` prints what it runs as it runs, `test` too; a failure exits 1. `update_steps`, `steps_for` and `default_steps` are pure: they say what runs."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Annotated

import typer

from debussy import git
from debussy.board import TestStepView
from debussy.kernel import settings as kernel_settings
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.clock import seconds
from debussy.kernel.errors import DomainError, invalid
from debussy.kernel.work import Work
from debussy.queue import inside_a_job
from debussy.runtime import UpdateCheck
from debussy_cli import stack, wiring
from debussy_cli.common import Json, caller_of, guarded, output
from debussy_cli.run import follow
from debussy_cli.stack import Command, Site


def a_checkout(s: Site, verb: str) -> Path:
    """Debussy's checkout, which `update apply` and `test` act on; an installed Debussy has none (it is updated by its pin)."""
    if s.home is None:
        typer.echo(f"{verb}: this Debussy is installed, not checked out: it has no checkout to act on", err=True)
        raise typer.Exit(1)
    return s.home


def sync_step(s: Site) -> Command:
    """The Python packages of the project whose environment runs Debussy (its `.venv`): the checkout's `core/`, as its lockfile pins
    them, or a dev instance's folder, whose lockfile follows the checkout it pins."""
    project = Path(sys.prefix).parent
    if s.home is not None and project == s.home / "core":
        return Command("sync", ("uv", "sync", "--locked"), project)
    return Command("sync", ("uv", "sync"), project)


def pull_steps(s: Site) -> list[Command]:
    """The code and its packages: what `debussy start` runs before it runs again on the new code."""
    return [Command("pull", git.PULL, a_checkout(s, "UPDATE")), sync_step(s)]


def update_steps(s: Site) -> list[Command]:
    return [*pull_steps(s), stack.install_step(s), stack.build_step(s)]


_timer = time.monotonic  # what times a light step (a test plays it)
REPORT_FILE = ".venv/debussy-report.json"  # in `core/`, beside the coverage data the report reads


@dataclass(frozen=True)
class Step:
    """One step of `debussy test`: what to run, where, and whether it is heavy (a job of the queue) or light (run here)."""

    id: str
    argv: tuple[str, ...]
    cwd: Path
    heavy: bool = False
    report: Path | None = None  # the file this step writes, a report of named numbers for the measure (ADR 0070); its failure fails nothing


def default_steps(root: Path, fast: bool = False) -> list[Step]:
    """Debussy's own steps in the checkout `root`: what to pass before pushing. Heavy: mypy, pytest (on every core), the console's types and
    its end-to-end run (the one that opens Chromium); light: the rest, each a single quick process. The last, `report`, writes the report of
    named numbers the measure keeps (coverage, complexity, debts: `core/tools/report.py`), after the tests it reads. The fast track (`fast`)
    keeps the checks under a minute: pytest without the tests marked slow nor the coverage floor, and nothing after the console's tests."""
    core, console = root / "core", root / "core" / "console"
    first = [] if (console / "node_modules").is_dir() else [Step("install", ("pnpm", "install", "--frozen-lockfile"), console)]
    pytest = ("-m", "not slow") if fast else ("--cov", "--junitxml=.venv/junit-pytest.xml")
    steps = [
        *first,
        Step("ruff", ("uv", "run", "ruff", "check"), core),
        Step("format", ("uv", "run", "ruff", "format", "--check"), core),
        Step("imports", ("uv", "run", "lint-imports"), core),
        Step("mypy", ("uv", "run", "mypy"), core, True),
        Step("pytest", ("uv", "run", "pytest", "-n", "auto", *pytest), core, True),
        Step("types", ("pnpm", "gen:gateway"), console),  # the gateway's types, which the console's tests import
        Step("lint", ("pnpm", "lint"), console),
        Step("test", ("pnpm", "test"), console),
    ]
    if fast:
        return steps
    return [
        *steps,
        Step("typecheck", ("pnpm", "typecheck"), console, True),
        Step("e2e", ("pnpm", "e2e"), console, True),
        Step("report", ("uv", "run", "python", "tools/report.py", REPORT_FILE), core, True, core / REPORT_FILE),
    ]


def steps_for(declared: Sequence[TestStepView], root: Path, fast: bool = False) -> list[Step] | None:
    """The steps to run in the repository at `root`: those the board declares (every one: a board's steps have no fast track), else Debussy's
    own when `root` is a checkout of Debussy (its fast track when `fast`), else None: nothing says what to run."""
    if declared:
        return [Step(x.id, tuple(x.argv), root / x.cwd, x.heavy) for x in declared]
    return default_steps(root, fast) if (root / "core" / "cli" / "debussy_cli").is_dir() else None


def repository(s: Site) -> Path | None:
    """The root of the tree this runs in (a card's session works in its own tree, not in Debussy's clone), else Debussy's checkout."""
    return git.root(Path.cwd()) or s.home


update_app = typer.Typer(
    help="Debussy's updates: check (the versions published above the running one), apply (this checkout brought up to date).",
    invoke_without_command=True,
)


@update_app.callback()
def update(ctx: typer.Context) -> None:
    """Debussy's updates; alone, `apply`."""
    if ctx.invoked_subcommand is None:
        apply()


@update_app.command()
@guarded
def check(as_json: Json = False) -> None:
    """The versions of Debussy published above the one that runs."""
    output(wiring.debussy().runtime.updates(fresh=True), as_json, said)


def said(c: UpdateCheck) -> str:
    unit = "commit" if c.by == "commit" else "version"
    if c.latest is None:
        state = "nothing published yet"
    elif c.up_to_date:
        state = f"up to date (latest {c.latest})"
    else:
        state = f"{len(c.behind)} {unit}{'s' if len(c.behind) > 1 else ''} behind: {', '.join(c.behind)} (latest {c.latest})"
    mode = " (checkout, dev)" if c.by == "commit" else " (channel nightly)" if c.channel == "nightly" else ""
    return f"debussy {c.running}{mode}\n{state}\nsource {c.source}"


@update_app.command()
@guarded
def apply(
    version: Annotated[
        str | None, typer.Option(help="The version an installed Debussy goes to (default: the last of its channel).")
    ] = None,
) -> None:
    """Bring Debussy up to date: a checkout's code, the Python packages, the console's dependencies and its build; an installed Debussy
    moves to a version of its channel, its instance's pin with it."""
    s = Site.of(wiring.settings())
    if (pid := stack.running(s)) is not None:
        d = wiring.debussy()
        asked = d.instance.update(caller_of(d), version)
        if s.home is None:
            to = d.runtime.phase().target
            typer.echo(
                f"update to {to} asked ({asked.asked_at}): the debussy start that runs (pid {pid}) copies the ledger, moves the pin, "
                "syncs and restarts on the new version"
            )
        else:
            typer.echo(
                f"update asked ({asked.asked_at}): the debussy start that runs (pid {pid}) pulls, syncs and restarts on the new code"
            )
        return
    if s.home is not None:
        if version:
            raise invalid("BY_COMMITS", "ce Debussy tourne depuis un checkout : il se met à jour par ses commits, pas par une version")
        _run("UPDATE", s, update_steps(s))
    else:  # installed: the pin moved and the packages synced, both back where they were if the sync fails (`Runtime.repin`)
        runtime = wiring.debussy().runtime
        try:
            moved = runtime.repin(lambda: _run("UPDATE", s, [sync_step(s)]), version)
        except typer.Exit:
            typer.echo("the instance's pin and its packages are back where they were", err=True)
            raise
        typer.echo(f"the instance's pin moved from {moved.before} to {moved.after}; `debussy start` builds its console")
        typer.echo(
            f"pin of debussy {moved.after}: {runtime.publish(moved.after)}"
        )  # a push refused is refused (3), the packages stay synced
    typer.echo("up to date; `debussy start` applies the ledger's migrations")


@guarded
def run_tests(
    board: Annotated[str, typer.Option(help="The board whose test steps to run (a session reads its own board's).")] = "",
    list_steps: Annotated[bool, typer.Option("--list", help="Say what would run, light or heavy, and run nothing.")] = False,
    fast: Annotated[
        bool, typer.Option("--fast", help="Debussy's fast track, under a minute: no slow test, coverage, console types, e2e nor measure.")
    ] = False,
    detach: Annotated[
        bool, typer.Option(help="Queue one job for the whole suite, print its id and leave (`debussy run wait --id N`).")
    ] = False,
    timeout: Annotated[
        int | None, typer.Option(help="The most seconds each heavy step, or the detached suite, may run (default: the line's).")
    ] = None,
) -> None:
    """Run the steps to pass before pushing, in this repository's tree: the board's (`[[test]]`), else Debussy's own. A light step runs
    here, a heavy one goes through the queue; the first failure stops the rest (exit 1). `--list` says what would run. `--fast`, Debussy's
    fast track: the checks under a minute, the full suite left for later; it measures nothing. For a long suite (a tool call has a time
    limit) `--detach`, then `debussy run wait --id N`. Any other heavy command: `debussy run -- <command>`."""
    if kernel_settings.checkout() is None:
        _suite(wiring.settings(), board, list_steps, fast, detach, timeout, isolated=False)
        return
    if detach:
        raise invalid(
            "CHECKOUT",
            "depuis un checkout, `debussy test` ne détache rien : c'est le `debussy test --detach` de l'instance qui détache et mesure",
        )
    runtime = tempfile.mkdtemp("debussy-test-")  # a runtime of its own: the instance's ledger is never opened (ADR 0075)
    try:
        _suite(replace(wiring.settings(), runtime=Path(runtime), instance=None), "", list_steps, fast, False, timeout, isolated=True)
    finally:
        shutil.rmtree(runtime, ignore_errors=True)


def _suite(settings, board: str, list_steps: bool, fast: bool, detach: bool, timeout: int | None, *, isolated: bool) -> None:  # type: ignore[no-untyped-def]
    """`run_tests` on `settings`. Isolated (run from a checkout), the steps are Debussy's own, the caller the Director, nothing measured."""
    s = Site.of(settings)
    d = wiring.debussy(settings if isolated else None)
    who = DIRECTOR if isolated else caller_of(d)
    if not board and who.kind == "session":
        board = _board_of(d, who.ref)
    root = repository(s)
    declared = d.boards.test_steps(board) if board else []
    steps = steps_for(declared, root, fast) if root else None
    if steps is None:
        typer.echo(
            f"TEST: this board declares no test step (boards/{board}.toml, [[test]]), and this is not Debussy's checkout"
            if board
            else "TEST: no board to take the steps from (--board ID) and this is not Debussy's checkout",
            err=True,
        )
        raise typer.Exit(1)
    if fast and declared:
        typer.echo(
            f"TEST: board {board} declares its own steps (boards/{board}.toml, [[test]]), with no fast track: every one runs", err=True
        )
    if list_steps:
        for x in steps:
            typer.echo(f"{x.id:<10}{'heavy' if x.heavy else 'light':<6}{' '.join(x.argv)}  ({x.cwd})")
        return
    queued = not inside_a_job(os.environ)
    if detach:
        if not queued:
            raise invalid("INLINE", "dans un job, une commande s'exécute en ligne : il n'y a rien à détacher, pas de --detach")
        job = d.queue.submit(
            ["debussy", "test", *(["--board", board] if board else []), *(["--fast"] if fast else [])],
            os.getcwd(),
            who,
            timeout,
            os.environ,
            detached=True,
        )
        typer.echo(job.id)
        return
    for x in steps:
        if x.report:
            x.report.unlink(missing_ok=True)  # what an earlier run left is no report of this one
    report: str | None = None
    timings: dict[str, float] = {}
    work = Work.of(d.settings).env(os.environ)  # a step run here runs as the work does (ADR 0075); a job is made so by the queue
    for x in steps:
        failed, took = _step(s, d, who, x, timeout, work) if queued else _timed(s, x, work)
        if took is not None:
            timings[x.id] = took
        if failed and x.report:
            typer.echo(f"TEST: {failed}: the tree will be measured without its report", err=True)
            x.report.unlink(missing_ok=True)
        elif failed:
            typer.echo(f"TEST: {failed}", err=True)
            raise typer.Exit(1)
        elif x.report and x.report.is_file():
            report = x.report.read_text(errors="replace")
    typer.echo(f"all {len(steps)} steps passed")
    if isolated:
        typer.echo(
            "TEST: run from a checkout, on a runtime of its own: nothing is measured, `debussy test` of the instance measures", err=True
        )
        return
    if fast:
        typer.echo("TEST: the fast track measures nothing: the full suite (`debussy test`) does", err=True)
        return
    assert root is not None  # the steps came from it
    _measure(d, who, root, report, {**timings, "total": sum(timings.values())})


def _board_of(d, session: str) -> str:  # type: ignore[no-untyped-def]
    """The board a session works for, through Card's home (its card's, or the board whose steward it is): empty when it has none."""
    try:
        return str(d.cards.home(session).board)
    except DomainError:
        return ""


def _measure(d, who, root: Path, report: str | None, timings: dict[str, float]) -> None:  # type: ignore[no-untyped-def]
    """Once every step passed in a card's session, the card's tree is measured (ADR 0070): a line of its journal, which this prints. A
    caller who is no session of a card measures nothing. A measure that cannot be taken is said on stderr and never fails the tests."""
    if who.kind != "session":
        return
    try:
        card = d.cards.home(who.ref).card
        if card:
            typer.echo(d.cards.measure(str(card), root, who, report, timings).text)
    except DomainError as e:
        typer.echo(f"TEST: the tree was not measured: {e.why}", err=True)


def _line(s: Site, x: Step, env: dict[str, str]) -> str:
    """Run a step here, on the terminal, in `env` alone; why it failed, empty when it passed."""
    try:
        wiring.stack(s).run([Command(x.id, x.argv, x.cwd, env, inherit=False)], logged=False)
    except stack.StartError as e:
        return str(e)
    return ""


def _timed(s: Site, x: Step, env: dict[str, str]) -> tuple[str, float]:
    """Run a step here, and the seconds it took."""
    started = _timer()
    failed = _line(s, x, env)
    return failed, _timer() - started


def _step(s: Site, d, who, x: Step, timeout: int | None, env: dict[str, str]) -> tuple[str, float | None]:  # type: ignore[no-untyped-def]
    """A light step runs here; a heavy one is a job of the queue, waited for here. Why it failed, empty when it passed, and the seconds it
    took: a light step's own, a heavy one's from its job's start to its end, never the wait in line for a place (None when the job has no
    such span, as one that never started)."""
    if not x.heavy:
        return _timed(s, x, env)
    typer.echo(f"{x.id}… (queue)")
    job = d.queue.submit(list(x.argv), str(x.cwd), who, timeout, os.environ)
    code = follow(d.queue, job)
    ran = d.queue.get(job.id)
    took = seconds(ran.started_at, ran.ended_at) if ran.started_at and ran.ended_at else None
    return (f"{x.id} failed (exit {code})" if code else ""), took


def _run(verb: str, s: Site, steps: list[Command]) -> None:
    try:
        wiring.stack(s).run(steps, logged=False)
    except stack.StartError as e:
        typer.echo(f"{verb}: {e}", err=True)
        raise typer.Exit(1) from None
