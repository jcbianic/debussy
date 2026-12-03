"""`Harnesses` is an `AgentRunner` that gives each run to the adapter of its session's harness (ADR 0090, D2): launch and send by the
launch's harness, observe and kill by the ref's. It is given the adapters and learns from each the harness it runs (`traits`)."""

from dataclasses import replace
from typing import cast

import pytest

from debussy.session import FakeAgent
from debussy.session.harnesses import Harnesses
from debussy.session.places import PlaceKey
from debussy.session.remote import Remote
from debussy.session.runner import Launch, LaunchError, Ref, Traits


def only(harness):
    """An adapter of one harness."""
    return FakeAgent(known=[Traits(harness, harness.title())])


def launch(harness="claude", run="r1"):
    return Launch(session="s1", run=run, told=(("go", ()),), cwd=PlaceKey("local:w"), model="m", harness=harness)


def test_a_launch_goes_to_the_adapter_of_its_harness():
    claude, vibe = only("claude"), only("vibe")
    h = Harnesses([claude, vibe])
    h.launch(launch("vibe", "r1"))
    h.launch(launch("claude", "r2"))
    assert [x[0].run for x in vibe.launches] == ["r1"] and [x[0].run for x in claude.launches] == ["r2"]


def test_a_send_goes_to_the_adapter_of_its_harness_with_the_id_to_resume_by():
    claude, vibe = only("claude"), only("vibe")
    Harnesses([claude, vibe]).send("native-1", launch("vibe"))
    assert vibe.launches[0][1] == "native-1" and claude.launches == []


def test_observe_and_kill_go_by_the_harness_the_ref_carries():
    claude, vibe = only("claude"), only("vibe")
    h = Harnesses([claude, vibe])
    ref = h.launch(launch("vibe"))
    assert ref.harness == "vibe"  # the router says which harness took it
    vibe.native("r1", "v-1")
    assert h.observe(Ref("r1", ref.pid, "s1", None, "vibe")).native == "v-1"
    h.kill(Ref("r1", ref.pid, "s1", None, "vibe"))
    assert [r.run for r in vibe.stopped] == ["r1"] and claude.stopped == []


def test_a_harness_with_no_adapter_fails_the_launch_naming_it():
    h = Harnesses([only("claude")])
    with pytest.raises(LaunchError) as e:
        h.launch(launch("vibe"))
    assert "vibe" in e.value.why
    with pytest.raises(LaunchError):
        h.send("x", launch("vibe"))


def test_a_run_of_a_harness_with_no_adapter_is_observed_as_gone_and_killed_as_nothing():
    h = Harnesses([only("claude")])
    assert h.observe(Ref("r1", 1, "s1", None, "vibe")).alive is False
    h.kill(Ref("r1", 1, "s1", None, "vibe"))


def test_ready_goes_to_the_adapter_of_its_harness():
    claude, vibe = only("claude"), only("vibe")
    vibe.unready("vibe", "Vibe n'est pas connecté.")
    h = Harnesses([claude, vibe])
    assert h.ready("vibe") == "Vibe n'est pas connecté." and h.ready("claude") == ""


def test_a_harness_with_no_adapter_is_not_ready_naming_it():
    assert "vibe" in Harnesses([only("claude")]).ready("vibe")


def test_the_harnesses_are_those_its_adapters_say_the_first_adapters_first():
    h = Harnesses([only("claude"), FakeAgent(known=[Traits("zed", "Zed", own_id=True), Traits("yak", "Yak")])])
    assert [t.harness for t in h.traits()] == ["claude", "zed", "yak"] and h.traits()[1].own_id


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


class Workshops:
    """What stands for `Remote`: it takes whatever goes to a workshop and says it is ready."""

    def __init__(self):
        self.taken = []

    def launch(self, launch):
        self.taken.append(launch.run)
        return Ref(launch.run)

    send = lambda self, session, launch: self.launch(launch)  # noqa: E731

    def ready(self, harness, runner):
        return ""


def a_cloud_and_a_workshop():
    shop = Workshops()
    return Harnesses([only("claude"), FakeAgent(known=[Traits("sky", "Sky", cloud=True)])], remote=cast(Remote, shop)), shop


def test_a_cloud_session_asked_for_a_directors_workshop_is_refused_with_its_reason():
    h, _ = a_cloud_and_a_workshop()
    why = h.ready("sky", "atelier-alice")
    assert "atelier" in why and "siège" in why  # the Director who has a workshop pays no cloud on the seat's account
    assert h.ready("sky") == "" and h.ready("claude", "atelier-alice") == ""  # a cloud harness at the seat, a local one at a workshop: fine


def test_a_cloud_run_for_a_workshop_is_never_launched_nor_sent_nor_sent_to_the_workshop():
    h, shop = a_cloud_and_a_workshop()
    with pytest.raises(LaunchError, match="atelier"):
        h.launch(replace(launch("sky"), runner="atelier-alice"))
    with pytest.raises(LaunchError, match="atelier"):
        h.send("native", replace(launch("sky"), runner="atelier-alice"))
    assert shop.taken == []  # it did not fall back on the workshop, as Claude Code, either
