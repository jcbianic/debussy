"""The module Runners, through its interface (ADR 0106): the register of the places where runs happen, the Hub's among them. The words
of a runner's work are made up and no brick is named: the module reads none."""

import pytest

from debussy.kernel.errors import DomainError, Kind
from debussy.runners import PROTOCOL, Report, Runners
from debussy.schema import open_ledger


@pytest.fixture
def ledger():
    return open_ledger(":memory:")


@pytest.fixture
def runners(ledger, tmp_path):
    return Runners(ledger, tmp_path / "runners")


def test_the_hub_s_runner_is_in_the_register_and_is_shared(runners):
    [hub] = runners.list()
    assert (hub.id, hub.director, hub.retired_at) == ("", "", "")
    assert runners.of("") == ""


def test_the_register_says_which_runner_is_absent_and_since_when(ledger, tmp_path):
    clock = {"now": "2026-01-01T00:00:00Z"}
    runners = Runners(ledger, tmp_path / "runners", clock=lambda: clock["now"])
    runner = runners.join("jc", "laptop").id
    absent = lambda: {r.id: r.absent for r in runners.list()}  # noqa: E731
    assert absent() == {"": "", runner: ""}  # joined a moment ago: present, and the Hub's never is not
    clock["now"] = "2026-01-01T00:05:00Z"
    assert absent() == {"": "", runner: "silencieux depuis 2026-01-01T00:00:00Z"}


def test_a_second_join_from_the_same_folder_renews_its_token_and_keeps_its_id(runners):
    first = runners.join("jc", "laptop")
    again = runners.join("jc", "laptop", id=first.id, token=first.token)
    assert again.id == first.id and again.token != first.token
    assert runners.of("jc") == first.id
    assert [r.director for r in runners.list()] == ["", "jc"]
    # the former token proves nothing: presenting it is another folder's join
    assert runners.join("jc", "laptop", id=first.id, token=first.token).id != first.id


def test_a_join_from_another_folder_retires_the_runner_its_director_had(runners):
    first = runners.join("jc", "laptop")
    other = runners.join("jc", "laptop")
    assert other.id != first.id and runners.of("jc") == other.id
    retired = {r.id: r.retired_at for r in runners.list()}
    assert retired[first.id] != "" and retired[other.id] == "" and retired[""] == ""


def test_a_join_at_another_protocol_is_refused_and_says_both_numbers(runners):
    with pytest.raises(DomainError) as refusal:
        runners.join("jc", "laptop", protocol=PROTOCOL + 1)
    assert refusal.value.code == "PROTOCOL" and refusal.value.kind == Kind.REFUSED
    assert str(PROTOCOL + 1) in refusal.value.why and str(PROTOCOL) in refusal.value.why
    assert runners.of("jc") == ""


def test_a_director_with_no_runner_has_the_hub_s(runners):
    runners.join("ana", "desk")
    assert runners.of("jc") == "" and runners.of("") == ""


def test_the_hub_s_runner_cannot_be_joined(runners):
    with pytest.raises(DomainError) as refusal:
        runners.join("", "laptop")
    assert refusal.value.kind == Kind.INVALID
    assert [r.id for r in runners.list()] == [""]


def test_an_order_is_given_in_order_taken_once_and_its_secret_kept_as_a_hash(runners, ledger):
    runner = runners.join("jc", "laptop").id
    first = runners.order(runner, "probe.ping", "one", "ref-1")
    second = runners.order(runner, "probe.ping", "two", "ref-2")
    given = runners.pending(runner, 0)
    assert [o.id for o in given] == [first.id, second.id] and [o.body for o in given] == ["one", "two"]
    assert [o.id for o in runners.pending(runner, first.id)] == [second.id]
    assert runners.pending(runners.join("ana", "desk").id, 0) == []

    taken = runners.take(runner, first.id)
    assert taken.order.id == first.id and taken.secret
    with pytest.raises(DomainError) as again:
        runners.take(runner, first.id, "not-the-secret")
    assert again.value.kind == Kind.REFUSED
    assert runners.taken_with(taken.secret).id == first.id and runners.taken_with("not-the-secret") is None
    assert taken.secret not in repr([tuple(r) for r in ledger.db.execute("SELECT * FROM orders")])


def test_a_retake_mints_a_new_secret_and_the_former_proves_nothing(runners):
    runner = runners.join("jc", "laptop").id
    order = runners.order(runner, "probe.ping", "", "ref").id
    first = runners.take(runner, order)
    with pytest.raises(DomainError):
        runners.take(runner, order, "not-the-former")
    again = runners.take(runner, order, first.secret)
    assert again.secret != first.secret and again.order.taken_at == first.order.taken_at
    assert runners.taken_with(first.secret) is None and runners.taken_with(again.secret).id == order
    runners.report(runner, order, Report(code=0))
    assert runners.taken_with(again.secret) is None
    assert runners.orders_of("ref")[0].report == Report(code=0)


