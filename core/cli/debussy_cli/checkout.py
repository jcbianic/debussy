"""checkout: what acts on the checkout itself rather than on a running Debussy.

    debussy update check   the versions of Debussy published above the one that runs (`debussy.instance`, ADR 0015); the gateway
                           answers the same (`GET /instance/update`)
    debussy update notes [--from V] [--to V] [--json]
                           what the versions in `V < v <= --to` ask of the instance, from the notes the package ships (card 455,
                           `debussy.runtime.notes`); a `--to` above the running version is read in the file at its tag of the upstream
                           (the module Git); when that does not answer, the package's notes are given and stderr says what is missing
    debussy update apply [--version V]
                           the instance's pin moved to `--version` of its channel (default: the newest), the ledger copied first
                           (ADR 0064 D4, D6), the Python packages synced (`uv sync --locked`: a pin without a consistent lock fails
                           there, the root's `uv.lock` untouched). REFUSED (FROM_CHECKOUT, exit 3, nothing run) from a
                           checkout: Debussy run from its sources is never updated (ADR 0064 D2). While Debussy is up, it asks the
                           `debussy start` that runs (`<runtime>/UPDATE`, as the console's « Mettre à jour » does): that one prepares
                           the new code and builds the next console aside while it runs, then stops a second or so, switches and runs
                           again on the new code. The pin is written in the draft and published as a merged pull request (by the
                           `start` that runs, or here when nothing runs), then the instance aligns on it.
    debussy update         short for `debussy update apply`
    debussy test     the steps to pass before pushing, in order, the first failure stops the rest, in the tree of the repository it is run in.
                     The steps are the caller's board's (`[[test]]` in `boards/<id>.toml`: a session of a board's cards, or `--board ID`), else
                     Debussy's own in a checkout of Debussy: ruff (lint, format), lint-imports, mypy, pytest with its coverage floor, then the
                     console's lint, tests, types and its end-to-end run. A light step runs here; a heavy one is a job of the queue
                     (`debussy run`), one per step, waited for here, in line when this runs under a job. `--list` says what would run and runs
                     nothing; `--detach` queues one job for the whole suite and prints its id (`debussy run wait --id N`). When every step
                     passed in the session of a card, its tree is measured: one line `measured` in the card's journal, which this prints;
                     a measure that cannot be taken is said on stderr, and the tests still pass (ADR 0072). A step may write a report of
                     named numbers (`Step.report`: Debussy's own last step does, a board's step that declares `report` too): its file is erased before the steps, its text goes to the
                     measure as it is, and a failing report step is said and fails nothing. Each step is timed (a light one here, a heavy one from its job's start
                     to its end, the wait in line left out) and the durations go to the measure beside the report's numbers.
                     `--fast` runs the fast track, Debussy's own, under 3 minutes on the CI, in two lanes: pytest without its slow tests (`-m 'not slow'`) nor its
                     coverage floor, no end-to-end run, and a light report without coverage nor console complexity,
                     the tests it counts leaving out the slow ones and the e2e; it measures all the same; a board's own steps have no fast
                     track, `--fast` runs them all and says so. `--lane python|console` runs one lane of the track (the CI's: one runner each) and measures nothing.
                     The full track has two more, the e2e of the console's pages (`pages`) and of its longest file (`sessions`); `console` keeps the extensions'.
                     Run from a checkout of Debussy for no instance (not by an installed one, nor by the checkout an instance runs,
                     `init --dev`), it runs Debussy's own steps, never a board's, on a runtime of its own (a temporary one, removed at the
                     end): no instance's ledger is opened nor migrated and no job is written in one. No session shares the machine there: the steps
                     that can run side by side do (`Step.after`, `debussy_cli.abreast`), none through the queue. Nothing is measured, said on stderr,
                     and `--detach` is refused (INVALID, exit 2): the instance's `debussy test --detach` detaches and measures (ADR 0075).
                     For an instance, the checkout is that instance's Debussy: its board's steps run and its card is measured, as installed.

`apply` prints what it runs as it runs, `test` too; a failure exits 1. `steps_for` and `default_steps` are pure: they say what runs."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Annotated, Literal, get_args

import typer

from debussy import git
from debussy.board import TestStepView
from debussy.card import Measure
from debussy.instance import Waiting
from debussy.kernel import settings as kernel_settings
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.clock import seconds
from debussy.kernel.errors import DomainError, invalid, refused
from debussy.kernel.instance import debussy_version
from debussy.kernel.work import Work
from debussy.queue import inside_a_job
from debussy.runtime import UpdateCheck, UpdateNotes, locked
from debussy_cli import abreast, stack, wiring
from debussy_cli.abreast import Step
from debussy_cli.common import Json, caller_of, guarded, output
from debussy_cli.run import follow
from debussy_cli.stack import Command, Site


def way_out() -> str:
    """What a person does when an update failed after its merge: an update to the version that runs, which is a pull request that pins it again
    (ADR 0064 D6)."""
    v = debussy_version()
    return f"the way out is an update to {v} (`debussy update apply --version {v}`: a pull request that pins it again)"


def sync_step(s: Site) -> Command:
    """The Python packages of the instance's project, whose environment runs Debussy (its `.venv`), as its lockfile follows the pin. `--locked`: the lockfile is never rewritten in the root; a pin
    without a consistent lock fails here, with uv's reason."""
    return Command("sync", ("uv", "sync", "--locked"), Path(sys.prefix).parent)


