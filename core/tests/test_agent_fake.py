import pytest

from debussy.repository.agent_fake import FakeAgent
from debussy.repository.agent_runner import Launch, LaunchError, Ref


def launch(run="r1"):
    return Launch(session="s1", run=run, prompt="p", cwd="/w", model="m")


def test_launch_and_send_register_runs_and_what_they_resume():
    a = FakeAgent()
    r1, r2 = a.launch(launch("r1")), a.send("s1", launch("r2"))
    assert [resumes for _, resumes in a.launches] == [None, "s1"] and r1.pid != r2.pid
    assert a.observe(r1).alive and a.observe(r1).exit_code is None


def test_the_script_is_what_observe_says():
    a = FakeAgent()
    r = a.launch(launch())
    a.say("r1", "un")
    a.say("r1", "deux", kind="tool")
    assert [s.text for s in a.observe(r, steps=1).steps] == ["deux"] and a.observe(r).steps == ()
    a.finish("r1", result="ok", cost=0.4, turns=2)
    ev = a.observe(r)
    assert (ev.alive, ev.exit_code, ev.summary.result, ev.summary.cost, ev.summary.turns) == (False, 0, "ok", 0.4, 2)


def test_vanish_leaves_no_exit_code_and_kill_is_recorded():
    a = FakeAgent()
    r = a.launch(launch())
    a.vanish("r1")
    assert not a.observe(r).alive and a.observe(r).exit_code is None
    r2 = a.launch(launch("r2"))
    a.kill(r2)
    assert a.stopped == [r2] and not a.observe(r2).alive


def test_a_run_never_started_reads_as_gone():
    assert not FakeAgent().observe(Ref("ghost")).alive


def test_refuse_makes_launches_fail():
    a = FakeAgent()
    a.refuse = "no"
    with pytest.raises(LaunchError):
        a.launch(launch())
    with pytest.raises(LaunchError):
        a.send("s1", launch())
