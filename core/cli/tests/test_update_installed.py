"""An installed Debussy updates itself while it serves (card 12, ADR 0064 D4 amended, D6; card 331, T7): the pin is a merged pull request that
`align` found moved, so `debussy start` copies the ledger, syncs, builds the next console aside, switches and runs the new code. What is run is
faked (the stack), as in test_cli.py."""

from types import SimpleNamespace
from typing import Any, cast

import pytest

from debussy.kernel.errors import refused
from debussy.kernel.instance import debussy_version
from debussy.runtime import Cycle
from debussy_cli import checkout, stack, wiring

NEXT = "0.9.0"  # the version the update reaches


class Runtime:
    """What `Runtime` does for the update, played: it says what was asked of it. Its `follow` runs the `sync` it is given and returns the pin
    a merge moved, which is never written back: a `sync` that fails restores nothing."""

    def __init__(self, tmp_path):
        self.log, self.refuse_follow = [], None
        self.cycle = Cycle(tmp_path / "state")

    def follow(self, sync):
        if self.refuse_follow:
            raise self.refuse_follow
        self.log.append("follow")
        sync()
        return NEXT

    def update(self, version=None, agreed=False):
        self.asked_update = version


@pytest.fixture
def wheel(monkeypatch, tmp_path):
    """The console's sources the installed Debussy ships: `package.json` says which version they are."""
    src = tmp_path / "wheel"
    (src / "app").mkdir(parents=True)
    (src / "package.json").write_text('{"v": "old"}')
    monkeypatch.setattr(stack, "SHIPPED", src)
    return src


@pytest.fixture
def runtime(monkeypatch, tmp_path):
    here = Runtime(tmp_path)

    def debussy(s=None):
        return SimpleNamespace(runtime=here, instance=SimpleNamespace(verify=lambda: SimpleNamespace(session="abc123")))

    monkeypatch.setattr(wiring, "debussy", debussy)
    monkeypatch.setattr(wiring, "reexec", lambda: (_ for _ in ()).throw(Reexec()))
    monkeypatch.setattr(stack, "switch_console", lambda s: None)
    return here


class Reexec(Exception):
    pass


def asked(tmp_path, target=NEXT):
    """A `wait` that asks an update of the version `target`, as the console does, and sees it asked."""

    def wait(until):
        Cycle(tmp_path / "state", clock=lambda: "now")._ask("update", target)
        assert until()
        return stack.RESTART

    return wait


def failing(fake, *, at):
    """A stack whose step `at` fails (the others, run to the terminal, pass): each call is kept in `fake.calls`."""
    run = fake.run

    def step(steps, logged=True):
        run(steps, logged)
        if not logged and at in [s.name for s in steps]:
            raise stack.StartError(f"{at} failed (exit 1)")

    fake.run = step


def test_an_installed_update_follows_the_pin_syncs_and_builds_the_next_console_aside_while_it_serves(
    wheel, runtime, tmp_path, installed_verb, FakeStack
):
    fake = FakeStack(waits=[asked(tmp_path)])
    r = installed_verb(fake, "start")
    assert isinstance(r.exception, Reexec), r.output
    # while it is up: the pin followed, the packages synced, the console's dependencies and build; then it stops and runs the new code
    assert [c[0] for c in fake.calls] == ["run", "up", "wait", "run, to the terminal", "run, to the terminal", "down"]
    assert fake.calls[3][1] == ["sync"] and runtime.log == ["follow"]
    going = Cycle(tmp_path / "state").phase()
    assert (going.state, going.kind, going.target, going.stage) == ("going", "update", NEXT, "switching")
    assert "installed, not checked out" not in r.output and "the console built aside while Debussy runs" in r.output


def test_the_new_sources_are_laid_out_beside_the_console_that_serves_it(wheel, runtime, tmp_path, installed_verb, FakeStack):
    served = tmp_path / "state" / "console" / ".output"

    def new_sources_shipped(until):  # `uv sync` replaced the sources in the wheel while Debussy ran
        (wheel / "package.json").write_text('{"v": "new"}')
        (served / "server").mkdir(parents=True, exist_ok=True)
        (served / "server" / "index.mjs").write_text("the console that serves")
        return asked(tmp_path)(until)

    installed_verb(FakeStack(waits=[new_sources_shipped]), "start")
    c = tmp_path / "state" / "console"
    assert (c / "package.json").read_text() == '{"v": "new"}' and (c / stack.STAGED).read_text() == NEXT
    assert (served / "server" / "index.mjs").read_text() == "the console that serves"  # what serves is not touched


