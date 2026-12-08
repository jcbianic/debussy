"""The setup of an instance (`debussy.instance`, setup.py): seven steps worked out from what exists, never stored (ADR 0117 D1)."""

from debussy.instance.setup import STEPS, Setup, steps

LIB = "jcbianic/debussy-templates"


def work(**given) -> Setup:
    """A fresh instance (only its Product declared) unless `given` says more."""
    base = {
        "product": "acme/app",
        "sources": [],
        "source": LIB,
        "steward_own": False,
        "persona": "",
        "plays": "",
        "proposal": "",
        "boards": 0,
        "agents": 0,
        "card": False,
    }
    return steps(**{**base, **given})


def done(s: Setup) -> list[str]:
    return [x.id for x in s.steps if x.done]


def test_the_seven_steps_come_in_their_order():
    assert [x.id for x in work().steps] == list(STEPS) == ["product", "library", "steward", "proposal", "board", "agents", "card"]


def test_a_fresh_instance_has_its_product_and_waits_for_the_library():
    s = work()
    assert (done(s), s.next, s.count, s.open) == (["product"], "library", 1, True)


def test_without_a_product_the_first_step_is_to_do():
    s = work(product="")
    assert (done(s), s.next) == ([], "product")


def test_the_library_is_done_when_the_default_source_is_declared():
    assert "library" in done(work(sources=[LIB]))
    assert "library" not in done(work(sources=["someone/else"]))


def test_the_steward_needs_its_own_agent_and_a_persona():
    assert "steward" in done(work(steward_own=True, persona="satie"))
    assert "steward" not in done(work(steward_own=True, persona=""))
    assert "steward" not in done(work(steward_own=False, persona="satie"))


def test_a_steward_born_on_the_core_template_leaves_the_step_to_do():
    assert "steward" not in done(work(steward_own=True, persona="satie", plays="core"))
    assert "steward" in done(work(steward_own=True, persona="satie", plays="own"))


def test_the_proposal_is_done_with_the_session_of_the_subject_on_the_thread_setup():
    s = work(proposal="s-12")
    step = next(x for x in s.steps if x.id == "proposal")
    assert (step.done, step.session) == (True, "s-12")
    assert next(x for x in work().steps if x.id == "proposal").session == ""


def test_board_agents_and_card_are_done_from_what_the_instance_holds():
    s = work(boards=1, agents=2, card=True)
    assert {"board", "agents", "card"} <= set(done(s))
    assert not {"board", "agents", "card"} & set(done(work()))


def test_next_is_the_first_step_not_done_even_when_a_later_one_is():
    s = work(sources=[LIB], boards=1)
    assert s.next == "steward"


def test_all_seven_done_closes_the_region():
    s = work(sources=[LIB], steward_own=True, persona="satie", proposal="s-1", boards=1, agents=1, card=True)
    assert (s.count, s.next, s.open) == (7, "", False)


def test_an_instance_already_running_without_a_proposal_does_not_open_the_region():
    s = work(boards=1, card=True)
    assert (s.open, s.next) == (False, "library")


def test_a_board_without_a_card_still_opens_it():
    assert work(boards=1).open is True
