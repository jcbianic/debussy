"""stack: what `debussy start` runs together: the gateway and the console, prepared and supervised as one.

`Site` is where it runs: the checkout (none once Debussy is installed), the runtime, the instance's folder (if any), and the two ports,
each from the first that gives it: an option of `debussy start`, DEBUSSY_GATEWAY_PORT or DEBUSSY_CONSOLE_PORT, the instance's
`[ports]` (`debussy.toml`), then 3151 and 3150; `Site` keeps where each came from, for `debussy start` to say. The gateway listens on
127.0.0.1 always; the console on `listen`, from `--listen`, DEBUSSY_LISTEN_ADDRESS, `[listen] address`, then 127.0.0.1, and it is the
only service of the two that may listen off loopback (ADR 0107): `listen_refusal`, pure, says when `debussy start` must not start on it.
When `[runners] listen` is written, a third service, the door of the runners (`debussy_gateway.door`, ADR 0106 D6), listens in TLS on that
address (`runners_refusal`: the same refusals) with a certificate `certificate` makes once under the runtime and whose fingerprint it returns.
The gateway is given `DEBUSSY_START_PID`, this process's pid: the loop of `debussy start` takes the update, restart and publication requests, and the gateway refuses them (`NO_TAKER`) once it is gone.
`prepare_steps` and `commands` are pure (they read the filesystem, start nothing): they say what to run on a given `Site`.
`Stack` runs them: `run` (steps in order: install the console's dependencies, build it), `up` (start each service in its own process
group and wait until it answers), `wait` (block until one exits, a restart is asked, or until interrupted), `down` (stop them all). The processes, the
clock and the probe are injected, so the tests run it on fakes and once on a real process. Given a `Watch`, `wait` hands the waiting over to
the waiter (`_wait.py`, the standard library alone) once nothing is to be done; the start the waiter runs again when a watched file moves
(`adopted`) takes the services back (`Stack.adopt`).

The console reads the gateway's address when it runs (`NUXT_CORE_URL`), so a build serves any gateway: a marker in the build says
which sources it was made from, and a build from other sources (`sources_key`: after a pull, a change, a new version) is redone,
and the dependencies are installed again when the lockfile changes (`lock_key`). A build from other sources is set aside rather than
lost (`reuse_console`), and serves again when its sources do: the sets of layers an e2e goes through are built once each. Two starts of
one checkout prepare it one after the other (`preparing`), and share the build: the e2e starts several instances at once. The console is built with the layers of the extensions the
instance turns on (`Site.layers`, `DEBUSSY_CONSOLE_LAYERS`: nuxt.config.ts extends them; ADR 0057 D10), whose sources are part of `sources_key`. A build those layers break is made again without any (`Command.fallback`), the extensions at fault are recorded (`kernel.extension.condemn`) and the same sources are not tried again with them (`tolerant`); an update falls back the same way (446 C3). In a checkout it is built where it lives (`core/console`); an installed Debussy (a pinned
dependency of an instance, ADR 0015) carries its sources in its wheel (`SHIPPED`), and `stage_console` lays them out in the instance's
state (`<runtime>/console`) once per version of Debussy, before they are installed and built there.

While it is up, `debussy start` leaves its pid in `runtime/debussy.pid` (`mark_up`), so another terminal finds it (`running`) and
stops it as Ctrl-C would (`stop`: SIGTERM, which `debussy start` takes as Ctrl-C). When it is lost, its services stay listening: `orphans`
finds them through `/proc` where there is one, and otherwise (macOS) by asking `lsof` and `ps`, which come with the system."""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import ipaddress
import json
import os
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any

from debussy.kernel.errors import invalid
from debussy.kernel.extension import condemn, condemned, forgive, named_layers
from debussy.kernel.instance import (
    CONSOLE_PORT,
    GATEWAY_PORT,
    LOOPBACK,
    RUNNERS_PORT,
    Instance,
    Origin,
    debussy_version,
    is_port,
    port,
)
from debussy.kernel.settings import Settings, console_dir
from debussy_cli._wait import HAND_OVER as HAND_OVER  # the version of the hand-over `start` takes
from debussy_cli._wait import STOPS, Child, become, down, look
from debussy_cli._wait import adopted as adopted  # `start` asks it first: did the waiter wake it
from debussy_cli._wait import let_go as let_go  # what `start` does with a hand-over of another version

MARKER = ".built-from"
SERVED = ".output"
NEXT = ".output-next"  # beside .output: the next console, built while the current one serves, switched in once everything is down
ASIDE = "node_modules/.cache/debussy-builds"
KEPT_ASIDE = 3  # builds kept aside at most, the latest set aside first: an e2e goes through three sets of layers, and one that breaks
LOCKED = ".debussy-lock"
SOURCES = (
    "app",
    "i18n",
    "layers",
    "modules/fonts",
    "modules/icons",
    "public",
    "server",
    "nuxt.config.ts",
    "package.json",
    "pnpm-lock.yaml",
    "pnpm-workspace.yaml",
    "tsconfig.json",
)
# ^ what the console is built from; the same list as the wheel's force-include (core/cli/pyproject.toml)
LINT_TOOLS = ("lint/debussy.mjs", "lint/nuxt-maps.mjs")
# ^ shipped with the wheel too, outside SOURCES: the build does not read them (a change to them must not rebuild the console), an extension's
#   repository loads `layer-calls` from them (ADR 0104 D1)
SHIPPED = Path(__file__).parent / "console"
STAGED = ".debussy-version"
PIDFILE = "debussy.pid"
LAYERS = "DEBUSSY_CONSOLE_LAYERS"
LISTEN = "DEBUSSY_LISTEN_ADDRESS"
EXPOSED = "DEBUSSY_LISTEN_EXPOSED"  # for the gateway: the hub listens off loopback, so the key opens no door
START_PID = "DEBUSSY_START_PID"  # for the gateway: the pid of the `debussy start` that launched it, whose loop takes the update, restart and publication requests
HOSTS = "DEBUSSY_CONSOLE_HOSTS"  # for the console: the `Host` values it answers to (`server/middleware/hub.ts`), comma-separated
RESTART = "restart"  # what `Stack.wait` says when it stops for a restart, not for a service that died


