"""start: `debussy start`, one command for everything, and `debussy stop`, its Ctrl-C from another terminal.

    debussy start [--dev] [--build] [--no-console] [--init-only] [--gateway-port P] [--console-port P] [--listen ADDRESS]
    debussy stop

`start` creates the ledger and applies its missing migrations, installs and builds the console when needed, starts the gateway
and the console, waits until both answer, runs until Ctrl-C (or `debussy stop`), then stops them; if one dies, it stops the other
and exits 1. It shows the brand first (a terminal only), makes sure of what it needs (`preflight.ensure`: Claude Code reachable from the
shell, the Director's login set, asked for on a terminal; else it refuses, 1), makes the Director's key the gateway asks for (ADR 0027) before
starting it, refuses to serve the console where it must not (`stack.listen_refusal`: `--listen`, DEBUSSY_LISTEN_ADDRESS or `[listen]`
off loopback, ADR 0107; 1, before anything is launched, the same for the door of the runners, `[runners] listen`, which also gets its certificate here and says its fingerprint), and ends on a block: the version, the instance, the login and the one address to open, the console's. It starts for an instance: where it finds none, it offers to create one here (`debussy instance init`), on a
terminal only, and never in Debussy's checkout; in a folder that holds files, the answer it assumes is no. It says first which
Debussy runs, for which instance. --init-only stops after the ledger. A restart asked from the console or by the instance's session (`debussy
instance restart`, `debussy.instance`) stops the gateway and the console, reads the instance's definition again (its state stays where
it is; one that asks the console or the runners' door to listen where they must not keeps the site that runs), applies the migrations, and
starts them again; a definition that does not read fails the restart, said, and Debussy runs on as it was (`_resume`; asked before
the waiting began, the former definition is kept). An update asked
(`debussy update apply` while it runs, the console's « Mettre à jour ») prepares the new code while they run (`_update`): a checkout is
pulled and its packages synced; an installed Debussy has the ledger copied and its packages synced to the pin a merged pull request moved
(ADR 0064 D4 amended, D6; `Runtime.follow`: it writes no pin); both build the next console beside the one that serves. Then it stops them, switches to
the new console and runs this command again on the new code: down a second or so, the migrations applied as any start does. The cycle
says each stage (`Cycle.advance`) for the console. A step that fails stops nothing: Debussy keeps running as it was, and says the way out.
An installed Debussy builds its console in the instance's state (`stack.stage_console`). A second `start` on the same runtime is
refused. What runs is said by `stack.py`. Once everything is up and nothing is asked, this process becomes the waiter (`_wait.py`, the
standard library alone, ADR 0064 amended): it stops everything itself on a stop or a service that ended, and runs `start` again when a
restart, an update or a publication is asked; that start adopts the services on the site they run on (`_resume`) and goes on where the
waiting was."""

from __future__ import annotations

import signal
from collections.abc import Iterator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import replace
from pathlib import Path
from types import FrameType
from typing import Annotated, Any, Literal

import typer

from debussy.agent import remember_commands
from debussy.build import LedgerState, init_ledger
from debussy.instance import entries, inside_checkout
from debussy.kernel.director import Login
from debussy.kernel.errors import DomainError
from debussy.kernel.instance import debussy_version
from debussy.kernel.settings import Settings
from debussy.runtime import Cycle
from debussy_cli import brand, checkout, instance, preflight, stack, wiring
from debussy_cli.common import guarded
from debussy_cli.instance_agents import commands


