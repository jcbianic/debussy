"""A run's cost is its own: Claude Code reports a total over the whole session (and a `modelUsage` too), so the Session brick subtracts
the cumulative its last run ended on (`sessions.cost_base_usd`, `session_model_base`). Through `Sessions`, on a FakeAgent that writes the
cumulative stream the real one does (its `spend`, `served` and `finish` say what a run costs)."""

from pathlib import Path

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.session import SetCeilings, Start, Tell
from debussy.session.stream import parse_stream

START = Start(cwd="/w", model="sonnet")
FIXTURE = Path(__file__).with_name("fixtures") / "resume-results.jsonl"


def run(w, name, cost, **served):
    """A run of `name` that costs `cost` (and, per model, `served`), ended and settled."""
    t = w.sessions.tell(Tell(name=name, text="x", start=None if w.store.session(name) else START), DIRECTOR)
    for model, (usd, tokens) in served.items():
        w.agent.served(t.run, model.replace("_", "-"), usd, input_tokens=tokens, output_tokens=tokens * 2)
    w.agent.finish(t.run, cost=cost)
    w.sessions.sweep()
    return t


def costs(w, name):
    return [r.cost_usd for r in w.sessions.get(name).runs]


def test_the_two_results_of_a_resumed_session_say_the_cumulative_and_the_stream_reads_it_as_given():
    first, second = (parse_stream([line])[0] for line in FIXTURE.read_text().splitlines())
    assert first.cost == pytest.approx(0.1022331) and second.cost == pytest.approx(0.1926662)  # the second run's total holds the first's
    assert (first.models[0].input_tokens, second.models[0].input_tokens) == (6, 16)  # and so do its tokens


def test_the_fake_writes_the_cumulative_a_run_costing_less_would_not_say(world):
    a = run(world, "alpha", 0.23)
    b = world.sessions.tell(Tell(name="alpha", text="again"), DIRECTOR)
    world.agent.finish(b.run, cost=0.27)
    world.sessions.sweep()
    totals = [parse_stream(world.agent._runs[r].stream)[0].cost for r in (a.run, b.run)]
    assert totals == pytest.approx([0.23, 0.50])  # not 0.27: the session has cost 0.50 so far
    world.agent.forget_cumulative(world.sessions.get("alpha").session.id)
    c = world.sessions.tell(Tell(name="alpha", text="once more"), DIRECTOR)
    world.agent.spend(c.run, 0.10)
    assert parse_stream(world.agent._runs[c.run].stream)[0].cost == pytest.approx(0.10)  # a new account starts over


def test_a_run_costs_what_the_cumulative_rose_by(world):
    for cost in (0.23, 0.27, 0.30):
        run(world, "alpha", cost)
    assert costs(world, "alpha") == pytest.approx([0.23, 0.27, 0.30])
    s = world.sessions.get("alpha").session
    assert s.cost_usd == pytest.approx(0.80)  # the sum of the runs is the last cumulative
    assert world.store.session("alpha").cost_base_usd == pytest.approx(0.80)


def test_a_session_with_one_run_costs_its_total(world):
    run(world, "alpha", 0.42)
    assert costs(world, "alpha") == [0.42]


def test_a_run_lost_between_two_costs_nothing_and_leaves_the_base(world):
    run(world, "alpha", 0.23)
    lost = world.sessions.tell(Tell(name="alpha", text="x"), DIRECTOR)
    world.agent.vanish(lost.run)  # no `result`: nothing was read
    world.sessions.sweep()
    run(world, "alpha", 0.30)
    assert costs(world, "alpha")[1] is None  # it said nothing: it counts for nothing
    assert [c or 0.0 for c in costs(world, "alpha")] == pytest.approx([0.23, 0.0, 0.30])
    assert world.store.session("alpha").cost_base_usd == pytest.approx(0.53)


def test_a_run_going_is_costed_the_same_every_time_and_moves_the_base_only_when_it_ends(world):
    run(world, "alpha", 0.23)
    t = world.sessions.tell(Tell(name="alpha", text="x"), DIRECTOR)
    world.agent.spend(t.run, 0.27)
    for _ in range(3):  # a run settled again and again while it goes
        world.sessions.sweep()
        assert costs(world, "alpha") == pytest.approx([0.23, 0.27])
        assert world.store.session("alpha").cost_base_usd == pytest.approx(0.23)
    world.agent.finish(t.run, cost=0.27)
    world.sessions.sweep()
    assert costs(world, "alpha") == pytest.approx([0.23, 0.27])
    assert world.store.session("alpha").cost_base_usd == pytest.approx(0.50)