def _listen(env: Mapping[str, str], instance: Instance | None) -> tuple[str, Origin]:
    """The address the console listens on and where it came from: the environment's, else the instance's file if it writes one, else loopback."""
    if given := env.get(LISTEN, "").strip():
        return given, "environment"
    if instance and instance.listen_written:
        return instance.listen, "debussy.toml"
    return LOOPBACK, "default"


def option_listen(value: str) -> str:
    """An address an option of `debussy start` gives: its text; whether it may be listened on is `listen_refusal`'s."""
    if not value.strip():
        raise invalid("LISTEN", "adresse invalide : --listen vaut « », il faut une adresse IP privée de cette machine")
    return value.strip()


def option_port(flag: str, value: int) -> int:
    """A port an option of `debussy start` gives: the same rule as the environment's and the file's."""
    if not is_port(value):
        raise invalid("PORT", f"port invalide : {flag} vaut « {value} », il faut un nombre de 1 à 65535")
    return value


def apart(s: Site) -> Site:
    """`s` once its two ports are known to differ, whatever sources gave them (an option, the environment, the file); else invalid."""
    if s.gateway_port == s.console_port:
        raise invalid(
            "PORT",
            f"port invalide : le gateway ({s.gateway_from}) et la console ({s.console_from}) auraient tous deux le port {s.gateway_port}, "
            "il leur en faut deux distincts",
        )
    return s


@dataclass(frozen=True)
class Site:
    home: Path | None
    runtime: Path
    gateway_port: int = GATEWAY_PORT
    console_port: int = CONSOLE_PORT
    instance: Path | None = None  # the instance's folder, handed to the gateway, so the sessions it runs know it too
    gateway_from: Origin = "default"
    console_from: Origin = "default"
    layers: tuple[Path, ...] = ()
    listen: str = LOOPBACK
    listen_from: Origin = "default"
    runners_listen: str = ""  # the address the door of the runners listens on, as written; "" when `[runners]` is left out: no door
    runners_port: int = RUNNERS_PORT
    runners_from: Origin = "default"
    layer_names: tuple[str, ...] = ()

    @classmethod
    def of(cls, s: Settings) -> Site:
        """Where Debussy runs by its settings: the environment, then the instance's file, then the defaults (an option comes over
        them, in `debussy start`; `apart` then checks the ports are two)."""
        (gateway, gateway_from), (console, console_from) = (
            port(s.env, "gateway", s.instance),
            port(s.env, "console", s.instance),
        )
        folder = s.instance.folder if s.instance else None
        listen, listen_from = _listen(s.env, s.instance)
        door = (s.instance.runners_listen, s.instance.runners_port, "debussy.toml") if s.instance and s.instance.runners_listen else ("",)
        layers = named_layers(s.instance)
        site = cls(
            s.home, s.runtime, gateway, console, folder, gateway_from, console_from, tuple(layers.values()), listen, listen_from, *door
        )
        return replace(site, layer_names=tuple(layers))

    def plain(self) -> dict[str, Any]:
        """The site as the hand-over carries it, in JSON (`handed` reads it back): its paths as text."""
        values = {f.name: getattr(self, f.name) for f in fields(self)}
        return {k: str(v) if isinstance(v, Path) else [str(x) for x in v] if isinstance(v, tuple) else v for k, v in values.items()}

    @classmethod
    def handed(cls, d: Mapping[str, Any]) -> Site:
        """The site a hand-over carries (`plain`): where the services the waiter hands back run, as they were judged when they started."""
        home, instance = (None if d[k] is None else Path(d[k]) for k in ("home", "instance"))
        paths = {"home": home, "runtime": Path(d["runtime"]), "instance": instance, "layers": tuple(map(Path, d["layers"]))}
        return cls(**{**d, **paths, "layer_names": tuple(d["layer_names"])})

    @property
    def console_dir(self) -> Path:
        return console_dir(self.home, self.runtime)

    @property
    def build_env(self) -> dict[str, str]:
        """What the console's build reads of the site: the extensions' layers, if any."""
        return {LAYERS: os.pathsep.join(map(str, self.layers))} if self.layers else {}

    @property
    def console_env(self) -> dict[str, str]:
        """What the console reads of the site when it runs (built or in dev): the gateway's address, and the layers."""
        return {"NUXT_CORE_URL": self.gateway_url} | self.build_env

    @property
    def logs(self) -> Path:
        return self.runtime / "logs"

    @property
    def gateway_url(self) -> str:
        return f"http://127.0.0.1:{self.gateway_port}"

    @property
    def exposed(self) -> bool:
        """Whether the console listens off loopback: anything but an IP address of loopback (a name counts, though it is refused)."""
        ip = _ip(self.listen)
        return not (ip and ip.is_loopback)

    @property
    def local(self) -> bool:
        """Whether nothing listens off loopback, neither the console nor the door of the runners (card 413): only then may the console's
        door found the first login, on the key a link carries."""
        door = _ip(self.runners_listen) if self.runners_listen else None
        return not self.exposed and (not self.runners_listen or bool(door and door.is_loopback))

    @property
    def console_url(self) -> str:
        return f"http://{self._host}:{self.console_port}"

    @property
    def console_hosts(self) -> tuple[str, ...]:
        """The `Host` values the console answers to: the address and the port it listens on, nothing else; on loopback, its names too."""
        names = (self._host,) if self.exposed else ("127.0.0.1", "localhost", "[::1]")
        return tuple(f"{n}:{self.console_port}" for n in names)

    @property
    def runners_host(self) -> str:
        return f"[{self.runners_listen}]" if ":" in self.runners_listen else self.runners_listen

    @property
    def _host(self) -> str:
        return f"[{self.listen}]" if ":" in self.listen else self.listen


