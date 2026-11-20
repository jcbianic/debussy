"""The Queue's share of a group, a board's (ADR 0052): the terms of the owner copied on the job when it is queued, a group's jobs running at
once held to its share besides the instance's cap, the others passing it. The terms are a callback `build.py` hands over."""

from debussy.build import queue_terms
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.queue import Queue, Terms
from debussy.session import Start, Tell


def queue(world, terms, cap=4):
    world.executor.stay = True
    return Queue(world.ledger, world.executor, clock=world.clock, env={"DEBUSSY_QUEUE_CAP": str(cap)}, terms_for=terms)


def of(**owners):
    """The terms by owner key: `of(alpha=Terms("alpha", 1))` gives the owner `alpha` those."""
    return lambda owner: owners.get(owner, Terms())


A = Caller("session", "a")
B = Caller("session", "b")


def test_the_terms_of_the_owner_are_copied_on_the_job_and_kept(world):
    terms = {"a": Terms("alpha", 2)}
    q = queue(world, lambda owner: terms.get(owner, Terms()))
    job = q.submit(["x"], "/w", A)
    assert (job.group_key, job.group_share) == ("alpha", 2)
    terms["a"] = Terms("alpha", 1)  # the board's share is changed: the job keeps the terms of its deposit
    assert (q.get(job.id).group_key, q.get(job.id).group_share) == ("alpha", 2)
    free = q.submit(["y"], "/w", DIRECTOR)
    assert (free.group_key, free.group_share) == ("", 0)


def test_a_group_at_its_share_holds_its_next_job_and_says_so_while_another_group_and_a_free_owner_start(world):
    q = queue(world, of(a=Terms("alpha", 1), b=Terms("beta", 1)))
    first = q.submit(["a1"], "/w", A)
    second = q.submit(["a2"], "/w", A)
    other = q.submit(["b1"], "/w", B)
    free = q.submit(["f1"], "/w", DIRECTOR)
    assert (first.state, second.state, other.state, free.state) == ("running", "queued", "running", "running")
    held = q.get(second.id)
    assert (held.place, held.held_by) == (1, "1 job du groupe « alpha » en cours sur 1 : en attente d'une place")
    assert q.list()[1].held_by == held.held_by  # the console's list says it too


def test_a_job_held_by_its_share_does_not_hold_up_the_jobs_behind_it(world):
    q = queue(world, of(a=Terms("alpha", 1), b=Terms("beta", 1)))
    q.submit(["a1"], "/w", A)
    held = q.submit(["a2"], "/w", A)
    behind = q.submit(["b1"], "/w", B)  # asked after a2, which waits: it goes
    assert (q.get(held.id).state, q.get(behind.id).state) == ("queued", "running")
    assert q.get(held.id).place == 1


def test_the_next_job_of_a_group_starts_when_one_of_its_own_ends_in_the_order_it_was_asked(world):
    q = queue(world, of(a=Terms("alpha", 1)))
    first = q.submit(["a1"], "/w", A)
    second = q.submit(["a2"], "/w", A)
    third = q.submit(["a3"], "/w", A)
    world.executor.finish(first.id, 0)
    assert q.sweep().started == 1
    assert [q.get(i).state for i in (first.id, second.id, third.id)] == ["done", "running", "queued"]
    assert world.executor.started == [first.id, second.id]


def test_a_share_above_the_instances_cap_never_passes_it(world):
    q = queue(world, of(a=Terms("alpha", 5)), cap=2)
    states = [q.submit(["x"], "/w", A).state for _ in range(3)]
    assert states == ["running", "running", "queued"]
    assert q.get(3).held_by == "2 jobs en cours sur 2 : en attente d'une place"  # the instance's cap speaks first


def test_a_group_with_no_share_or_an_owner_with_no_group_has_only_the_instances_cap(world):
    q = queue(world, of(a=Terms("alpha", 0)), cap=3)
    assert [q.submit(["x"], "/w", A).state for _ in range(2)] == ["running", "running"]
    assert q.submit(["y"], "/w", DIRECTOR).state == "running"


def test_the_terms_are_read_with_the_ledgers_lock_released(world):
    from conftest import held

    seen = []

    def terms(owner):
        seen.append(held(world.ledger.lock))
        return Terms()

    queue(world, terms).submit(["x"], "/w", A)
    assert seen == [False]


def test_a_queue_with_no_terms_gives_every_job_none(world):
    assert world.queue.submit(["x"], "/w", A).group_key == ""


# --- the composition: Session's owner, Card's home, Board's share


def test_the_terms_of_an_owner_are_its_boards_id_and_share_through_the_home_of_its_session(world):
    world.add_board("alpha", "todo", "shipped")
    world.add_board("beta", "todo", "shipped")
    from debussy.board import SetQueueShare

    world.boards.set_queue_share("alpha", SetQueueShare(value=2), DIRECTOR)
    terms = queue_terms(world.cards, world.boards)
    steward = world.sessions.tell(Tell(name="steward", text="x", start=Start(owner="board:alpha", cwd="/w"))).session
    other = world.sessions.tell(Tell(name="other", text="x", start=Start(owner="board:beta", cwd="/w"))).session
    free = world.sessions.tell(Tell(name="free", text="x", start=Start(cwd="/w"))).session
    assert terms(steward) == Terms("alpha", 2)
    assert terms(other) == Terms("beta", 0)  # a board with no share: the group is known, the share none
    assert terms(free) == Terms()
    assert terms("director") == Terms()
    assert terms("engine:sweep") == Terms()
    assert terms("nobody") == Terms()  # an unknown session: no group, not an error


def test_a_world_whose_queue_reads_the_boards_holds_a_second_job_of_a_board_at_its_share(world):
    world.add_board("alpha", "todo", "shipped")
    from debussy.board import SetQueueShare

    world.boards.set_queue_share("alpha", SetQueueShare(value=1), DIRECTOR)
    steward = world.sessions.tell(Tell(name="steward", text="x", start=Start(owner="board:alpha", cwd="/w"))).session
    q = queue(world, queue_terms(world.cards, world.boards))
    caller = Caller("session", steward)
    assert [q.submit(["x"], "/w", caller).state for _ in range(2)] == ["running", "queued"]
