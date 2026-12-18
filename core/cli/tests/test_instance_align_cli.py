"""`debussy instance align` and the refusal of `debussy update apply` on a root that is behind its remote (card 331, T2; ADR 0064 D5): what
the CLI says and its exit codes, on a real repository (`instance_repo`); what is run is faked (the stack), as in test_cli.py."""

import pytest
from typer.testing import CliRunner

from conftest import BOARD, PYPROJECT
from debussy.kernel import settings as kernel_settings
from debussy.kernel.instance import debussy_version
from debussy.runtime import Cycle
from debussy_cli import app as debussy
from debussy_cli import instance, stack, wiring


@pytest.fixture
def align(monkeypatch, instance_repo):
    """`align("instance", "align")`: a verb on the instance's root, `up` the pid of a `debussy start` that runs (None: none)."""
    r = instance_repo

    def invoke(fake, *args, up=None):
        monkeypatch.setattr(kernel_settings, "checkout", lambda start=None: None)
        monkeypatch.setattr(wiring, "settings", lambda: r.settings)
        monkeypatch.setattr(wiring, "debussy", lambda s=None: r.world.debussy_for(s or r.settings))
        monkeypatch.setattr(wiring, "stack", lambda s: fake)
        monkeypatch.setattr(stack, "running", lambda s: up)
        monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)
        return CliRunner().invoke(debussy.app, list(args))

    return invoke


@pytest.mark.proves("331:C1")
def test_align_refuses_a_dirty_root_with_exit_3_naming_the_file(align, instance_repo, FakeStack):
    r = instance_repo
    r.land({"boards/x.toml": BOARD.format(name="Deux")}, "two")
    (r.root / "boards" / "y.toml").write_text("new")
    head = r.head()
    out = align(FakeStack(), "instance", "align")
    assert out.exit_code == 3 and "ALIGN_BLOCKED" in out.output and "boards/y.toml" in out.output and r.head() == head


@pytest.mark.proves("331:C3")
def test_align_names_the_board_it_adopted(align, instance_repo, FakeStack):
    r = instance_repo
    r.land({"boards/x.toml": BOARD.format(name="Deux")}, "two")
    out = align(FakeStack(), "instance", "align")
    assert out.exit_code == 0, out.output
    assert "adopted x" in out.output and r.head() == r.origin()


@pytest.mark.proves("331:C4")
def test_align_exits_2_naming_the_invalid_file_and_why(align, instance_repo, FakeStack):
    r = instance_repo
    r.land({"boards/x.toml": "[board]\nname = \n"}, "broken")
    out = align(FakeStack(), "instance", "align")
    assert out.exit_code == 2 and "boards/x.toml" in out.output and r.head() == r.origin()


@pytest.mark.proves("331:C6")
def test_align_lists_the_field_that_waits_for_a_restart(align, instance_repo, FakeStack):
    r = instance_repo
    r.land({"debussy.toml": (r.root / "debussy.toml").read_text().replace("acme/produit", "acme/autre")}, "two")
    out = align(FakeStack(), "instance", "align")
    assert out.exit_code == 0 and "restart needed for debussy.toml: product" in out.output


@pytest.mark.proves("331:C5")
def test_align_with_nothing_running_follows_the_pin_by_a_sync_after_the_ledger_is_kept(align, instance_repo, FakeStack):
    r = instance_repo
    r.land({"pyproject.toml": PYPROJECT.format(pin="0.0.2")}, "pin")
    fake = FakeStack()
    out = align(fake, "instance", "align")
    assert out.exit_code == 0, out.output
    assert fake.calls == [("run, to the terminal", ["sync"])]
    assert r.world.debussy_for(r.settings).runtime.about().pinned == "0.0.2"
    assert (r.state / "backups" / f"debussy-{debussy_version()}.sqlite").is_file() and r.head() == r.origin()
    assert (r.root / "pyproject.toml").read_text() == PYPROJECT.format(pin="0.0.2")  # not written again: it is the merged file


@pytest.mark.proves("331:C5")
def test_align_with_a_debussy_that_runs_asks_the_update_and_follows_it_to_the_switch_only(align, instance_repo, FakeStack, monkeypatch):
    r = instance_repo
    r.world.published = ["0.0.2"]
    r.land({"pyproject.toml": PYPROJECT.format(pin="0.0.2")}, "pin")
    cycle = Cycle(r.state, clock=lambda: "now")
    seen = []

    def sleep(seconds):  # the `debussy start` that runs: it takes the request, then reaches the switch
        seen.append(cycle.phase().state)
        if cycle.phase().state == "asked":
            cycle.take()
            cycle.advance("switching")

    monkeypatch.setattr(instance, "sleep", sleep)
    fake = FakeStack()
    out = align(fake, "instance", "align", up=4242)
    assert out.exit_code == 0, out.output
    phase = cycle.phase()
    assert (phase.target, phase.stage) == ("0.0.2", "switching") and seen[0] == "asked"
    assert fake.calls == [] and "switching" in out.output


@pytest.mark.proves("331:C5")
def test_align_exits_1_when_the_update_it_follows_fails(align, instance_repo, FakeStack, monkeypatch):
    r = instance_repo
    r.world.published = ["0.0.2"]
    r.land({"pyproject.toml": PYPROJECT.format(pin="0.0.2")}, "pin")
    cycle = Cycle(r.state, clock=lambda: "now")

    def sleep(seconds):
        cycle.take()
        cycle.fail("sync failed")

    monkeypatch.setattr(instance, "sleep", sleep)
    out = align(FakeStack(), "instance", "align", up=4242)
    assert out.exit_code == 1 and "sync failed" in out.output


@pytest.mark.proves("331:C9")
def test_update_apply_refuses_a_root_behind_its_remote_and_runs_nothing(align, instance_repo, FakeStack):
    r = instance_repo
    r.world.published = ["0.0.2"]
    r.land({"boards/x.toml": BOARD.format(name="Deux")}, "two")
    fake = FakeStack()
    out = align(fake, "update", "apply")
    assert out.exit_code == 3 and "ROOT_BEHIND" in out.output and "debussy instance align" in out.output
    assert fake.calls == [] and not (r.state / "backups").exists()
    assert (r.root / "pyproject.toml").read_text() == PYPROJECT.format(pin="0.0.1")
    out = align(FakeStack(), "update", "apply", up=4242)  # asked of the debussy start that runs: the same refusal
    assert out.exit_code == 3 and "ROOT_BEHIND" in out.output and not (r.state / "UPDATE").exists()


@pytest.mark.proves("331:C17")
def test_a_pin_merged_whose_sync_fails_exits_1_keeps_debussy_on_its_version_and_says_the_way_out(align, instance_repo, FakeStack):
    r = instance_repo
    r.land({"pyproject.toml": PYPROJECT.format(pin="0.0.2")}, "Pin Debussy 0.0.2")  # the pull request of the pin, merged
    fake = FakeStack()
    run = fake.run

    def refuse(steps, logged=True):
        run(steps, logged)
        raise stack.StartError("sync failed (exit 1)")

    fake.run = refuse
    out = align(fake, "instance", "align")
    assert out.exit_code == 1, out.output
    v = debussy_version()
    assert f"update apply --version {v}" in out.output and "pins it again" in out.output  # a way out: a pull request that pins what runs
    assert r.head() == r.origin()  # the root is the remote's: nothing was rewritten
    shown = align(FakeStack(), "instance", "show")
    assert f"debussy {r.world.running}" in shown.output  # `about()`: the version the runtime runs (in production, `debussy_version()`)