@guarded
def start(
    dev: Annotated[bool, typer.Option("--dev", help="Run the console in dev mode (hot reload) instead of its build.")] = False,
    rebuild: Annotated[bool, typer.Option("--build", help="Build the console even if a build of these sources exists.")] = False,
    no_console: Annotated[bool, typer.Option("--no-console", help="The gateway only.")] = False,
    init_only: Annotated[bool, typer.Option("--init-only", help="Create the ledger, apply its migrations, and stop.")] = False,
    verbose: Annotated[
        bool, typer.Option("--verbose", help="Say where things are: the checkout Debussy runs from, the instance's folder, the ledger.")
    ] = False,
    gateway_port: Annotated[
        int | None, typer.Option(help="The gateway's port (default: DEBUSSY_GATEWAY_PORT, the instance's [ports] gateway, 3151).")
    ] = None,
    console_port: Annotated[
        int | None, typer.Option(help="The console's port (default: DEBUSSY_CONSOLE_PORT, the instance's [ports] console, 3150).")
    ] = None,
    listen: Annotated[
        str | None,
        typer.Option(
            help="The address the console listens on, a private IP address of this machine "
            "(default: DEBUSSY_LISTEN_ADDRESS, the instance's [listen] address, 127.0.0.1). The gateway always listens on 127.0.0.1."
        ),
    ] = None,
) -> None:
    """Start everything: the ledger and its migrations, then the gateway and the console, until Ctrl-C or `debussy stop`."""
    if (handed := stack.adopted()) is not None:  # the waiter ran this start again: the services run, something is asked
        return _resume(handed, dev=dev, console=not no_console, verbose=verbose, fixed=(gateway_port, console_port, listen))
    brand.banner()
    settings = wiring.settings()
    if settings.instance is None:
        settings = _an_instance(settings)
    # an option beats the environment and the file, now and at each restart
    s = _site(settings, gateway_port, console_port, listen)
    _listen_ok(s, dev, settings.directors.logins(), counted=False)
    preflight.ensure(settings)
    preflight.first_login(settings, s, console=not no_console)
    _listen_ok(s, dev, settings.directors.logins())
    if (pid := stack.running(s)) is not None:
        typer.echo(f"START: debussy is already up (pid {pid}); `debussy stop` stops it", err=True)
        raise typer.Exit(1)
    if lost := stack.reap(s):  # a start that was killed leaves its services listening, with no pid file: stop them, then start
        typer.echo(f"START: the services of a lost start were still listening (pids {', '.join(map(str, lost))}); stopped")
    i = settings.instance
    # no local path unless asked: the Director reads a version and a name, not where they sit on this machine
    runs = f"debussy {debussy_version()}" + ((f" (checkout {settings.home})" if verbose else " (dev)") if settings.home else "")
    typer.echo((f"{runs} for {i.id}" + (f" ({i.folder})" if verbose else "")) if i else runs)
    typer.echo(_ports_line(s))
    ledger = init_ledger(settings)
    typer.echo(_ledger_line(ledger, verbose))
    if init_only:
        return
    with _stops_as_ctrl_c():
        st = wiring.stack(s)
        why = _serve(s, st, settings, dev=dev, rebuild=rebuild, console=not no_console)
        _again_and_again(why, s, st, settings, dev=dev, console=not no_console, verbose=verbose, fixed=(gateway_port, console_port, listen))


def _resume(handed: dict[str, Any], *, dev: bool, console: bool, verbose: bool, fixed: tuple[int | None, int | None, str | None]) -> None:
    """A start the waiter ran again (`stack.adopted`): a watched file moved while the services ran. The services adopted on the site they
    run on, judged when they started (a restart judges the definition it reads against it, as `_again_and_again` does), the definition
    read again as a restart reads it, then the waiting of `start` where it was. On a definition that does not read, Debussy runs on as it
    was: a restart or an update asked fails, said; a publication waits for a gesture that asks it again. A hand-over of another version
    (the packages changed under the running start) is not taken: everything is stopped, said (1)."""
    if handed.get("version") != stack.HAND_OVER:
        why = "the waiting was handed over by another version of debussy start, which this one cannot take; everything is stopped"
        raise typer.Exit(stack.let_go(handed, f"START: {why}: `debussy start` starts it again"))
    s = stack.Site.handed(handed["site"])
    try:
        settings = _reread(wiring.settings().env, s)
    except DomainError as e:
        cycle = Cycle(s.runtime)
        if kind := cycle.take():
            _failed(cycle, str(e))
        typer.echo(f"{(kind or 'publish').upper()}: {e}; Debussy runs on as it was", err=True)
        stack.hand_back(handed)  # the files as they stand now: the waiter wakes on a request made again
        return
    with _stops_as_ctrl_c():
        st = wiring.stack(s)
        st.adopt(handed)
        why = _watch(s, st, settings, console=console, dev=dev)
        _again_and_again(why, s, st, settings, dev=dev, console=console, verbose=verbose, fixed=fixed)


@contextmanager
def _stops_as_ctrl_c() -> Iterator[None]:
    """`debussy stop` (SIGTERM, and systemd) and a closed terminal (SIGHUP) stop it as Ctrl-C does: the services, in their own sessions,
    would outlive a start that dies any other way."""
    previous = {n: signal.signal(n, _as_ctrl_c) for n in (signal.SIGTERM, signal.SIGHUP)}
    try:
        yield
    finally:
        for n, h in previous.items():
            signal.signal(n, h)