def test_other_sources_under_the_same_version_are_staged_again_and_built(wheel, tmp_path):
    s = stack.Site(None, tmp_path / "state")
    assert stack.stage_console(s, version="1.0.0.dev1")
    c = s.console_dir
    (c / "node_modules").mkdir()
    (c / "node_modules" / stack.LOCKED).write_text(stack.lock_key(c))
    (c / ".output" / "server").mkdir(parents=True)
    (c / ".output" / "server" / "index.mjs").write_text("the console that serves")
    (c / ".output" / stack.MARKER).write_text(stack.built_for(s))
    assert not stack.stage_console(s, version="1.0.0.dev1") and stack.prepare_steps(s) == []  # same version, same sources
    (wheel / "package.json").write_text('{"v": "new"}')  # `uv sync` shipped other sources under the same version
    assert stack.stage_console(s, version="1.0.0.dev1")
    assert (c / "package.json").read_text() == '{"v": "new"}'
    assert [x.name for x in stack.prepare_steps(s)] == ["build"]


def test_a_step_that_fails_keeps_debussy_running_and_says_the_way_out_is_an_update_to_the_version_that_runs(
    wheel, runtime, tmp_path, installed_verb, FakeStack
):
    fake = FakeStack(waits=[asked(tmp_path), lambda until: None])
    failing(fake, at="sync")
    r = installed_verb(fake, "start")
    assert r.exit_code == 0, r.output
    assert "UPDATE: sync failed (exit 1); Debussy keeps running as it was" in r.output
    assert (
        f"an update to {debussy_version()} (`debussy update apply --version {debussy_version()}`: a pull request that pins it again)"
        in r.output
    )
    assert runtime.log == ["follow"]  # nothing is written back: the pin is the merge's
    assert [c[1] for c in fake.calls if c[0] == "run, to the terminal"] == [["sync"]]
    assert r.output.count("debussy is up") == 1  # never stopped
    done = Cycle(tmp_path / "state").phase()
    assert (done.state, done.target, done.why, done.stage) == ("failed", NEXT, "sync failed (exit 1)", "")


def test_a_console_that_does_not_build_is_a_step_that_failed_and_its_former_sources_come_back(
    wheel, runtime, tmp_path, installed_verb, FakeStack
):
    fake = FakeStack(waits=[asked(tmp_path), lambda until: None])
    failing(fake, at="build")  # the console's sources are laid out aside by then

    def new_sources(until):
        (wheel / "package.json").write_text('{"v": "new"}')
        return asked(tmp_path)(until)

    fake.waits[0] = new_sources
    r = installed_verb(fake, "start")
    assert "UPDATE: build failed" in r.output and runtime.log == ["follow"]
    c = tmp_path / "state" / "console"
    assert (c / stack.STAGED).read_text() == debussy_version()  # the sources of the version that still runs
    assert Cycle(tmp_path / "state").phase().state == "failed"


def test_a_pin_that_cannot_be_followed_leaves_everything_as_it_was(wheel, runtime, tmp_path, installed_verb, FakeStack):
    runtime.refuse_follow = refused("NO_PIN", "pyproject.toml n'épingle pas debussy-cli par un tag")
    fake = FakeStack(waits=[asked(tmp_path), lambda until: None])
    r = installed_verb(fake, "start")
    assert "UPDATE: NO_PIN: pyproject.toml n'épingle" in r.output and runtime.log == []
    assert [c for c in fake.calls if c[0] == "run, to the terminal"] == []  # nothing synced
    assert Cycle(tmp_path / "state").phase().state == "failed"


