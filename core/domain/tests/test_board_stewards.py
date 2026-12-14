"""What watches a board (card 56, ADR 0040 and 0046, amended): `Boards.stewards` reads each steward of a board (its task stewards and its stage
stewards, the archivist among them): its post read without drawing, its sessions, the cards told and those to tell, the next due. Reading
births nothing. Through the interface, on an in-memory ledger."""

from datetime import timedelta

import pytest

from conftest import World
from debussy.card import Change, NewCard, Split, SubCard
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.clock import instant, stamp
from debussy.kernel.errors import DomainError
from debussy.kernel.instance import Archive
from debussy.session import Tell

HEAD = """
[board]
name = "Veille"

[[types]]
id = "idea"
handler = "card-handler"
"""
WATCH = """
[watch]
steward = "gardien"
stalled = "15m"
pool = 5
"""
STATES = """
[[states]]
id = "build"

[[states]]
id = "landing"
steward = "lander"
steward_after = "4h"

[[states]]
id = "done"
end = "success"
"""
PLAIN = HEAD + '\n[[states]]\nid = "build"\n\n[[states]]\nid = "done"\nend = "success"\n'
T0 = "2026-11-19T10:00:00Z"


@pytest.fixture
def world(tmp_path):
    w = World(cap=40, folder=tmp_path / "boards")
    w.at = T0
    return w


def moved(at, seconds):
    return stamp(instant(at) + timedelta(seconds=seconds))


def stop(w, n=1):
    """`n` new cards of the board `veille`, whose handlers rest now."""
    cards = [str(w.cards.create(NewCard(title=f"Carte {i}", board="veille")).id) for i in range(n)]
    for c in cards:
        w.agent.finish(w.sessions.get(w.cards.get(c).handler.name).runs[-1].id)
    w.sessions.sweep()
    return cards


def post(w, board, key):
    return next(m for m in w.boards.stewards(board).stewards if m.id == key)


def test_a_board_without_watch_nor_stage_steward_has_no_steward(world):
    world.define("plain", PLAIN)
    assert world.boards.stewards("plain").stewards == []
    with pytest.raises(DomainError):
        world.boards.stewards("nowhere")


def test_the_watch_says_its_post_threshold_pool_and_status(world):
    world.define("veille", HEAD + WATCH + STATES)
    w = post(world, "veille", "watch")
    assert (w.kind, w.status, w.stalled, w.pool, w.agents, w.in_charge) == ("task", "unborn", 15, 5, [], 0)
    assert w.post.agent == "gardien" and (w.next_card, w.next_at) == (0, "")
    stop(world)
    world.at = moved(T0, 16 * 60)
    world.sweep()
    w = post(world, "veille", "watch")
    assert w.status == "running" and [a.name for a in w.agents] == ["task-veille-1"] and w.agents[0].current is not None
    world.agent.finish(world.sessions.get(w.agents[0].current.id).runs[-1].id)
    world.sessions.sweep()
    assert post(world, "veille", "watch").status == "idle"
    stop(world)
    world.at = moved(world.at, 16 * 60)
    world.sweep()
    w = post(world, "veille", "watch")
    assert w.status == "running"
    world.agent.finish(world.sessions.get(w.agents[0].current.id).runs[-1].id, rc=1, error=True)
    world.sessions.sweep()
    assert post(world, "veille", "watch").status == "failed"


def test_a_stalled_card_told_is_in_charge_and_one_on_its_way_is_next(world):
    world.define("veille", HEAD + WATCH + STATES)
    (a,) = stop(world)
    world.at = moved(T0, 16 * 60)
    world.sweep()
    (b,) = stop(world)
    w = post(world, "veille", "watch")
    assert [(c.card, c.told) for c in w.cards] == [(int(a), True), (int(b), False)]
    assert w.cards[0].kept_by == "task-veille-1" and w.cards[1].kept_by == ""
    assert (w.in_charge, w.next_card, w.next_at) == (1, int(b), w.cards[1].at)
    assert w.cards[1].at == moved(w.cards[1].since, 15 * 60)