def _again_and_again(
    why: str,
    s: stack.Site,
    st: stack.Stack,
    settings: Settings,
    *,
    dev: bool,
    console: bool,
    verbose: bool,
    fixed: tuple[int | None, int | None, str | None],
) -> None:
    """Until neither a restart nor an update is asked: the definition read again and everything started again, the Director's key made,
    or read, before each start of the gateway; an update prepared (the next console built aside) is switched to, and its new code run
    in this process."""
    while why:
        if why == "update":
            Cycle(s.runtime).advance("switching")
            stack.switch_console(s)
            wiring.reexec()
        settings, s = _restarted(_again(settings, s, verbose), settings, s, fixed, dev)
        typer.echo(_ports_line(s))
        why = _serve(s, st, settings, dev=dev, rebuild=False, console=console)


def _site(settings: Settings, gateway: int | None, console: int | None, listen: str | None = None) -> stack.Site:
    """Where Debussy runs: `stack.Site.of`, the ports and the address an option fixed (not None) over it, and the two ports known to differ."""
    s = stack.Site.of(settings)
    if listen is not None:
        s = replace(s, listen=stack.option_listen(listen), listen_from="option")
    if gateway is not None:
        s = replace(s, gateway_port=stack.option_port("--gateway-port", gateway), gateway_from="option")
    if console is not None:
        s = replace(s, console_port=stack.option_port("--console-port", console), console_from="option")
    return stack.apart(s)


def _ports_line(s: stack.Site) -> str:
    """The line `debussy start` says first and after each restart: each port and where it came from; off loopback, the address the
    console listens on, on a line of its own."""
    ports = f"ports: gateway :{s.gateway_port} ({s.gateway_from}), console :{s.console_port} ({s.console_from})"
    return ports + (
        f"\nlisten {s.listen} ({s.listen_from}): the console is on the local network; the gateway stays on 127.0.0.1" if s.exposed else ""
    )


def _listen_ok(s: stack.Site, dev: bool, logins: list[Login], *, counted: bool = True) -> None:
    """Refuse (1) to start where the console must not listen (`stack.listen_refusal`), before anything is launched; `counted`: the
    logins' count is known (the first one may still be asked for, so the address alone is judged first)."""
    active = sum(x.state == "active" for x in logins) if counted else None
    if why := stack.listen_refusal(s, dev=dev, logins=active) or stack.runners_refusal(s, logins=active):
        typer.echo(f"START: {why}", err=True)
        raise typer.Exit(1)


def _restarted(
    again: Settings, settings: Settings, s: stack.Site, fixed: tuple[int | None, int | None, str | None], dev: bool
) -> tuple[Settings, stack.Site]:
    """For a restart: the definition read again and the site it gives (the options of the launch over it); one that asks the console to
    listen where it must not (`stack.listen_refusal`) is said, and the former one kept."""
    site = _site(again, *fixed)
    active = sum(x.state == "active" for x in again.directors.logins())
    if why := stack.listen_refusal(site, dev=dev, logins=active) or stack.runners_refusal(site, logins=active):
        typer.echo(f"RESTART: {why}; restarting with the former definition", err=True)
        Cycle(s.runtime).fail(why)
        return settings, s
    return again, site


def _update(s: stack.Site, st: stack.Stack, cycle: Cycle, settings: Settings, *, console: bool) -> bool:
    """An update taken (`debussy update apply`, the console), done as far as it can be while Debussy runs: the
    pin of its instance moved, its packages synced and, if the console's sources changed, the next console built beside the one that
    serves (blue-green). True: ready to stop, switch and run the new code (`wiring.reexec`), so the gateway and the console are down a
    second or so. A step that fails stops nothing: Debussy keeps running as it was, and says why."""
    return _update_installed(s, st, cycle, settings, cycle.phase().target, console=console)


def _update_installed(s: stack.Site, st: stack.Stack, cycle: Cycle, settings: Settings, target: str, *, console: bool) -> bool:
    """An installed Debussy's update, while it runs, to the pin a merge moved (the pull request « Pin Debussy N+1 », then `align`): the ledger
    copied and the packages synced (`Runtime.follow`: the pin is not written here), the next console's sources laid out and built beside the
    one that serves. A step that fails stops nothing: the packages may be the new version's, Debussy keeps running as it was, and the way out
    is an update to the version that runs (a pull request that pins it again), which is said."""
    runtime = wiring.debussy(settings).runtime
    typer.echo(f"updating to debussy {target}: the ledger copied, the packages synced, the console built aside while Debussy runs")

    def sync() -> None:
        st.run([checkout.sync_step(s)], logged=False)

    version = target
    try:
        version = runtime.follow(sync) or target
        if console:
            stack.stage_console(s, version=version, keep=(stack.SERVED,))
            st.run(stack.next_console_steps(s), logged=False)
    except (stack.StartError, DomainError) as e:
        why = e.why if isinstance(e, DomainError) else str(e)
        if console:  # the former sources again, whether or not the new ones were laid out
            with suppress(stack.StartError, DomainError):
                stack.stage_console(s, version=debussy_version(), keep=(stack.SERVED,))
        typer.echo(f"UPDATE: {e}; Debussy keeps running as it was; {checkout.way_out()}", err=True)
        return _failed(cycle, why)
    return _ready(cycle, f"to {version}, ")