def test_an_order_cancelled_before_its_take_is_not_given_and_after_it_cannot_be(runners):
    runner = runners.join("jc", "laptop").id
    early, late = (runners.order(runner, "probe.ping", "", f"r{i}").id for i in range(2))
    assert runners.cancel(early).cancelled_at
    assert [o.id for o in runners.pending(runner, 0)] == [late]
    runners.take(runner, late)
    with pytest.raises(DomainError) as refusal:
        runners.cancel(late)
    assert refusal.value.kind == Kind.REFUSED
    with pytest.raises(DomainError):
        runners.take(runner, early)


def test_a_stream_pushed_twice_at_an_offset_is_kept_once_and_a_gap_is_refused_with_the_expected_offset(runners):
    runner = runners.join("jc", "laptop").id
    order = runners.order(runner, "probe.ping", "", "ref").id
    assert runners.push(runner, order, 0, b"hello ") == 6
    assert runners.push(runner, order, 0, b"hello ") == 6
    assert runners.push(runner, order, 6, b"world") == 11
    assert runners.stream(order).read_bytes() == b"hello world"
    with pytest.raises(DomainError) as gap:
        runners.push(runner, order, 20, b"x")
    assert gap.value.code == "OFFSET" and "11" in gap.value.why
    with pytest.raises(DomainError):
        runners.push(runner, order, 0, b"HELLO")
    assert runners.stream(order).read_bytes() == b"hello world"


def test_a_runner_unheard_past_the_delay_is_absent_and_says_since_when(ledger, tmp_path):
    clock = {"now": "2026-01-01T00:00:00Z"}
    runners = Runners(ledger, tmp_path / "runners", clock=lambda: clock["now"])
    runner = runners.join("jc", "laptop").id
    assert runners.absent("", "2030-01-01T00:00:00Z") == "" and runners.absent(runner, "2026-01-01T00:01:29Z") == ""
    assert "2026-01-01T00:00:00Z" in runners.absent(runner, "2026-01-01T00:01:30Z")
    clock["now"] = "2026-01-01T00:01:00Z"
    runners.pending(runner, 0)  # asking for orders is being heard
    assert runners.absent(runner, "2026-01-01T00:02:29Z") == ""
    assert "2026-01-01T00:01:00Z" in runners.absent(runner, "2026-01-01T00:02:30Z")
    clock["now"] = "2026-01-01T00:01:10Z"
    runners.pending(runner, 0)  # within the same beat: not written again
    assert "2026-01-01T00:01:00Z" in runners.absent(runner, "2026-01-01T00:02:30Z")
    runners.join("jc", "other")  # a new machine retires it
    assert "retiré" in runners.absent(runner, "2026-01-01T00:01:20Z")


def test_no_order_is_written_for_an_absent_runner(ledger, tmp_path):
    clock = {"now": "2026-01-01T00:00:00Z"}
    runners = Runners(ledger, tmp_path / "runners", clock=lambda: clock["now"])
    runner = runners.join("jc", "laptop").id
    clock["now"] = "2026-01-01T00:05:00Z"
    with pytest.raises(DomainError) as refusal:
        runners.order(runner, "probe.ping", "", "ref")
    assert refusal.value.code == "ABSENT" and refusal.value.kind == Kind.REFUSED
    with pytest.raises(DomainError) as malformed:
        runners.order(runner, "ping", "", "ref")
    assert malformed.value.kind == Kind.INVALID
    assert runners.orders_of("ref") == [] and ledger.db.execute("SELECT count(*) FROM orders").fetchone()[0] == 0


def test_a_heartbeat_wakes_changes_only_when_a_runner_falls_silent_or_comes_back(ledger, tmp_path):
    """`Ledger.mark` is what the console's `/changes` watches: a beat every 25 s per runner must not move it, a change of presence must."""
    clock = {"now": "2026-01-01T00:00:00Z"}
    runners = Runners(ledger, tmp_path / "runners", clock=lambda: clock["now"])
    runner = runners.join("jc", "laptop").id

    def beat(at):
        clock["now"] = at
        before = ledger.mark()
        runners.pending(runner, 0)
        return ledger.mark() != before

    def sweep(at):
        clock["now"] = at
        before = ledger.mark()
        noticed = runners.sweep()
        return noticed, ledger.mark() != before

    assert sweep("2026-01-01T00:00:10Z") == (0, False)  # joined, never heard: nothing to notice
    assert beat("2026-01-01T00:00:20Z") is True  # first heard: it comes back
    assert [beat(f"2026-01-01T00:{m:02d}:00Z") for m in range(1, 6)] == [False] * 5  # a beat is heard, kept, and wakes no one
    assert {r.id: r.seen_at for r in runners.list()}[runner] == "2026-01-01T00:05:00Z"  # …and Observabilité reads when it was last heard
    assert sweep("2026-01-01T00:06:00Z") == (0, False)  # heard a minute ago: present
    assert sweep("2026-01-01T00:06:31Z") == (1, True)  # silent for 90 s: it falls silent, once
    assert sweep("2026-01-01T00:07:00Z") == (0, False)
    assert beat("2026-01-01T00:07:30Z") is True  # and comes back, once
    assert beat("2026-01-01T00:08:00Z") is False
    assert runners.absent(runner, "2026-01-01T00:08:10Z") == ""
