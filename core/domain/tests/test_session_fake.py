import pytest

from debussy.session.fake import FakeAgent
from debussy.session.places import PlaceKey
from debussy.session.runner import Launch, LaunchError, Ref


def launch(run="r1"):
    return Launch(session="s1", run=run, told=(("p", ()),), cwd=PlaceKey("local:w"), model="m")


def test_launch_and_send_register_runs_and_what_they_resume():
    a = FakeAgent()
    r1, r2 = a.launch(launch("r1")), a.send("s1", launch("r2"))
    assert [resumes for _, resumes in a.launches] == [None, "s1"] and r1.pid != r2.pid
    assert a.observe(r1).alive and a.observe(r1).exit_code is None


def test_the_script_is_what_observe_says():
    a = FakeAgent()
    r = a.launch(launch())
    a.say("r1", "un")
    a.say("r1", "deux")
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


def test_the_script_can_trace_a_run_the_way_claude_reports_it():
    from debussy.session.trace import Edit

    a = FakeAgent()
    r = a.launch(launch())
    a.init("r1", mode="bypassPermissions", servers=(("github", "connected"),))
    a.call("r1", "Read", "/w/a.py", output="42 lignes")
    a.call("r1", "Skill", "tdd", skill="tdd")
    a.edit("r1", "/w/a.py", "x\n", "y\n")
    a.usage("r1", used=1000, window=200_000)
    t = a.observe(r).trace
    assert [(c.name, c.output, c.skill) for c in t.calls] == [("Read", "42 lignes", ""), ("Skill", "", "tdd"), ("Edit", "", "")]
    assert t.edits == (Edit("/w/a.py", "x\n", "y\n"),)
    assert (t.init.mode, t.init.servers, t.usage.used, t.usage.window) == ("bypassPermissions", (("github", "connected"),), 1000, 200_000)