def test_update_apply_while_an_installed_debussy_runs_asks_a_version(world, monkeypatch, tmp_path, installed_verb, FakeStack):
    monkeypatch.setattr(checkout, "locked", lambda folder: None)  # `uv lock` is the network's
    world.published = ["0.1.0", "0.2.0"]
    (tmp_path / "acme").mkdir(exist_ok=True)
    (tmp_path / "acme" / "pyproject.toml").write_text('debussy-cli = { git = "https://x/d.git", tag = "v0.0.0" }\n')
    monkeypatch.setattr(wiring, "debussy", lambda s=None: world.debussy_for(s or wiring.settings()))
    r = installed_verb(FakeStack(), "update", "apply", "--version", "0.1.0", up=4242)
    assert r.exit_code == 0, r.output
    assert "no pull request" in r.output  # no draft in this folder: the pin is written in place, the update asked
    assert Cycle(tmp_path / "state").phase().target == "0.1.0"
    r = installed_verb(FakeStack(), "update", "apply", up=4242)  # no version: the last of the channel
    assert Cycle(tmp_path / "state").phase().target == "0.2.0"
    r = installed_verb(FakeStack(), "update", "apply", "--version", "9.9.9", up=4242)
    assert r.exit_code == 2 and "BAD_VERSION" in r.output


def test_update_apply_of_an_installed_debussy_that_does_not_run_moves_the_pin_in_a_folder_with_no_draft_and_syncs(
    world, monkeypatch, tmp_path, installed_verb, FakeStack
):
    monkeypatch.setattr(checkout, "locked", lambda folder: None)
    world.published = ["0.1.0", "0.2.0"]
    (tmp_path / "acme").mkdir(exist_ok=True)
    pin = tmp_path / "acme" / "pyproject.toml"
    pin.write_text('debussy-cli = { git = "https://x/d.git", tag = "v0.0.0" }\n')
    monkeypatch.setattr(wiring, "debussy", lambda s=None: world.debussy_for(s or wiring.settings()))
    fake = FakeStack()
    r = installed_verb(fake, "update", "apply", "--version", "0.1.0")
    assert r.exit_code == 0, r.output
    assert 'tag = "v0.1.0"' in pin.read_text() and fake.calls == [("run, to the terminal", ["sync"])]
    assert "no pull request" in r.output  # the folder is in no repository: nothing to publish
    assert not (tmp_path / "state" / "UPDATE").exists()  # nothing runs to take an update: it was done here


def test_update_apply_of_a_checkout_names_no_version(verb, FakeStack):
    fake = FakeStack()
    r = verb(fake, "update", "apply", "--version", "0.2.0")
    assert r.exit_code == 3 and "FROM_CHECKOUT" in r.output and fake.calls == []


@pytest.mark.proves("331:C10")
def test_a_publication_the_director_asked_is_done_by_the_loop_and_debussy_runs_on(
    wheel, runtime, tmp_path, installed_verb, FakeStack, monkeypatch
):
    published = []

    def publish_asked(follow):
        (tmp_path / "state" / "PUBLISH").unlink()
        published.append(follow("0.9.0"))  # an alignment that finds the pin moved asks the update, it does not wait for it
        return SimpleNamespace(state="published", title="board edit x")

    def asks(until):
        (tmp_path / "state").mkdir(parents=True, exist_ok=True)
        (tmp_path / "state" / "PUBLISH").write_text("")
        assert until()
        return stack.RESTART

    def debussy(s=None):
        return SimpleNamespace(
            runtime=runtime,
            instance=SimpleNamespace(verify=lambda: SimpleNamespace(session="abc123"), publish_asked=publish_asked),
        )

    monkeypatch.setattr(wiring, "debussy", debussy)
    r = installed_verb(FakeStack(waits=[asks, lambda until: None]), "start")
    assert r.exit_code == 0, r.output
    assert "publish: published board edit x" in r.output and r.output.count("debussy is up") == 1
    assert published == ["asked"] and runtime.asked_update == "0.9.0"


def test_sync_step_keeps_the_lockfile_as_it_is():
    """The preparation of an update never rewrites `uv.lock` in the root: a pin without a consistent lock fails with uv's reason."""
    assert checkout.sync_step(cast(Any, SimpleNamespace())).argv == ("uv", "sync", "--locked")