def test_the_next_due_card_is_told_at_the_announced_instant(world):
    world.define("veille", HEAD + WATCH + STATES)
    stop(world)
    due = post(world, "veille", "watch").next_at
    world.at = moved(due, -1)
    world.sweep()
    assert post(world, "veille", "watch").agents == [] and not post(world, "veille", "watch").cards[0].told
    world.at = due
    world.sweep()
    w = post(world, "veille", "watch")
    assert w.cards[0].told and w.in_charge == 1 and w.next_card == 0


def test_a_stage_steward_with_steward_after_announces_state_at_plus_after(world):
    world.define("veille", HEAD + STATES)
    c = world.cards.create(NewCard(title="Une", board="veille")).id
    world.cards.set(str(c), Change.to_state("landing"))
    m = post(world, "veille", "stage:landing")
    (x,) = m.cards
    assert (m.kind, m.state, m.after, m.archiving, m.status) == ("stage", "landing", 240, False, "unborn")
    assert (x.card, x.told, x.since, x.at) == (int(c), False, T0, moved(T0, 4 * 3600)) and (m.next_card, m.next_at) == (int(c), x.at)
    assert [m.id for m in world.boards.stewards("veille").stewards] == ["stage:landing"]
    world.at = moved(x.at, -1)
    world.sweep()
    assert not post(world, "veille", "stage:landing").cards[0].told
    world.at = x.at
    world.sweep()
    m = post(world, "veille", "stage:landing")
    assert m.cards[0].told and m.in_charge == 1 and m.next_card == 0


def test_the_archivist_holds_a_final_state_that_names_none(world):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "nadia.toml").write_text('instructions = "Tu archives."\n')
    world.archive = Archive(agent="nadia", after=60)
    world.define("veille", HEAD + STATES)
    ids = [m.id for m in world.boards.stewards("veille").stewards]
    assert ids == ["stage:landing", "stage:done"]
    m = post(world, "veille", "stage:done")
    assert m.archiving and m.after == 60 and m.post.agent == "nadia"
    assert m.post.function == post(world, "veille", "stage:landing").post.function
    assert not post(world, "veille", "stage:landing").archiving


def test_reading_the_stewards_births_no_assignment(world):
    world.define("veille", HEAD + WATCH + STATES)
    stop(world)
    before = world.assignments.list(owner="board:veille").total
    out = world.boards.stewards("veille")
    w = next(m for m in out.stewards if m.id == "watch")
    assert w.post.agent == "gardien"
    assert world.assignments.list(owner="board:veille").total == before and w.status == "unborn"


def test_a_stewards_sessions_are_its_assignments_by_the_one_name_rule(world):
    world.define("veille", HEAD + WATCH + STATES)
    stop(world)
    world.sweep()
    c = world.cards.create(NewCard(title="Une", board="veille")).id
    world.cards.set(str(c), Change.to_state("landing"))
    world.at = moved(world.at, 5 * 3600)
    world.sweep()
    out = world.boards.stewards("veille")
    names = {m.id: [a.name for a in m.agents] for m in out.stewards}
    assert names == {"watch": ["task-veille-1"], "stage:landing": ["stage-veille-landing"]}
    everyone = [a.name for a in world.assignments.list(owner="board:veille").assignments]
    assert {"task-veille-1", "stage-veille-landing"} <= set(everyone)  # the Board Steward's and any recruit's are no steward's


def test_a_steward_holds_its_post_by_the_thread_it_was_born_with_never_by_its_name():
    from debussy.board import post_of

    assert (post_of("task:2"), post_of("stage:review"), post_of("steward"), post_of("")) == ("watch", "stage:review", None, None)


def landed(w):
    """A card entering `landing`: its stage steward is born and told by the engine, then ends its run on a sentence."""
    w.define("veille", HEAD + STATES)
    c = str(w.cards.create(NewCard(title="Une", board="veille")).id)
    w.cards.set(c, Change.to_state("landing"))
    w.at = moved(w.at, 5 * 3600)
    w.sweep()
    return c, w.boards.stewards("veille").stewards[0].agents[0].current.id