def test_a_cumulative_that_goes_down_is_a_new_one_and_the_trail_says_so(world):
    run(world, "alpha", 0.50)
    world.agent.forget_cumulative(world.sessions.get("alpha").session.id)  # another account
    run(world, "alpha", 0.20)
    assert costs(world, "alpha") == pytest.approx([0.50, 0.20])
    assert world.store.session("alpha").cost_base_usd == pytest.approx(0.20)
    [settle] = [e for e in world.sessions.trail("alpha") if e.detail.startswith("cumul en baisse")]
    assert settle.verb == "settle" and "0.2" in settle.detail and "0.5" in settle.detail
    t = world.sessions.tell(Tell(name="alpha", text="x"), DIRECTOR)  # and the next one subtracts the new base
    world.agent.spend(t.run, 0.05)
    world.sessions.sweep()
    assert costs(world, "alpha")[-1] == pytest.approx(0.05)


def test_a_total_read_as_given_that_goes_down_is_a_new_cumulative(world):
    run(world, "alpha", 0.50)
    t = world.sessions.tell(Tell(name="alpha", text="x"), DIRECTOR)
    world.agent.spend_cumulative(t.run, 0.10)
    world.agent.finish(t.run)  # ends: the `result` already says 0.10 in the last line it wrote
    world.agent.spend_cumulative(t.run, 0.10)
    world.sessions.sweep()
    assert costs(world, "alpha")[-1] == pytest.approx(0.10)


def test_a_run_costs_by_model_what_each_model_rose_by(world):
    run(world, "alpha", 0.7, claude_opus_5_5=(0.6, 10), claude_haiku_5_5=(0.1, 5))
    run(world, "alpha", 0.5, claude_opus_5_5=(0.4, 20))  # haiku is not named: it adds nothing
    first, second = world.sessions.get("alpha").runs
    assert [(m.model, m.cost_usd, m.input_tokens, m.output_tokens) for m in first.models] == [
        ("claude-opus-5-5", 0.6, 10, 20),
        ("claude-haiku-5-5", 0.1, 5, 10),
    ]
    assert [(m.model, m.cost_usd, m.input_tokens, m.output_tokens) for m in second.models] == [("claude-opus-5-5", 0.4, 20, 40)]


def test_the_families_of_a_session_add_up_to_what_it_cost(world):
    run(world, "alpha", 0.7, claude_opus_5_5=(0.6, 10), claude_haiku_5_5=(0.1, 5))
    run(world, "alpha", 0.5, claude_opus_5_5=(0.4, 20), claude_haiku_5_5=(0.1, 5))
    cost = world.sessions.by_model(["director:"])
    assert cost.total_usd == pytest.approx(world.sessions.get("alpha").session.cost_usd) == pytest.approx(1.2)
    assert sum(f.cost_usd for f in cost.families) == pytest.approx(cost.total_usd)


def test_a_model_whose_cumulative_goes_down_takes_the_value_read(world):
    run(world, "alpha", 0.6, claude_opus_5_5=(0.6, 100))
    world.agent.forget_cumulative(world.sessions.get("alpha").session.id)
    run(world, "alpha", 0.2, claude_opus_5_5=(0.2, 30))
    second = world.sessions.get("alpha").runs[1]
    assert [(m.cost_usd, m.input_tokens) for m in second.models] == [(0.2, 30)]


def test_a_session_whose_earlier_runs_kept_no_model_scales_the_first_reading_to_the_run(world):
    """An approximation: the first `modelUsage` read holds the whole past of the session, of models nobody kept; the models of that run
    share its cost in the proportion they have in what was read."""
    first = run(world, "alpha", 0.4)  # a run from before the models were kept: no `run_models` row, a cost
    world.store.save_run_models(first.run, [])
    t = world.sessions.tell(Tell(name="alpha", text="x"), DIRECTOR)
    world.agent.served(t.run, "claude-opus-5-5", 0.6)  # it reads the 0.4 of the past in with the run's own
    world.agent.served(t.run, "claude-haiku-5-5", 0.2)
    world.agent.finish(t.run, cost=0.2)  # the session has cost 0.6; the run, 0.2
    world.sessions.sweep()
    second = world.sessions.get("alpha").runs[1]
    assert second.cost_usd == pytest.approx(0.2)
    assert sum(m.cost_usd for m in second.models) == pytest.approx(0.2)
    assert {m.model: m.cost_usd for m in second.models} == pytest.approx({"claude-opus-5-5": 0.15, "claude-haiku-5-5": 0.05})


def test_the_budget_counts_what_the_runs_cost_and_the_gate_holds_at_it_not_under(world):
    world.at = "2026-11-08T10:00:00Z"
    world.sessions.set_ceilings(SetCeilings(budget_usd=5.0), DIRECTOR)
    run(world, "alpha", 1.0)
    run(world, "alpha", 1.0)
    run(world, "alpha", 1.0)  # three runs: the cumulative is 1 / 2 / 3, the spent 3 and not 6
    assert world.sessions.ceilings().spent == pytest.approx(3.0)
    assert world.sessions.tell(Tell(name="beta", text="x", start=START), DIRECTOR).outcome == "started"
    run(world, "gamma", 2.0)  # 5 in all
    assert world.sessions.tell(Tell(name="delta", text="x", start=START), DIRECTOR).outcome == "held"