_timer = time.monotonic
REPORT_FILE = ".venv/debussy-report.json"  # in `core/`, beside the coverage data the report reads


Lane = Literal["python", "console", "pages", "sessions"]


def lanes(fast: bool) -> tuple[Lane, ...]:
    """The parts of a track, a runner each on the CI (`debussy test --lane`); `report` belongs to none. `pages` and `sessions` are of the e2e,
    which the fast track leaves out."""
    every: tuple[Lane, ...] = get_args(Lane)
    return every[:2] if fast else every


def default_steps(root: Path, fast: bool = False, lane: Lane | None = None) -> list[Step]:
    """Debussy's own steps in the checkout `root`: what to pass before pushing. Heavy: mypy, pytest (on every core), the console's typecheck and
    its end-to-end run (the one that opens Chromium); light: the rest, each a single quick process. The last, `report`, writes the report of
    named numbers the measure keeps (coverage, complexity, debts: `core/tools/report.py`), after the tests it reads. The fast track (`fast`)
    is the full one without the e2e: pytest without the tests marked slow nor the coverage floor, then a light `report --fast` (tests,
    Python complexity, debts: no coverage, no console complexity). A lane (`python`: ruff to pytest; `console`: the generated types to the
    console's tests, then the extensions' e2e when not `fast`; `pages`: the e2e of the console's pages; `sessions`: that of its longest file) is
    one part of the track, without the report, which reads them all: the CI runs one per runner. They are given in an order that holds one
    after the other; `after` says which of them could not run beside another."""
    core, console = root / "core", root / "core" / "console"
    # before the console's steps, the first to need its dependencies: the python lane of the fast track installs neither Node nor a package of it on the CI
    install = [] if (console / "node_modules").is_dir() else [Step("install", ("pnpm", "install", "--frozen-lockfile"), console)]
    pytest = ("-m", "not slow", "--junitxml=.venv/junit-pytest.xml") if fast else ("--cov", "--junitxml=.venv/junit-pytest.xml")
    python = [
        Step("ruff", ("uv", "run", "ruff", "check"), core),
        Step("format", ("uv", "run", "ruff", "format", "--check"), core),
        Step("imports", ("uv", "run", "lint-imports"), core),
        Step("mypy", ("uv", "run", "mypy"), core, True),
        Step("pytest", ("uv", "run", "pytest", "-n", "auto", *pytest), core, True),
    ]
    node = [
        *install,
        Step("types", ("pnpm", "gen"), console, after=("install",)),  # the gateway's and Nuxt's: the three steps below read them
        Step("lint", ("pnpm", "lint"), console, after=("types",)),
        Step("typecheck", ("pnpm", "typecheck"), console, True, after=("types",)),  # before `test`: a type error shows sooner
        Step("test", ("pnpm", "test"), console, after=("types",)),
    ]
    # the e2e alone: it builds the console, which writes over the types the steps above read, and it takes every core
    checks = tuple(x.id for x in (*python, *node))

    def e2e(script: str) -> list[Step]:
        return [] if fast else [Step("e2e", ("pnpm", script), console, True, after=("install", *checks))]

    if lane is not None:
        if lane not in lanes(fast):
            raise ValueError(f"unknown lane {lane!r}: {', '.join(lanes(fast))}")
        return {
            "python": python,
            "console": [*node, *e2e("e2e:extensions")],
            "pages": [*install, *e2e("e2e:pages")],
            "sessions": [*install, *e2e("e2e:sessions")],
        }[lane]
    if fast:  # the report is light: no coverage, no ESLint, and it reads the JUnit files of pytest and the console only
        report = Step("report", ("uv", "run", "python", "tools/report.py", "--fast", REPORT_FILE), core, False, core / REPORT_FILE, checks)
    else:
        report = Step("report", ("uv", "run", "python", "tools/report.py", REPORT_FILE), core, True, core / REPORT_FILE, ("e2e",))
    return [*python, *node, *e2e("e2e"), report]