def _failed(cycle: Cycle, why: str) -> bool:
    """An update that failed: said in its record, and over (nothing restarts)."""
    cycle.fail(why)
    cycle.settle(debussy_version())
    return False


def _ready(cycle: Cycle, moved: str = "") -> bool:
    typer.echo(f"update ready: {moved}Debussy stops a moment and runs again on the new code")
    cycle.advance("ready")
    return True


def _ledger_line(ledger: LedgerState, verbose: bool) -> str:
    """The ledger, its version and what was done to it; where it is only when asked."""
    return f"ledger {str(ledger.path) + ' ' if verbose else ''}v{ledger.version} ({ledger.what})"


def _again(settings: Settings, s: stack.Site, verbose: bool) -> Settings:
    """For a restart: the instance's definition read again (`_reread`), the ledger migrated. A definition that does not read any more
    keeps the former one, and says why."""
    try:
        again = _reread(settings.env, s)
    except DomainError as e:
        typer.echo(f"RESTART: {e}; restarting with the former definition", err=True)
        Cycle(s.runtime).fail(str(e))
        return settings
    ledger = init_ledger(again)
    typer.echo(_ledger_line(ledger, verbose))
    return again


def _reread(env: Mapping[str, str], s: stack.Site) -> Settings:
    """The instance's definition read again where Debussy runs: its folder and its state where they are (a changed id does not move it)."""
    return Settings.from_env({**env, "DEBUSSY_RUNTIME": str(s.runtime)} | ({"DEBUSSY_INSTANCE": str(s.instance)} if s.instance else {}))


def _an_instance(settings: Settings) -> Settings:
    """Debussy starts for an instance: where none is found, a person is offered to create one here; without a terminal, or in
    Debussy's checkout (which holds none), it does not start (1)."""
    here = Path.cwd().resolve()
    if not wiring.interactive():
        typer.echo(
            f"START: no instance in {here} (no debussy.toml from here up, DEBUSSY_INSTANCE not set): start in an instance's folder, or create one with `debussy instance init`",
            err=True,
        )
        raise typer.Exit(1)
    if inside_checkout(here, settings):
        typer.echo(
            "START: no instance here, and Debussy's checkout holds none: `debussy instance init --folder <a folder of its own>`, then start there",
            err=True,
        )
        raise typer.Exit(1)
    n = entries(here)
    ask = (
        f"No instance in {here}, which holds {n} entries already. Create one here anyway?"
        if n
        else f"No instance in {here}. Create one here?"
    )
    if not typer.confirm(ask, default=not n):
        raise typer.Exit(1)
    made = instance.create(here)
    return Settings.from_env({**settings.env, "DEBUSSY_INSTANCE": str(made.instance.folder)}, cwd=here)


def _serve(s: stack.Site, st: stack.Stack, settings: Settings, *, dev: bool, rebuild: bool, console: bool) -> str:
    """Run the gateway and the console until Ctrl-C (""), a restart asked ("restart") or an update asked ("update"); a service that
    dies stops everything (1). `settings`: the Directors' key and logins are its own; the key is made before the gateway reads it."""
    settings.directors.key()
    remember_commands(s.runtime, commands())  # the gateway checks the commands an agent cites against these: it never imports the CLI
    try:
        if console:
            if dev and s.home is None:
                raise stack.StartError("--dev runs the console from Debussy's checkout, and this Debussy is installed")
            if stack.stage_console(s):
                typer.echo(f"console: the sources of debussy {debussy_version()} laid out in {s.console_dir}")
            if not dev and not rebuild and stack.reuse_console(s):
                typer.echo(f"console: the build of these sources set aside serves again ({s.console_dir / stack.SERVED})")
            st.run(stack.prepare_steps(s, dev=dev, build=rebuild))
            if not dev and stack.tolerant(s).layers != s.layers:
                typer.echo(
                    "console: built without the extensions' layers, one of them broke the build (see /extensions, and logs/build.log)"
                )
        stack.settle(s)  # the gateway reads the record at start: a stale one must not fail an extension whose layers serve
        if s.runners_listen:  # the door's certificate: made the first time, read after; a runner pins its fingerprint
            typer.echo(f"runners: the door listens on {s.runners_host}:{s.runners_port}, fingerprint {stack.certificate(s.runtime)}")
        st.up(stack.commands(s, dev=dev, console=console))
    except stack.StartError as e:
        typer.echo(f"START: {e}", err=True)
        raise typer.Exit(1) from None
    stack.mark_up(s)
    # what was taken is done once everything is up again; how it went is kept, for the console
    went = Cycle(s.runtime).settle(debussy_version())
    typer.echo(preflight.door(settings, s, console=console))
    if went == "update":
        _verify()
    return _watch(s, st, settings, console=console, dev=dev)