def _ip(address: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(address)
    except ValueError:
        return None


def listen_refusal(s: Site, *, dev: bool, logins: int | None = None) -> str | None:
    """Why `debussy start` must not start on this `Site`'s address, in a line that says what to change; None when it may. Loopback is
    always fine. Off it, the console is on the local network (ADR 0107), so it refuses: an address that is no IP (a name), every
    interface (0.0.0.0, ::), an address that is not private, `--dev` (the dev server holds no door), and no active login (`logins`
    counts them; None: not counted yet, the address alone is judged)."""
    fix = "set `[listen] address` in debussy.toml, DEBUSSY_LISTEN_ADDRESS or --listen to a private IP address of this machine"
    return _refusal(s.listen, s.listen_from, fix, "the console", dev=dev, logins=logins)


def runners_refusal(s: Site, *, logins: int | None = None) -> str | None:
    """Why `debussy start` must not open the door of the runners on this `Site`'s address (ADR 0106 D6): the refusals of `listen_refusal`,
    but `--dev`, which is the console's. None when no door is asked for (`runners_listen` is empty) or when it may."""
    if not s.runners_listen:
        return None
    fix = "set `[runners] listen` in debussy.toml to a private IP address of this machine, or leave `[runners]` out"
    return _refusal(s.runners_listen, s.runners_from, fix, "the door of the runners", dev=False, logins=logins)


def _refusal(address: str, origin: Origin, fix: str, what: str, *, dev: bool, logins: int | None) -> str | None:
    ip, here = _ip(address), f"the address {address} (from {origin})"
    if ip is None:
        return f"{here} is not an IP address: a name may point anywhere. {fix}"
    if ip.is_unspecified:
        return f"{here} listens on every interface, the public ones too. {fix}"
    if ip.is_loopback:
        return None
    if not ip.is_private:
        return f"{here} is not a private address: {what} is never put on a public network. {fix}"
    if dev:
        return f"--dev is refused off loopback ({here}): its dev server holds no door. Start without --dev, or listen on 127.0.0.1"
    if logins == 0:
        return f"no Director has an active login, and the key opens no door off loopback ({here}): `debussy director invite <login>`, open the link, then start again"
    return None


class StartError(Exception):
    """What stopped the start: one line, the log's tail when a service died."""


@dataclass(frozen=True)
class Command:
    """One thing to run. `url`: for a service, where it answers once ready. `marker`: written after a successful run."""

    name: str
    argv: tuple[str, ...]
    cwd: Path
    env: Mapping[str, str] = field(default_factory=dict)
    url: str = ""
    marker: tuple[Path, str] | None = None
    origin: Origin | None = None
    fallback: Command | None = None  # a build without the extensions' layers, run when this one fails
    on_failure: Callable[[str], None] | None = None
    on_success: Callable[[], None] | None = None
    inherit: bool = True  # False: `env` is the whole environment of the command, not added to this process's (a test step, ADR 0075)


def stage_console(s: Site, shipped: Path | None = None, version: str | None = None, keep: tuple[str, ...] = ()) -> bool:
    """Lay the console's sources out in the instance's state, when Debussy is installed and they come from another version, or are other
    than those shipped (or are not there): the former sources and build go, its dependencies (`node_modules`) stay for pnpm to update,
    and so do the entries of `keep` (an update keeps the build that serves, `.output`, while it lays the next sources out aside). True
    when it staged them."""
    if s.home is not None:
        return False
    shipped, v, c = shipped or SHIPPED, version or debussy_version(), s.console_dir
    # the same version with other sources (two commits under one `devN`, a wheel synced while Debussy runs) is staged again too
    same_version = (c / STAGED).is_file() and (c / STAGED).read_text().strip() == v
    if same_version and (not shipped.is_dir() or sources_key(shipped) == sources_key(c)):
        return False
    if not shipped.is_dir():
        raise StartError(f"the console's sources are not in this installation of Debussy ({shipped})")
    c.mkdir(parents=True, exist_ok=True)
    for p in c.iterdir():
        if p.name != "node_modules" and p.name not in keep:
            shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()
    shutil.copytree(shipped, c, dirs_exist_ok=True)
    (c / STAGED).write_text(v)
    return True


def sources_key(c: Path, layers: tuple[Path, ...] = ()) -> str:
    """A fingerprint of the console's sources (`SOURCES`, their paths and contents) and of the extensions' layers it is built with (each
    by its place in the list and its files): a build made from other sources, or with other layers, is redone."""
    h = hashlib.sha256()
    for root, name in [(c, n) for n in SOURCES] + [(layer, ".") for layer in layers]:
        p = root / name
        for f in sorted(x for x in p.rglob("*") if x.is_file()) if p.is_dir() else [p] if p.is_file() else []:
            label = f.relative_to(c) if root == c else Path("layer", str(layers.index(root)), f.relative_to(root))
            h.update(f"{label}\0".encode() + f.read_bytes() + b"\0")
    return h.hexdigest()[:16]


def lock_key(c: Path) -> str:
    lock = c / "pnpm-lock.yaml"
    return hashlib.sha256(lock.read_bytes()).hexdigest()[:16] if lock.is_file() else ""


def built_for(s: Site) -> str:
    """What a build is made for: the sources as they are, with the layers."""
    return sources_key(s.console_dir, s.layers)


def tolerant(s: Site) -> Site:
    """The site to build and serve: without its layers when the record condemns these sources with these layers (a build with them
    already broke, so it is not tried again until a source or a layer changes)."""
    broken = s.layers and condemned(s.runtime).get("for") == sources_key(s.console_dir, s.layers)
    return replace(s, layers=(), layer_names=()) if broken else s


def settle(s: Site) -> None:
    """Once the console is prepared: a record that is not for these sources and layers is dropped. The console that serves is not the
    one it condemned (a return to sources already built, a layer fixed, an extension removed), so its extensions are not at fault."""
    record = condemned(s.runtime)
    if record and record["for"] != sources_key(s.console_dir, s.layers):
        forgive(s.runtime)


def _cause(line: str) -> str:
    """That line of the log, 300 characters at most, and what happened to the console."""
    return f"{line.strip()[:300]} — la console a démarré sans aucune couche d'extension (journal : logs/build.log)"


def _blame(s: Site, log: str) -> None:
    """Record the build with the layers as broken, and which extensions' layers the log names (all of them, when it names none)."""
    lines = log.splitlines()
    failed: dict[str, str] = {}
    for name, layer in zip(s.layer_names, s.layers, strict=False):
        places = {str(layer), str(layer.resolve())}
        if line := next((x for x in lines if any(p in x for p in places)), None):
            failed[name] = _cause(line)
    for name in s.layer_names if not failed else ():
        failed[name] = _cause("non attribuée")
    condemn(s.runtime, sources_key(s.console_dir, s.layers), failed)


def _build(s: Site, env: Mapping[str, str], marker: Path) -> Command:
    """The console's build for the site `s` (marker at `marker`): with layers, it carries its fallback, the build without them. Nuxt is run
    itself, so that a start stopped while it builds stops the build: `pnpm build`, killed, leaves it at work, and Nuxt refuses any other."""
    argv = (str(s.console_dir.absolute() / "node_modules" / ".bin" / "nuxt"), "build")  # run in that folder, whatever names it
    # The bundler's allocator gives back at once what it frees: 290 MB less at the build's peak, for no more CPU.
    env = {"MIMALLOC_PURGE_DELAY": "0", **env}
    build = Command("build", argv, s.console_dir, {**s.build_env, **env}, marker=(marker, built_for(s)))
    if not s.layers:
        return build
    bare = replace(s, layers=(), layer_names=())
    fallback = Command("build-bare", argv, s.console_dir, dict(env), marker=(marker, built_for(bare)))
    return replace(build, fallback=fallback, on_failure=lambda log: _blame(s, log), on_success=lambda: forgive(s.runtime))


def next_console_steps(s: Site) -> list[Command]:
    """For an update, while the console serves: its dependencies if the lockfile changed, and, if its sources changed, the next build
    beside the one that serves (`NEXT`: Nuxt builds where `CONSOLE_OUTPUT_DIR` says), to be switched in once everything is down."""
    s = tolerant(s)
    c = s.console_dir
    shutil.rmtree(c / NEXT, ignore_errors=True)
    steps = []
    locked = c / "node_modules" / LOCKED
    if not locked.is_file() or locked.read_text().strip() != lock_key(c):
        steps.append(install_step(s))
    marker = c / ".output" / MARKER
    if not marker.is_file() or marker.read_text().strip() != built_for(s):
        nxt = c / NEXT
        steps.append(_build(s, {"CONSOLE_OUTPUT_DIR": str(nxt)}, nxt / MARKER))
    return steps


def switch_console(s: Site) -> None:
    """Put the console built aside (`NEXT`) in place of the one that served; nothing built aside, nothing moves, and a build aside that
    is not for these sources (`built_for`) is dropped, not switched in. Everything is down."""
    s = tolerant(s)
    c = s.console_dir
    if (c / NEXT).is_dir():
        marker = c / NEXT / MARKER
        if marker.is_file() and marker.read_text().strip() == built_for(s):
            shutil.rmtree(c / ".output", ignore_errors=True)
            (c / NEXT).rename(c / ".output")
        else:
            shutil.rmtree(c / NEXT, ignore_errors=True)


@contextlib.contextmanager
def preparing(s: Site, say: Callable[[str], None]) -> Iterator[None]:
    """One start at a time prepares the console of a folder: the instances of a checkout share its dependencies and its build, and a start
    that waited (`say` tells it) finds them made. The folder itself is locked, by the process: a start that is killed lets go."""
    s.console_dir.mkdir(parents=True, exist_ok=True)
    folder = os.open(s.console_dir, os.O_RDONLY)
    try:
        try:
            fcntl.flock(folder, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            say("console: another start is preparing it, waiting…")
            fcntl.flock(folder, fcntl.LOCK_EX)
        yield
    finally:
        os.close(folder)


def reuse_console(s: Site) -> bool:
    """Before a start: a build made from other sources is set aside (`ASIDE`, at its fingerprint), and one made from these sources, if
    one was set aside, takes its place; at most `KEPT_ASIDE` stay aside. True when a build set aside serves again, and nothing is built."""
    s = tolerant(s)
    c, want = s.console_dir, built_for(s)
    served, aside = c / SERVED, c / ASIDE
    marker = served / MARKER
    made_from = marker.read_text().strip() if marker.is_file() else None
    if made_from == want:
        return False
    if made_from and made_from.isalnum() and (served / "server" / "index.mjs").is_file():
        aside.mkdir(parents=True, exist_ok=True)
        shutil.rmtree(aside / made_from, ignore_errors=True)
        served.rename(aside / made_from)
        os.utime(aside / made_from)
    kept = aside / want
    reused = (kept / "server" / "index.mjs").is_file()
    if reused:
        shutil.rmtree(served, ignore_errors=True)
        kept.rename(served)
    if aside.is_dir():
        for old in sorted(aside.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)[KEPT_ASIDE:]:
            shutil.rmtree(old, ignore_errors=True)
    return reused


def install_step(s: Site) -> Command:
    """The console's dependencies, as its lockfile pins them (the marker says which lockfile)."""
    c = s.console_dir
    return Command("install", ("pnpm", "install", "--frozen-lockfile"), c, marker=(c / "node_modules" / LOCKED, lock_key(c)))


def build_step(s: Site) -> Command:
    """The console's build, for these sources (the marker says which)."""
    return _build(s, {}, s.console_dir / ".output" / MARKER)


def prepare_steps(s: Site, *, dev: bool = False, build: bool = False) -> list[Command]:
    """What the console needs before it can run: its dependencies, and (not in dev) a build made from these sources."""
    s = tolerant(s)
    c = s.console_dir
    steps = []
    locked = c / "node_modules" / LOCKED
    if not locked.is_file() or locked.read_text().strip() != lock_key(c):
        steps.append(install_step(s))
    if not dev:
        marker = c / ".output" / MARKER
        made_for = marker.read_text().strip() if marker.is_file() else None
        if build or not (c / ".output" / "server" / "index.mjs").is_file() or made_for != built_for(s):
            steps.append(build_step(s))
    return steps


def commands(s: Site, *, dev: bool = False, console: bool = True) -> list[Command]:
    """The services, in the order they start: the gateway, the door of the runners when `[runners]` asks for one, then the console."""
    s = s if dev else tolerant(s)  # the dev server shows its own errors: it keeps the layers
    out = [
        Command(
            "gateway",
            (sys.executable, "-m", "debussy_gateway.app"),
            s.home or s.instance or s.runtime,
            {"DEBUSSY_RUNTIME": str(s.runtime), "DEBUSSY_GATEWAY_PORT": str(s.gateway_port)}
            | ({"DEBUSSY_HOME": str(s.home)} if s.home else {})
            | ({"DEBUSSY_INSTANCE": str(s.instance)} if s.instance else {})
            | ({EXPOSED: "1"} if s.exposed else {})
            | {START_PID: str(os.getpid())},
            url=f"{s.gateway_url}/health",
            origin=s.gateway_from,
        )
    ]
    if s.runners_listen:  # the door: a service of its own, in TLS, that the gateway's loopback never serves (ADR 0106 D6)
        out.append(
            Command(
                "runners",
                (sys.executable, "-m", "debussy_gateway.door"),
                out[0].cwd,
                {
                    k: v
                    for k, v in out[0].env.items()
                    if k in ("DEBUSSY_RUNTIME", "DEBUSSY_GATEWAY_PORT", "DEBUSSY_HOME", "DEBUSSY_INSTANCE")
                }
                | {"DEBUSSY_RUNNERS_ADDRESS": s.runners_listen, "DEBUSSY_RUNNERS_PORT": str(s.runners_port)},
                url=f"https://{s.runners_host}:{s.runners_port}/health",
                origin=s.runners_from,
            )
        )
    if console:
        # NITRO_SHUTDOWN_TIMEOUT: the stream each browser holds (`/api/changes`, ADR 0087) never ends, and Nitro waits 30 s for it by
        # default; a second, as the gateway does, and the stop is not left to `down`'s SIGKILL
        env = {**s.console_env, "HOST": s.listen, HOSTS: ",".join(s.console_hosts), "NITRO_SHUTDOWN_TIMEOUT": "1000"}
        # --no-memory-reducer: at rest, node gives back its memory and lets go of the code it compiled, and a page opened a few seconds after
        # another then takes the server twice its CPU, some 35 ms more before its first byte. It keeps some 60 MB for it (ADR 0126)
        argv = (
            ("pnpm", "exec", "nuxt", "dev", "--port", str(s.console_port), "--host", s.listen)
            if dev
            else ("node", "--no-memory-reducer", ".output/server/index.mjs")
        )
        out.append(Command("console", argv, s.console_dir, {**env, "PORT": str(s.console_port)}, url=s.console_url, origin=s.console_from))
    return out


TLS = "runners/tls"
VALID_DAYS = 3650  # a certificate is pinned by its fingerprint, never judged by its date; it is made once and never renewed by itself


_UNVERIFIED = ssl._create_unverified_context()  # the probe asks the door if it answers, not who it is (a runner pins the fingerprint)


def certificate(runtime: Path, *, run: Callable[..., subprocess.CompletedProcess[Any]] = subprocess.run) -> str:
    """The door's certificate, made once with `openssl` (self-signed, `<runtime>/runners/tls/cert.pem`, its key `key.pem` in 0600) and
    never made again by itself: a runner pins its fingerprint at `join`, so a new one sends every runner to join again (ADR 0064).
    Returns the fingerprint, the sha256 of the certificate (hex); no `openssl`, or one that fails, is a `StartError` that says why."""
    tls = runtime / TLS
    cert, key = tls / "cert.pem", tls / "key.pem"
    if not (cert.is_file() and key.is_file()):
        if shutil.which("openssl") is None:
            raise StartError("the door of the runners needs `openssl` to make its certificate, and it is not installed")
        tls.mkdir(parents=True, exist_ok=True)
        argv = ["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", str(VALID_DAYS)]
        made = run(
            [*argv, "-subj", "/CN=debussy-hub", "-keyout", str(key), "-out", str(cert)],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        if made.returncode != 0:
            cert.unlink(missing_ok=True)
            key.unlink(missing_ok=True)
            raise StartError(f"openssl could not make the door's certificate (exit {made.returncode}): {made.stderr.strip()[-300:]}")
        key.chmod(0o600)
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()


def http_ok(url: str) -> bool:
    """Something answers at `url`. A second for the connection, which the kernel takes or refuses at once, or drops (an address this machine
    no longer has); ten for the answer, since a service under load is up (`start` and `stop` reap one they take for lost)."""
    try:
        at = urllib.parse.urlsplit(url)
        socket.create_connection((at.hostname, at.port or 80), timeout=1).close()
        with urllib.request.urlopen(url, timeout=10, context=_UNVERIFIED if url.startswith("https:") else None):
            return True
    except urllib.error.HTTPError:
        return True
    except OSError, ValueError:
        return False


def _ask(argv: Sequence[str]) -> str:
    """The standard output of `argv`; "" when the command is missing, does not start or takes over 5 s (its exit code means nothing:
    `lsof -t` exits 1 when nobody listens). What cannot be read is never taken for ours."""
    try:
        return subprocess.run(list(argv), capture_output=True, text=True, timeout=5, check=False).stdout
    except OSError, subprocess.SubprocessError:
        return ""


def occupant(port: int, proc: Path = Path("/proc"), *, ask: Ask = _ask) -> tuple[int, str] | None:
    """The pid and the command name of what listens on `port`, or None when nobody does or it cannot be read."""
    reader = _processes(proc, ask)
    for pid in reader.listening(port)[:1]:
        if name := reader.name(pid):
            return pid, name
    return None


def hand_back(handed: Mapping[str, Any]) -> None:
    """The waiting handed back to the waiter, as it was handed over (`adopted`) but for where the watched files stand: now, so that
    what is asked waits for its file to move again."""
    become({**handed, "seen": look(handed["watch"])})


@dataclass(frozen=True)
class Watch:
    """What `Stack.wait` hands the waiter with the services once nothing is to be done: the files whose change asks for the full start
    (what `until` reads), the site the services run on (its runtime's pid file, removed when the waiter stops everything; the start it
    wakes adopts them there), and what is said once everything is stopped: `said("")` after a stop asked, `said(name)` after that service
    ended."""

    files: tuple[Path, ...]
    site: Site
    said: Callable[[str], str]


class Stack:
    def __init__(
        self,
        logs: Path,
        *,
        popen: Callable[..., subprocess.Popen[bytes]] = subprocess.Popen,
        run: Callable[..., subprocess.CompletedProcess[Any]] = subprocess.run,
        probe: Callable[[str], bool] = http_ok,
        occupant: Callable[[int], tuple[int, str] | None] = occupant,
        which: Callable[[str], str | None] = shutil.which,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        kill: Callable[[int, int], None] = os.killpg,
        say: Callable[[str], None] = lambda _: None,
        hand_over: Callable[[dict[str, Any]], None] = become,
    ):
        self._logs = Path(logs)
        self._popen, self._run, self._probe, self._which = popen, run, probe, which
        self._occupant = occupant
        self._clock, self._sleep, self._kill, self._say = clock, sleep, kill, say
        self._hand_over = hand_over
        self._procs: dict[str, subprocess.Popen[bytes] | Child] = {}

    def adopt(self, handed: Mapping[str, Any]) -> None:
        """Take back the services the waiter hands over (`adopted`): still children of this process, known by their pids."""
        self._procs = {name: Child(int(pid)) for name, pid in handed["pids"].items()}

    def run(self, steps: list[Command], *, logged: bool = True) -> None:
        """Run each step in order; the first that fails stops the rest. Its output goes to `logs/<name>.log`, or to the terminal
        when not `logged`."""
        self._logs.mkdir(parents=True, exist_ok=True)
        for st in steps:
            self._say(f"{st.name}…")
            self._need(st)
            log = self._logs / f"{st.name}.log"
            with open(log, "wb") if logged else contextlib.nullcontext() as out:
                rc = self._run(
                    list(st.argv),
                    cwd=st.cwd,
                    env={**(os.environ if st.inherit else {}), **st.env},
                    stdout=out,
                    stderr=subprocess.STDOUT if logged else None,
                    stdin=subprocess.DEVNULL,
                ).returncode
            if rc != 0 and st.fallback:  # a build the layers broke: the console is served without them
                if st.on_failure:
                    st.on_failure(log.read_text(errors="replace") if logged else "")
                self._say("the extensions' layers broke the build: building the console without them…")
                self.run([st.fallback], logged=logged)
                continue
            if rc != 0:
                raise StartError(f"{st.name} failed (exit {rc})" + (f":\n{_tail(log)}" if logged else ""))
            if st.marker:
                st.marker[0].parent.mkdir(parents=True, exist_ok=True)
                st.marker[0].write_text(st.marker[1])
            if st.on_success:
                st.on_success()

    def up(self, services: list[Command], timeout: float = 90.0) -> None:
        """Start each service and wait until it answers. On any failure the ones already started are stopped."""
        self._logs.mkdir(parents=True, exist_ok=True)
        try:
            for sv in services:
                self._need(sv)
                if sv.url and self._probe(sv.url):
                    where = f" (port from {sv.origin})" if sv.origin else ""
                    port = urllib.parse.urlsplit(sv.url).port
                    held = self._occupant(port) if port else None
                    if held:
                        raise StartError(
                            f"{sv.name}: {sv.url} already answers: pid {held[0]} ({held[1]}), not this instance's; "
                            f"free the port or set another{where}"
                        )
                    raise StartError(f"{sv.name}: {sv.url} already answers, something else is running there{where}")
                log = self._logs / f"{sv.name}.log"
                with open(log, "ab") as out:
                    proc = self._popen(
                        list(sv.argv),
                        cwd=sv.cwd,
                        env={**os.environ, **sv.env},
                        stdout=out,
                        stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL,
                        start_new_session=True,
                    )
                self._procs[sv.name] = proc
                deadline = self._clock() + timeout
                while not (sv.url and self._probe(sv.url)):
                    if proc.poll() is not None:
                        raise StartError(f"{sv.name} stopped at start (exit {proc.returncode}):\n{_tail(log)}")
                    if self._clock() > deadline:
                        raise StartError(f"{sv.name} did not answer on {sv.url} within {timeout:g} s:\n{_tail(log)}")
                    self._sleep(0.2)
                self._say(f"{sv.name} up on {sv.url}" if sv.url else f"{sv.name} up")
        except BaseException:
            self.down()
            raise

    def wait(self, until: Callable[[], bool] = lambda: False, watch: Watch | None = None) -> str | None:
        """Block until a service exits (its name), `until` says to stop (RESTART), or the user interrupts (None). With `watch`, once
        nothing is to be done, this process becomes the waiter (`hand_over`): it never returns, the waiter stops everything itself or
        runs the start again when a watched file moves from where it stood before `until` was asked."""
        try:
            signal.pthread_sigmask(signal.SIG_UNBLOCK, STOPS)  # a stop held across the waiter's exec back is taken here
            files = [str(f) for f in watch.files] if watch else []
            while True:
                seen = look(files)  # before `until` is asked: a file that moves after it wakes the waiter
                for name, proc in self._procs.items():
                    if proc.poll() is not None:
                        return name
                if until():
                    return RESTART
                if watch is not None:
                    self._hand_over(
                        {
                            "pids": {name: proc.pid for name, proc in self._procs.items()},
                            "watch": files,
                            "seen": seen,
                            "site": watch.site.plain(),
                            "pidfile": str(watch.site.runtime / PIDFILE),
                            "said": {name: watch.said(name) for name in ("", *self._procs)},
                            "every": 0.5,
                        }
                    )
                self._sleep(0.5)
        except KeyboardInterrupt:
            return None

    def down(self, grace: float = 5.0) -> None:
        """Stop every service: SIGTERM to its process group, SIGKILL for what is still there after `grace` seconds (`_wait.down`, which
        the waiter stops them with too)."""
        down(self._procs.values(), kill=self._kill, clock=self._clock, sleep=self._sleep, grace=grace)
        self._procs.clear()

    def _need(self, c: Command) -> None:
        exe = c.argv[0]
        if not (Path(exe).is_file() if os.sep in exe else self._which(exe)):
            raise StartError(f"{c.name}: `{exe}` not found")


Kill = Callable[[int, int], None]


def mark_up(s: Site, pid: int | None = None) -> None:
    """Debussy is up on this runtime: its pid and its gateway, for `running` and `stop`."""
    pidfile(s).write_text(json.dumps({"pid": pid or os.getpid(), "gateway": s.gateway_url}))


def mark_down(s: Site) -> None:
    pidfile(s).unlink(missing_ok=True)


def pidfile(s: Site) -> Path:
    return s.runtime / PIDFILE


def running(s: Site, *, kill: Kill = os.kill, probe: Callable[[str], bool] = http_ok) -> int | None:
    """The pid of the `debussy start` that is up on this runtime, or None. Up means its process lives and its gateway answers; a pid
    file that fails either was left by a start that could not clean up (killed, a reboot), and is removed."""
    try:
        mark = json.loads(pidfile(s).read_text())
        pid, gateway = int(mark["pid"]), str(mark["gateway"])
    except OSError, ValueError, KeyError, TypeError:
        return None
    if _alive(pid, kill) and probe(f"{gateway}/health"):
        return pid
    mark_down(s)
    return None


def stop(
    s: Site,
    *,
    kill: Kill = os.kill,
    probe: Callable[[str], bool] = http_ok,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    timeout: float = 30.0,
) -> int | None:
    """Stop the `debussy start` that is up, as Ctrl-C would (SIGTERM, which it takes as Ctrl-C: it stops the gateway and the
    console, then exits), and wait until it is gone. Its pid, or None when nothing was up."""
    pid = running(s, kill=kill, probe=probe)
    if pid is None:
        return None
    kill(pid, signal.SIGTERM)
    deadline = clock() + timeout
    while _alive(pid, kill):
        if clock() > deadline:
            raise StartError(f"debussy (pid {pid}) did not stop within {timeout:g} s")
        sleep(0.2)
    mark_down(s)
    return pid


def _alive(pid: int, kill: Kill) -> bool:
    try:
        kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _tail(path: Path, lines: int = 15) -> str:
    try:
        return "\n".join(path.read_text(errors="replace").splitlines()[-lines:])
    except OSError:
        return ""


Ask = Callable[[Sequence[str]], str]


def listeners(port: int, proc: Path = Path("/proc"), *, ask: Ask = _ask) -> list[int]:
    """The pids (of this user) that listen on the TCP `port` of this host: through `proc` where it exists (Linux), otherwise through
    `lsof`. Unreadable, nobody."""
    return _processes(proc, ask).listening(port)


class _Proc:
    """The processes as `/proc` shows them."""

    def __init__(self, proc: Path) -> None:
        self.proc = proc

    def listening(self, port: int) -> list[int]:
        """The socket inodes `proc/net/tcp*` lists in LISTEN state on `port`, found again among the descriptors of each process."""
        proc = self.proc
        inodes: set[str] = set()
        for table in ("tcp", "tcp6"):
            with contextlib.suppress(OSError):
                for row in (proc / "net" / table).read_text().splitlines()[1:]:
                    f = row.split()
                    if len(f) > 9 and f[3] == "0A" and int(f[1].rsplit(":", 1)[1], 16) == port:
                        inodes.add(f[9])
        if not inodes:
            return []
        sockets = {f"socket:[{i}]" for i in inodes}
        return [int(e.name) for e in proc.iterdir() if e.name.isdecimal() and any(_link(fd) in sockets for fd in _fds(e))]

    def carries(self, pid: int, entry: str) -> bool:
        with contextlib.suppress(OSError):
            return entry in (self.proc / str(pid) / "environ").read_text().split("\0")
        return False

    def cwd(self, pid: int) -> Path | None:
        with contextlib.suppress(OSError):
            return Path(os.readlink(self.proc / str(pid) / "cwd"))
        return None

    def name(self, pid: int) -> str | None:
        with contextlib.suppress(OSError):
            return (self.proc / str(pid) / "comm").read_text().strip() or None
        return None


class _Lsof:
    """The processes as `lsof` and `ps` tell them (macOS has no `/proc`)."""

    def __init__(self, ask: Ask) -> None:
        self.ask = ask

    def listening(self, port: int) -> list[int]:
        out = self.ask(["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-t"])
        return list(dict.fromkeys(int(w) for w in out.split() if w.isdecimal()))

    def carries(self, pid: int, entry: str) -> bool:
        """`ps eww` prints the command and then the environment: `entry` must stand alone between blanks (not `entry-old`)."""
        line = f" {self.ask(['ps', 'eww', '-o', 'command=', '-p', str(pid)]).strip()} "
        return f" {entry} " in line

    def cwd(self, pid: int) -> Path | None:
        for line in self.ask(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"]).splitlines():
            if line.startswith("n"):
                return Path(line[1:])
        return None

    def name(self, pid: int) -> str | None:
        """`ps` may print the whole path of the command on macOS: keep its name."""
        out = self.ask(["ps", "-o", "comm=", "-p", str(pid)]).strip()
        return Path(out).name if out else None


def _processes(proc: Path, ask: Ask) -> _Proc | _Lsof:
    return _Proc(proc) if proc.is_dir() else _Lsof(ask)


def _fds(process: Path) -> list[Path]:
    """The descriptors of a process; none when they cannot be read (another user's, or it is gone)."""
    try:
        return list((process / "fd").iterdir())
    except OSError:
        return []


def _link(fd: Path) -> str:
    """What a descriptor points at; "" when it closed meanwhile: one descriptor gone does not hide the others of its process."""
    try:
        return os.readlink(fd)
    except OSError:
        return ""


def orphans(s: Site, *, owners: Callable[[int], list[int]] | None = None, proc: Path = Path("/proc"), ask: Ask = _ask) -> list[int]:
    """The services of a `debussy start` that is gone (killed, its terminal closed), still listening where Debussy would: the gateway
    and the door of the runners (when `[runners] listen` is written) that have this runtime (their environment) and the console that runs in this site's console folder (its working directory, both sides
    resolved: macOS reports `/private/tmp` for `/tmp`). Whatever else listens on those ports is not ours, and is left alone."""
    t = _processes(proc, ask)
    owners = owners or t.listening
    ports = [s.gateway_port, *([s.runners_port] if s.runners_listen else [])]
    out = [pid for port in ports for pid in owners(port) if t.carries(pid, f"DEBUSSY_RUNTIME={s.runtime}")]
    console = s.console_dir.resolve()
    for pid in owners(s.console_port):
        where = t.cwd(pid)
        with contextlib.suppress(OSError):
            if where is not None and where.resolve() == console:
                out.append(pid)
    return out


def reap(
    s: Site,
    *,
    find: Callable[[Site], list[int]] = orphans,
    kill: Kill = os.killpg,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    timeout: float = 10.0,
) -> list[int]:
    """Stop the orphaned services of a lost `debussy start` (`orphans`): SIGTERM to each one's process group (they lead their own
    session), SIGKILL after `timeout` seconds. The pids stopped; none when nothing was left."""
    pids = find(s)
    if not pids:
        return []
    for pid in pids:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            kill(pid, signal.SIGTERM)
    deadline = clock() + timeout
    while find(s) and clock() < deadline:
        sleep(0.2)
    for pid in find(s):
        with contextlib.suppress(ProcessLookupError, PermissionError):
            kill(pid, signal.SIGKILL)
    return pids
