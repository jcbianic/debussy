"""`Harnesses` is an `AgentRunner` that gives each run to the adapter of its session's harness (ADR 0090, D2): launch and send by the
launch's harness, observe and kill by the ref's."""

import pytest

from debussy.session import FakeAgent
from debussy.session.harnesses import Harnesses
from debussy.session.places import PlaceKey
from debussy.session.runner import Launch, LaunchError, Ref


def launch(harness="claude", run="r1"):
    return Launch(session="s1", run=run, told=(("go", ()),), cwd=PlaceKey("local:w"), model="m", harness=harness)


def test_a_launch_goes_to_the_adapter_of_its_harness():
    claude, vibe = FakeAgent(), FakeAgent()
    h = Harnesses({"claude": claude, "vibe": vibe})
    h.launch(launch("vibe", "r1"))
    h.launch(launch("claude", "r2"))
    assert [x[0].run for x in vibe.launches] == ["r1"] and [x[0].run for x in claude.launches] == ["r2"]


def test_a_send_goes_to_the_adapter_of_its_harness_with_the_id_to_resume_by():
    claude, vibe = FakeAgent(), FakeAgent()
    Harnesses({"claude": claude, "vibe": vibe}).send("native-1", launch("vibe"))
    assert vibe.launches[0][1] == "native-1" and claude.launches == []


def test_observe_and_kill_go_by_the_harness_the_ref_carries():
    claude, vibe = FakeAgent(), FakeAgent()
    h = Harnesses({"claude": claude, "vibe": vibe})
    ref = h.launch(launch("vibe"))
    assert ref.harness == "vibe"  # the router says which harness took it
    vibe.native("r1", "v-1")
    assert h.observe(Ref("r1", ref.pid, "s1", None, "vibe")).native == "v-1"
    h.kill(Ref("r1", ref.pid, "s1", None, "vibe"))
    assert [r.run for r in vibe.stopped] == ["r1"] and claude.stopped == []


def test_a_harness_with_no_adapter_fails_the_launch_naming_it():
    h = Harnesses({"claude": FakeAgent()})
    with pytest.raises(LaunchError) as e:
        h.launch(launch("vibe"))
    assert "vibe" in e.value.why
    with pytest.raises(LaunchError):
        h.send("x", launch("vibe"))


def test_a_run_of_a_harness_with_no_adapter_is_observed_as_gone_and_killed_as_nothing():
    h = Harnesses({"claude": FakeAgent()})
    assert h.observe(Ref("r1", 1, "s1", None, "vibe")).alive is False
    h.kill(Ref("r1", 1, "s1", None, "vibe"))


def test_ready_goes_to_the_adapter_of_its_harness():
    claude, vibe = FakeAgent(), FakeAgent()
    vibe.unready("vibe", "Vibe n'est pas connecté.")
    h = Harnesses({"claude": claude, "vibe": vibe})
    assert h.ready("vibe") == "Vibe n'est pas connecté." and h.ready("claude") == ""


def test_a_harness_with_no_adapter_is_not_ready_naming_it():
    assert "vibe" in Harnesses({"claude": FakeAgent()}).ready("vibe")


def test_the_brick_is_wired_on_both_harnesses_each_with_its_instances_folder(tmp_path):
    from debussy.kernel.settings import Settings
    from debussy.schema import open_ledger
    from debussy.session import wire
    from debussy.session.claude import ClaudeLocal
    from debussy.session.vibe import VibeLocal

    settings = Settings.from_env(
        {"DEBUSSY_HOME": str(tmp_path), "DEBUSSY_RUNTIME": str(tmp_path / "r"), "DEBUSSY_VIBE": "/opt/vibe"}, cwd=tmp_path
    )
    runner = wire(open_ledger(":memory:"), settings)._runner
    assert isinstance(runner, Harnesses)
    claude, vibe = runner._runners["claude"], runner._runners["vibe"]
    assert isinstance(claude, ClaudeLocal) and isinstance(vibe, VibeLocal)
    assert vibe._home == settings.vibe_dir and vibe._vibe == "/opt/vibe"
