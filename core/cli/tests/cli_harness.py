"""The one harness of the CLI's tests (a pytest plugin, loaded by the root `conftest.py`: a `conftest.py` of its own would clash with the root's
for mypy): `cli` runs a command on the bricks of the `world`, and `verb`, `installed_verb` and `bare` run the
verbs of no brick on a faked stack.

The CLI's tests check its translation (the words and options reach the right brick verb as the caller `DEBUSSY_SESSION_ID` declares or
the Director, the view is printed as text and as `--json`, each kind of refusal has its exit code), not what a brick does: that is the
bricks' own tests (`domain/tests/`)."""

import functools
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
import typer.main
import typer.testing
from typer.testing import CliRunner, Result

from debussy.instance import Equipped
from debussy.kernel import settings as kernel_settings
from debussy.kernel.director import Directors
from debussy.kernel.settings import Settings
from debussy.session import Start, Tell, Told
from debussy_cli import app as debussy
from debussy_cli import instance, stack, wiring

run = CliRunner()


@pytest.fixture(autouse=True, scope="session")
def _the_cli_built_once():
    """typer turns the app into its click command at each `CliRunner.invoke`: 40 ms for Debussy's commands, most of a CLI test's
    time. Built once for the suite: no test changes the commands, and what a test patches (`wiring`, `stack`) is read as one runs."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(typer.testing, "_get_command", functools.cache(typer.main.get_command))
        # `commands()` builds it too, with every noun loaded, at each pull or check of an agent: 0.1 s, some seventy times in the suite
        patch.setattr("debussy_cli.instance_agents.get_command", functools.cache(typer.main.get_command))
        yield


if TYPE_CHECKING:
    from conftest import World


@pytest.fixture(autouse=True)
def _commands_built_afresh() -> None:
    """The commands `app.load` builds are kept for the process, and click keeps on each the help option its first context named: a test
    that reads one under a root of its own would leave `-h` unknown to the next. Each test builds them again."""
    from debussy_cli import app

    app.load.cache_clear()


@pytest.fixture
def cli(world: World, monkeypatch: pytest.MonkeyPatch) -> Callable[..., Result]:
    """`cli("session", "tell", ...)`: the command on the world's bricks (for the instance of the settings a verb names, if it names
    them), no session declared unless `env` says so, `tty` whether a person answers (`input`)."""

    def invoke(*args: str, env: dict[str, str] | None = None, input: str | None = None, tty: bool = False) -> Result:
        monkeypatch.setattr(wiring, "debussy", lambda s=None: world.debussy if s is None else world.debussy_for(s))
        monkeypatch.setattr(wiring, "interactive", lambda: tty)
        monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)
        monkeypatch.delenv("DEBUSSY_JOB_ID", raising=False)  # a test is not itself a job of the queue
        for k, v in (env or {}).items():
            monkeypatch.setenv(k, v)
        return run.invoke(debussy.app, list(args), input=input)

    return invoke


@pytest.fixture
def spawn(world: World) -> Callable[..., Told]:
    """A session started by the Director, through the brick: `spawn("alpha", cwd="/w")`."""

    def start(name: str = "alpha", text: str = "x", **start_options) -> Told:
        return world.sessions.tell(Tell(name=name, text=text, start=Start(**start_options)))

    return start


class FakeStack:
    """`waits`: what each `wait` does before it returns, in turn (a function of `until`); by default it returns `died` at once."""

    def __init__(self, died=None, fail=None, waits=()):
        self.calls, self.died, self.fail, self.waits = [], died, fail, list(waits)

    def run(self, steps, logged=True):
        self.calls.append(("run" if logged else "run, to the terminal", [s.name for s in steps]))
        if self.fail and not logged:
            raise stack.StartError(self.fail)

    def up(self, services):
        self.calls.append(("up", [s.name for s in services]))
        if self.fail:
            raise stack.StartError(self.fail)

    def adopt(self, handed):
        self.calls.append(("adopt", handed["pids"]))

    def wait(self, until=lambda: False, watch=None):
        self.calls.append(("wait",))
        self.watch = watch
        if self.waits:
            return self.waits.pop(0)(until)
        return self.died

    def down(self):
        self.calls.append(("down",))


@pytest.fixture(name="FakeStack")
def fake_stack_class() -> type[FakeStack]:
    return FakeStack


def fake_claude(folder) -> str:
    """A `claude` the shell reaches: an executable file, which `DEBUSSY_CLAUDE` names."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "claude"
    path.write_text("#!/bin/sh\nexit 0\n")
    path.chmod(0o755)
    return str(path)