def _watch(s: stack.Site, st: stack.Stack, settings: Settings, *, console: bool, dev: bool) -> str:
    """The waiting of `_serve` once everything is up: until Ctrl-C (""), a restart asked ("restart") or an update asked and prepared
    ("update"); a publication asked is done on the way. While nothing is asked this process becomes the waiter (`stack.Watch`), which
    stops everything itself, or runs `start` again (`_resume`) when a request's file moves."""
    cycle = Cycle(s.runtime)
    watch = stack.Watch((*cycle.requests(), _publication(s)), s, lambda died: _ended(s, died))
    try:
        while True:
            died = st.wait(until=lambda: cycle.phase().state == "asked" or _publication_asked(s), watch=watch)
            if died == stack.RESTART:
                if _publication_asked(s):
                    _publish(settings)  # the one publisher: the Director's gestures, one at a time, whoever wrote them
                if cycle.phase().state != "asked":
                    continue
            if died != stack.RESTART or cycle.take() != "update":
                break
            if _update(s, st, cycle, settings, console=console and not dev):  # nuxt dev serves the sources: nothing to build aside
                return "update"  # the finally below stops everything first
    finally:
        st.down()
        stack.mark_down(s)
    if died == stack.RESTART:
        typer.echo("restarting: the instance's definition is read again")
        return "restart"
    if died:
        typer.echo(_ended(s, died), err=True)
        raise typer.Exit(1)
    typer.echo(_ended(s, ""))
    return ""


def _ended(s: stack.Site, died: str) -> str:
    """What is said once everything is stopped: after a stop asked (""), or after the service `died` ended. The waiter says it too."""
    return f"START: {died} stopped; everything is stopped (logs in {s.logs})" if died else "stopped"


def _publication(s: stack.Site) -> Path:
    """The file by which a gesture of the Director asks a publication: `<runtime>/PUBLISH`."""
    return s.runtime / "PUBLISH"


def _publication_asked(s: stack.Site) -> bool:
    """Whether a gesture of the Director asked a publication (`_publication`): read from the file, never the ledger."""
    return _publication(s).exists()


def _publish(settings: Settings) -> None:
    """The publication a gesture of the Director asked, done here (card 331, T5): published, the root aligned, how it went kept for the
    console. An update the alignment finds is asked, never waited for: this loop takes it next. It never stops Debussy."""
    d = wiring.debussy(settings)

    def follow(version: str) -> Literal["asked", "moved"]:
        d.runtime.update(version, agreed=True)
        return "asked"

    try:
        done = d.instance.publish_asked(follow)
    except DomainError as e:
        typer.echo(f"PUBLISH: {e}", err=True)
        return
    if done is not None:
        typer.echo(f"publish: {done.state} {done.title}".rstrip())


def _verify() -> None:
    """After an update that went through: the instance's steward is asked to check that the boards came up. It never stops Debussy."""
    try:
        told = wiring.debussy().instance.verify()
    except DomainError as e:
        typer.echo(f"VERIFY: {e}", err=True)
        return
    typer.echo(f"the update is checked by session {told.session}: the boards, their cards")


def _as_ctrl_c(signum: int, frame: FrameType | None) -> None:
    raise KeyboardInterrupt


@guarded
def stop() -> None:
    """Stop the `debussy start` that is up, as Ctrl-C would: the gateway and the console with it. Nothing up is not an error."""
    s = stack.Site.of(wiring.settings())
    try:
        pid = stack.stop(s)
    except stack.StartError as e:
        typer.echo(f"STOP: {e}", err=True)
        raise typer.Exit(1) from None
    if pid is None and (lost := stack.reap(s)):
        typer.echo(f"stopped the orphaned services of a lost start (pids {', '.join(map(str, lost))})")
        return
    typer.echo("debussy is not running" if pid is None else f"stopped (pid {pid})")
