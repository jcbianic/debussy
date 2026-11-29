"""A request born in (or reopened to) `cadrage` on a post's board wakes the post, once per entry (ADR 0051): a message from the engine,
the Board Steward's in its conversation, the Instance Steward's as a new subject; a refusal (the pause) leaves it to a later pass.
Through the interface, on an in-memory ledger."""

import re

import pytest

from debussy.card import Change, NewCard
from debussy.kernel.errors import DomainError

LIVRAISON = '[board]\nname = "Livraison"\n[[types]]\nid = "carte"\n[[states]]\nid = "todo"\n'


@pytest.fixture
def post(world):
    world.define("livraison", LIVRAISON)  # the pass writes the boards of post of the instance and of livraison
    return world


def request(w, board=None, title="Un état des lieux"):
    return w.cards.create(NewCard(title=title, board=board or w.post_of("livraison"))).id


def steward_said(w):
    try:
        return [m.body for m in w.sessions.get("steward-livraison").messages if "t'attend" in m.body]
    except DomainError:  # the steward is born with its first message
        return []


def test_a_request_born_in_cadrage_is_told_to_the_board_steward_by_the_pass(post):
    n = request(post)
    assert steward_said(post) == []  # a pass tells, as for a stage steward
    post.cards.sweep()
    (said,) = steward_said(post)
    assert f"La requête {n} « Un état des lieux » t'attend" in said and f"`debussy card show --id {n}`" in said


def test_it_is_told_once_per_entry_however_many_passes(post):
    request(post)
    for _ in range(3):
        post.cards.sweep()
    assert len(steward_said(post)) == 1


def test_a_reopened_request_is_told_again_and_a_move_elsewhere_is_not_told(post):
    n = str(request(post))
    post.cards.sweep()
    post.cards.set(n, Change.to_state("en-cours"))
    post.cards.sweep()
    post.cards.set(n, Change.to_state("sans-suite"))
    post.cards.sweep()
    assert len(steward_said(post)) == 1
    post.cards.set(n, Change.to_state("cadrage"))  # reopened
    post.cards.sweep()
    post.cards.sweep()
    assert len(steward_said(post)) == 2


def test_the_pause_leaves_the_request_to_a_later_pass(post):
    n = request(post)
    post.paused = True
    post.cards.sweep()
    assert steward_said(post) == []
    post.paused = False
    post.cards.sweep()
    assert f"La requête {n}" in steward_said(post)[0]


def test_two_requests_are_told_in_the_order_they_entered(post):
    a, b = request(post, title="Une"), request(post, title="Deux")
    post.cards.sweep()
    assert [a, b] == [int(n) for s in steward_said(post) for n in re.findall(r"La requête (\d+)", s)]


def test_the_request_of_the_instance_is_told_to_the_instance_steward(post):
    n = request(post, post.post_of())
    post.cards.sweep()
    (said,) = post.instance_subjects
    assert f"La requête {n}" in said and post.post_of() in said
    post.cards.sweep()
    assert len(post.instance_subjects) == 1 and steward_said(post) == []


def test_a_card_of_an_ordinary_board_wakes_nobody(post):
    request(post, "livraison")
    post.cards.sweep()
    assert steward_said(post) == [] and post.instance_subjects == []


def test_a_request_is_not_told_by_a_board_whose_definition_is_unreadable(post):
    request(post)
    post.outdate(post.post_of("livraison"), "[board\n")
    post.cards.sweep()
    assert steward_said(post) == []


def test_a_request_put_aside_entering_cadrage_wakes_no_post_until_it_resumes(post):
    n = request(post)
    post.cards.set(str(n), Change.aside())
    post.cards.sweep()
    assert steward_said(post) == []
    post.cards.set(str(n), Change.aside(on=False))
    post.cards.sweep()
    assert f"La requête {n}" in steward_said(post)[0]
