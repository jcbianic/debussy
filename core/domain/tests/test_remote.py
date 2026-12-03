"""Remote: a session at a runner writes an order, and reads the run from what the runner reports (ADR 0106, card 300, 300-1.3).
The runner is played by hand, with `take`, `push` and `report`."""

import json

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.kernel.clock import now, shifted
from debussy.runners import Report, Runners
from debussy.schema import open_ledger
from debussy.session import FakeAgent, Sessions, Start, Tell
from debussy.session.claude import read_stream
from debussy.session.harnesses import Harnesses
from debussy.session.places import PlaceKey
from debussy.session.remote import Remote
from debussy.session.runner import Launch, LaunchError

DAY = 86400  # far past the delay after which a runner unheard is absent


class Site:
    """A Hub with one runner joined, its sessions routed by `Harnesses` with a `Remote`."""

    def __init__(self, tmp_path):
        self.ledger = open_ledger(":memory:")
        self.later = 0.0  # seconds the runners' clock is ahead of the real one
        clock = lambda: shifted(now(), self.later)  # noqa: E731
        self.runners = Runners(self.ledger, tmp_path / "runners", clock=clock)
        self.agent = FakeAgent()
        self.runner = self.runners.join("jc", "laptop").id
        self.sessions = Sessions(
            self.ledger,
            Harnesses([self.agent], remote=Remote(self.runners, {"claude": read_stream}, clock=clock)),
            media=tmp_path / "media",
            roots={"runtime": tmp_path / "runtime"},
            runners=self.runners,
            clock=clock,
        )

    def tell(self, name="alpha", text="bonjour", harness=""):
        return self.sessions.tell(
            Tell(name=name, text=text, start=Start(cwd="runtime:work/1", runner=self.runner, harness=harness)), DIRECTOR
        )

    def again(self, name="alpha", text="encore"):
        """A new message to a session that exists: its run is born with it."""
        return self.sessions.tell(Tell(name=name, text=text), DIRECTOR)

    def taken(self, name="alpha"):
        """The runner takes the order of the session's run and returns it."""
        (order,) = [o for o in self.orders() if o.ref == self.sessions.get(name).runs[-1].id]
        self.runners.take(self.runner, order.id)
        return order

    def say(self, order, *events):
        """The runner pushes its run's stream: one JSON line each, after what it pushed already."""
        path = self.runners.stream(order.id)
        kept = path.stat().st_size if path.exists() else 0
        self.runners.push(self.runner, order.id, kept, "".join(json.dumps(e) + "\n" for e in events).encode())

    def orders(self):
        return self.runners.pending(self.runner, 0)


@pytest.fixture
def site(tmp_path):
    return Site(tmp_path)


def test_a_session_at_a_runner_writes_an_order_and_stays_starting_until_it_is_taken(site):
    site.tell()
    (order,) = site.orders()
    assert (order.kind, json.loads(order.body)["session"] == site.sessions.get("alpha").session.id) == ("run.launch", True)
    assert "token" not in json.loads(order.body)  # the run's token is minted at the take, never written in an order
    run = site.sessions.get("alpha").runs[0]
    assert order.ref == run.id and site.agent.launches == []  # nothing runs on this machine
    site.sessions.sweep()
    assert site.sessions.get("alpha").runs[0].status == "starting"
    site.runners.take(site.runner, order.id)
    site.sessions.sweep()
    assert site.sessions.get("alpha").runs[0].status == "running"


def test_a_taken_order_s_stream_gives_the_steps_and_the_cost_as_on_the_hub(site):
    site.tell()
    order = site.taken()
    site.say(
        order,
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "je regarde"}]}},
        {"type": "result", "total_cost_usd": 0.25, "num_turns": 1, "result": "fait"},
    )
    site.sessions.sweep()
    assert [s.text for s in site.sessions.get("alpha", steps=5).steps] == ["je regarde"]
    assert site.sessions.get("alpha").runs[0].cost_usd == 0.25


def test_a_stop_before_the_take_cancels_the_order_and_after_it_orders_a_kill(site):
    site.tell("early")
    site.sessions.stop("early")
    (order,) = site.runners.orders_of(site.sessions.get("early").runs[0].id)
    assert order.cancelled_at and site.orders() == []  # never given to the runner

    site.tell("late")
    taken = site.taken("late")
    site.sessions.stop("late")
    run = site.sessions.get("late").runs[0].id
    kill = [o for o in site.orders() if o.kind == "run.kill"]
    assert [(o.ref, json.loads(o.body)) for o in kill] == [(run, {"order": taken.id})]


def test_an_order_untaken_when_its_runner_falls_silent_is_withdrawn_and_its_messages_wait_again(site):
    site.tell()
    run = site.sessions.get("alpha").runs[0].id
    site.later = DAY
    site.sessions.sweep()
    (order,) = site.runners.orders_of(run)
    detail = site.sessions.get("alpha")
    assert order.cancelled_at and detail.runs[0].status == "failed" and "silencieux depuis" in detail.runs[0].result
    assert [m.state for m in detail.messages] == ["pending"]