def end_run(w, session, said="Voilà, je vous attends."):
    w.agent.finish(w.sessions.get(session).runs[-1].id, result=said)
    w.sessions.sweep()


def stage(w):
    return next(m for m in w.boards.stewards("veille").stewards if m.id == "stage:landing")


def test_a_stage_steward_awaits_the_director_only_once_it_spoke_last_to_him(world):
    _, lander = landed(world)
    assert stage(world).awaits is False
    end_run(world, lander)
    assert stage(world).awaits is False  # its run ended on a sentence, but to the engine: nobody awaited
    world.sessions.tell(Tell(name="stage-veille-landing", text="Une page."), DIRECTOR)
    assert stage(world).awaits is False  # the Director's word waits for its place, or it works on it
    end_run(world, lander, "Reçu, une page.")
    assert stage(world).awaits is True  # the last word is its own, in an exchange the Director opened
    world.sessions.tell(Tell(name="stage-veille-landing", text="Merci."), DIRECTOR)
    assert stage(world).awaits is False


def test_what_a_steward_awaits_in_conversation_counts_for_no_card(world):
    c, lander = landed(world)
    end_run(world, lander)
    before = world.cards.reads.counts()
    world.sessions.tell(Tell(name="stage-veille-landing", text="Une page."), DIRECTOR)
    end_run(world, lander, "Reçu.")
    assert stage(world).awaits is True
    assert world.cards.reads.counts() == before and world.cards.reads.awaiting().cards == []
    assert world.cards.get(c).activity.word != "asks"


BOUNDED = """
[board]
name = "Veille"

[[types]]
id = "work"
handler = "card-handler"

[[types]]
id = "large"
handler = "card-handler"
states = ["framing", "implement", "done"]
from = { done = ["framing", "implement"] }

[[states]]
id = "framing"

[[states]]
id = "implement"
steward = "lander"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }

[split]
parent = "large"
"""


def staged(w, card):
    return [x for x in w.journal.of(f"card:{card}") if x.kind == "staged"]


@pytest.mark.proves("573:C9")
def test_a_mother_brought_back_to_a_state_with_a_stage_steward_is_not_announced_to_it(world):
    world.define("veille", BOUNDED)
    world.cards.create(NewCard(title="Mère", board="veille"))
    world.cards.split("1", Split(cards=[SubCard(title="A"), SubCard(title="B")]))
    world.cards.set("2", Change.to_state("implement"))
    world.cards.set("3", Change.to_state("implement"))
    assert world.cards.get("1").card.state == "implement"
    world.sweep()
    assert staged(world, 1) == [] and [c.card for c in post(world, "veille", "stage:implement").cards if c.told] == [2, 3]
    assert {c.card for c in post(world, "veille", "stage:implement").cards} == {2, 3}
    for n in ("2", "3"):
        world.cards.set(n, Change.to_state("done"))
    world.sweep()
    assert staged(world, 1) == [] and 1 not in {c.card for c in post(world, "veille", "stage:implement").cards}


def test_a_board_s_rules_and_its_cycles_read_its_row_once(world):
    world.add_board("plain", "todo", "done")
    for read in (world.boards.rules, world.boards.cycles):
        with world.ledger.metered() as took:
            read("plain")
        assert took.statements == 1  # before, the row was read twice: once to see whether it was still being founded


@pytest.mark.parametrize("cards", [0, 5])
def test_board_s_pass_reads_no_card_of_boards_whose_states_name_no_stage_steward(world, cards):
    def reads(n):
        for i in range(n):
            world.add_board(f"plain{i}", "todo", "done")
            for _ in range(cards):
                world.cards.create(NewCard(title="Une carte", board=f"plain{i}"))
        world.boards.sweep()
        with world.ledger.metered() as took:
            world.boards.sweep()
        return took.statements

    one = reads(1)
    # Each board more costs its row, read by each step that reads its rules and cycles (stage, watch, targets, routines), and nothing
    # of its cards: before, its stage read every card it holds, then its row was read twice each time (36 statements).
    assert reads(3) - one <= 2 * 14
