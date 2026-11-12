"""A run's cost by model: read from the `modelUsage` of its result, kept when it ends, shown in its detail and added up by model."""

import json

from debussy.kernel.caller import DIRECTOR
from debussy.session import Start, Tell
from debussy.session.model import family
from debussy.session.stream import parse_stream


def tell(w, name, text, owner=""):
    return w.sessions.tell(Tell(name=name, text=text, start=Start(cwd="/w", model="sonnet", owner=owner)), DIRECTOR)


def ends(w, told, **served):
    for model, cost in served.items():
        w.agent.served(told.run, model.replace("_", "-"), cost, input_tokens=10, output_tokens=5)
    w.agent.finish(told.run, cost=sum(served.values()))
    w.sessions.sweep()


def test_a_model_belongs_to_a_family_by_its_name():
    assert [family(m) for m in ("claude-opus-5-5", "Claude-Sonnet-4", "claude-haiku-5-5[1m]", "fake", "")] == [
        "opus",
        "sonnet",
        "haiku",
        "other",
        "other",
    ]


def test_the_stream_reads_the_cost_and_tokens_each_model_served():
    usage = {"claude-opus-5-5": {"costUSD": 0.6, "inputTokens": 7, "outputTokens": 3}, "claude-haiku-5-5": {"costUSD": 0.1}, "odd": 4}
    summary, _, _ = parse_stream([json.dumps({"type": "result", "total_cost_usd": 0.7, "modelUsage": usage})])
    assert [(m.model, m.cost_usd, m.input_tokens, m.output_tokens) for m in summary.models] == [
        ("claude-opus-5-5", 0.6, 7, 3),
        ("claude-haiku-5-5", 0.1, 0, 0),
    ]
    assert parse_stream([json.dumps({"type": "result", "total_cost_usd": 0.7})])[0].models == ()


def test_a_run_keeps_its_cost_by_model(world):
    t = tell(world, "alpha", "un")
    ends(world, t, claude_opus_5_5=0.6, claude_haiku_5_5=0.1)
    [run] = world.sessions.get("alpha").runs
    assert [(m.model, m.family, m.cost_usd, m.estimated) for m in run.models] == [
        ("claude-opus-5-5", "opus", 0.6, False),
        ("claude-haiku-5-5", "haiku", 0.1, False),
    ]
    assert round(sum(m.cost_usd for m in run.models), 6) == run.cost_usd == 0.7


def test_a_run_that_said_no_model_is_costed_to_the_one_asked_for_and_marked_estimated(world):
    t = tell(world, "alpha", "un")
    world.agent.finish(t.run, cost=0.3)  # no `modelUsage`: the fake, a run written before this was kept
    world.sessions.sweep()
    [run] = world.sessions.get("alpha").runs
    assert [(m.model, m.family, m.cost_usd, m.estimated) for m in run.models] == [("sonnet", "sonnet", 0.3, True)]


def test_a_run_with_no_cost_yet_has_no_model(world):
    t = tell(world, "alpha", "un")
    assert world.sessions.get("alpha").runs[0].models == []
    world.agent.served(t.run, "claude-opus-5-5", 0.2)
    world.sessions.sweep()  # going: the models are kept at its end
    assert world.sessions.get("alpha").runs[0].models == []


def test_the_cost_of_a_set_of_sessions_is_split_by_model_and_family(world):
    a = tell(world, "a", "un", owner="ticket:1")
    ends(world, a, claude_opus_5_5=0.6, claude_haiku_5_5=0.1)
    b = tell(world, "b", "un", owner="session:a")  # below a: counted with it
    ends(world, b, claude_opus_5_5=0.2)
    c = tell(world, "c", "un", owner="ticket:1")
    world.agent.finish(c.run, cost=0.4)  # never said which model served it
    world.sessions.sweep()
    other = tell(world, "d", "un", owner="ticket:2")
    ends(world, other, claude_opus_5_5=9.0)

    got = world.sessions.by_model(["ticket:1"])
    assert round(got.total_usd, 6) == 1.3
    assert [(m.model, round(m.cost_usd, 6), m.input_tokens, m.estimated) for m in got.models] == [
        ("claude-opus-5-5", 0.8, 20, False),
        ("sonnet", 0.4, 0, True),
        ("claude-haiku-5-5", 0.1, 10, False),
    ]
    assert [(f.family, round(f.cost_usd, 6), f.estimated) for f in got.families] == [
        ("opus", 0.8, False),
        ("sonnet", 0.4, True),
        ("haiku", 0.1, False),
    ]
    assert world.sessions.by_model(["ticket:9"]).models == []