def logged_in(runtime) -> None:
    """A first login in `runtime`, as the first `debussy start` makes it."""
    runtime.mkdir(parents=True, exist_ok=True)
    if Directors(runtime).asks() == "found":
        Directors(runtime).found("directeur", "Directeur", "un mot de passe")


@pytest.fixture
def verb(monkeypatch, tmp_path) -> Callable[..., Result]:
    """A verb of no brick, on a checkout in `tmp_path` and an instance in `tmp_path/demo` (its state in `tmp_path/runtime`), a FakeStack,
    and `up` the pid of a running `debussy start` (None: nothing up), `env` what the environment adds, `toml` what the definition's `[instance]` table gets after its keys: `verb(fake, "stop")`."""

    def invoke(
        fake: FakeStack, *args: str, up: int | None = None, env: dict[str, str] | None = None, input: str | None = None, toml: str = ""
    ) -> Result:
        demo = tmp_path / "demo"
        demo.mkdir(exist_ok=True)
        (demo / "debussy.toml").write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n' + toml)
        given = {"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_INSTANCE": str(demo), "DEBUSSY_RUNTIME": str(tmp_path / "runtime"), **(env or {})}
        given.setdefault("DEBUSSY_CLAUDE", fake_claude(tmp_path / "bin"))
        logged_in(tmp_path / "runtime")
        monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env(given))
        monkeypatch.setattr(wiring, "stack", lambda s: fake)
        monkeypatch.setattr(stack, "running", lambda s: up)
        return run.invoke(debussy.app, list(args), input=input)

    return invoke


@pytest.fixture
def start_cmd(verb) -> Callable[..., Result]:
    """`debussy start` as `verb` runs it: `start_cmd(fake, "--dev")`."""
    return lambda fake, *args, up=None: verb(fake, "start", *args, up=up)


@pytest.fixture
def installed_verb(monkeypatch, tmp_path) -> Callable[..., Result]:
    """A verb of no brick on an installed Debussy: no checkout, an instance in `tmp_path/acme`, its state in `tmp_path/state`, `up` the pid
    of a running `debussy start` (None: nothing up)."""

    def invoke(fake: FakeStack, *args: str, up: int | None = None) -> Result:
        folder = tmp_path / "acme"
        folder.mkdir(exist_ok=True)
        (folder / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
        monkeypatch.setattr(kernel_settings, "checkout", lambda start=None: None)
        env = {"DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(tmp_path / "state"), "DEBUSSY_CLAUDE": fake_claude(tmp_path / "bin")}
        logged_in(tmp_path / "state")
        monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env(env))
        monkeypatch.setattr(wiring, "stack", lambda s: fake)
        monkeypatch.setattr(stack, "running", lambda s: up)
        return run.invoke(debussy.app, list(args))

    return invoke


class Bare:
    """A verb run in `here` (default: an empty `tmp_path/work`) where no instance is defined, Debussy's checkout in `tmp_path/home`, the
    state under `tmp_path/state`; `tty`: a person answers (`input`). The default library is the network's: `equips` is what it gave (a test
    says another), `equipped` the instances it was asked for (test_instance_equip.py plays the real one)."""

    def __init__(self, monkeypatch, tmp_path):
        self.monkeypatch, self.tmp_path = monkeypatch, tmp_path
        self.equips = Equipped(done=["source", "agent", "persona", "cast"], left="")
        self.equipped: list[Path | None] = []

    def _equip(self, s: Settings) -> Equipped:
        self.equipped.append(s.instance.folder if s.instance else None)
        return self.equips

    def __call__(self, *args: str, tty: bool = False, input: str | None = None, here=None) -> Result:
        monkeypatch, tmp_path = self.monkeypatch, self.tmp_path
        home, here = tmp_path / "home", here or tmp_path / "work"
        (home / "core").mkdir(parents=True, exist_ok=True)
        (home / "core" / "pyproject.toml").touch()
        here.mkdir(parents=True, exist_ok=True)
        monkeypatch.chdir(here)
        env = {"DEBUSSY_HOME": str(home), "XDG_STATE_HOME": str(tmp_path / "state"), "DEBUSSY_UPSTREAM": "https://example.org/d.git"}
        env["DEBUSSY_CLAUDE"] = fake_claude(tmp_path / "bin")
        monkeypatch.setattr(wiring, "settings", lambda: Settings.from_env(env))
        monkeypatch.setattr(wiring, "interactive", lambda: tty)
        monkeypatch.setattr(wiring, "stack", lambda s: FakeStack())
        monkeypatch.setattr(stack, "running", lambda s: None)
        monkeypatch.setattr(instance, "equipped", self._equip)
        return run.invoke(debussy.app, list(args), input=input)


@pytest.fixture
def bare(monkeypatch, tmp_path) -> Bare:
    return Bare(monkeypatch, tmp_path)