def steps_for(declared: Sequence[TestStepView], root: Path, fast: bool = False, lane: Lane | None = None) -> list[Step] | None:
    """The steps to run in the repository at `root`: those the board declares (every one: a board's steps have no fast track), else Debussy's
    own when `root` is a checkout of Debussy (its fast track when `fast`, one lane of it when `lane`), else None: nothing says what to run."""
    if declared:
        return [Step(x.id, tuple(x.argv), root / x.cwd, x.heavy, root / x.cwd / x.report if x.report else None) for x in declared]
    return default_steps(root, fast, lane) if (root / "core" / "cli" / "debussy_cli").is_dir() else None


def repository(s: Site) -> Path | None:
    """The root of the tree this runs in (a card's session works in its own tree, not in Debussy's clone), else Debussy's checkout."""
    return git.root(Path.cwd()) or s.home


update_app = typer.Typer(
    help="Debussy's updates: check (the versions published above the running one), notes (what they ask of the instance), apply (this checkout brought up to date).",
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
    if c.latest is None:
        state = "nothing published yet"
    elif c.up_to_date:
        state = f"up to date (latest {c.latest})"
    else:
        state = f"{len(c.behind)} version{'s' if len(c.behind) > 1 else ''} behind: {', '.join(c.behind)} (latest {c.latest})"
    mode = " (channel nightly)" if c.channel == "nightly" else ""
    return f"debussy {c.running}{mode}\n{state}\nsource {c.source}"


@update_app.command()
@guarded
def notes(
    since: Annotated[str | None, typer.Option("--from", help="The version the instance is at (default: the one that runs).")] = None,
    until: Annotated[str | None, typer.Option("--to", help="The version it goes to (default: the last of its channel).")] = None,
    as_json: Json = False,
) -> None:
    """What the versions between two ask of the instance: the forms they stopped reading, the files to move, how to check."""
    found = wiring.debussy().runtime.notes(since, until)
    if found.partial:
        typer.echo(found.partial, err=True)
    output(found, as_json, notes_text)


def notes_text(n: UpdateNotes) -> str:
    if not n.notes:
        return f"nothing to put right between {n.since} and {n.until}"
    count = f"{len(n.notes)} note{'s' if len(n.notes) > 1 else ''}"
    body = "\n\n".join(f"## {x.version} · {x.title}\n{x.text.strip()}" for x in n.notes)
    return f"debussy {n.since} → {n.until} : {count}\n{body}"


def moved(waiting: Waiting) -> bool:
    """Whether the update wrote anything: a pin moved in place, or a gesture waiting in the draft."""
    return not waiting.armed or bool(waiting.subjects)


@update_app.command()
@guarded
def apply(
    version: Annotated[
        str | None, typer.Option(help="The version an installed Debussy goes to (default: the last of its channel).")
    ] = None,
) -> None:
    """Bring Debussy up to date: it moves to a version of its channel, its instance's pin with it. Refused from a checkout."""
    s = Site.of(wiring.settings())
    if s.home is not None:
        raise refused("FROM_CHECKOUT", "ce Debussy tourne depuis un checkout : il ne se met pas à jour (ADR 0064 D2)")
    d = wiring.debussy()
    d.instance.ensure_aligned()  # a root behind its remote: `align` first, before any lock, any copy
    from debussy_cli.instance import aligned, follower  # the instance's verbs name this module: imported here, not above

    follows = follower(d, s)
    running = stack.running(s)
    ask = lambda v: d.runtime.update(v, agreed=True)  # noqa: E731  what a folder with no draft does while a start runs: ask, never wait for the switch
    waiting = d.instance.update(caller_of(d), version, lock=locked, follow=ask if running is not None else follows)
    if not waiting.armed:
        typer.echo(
            "the instance's pin moved in place, no pull request (its folder keeps no draft); `debussy start` applies the ledger's migrations"
        )
    elif running is not None:
        typer.echo(
            f"pin written in the draft ({'; '.join(waiting.subjects)}): the debussy start that runs (pid {running}) publishes it, "
            "aligns the root and updates, syncing and restarting on the new version"
        )
    else:
        done = d.instance.publish(caller_of(d), follows)
        typer.echo(f"published {done.title}: {done.url}\n{aligned(done.aligned)}")
        typer.echo("up to date; `debussy start` applies the ledger's migrations")
    if moved(waiting):
        typer.echo(f"what changed: `debussy update notes --from {debussy_version()}`")


@guarded
def run_tests(
    board: Annotated[str, typer.Option(help="The board whose test steps to run (a session reads its own board's).")] = "",
    list_steps: Annotated[bool, typer.Option("--list", help="Say what would run, light or heavy, and run nothing.")] = False,
    fast: Annotated[
        bool,
        typer.Option(
            "--fast", help="Debussy's fast track, under 3 minutes on the CI, in two lanes: no slow test, coverage nor e2e; it measures."
        ),
    ] = False,
    lane: Annotated[
        str | None,
        typer.Option(
            "--lane",
            help="Only one lane of the track, `python`, `console` or, not with `--fast`, `pages`, `sessions` (what the CI runs, one per runner); it measures nothing.",
        ),
    ] = None,
    detach: Annotated[
        bool, typer.Option(help="Queue one job for the whole suite, print its id and leave (`debussy run wait --id N`).")
    ] = False,
    timeout: Annotated[
        int | None, typer.Option(help="The most seconds each heavy step, or the detached suite, may run (default: the line's).")
    ] = None,
) -> None:
    """Run the steps to pass before pushing, in this repository's tree: the board's (`[\\[test]]`), else Debussy's own. A light step runs
    here, a heavy one goes through the queue (from a checkout, for no instance, all run here, several at once); the first failure stops the rest (exit 1). `--list` says what would run. `--fast`, Debussy's
    fast track: the checks under 3 minutes on the CI, in two lanes, the full suite left for later; it measures, without coverage. `--lane python|console|pages|sessions`: one lane of the track (the CI's), nothing measured. For a long suite (a tool call has a time
    limit) `--detach`, then `debussy run wait --id N`. Any other heavy command: `debussy run -- <command>`."""
    settings = wiring.settings()
    if kernel_settings.checkout() is None or settings.instance is not None:
        _suite(settings, board, list_steps, fast, lane, detach, timeout, isolated=False)
        return
    if detach:
        raise invalid(
            "CHECKOUT",
            "depuis un checkout, `debussy test` ne détache rien : c'est le `debussy test --detach` de l'instance qui détache et mesure",
        )
    runtime = tempfile.mkdtemp("debussy-test-")  # a runtime of its own: the instance's ledger is never opened (ADR 0075)
    try:
        _suite(replace(settings, runtime=Path(runtime)), "", list_steps, fast, lane, False, timeout, isolated=True)
    finally:
        shutil.rmtree(runtime, ignore_errors=True)


def _suite(  # type: ignore[no-untyped-def]
    settings, board: str, list_steps: bool, fast: bool, lane: str | None, detach: bool, timeout: int | None, *, isolated: bool
) -> None:
    """`run_tests` on `settings`. Isolated (run from a checkout), the steps are Debussy's own, several at once, the caller the Director,
    nothing measured."""
    s = Site.of(settings)
    d = wiring.debussy(settings if isolated else None)
    who = DIRECTOR if isolated else caller_of(d)
    if lane is not None and lane not in lanes(fast):
        raise invalid("LANE", f"couloir inconnu {lane!r} : {', '.join(lanes(fast))}")
    if not board and who.kind == "session":
        board = _board_of(d, who.ref)
    root = repository(s)
    declared = d.boards.test_steps(board) if board else []
    steps = steps_for(declared, root, fast, lane) if root else None
    if steps is None:
        typer.echo(
            f"TEST: this board declares no test step (boards/{board}.toml, [[test]]), and this is not Debussy's checkout"
            if board
            else "TEST: no board to take the steps from (--board ID) and this is not Debussy's checkout",
            err=True,
        )
        raise typer.Exit(1)
    if lane is not None and declared:
        raise invalid("LANE", f"le board {board} déclare ses étapes (boards/{board}.toml, [[test]]) : un board n'a pas de couloirs")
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
            ["debussy", "test", *(["--board", board] if board else []), *(["--fast"] if fast else []), *(["--lane", lane] if lane else [])],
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
    if isolated:
        most = abreast.at_once(os.cpu_count() or 1, os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")) if queued else 1
        began = _timer()
        if failed := abreast.run(steps, work, most, typer.echo, timeout):
            typer.echo(f"TEST: {failed}", err=True)
            raise typer.Exit(1)
        typer.echo(f"all {len(steps)} steps passed in {_timer() - began:.0f} s")
        typer.echo(
            f"TEST: lane {lane} only: nothing is measured, the report needs them all"
            if lane is not None
            else "TEST: run from a checkout, on a runtime of its own: nothing is measured, `debussy test` of the instance measures",
            err=True,
        )
        return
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
    if lane is not None:
        typer.echo(f"TEST: lane {lane} only: nothing is measured, the report needs them all", err=True)
        return
    assert root is not None
    _measure(d, who, root, report, {**timings, "total": sum(timings.values())}, "fast" if fast and not declared else "full")


def _board_of(d, session: str) -> str:  # type: ignore[no-untyped-def]
    """The board a session works for, through Card's home (its card's, or the board whose steward it is): empty when it has none."""
    try:
        return str(d.cards.home(session).board)
    except DomainError:
        return ""


def _measure(d, who, root: Path, report: str | None, timings: dict[str, float], suite: Literal["fast", "full"]) -> None:  # type: ignore[no-untyped-def]
    """Once every step passed in a card's session, the card's tree is measured (ADR 0072): a line of its journal, which this prints. A
    caller who is no session of a card measures nothing. A measure that cannot be taken is said on stderr and never fails the tests."""
    if who.kind != "session":
        return
    try:
        card = d.cards.home(who.ref).card
        if card:
            found = git.tree(root)
            if found is None:
                typer.echo(f"TEST: the tree was not measured: {root}: git says nothing", err=True)
                return
            typer.echo(d.cards.write(str(card), Measure(found, report, timings, suite), who).text)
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