def test_a_refusal_of_the_runner_fails_the_run_and_says_why(site):
    site.tell()
    order = site.taken()
    site.runners.report(site.runner, order.id, Report(code=3, why="le dossier de travail n'existe pas ici"))
    site.sessions.sweep()
    run = site.sessions.get("alpha").runs[0]
    assert run.status == "failed" and run.result == "le dossier de travail n'existe pas ici"


def test_a_second_run_after_a_take_resumes_its_session(site):
    site.tell()
    order = site.taken()
    site.runners.report(site.runner, order.id, Report(code=0))
    site.sessions.sweep()
    site.again()
    (_, second) = site.sessions.get("alpha").runs
    kinds = [o.kind for o in site.runners.orders_of(second.id)]
    assert (
        kinds == ["run.send"] and json.loads(site.runners.orders_of(second.id)[0].body)["session"] == site.sessions.get("alpha").session.id
    )


def test_a_run_withdrawn_before_its_take_leaves_the_next_one_a_birth(site):
    site.tell()
    site.later = DAY
    site.sessions.sweep()
    site.later = 0
    site.again()
    second = site.sessions.get("alpha").runs[-1]
    assert [o.kind for o in site.runners.orders_of(second.id)] == ["run.launch"]


def test_a_harness_not_ready_at_the_runner_says_where(site):
    site.tell("beta", harness="vibe")
    run = site.sessions.get("beta").runs[0]
    assert run.status == "failed" and "atelier" in run.result and "vibe" in run.result
    assert site.runners.orders_of(run.id) == []
    assert site.sessions.harnesses(runner=site.runner)[1].why == run.result


def test_a_session_at_a_runner_wired_without_remote_still_says_not_yet_reachable(site):
    bare = Harnesses([site.agent])
    with pytest.raises(LaunchError, match="pas encore joignable"):
        bare.launch(
            Launch(session="s", run="r", told=(), cwd=PlaceKey("runtime:work/1"), model="sonnet", harness="claude", runner=site.runner)
        )


def test_a_message_to_a_session_at_a_silent_runner_waits_and_says_since_when(site):
    site.later = DAY
    site.tell()
    detail = site.sessions.get("alpha")
    assert detail.session.held == "ABSENT" and "silencieux depuis" in detail.session.held_why
    assert [m.state for m in detail.messages] == ["pending"] and detail.runs == []
    assert site.orders() == [] and site.agent.launches == []  # no order is written, nothing runs at the hub


def test_a_message_waits_for_a_retired_runner_and_says_so(site):
    site.tell()
    site.runners.report(site.runner, site.taken().id, Report(code=0))
    site.sessions.sweep()
    site.runners.join("jc", "desktop")  # another folder of the Director: the former runner is retired
    site.again()
    detail = site.sessions.get("alpha")
    assert detail.session.held == "ABSENT" and "retiré" in detail.session.held_why
    assert [m.state for m in detail.messages][-1] == "pending" and len(detail.runs) == 1
    assert site.orders() == []


def test_a_runner_heard_again_opens_the_barrier_at_the_next_pass(site):
    site.later = DAY
    site.tell()
    site.sessions.sweep()
    assert site.sessions.get("alpha").session.held == "ABSENT" and site.sessions.get("alpha").runs == []
    site.orders()  # the runner asks for its orders: it is heard
    site.sessions.sweep()
    detail = site.sessions.get("alpha")
    assert detail.session.held == "" and [m.state for m in detail.messages] == ["delivered"]
    (order,) = site.orders()
    assert order.ref == detail.runs[0].id


def _bearing(site, name="alpha"):
    """The runner takes the order of the session's run: the secret of its take."""
    (order,) = [o for o in site.orders() if o.ref == site.sessions.get(name).runs[-1].id]
    return order, site.runners.take(site.runner, order.id).secret


def test_a_run_at_a_runner_is_born_with_no_token_and_the_secret_of_its_take_proves_it(site):
    site.tell()
    run = site.sessions.get("alpha").runs[0]
    assert site.sessions.bearer("") is None
    order, secret = _bearing(site)
    bearer = site.sessions.bearer(secret)
    assert bearer is not None and (bearer.session, bearer.run) == (site.sessions.get("alpha").session.id, run.id)
    site.runners.report(site.runner, order.id, Report(code=0))
    site.sessions.sweep()
    assert site.sessions.bearer(secret) is None  # it dies with its run


def test_an_order_keeps_no_run_token_in_clear(site):
    site.tell()
    order, secret = _bearing(site)
    assert all(secret not in o.model_dump_json() for o in site.runners.orders_of(order.ref))
    assert secret not in json.dumps(site.sessions.get("alpha").runs[0].model_dump())  # nor does the run, which has no hash of it either


def test_a_secret_of_a_take_proves_no_session_of_another_runner(site):
    other = site.runners.join("ana", "desk").id
    site.sessions.tell(Tell(name="beta", text="salut", start=Start(cwd="runtime:work/2", runner=other)), DIRECTOR)
    site.tell()
    _, secret = _bearing(site)
    (theirs,) = site.runners.pending(other, 0)
    own = site.runners.take(other, theirs.id).secret
    assert site.sessions.bearer(secret).session == site.sessions.get("alpha").session.id
    assert site.sessions.bearer(own).session == site.sessions.get("beta").session.id
    assert site.sessions.bearer(secret).run != site.sessions.bearer(own).run
