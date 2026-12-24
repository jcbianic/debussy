"""The steward of a lot (card 598, T2; ADR 0123, D7): a post of the board that holds one conversation per lot, thread `lot:<name>`.
Through `Boards`, on an in-memory ledger."""

import json
from typing import Any

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.board import SetLot
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Produit"

[[types]]
id = "idea"
handler = "card-handler"

[[states]]
id = "framing"
"""


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


@pytest.fixture
def board(world):
    world.define("p", BOARD)
    world.boards.lot("p", SetLot(name="1.9.0", goal="Les exercices"))
    return world


def steward_of(world, lot="1.9.0"):
    """The session of a conversation born with the thread of `lot`, as the caller it is when it runs the CLI."""
    told = world.assignments.tell(
        AssignmentTell(name=f"lot-{lot}", text="x", birth=Birth(role="lead", owner="board:p", thread=f"lot:{lot}", cwd="/w"))
    )
    return Caller("session", told.session)


@pytest.mark.proves("635:C8")
def test_a_lots_steward_writes_the_goal_of_its_open_lot(board):
    steward = steward_of(board)
    assert board.boards.lot("p", SetLot(name=" 1.9.0 ", goal="Autre but"), steward).lots[0].goal == "Autre but"


@pytest.mark.proves("635:C9")
@pytest.mark.parametrize(
    "ask",
    [
        lambda b, s: b.boards.lot("p", SetLot(name="Autre lot", goal="x"), s),  # another lot
        lambda b, s: b.boards.lot("p", SetLot(name="2.0.0", goal="x"), s),  # a new one
        lambda b, s: b.boards.lot("p", SetLot(name="1.9.0", goal="x", state="landed"), s),
        lambda b, s: b.boards.lot("p", SetLot(name="1.9.0", state="open"), s),
        lambda b, s: b.boards.unlot("p", "1.9.0", s),
        lambda b, s: b.boards.unlot("p", "Autre lot", s),
    ],
)
def test_what_is_the_directors_stays_refused_to_a_lots_steward_and_the_journal_does_not_move(board, ask):
    board.boards.lot("p", SetLot(name="Autre lot", goal="y"))
    steward = steward_of(board)
    before = board.journal.page("board:p").model_dump()
    e = refusal(lambda: ask(board, steward))
    assert (e.kind, e.code) == (Kind.REFUSED, "DIRECTOR")
    assert board.journal.page("board:p").model_dump() == before


@pytest.mark.proves("635:C9")
def test_the_goal_of_a_landed_lot_is_the_directors(board):
    steward = steward_of(board)
    board.boards.lot("p", SetLot(name="1.9.0", state="landed"))
    before = board.journal.page("board:p").model_dump()
    e = refusal(lambda: board.boards.lot("p", SetLot(name="1.9.0", goal="x"), steward))
    assert (e.kind, e.code) == (Kind.REFUSED, "DIRECTOR")
    assert board.journal.page("board:p").model_dump() == before


def test_a_session_of_another_thread_still_sets_a_goal(board):
    other = Caller(
        "session",
        board.assignments.tell(
            AssignmentTell(name="talk", text="x", birth=Birth(role="lead", owner="board:p", thread="talk", cwd="/w"))
        ).session,
    )
    assert board.boards.lot("p", SetLot(name="1.9.0", goal="Autre but"), other).lots[0].goal == "Autre but"


LOTS = BOARD + '\n[lots]\nsteward = "gestionnaire"\n'


def test_a_board_file_declares_the_post_of_its_lot_steward_and_none_by_default():
    from debussy.board import grammar

    assert grammar.parse(BOARD).lots is None
    x = grammar.parse(LOTS)
    assert x.lots is not None and x.lots.agent == "gestionnaire"
    assert ("", x.lots) in x.posts() and "gestionnaire" in x.team()
    assert ("lots.steward", "gestionnaire") in grammar.named(x)
    with pytest.raises(DomainError) as e:
        grammar.parse(BOARD + "\n[lots]\n")
    assert "steward" in e.value.why and "meaning" in e.value.why
    with pytest.raises(DomainError):
        grammar.parse(BOARD + '\n[lots]\nsteward = "a"\nautre = 1\n')


def with_lots(body: str) -> str:
    return f"{BOARD}\n[lots]\n{body}\n"


@pytest.mark.proves("664:C1")
def test_lots_says_what_a_lot_means_alone_with_a_steward_or_not_at_all():
    from debussy.board import grammar

    alone = grammar.parse(with_lots('meaning = "  Une branche `release/x.y.z`.\\n"'))
    assert (alone.lots_meaning, alone.lots) == ("Une branche `release/x.y.z`.", None)
    both = grammar.parse(with_lots('meaning = "Une version."\nsteward = "gestionnaire"'))
    assert both.lots_meaning == "Une version." and both.lots is not None
    assert grammar.parse(LOTS).lots_meaning == grammar.parse(BOARD).lots_meaning == ""


@pytest.mark.proves("664:C1")
def test_a_meaning_is_a_text_of_at_most_1200_characters_and_a_bare_lots_names_both_keys():
    from debussy.board import grammar

    assert len(grammar.parse(with_lots(f'meaning = "  {"x" * 1200}  "')).lots_meaning) == 1200
    for body in ['meaning = ""', 'meaning = "   "', f'meaning = "{"x" * 1201}"', "meaning = 3", ""]:
        e = refusal(lambda: grammar.parse(with_lots(body)))  # noqa: B023
        assert e.kind == Kind.INVALID and "lots" in e.why, body
    assert "lots.meaning" in refusal(lambda: grammar.parse(with_lots('meaning = ""'))).why
    bare = refusal(lambda: grammar.parse(with_lots(""))).why
    assert "steward" in bare and "meaning" in bare


@pytest.mark.proves("664:C4")
def test_a_meaning_without_a_steward_leaves_a_lot_with_nobody_to_tell(world):
    world.define("p", with_lots('meaning = "Une version."'))
    world.boards.lot("p", SetLot(name="1.9.0"))
    assert world.boards.get("p").board.lots_meaning == "Une version."
    e = refusal(lambda: world.boards.tell("p", "?", lot="1.9.0"))
    assert (e.kind, e.code) == (Kind.REFUSED, "NO_LOT_STEWARD")


@pytest.fixture
def lots(world):
    """A board with a steward of lots and two lots."""
    world.define("p", LOTS)
    world.boards.lot("p", SetLot(name="1.9.0", goal="Les exercices"))
    world.boards.lot("p", SetLot(name="Lot été 2"))
    return world


def rest(w, name):
    """The run of the conversation `name` ends: it is at rest."""
    a = w.assignments.get(name).assignment
    w.agent.finish(w.sessions.get(a.current.id).runs[-1].id)
    w.sessions.sweep()


def mine(world, thread):
    return [a for a in world.assignments.owned_by(["board:p"])["board:p"].assignments if a.thread == thread and not a.archived]


@pytest.mark.proves("598:C5")
def test_a_board_without_the_post_refuses_a_message_to_a_lot(board):
    e = refusal(lambda: board.boards.tell("p", "Où en es-tu ?", lot="1.9.0"))
    assert (e.kind, e.code) == (Kind.REFUSED, "NO_LOT_STEWARD")
    assert "[lots] steward" in e.why


def test_a_lot_that_is_not_there_is_not_found_before_the_post_is_asked(board):
    e = refusal(lambda: board.boards.tell("p", "?", lot="9.9.9"))
    assert (e.kind, e.code) == (Kind.NOT_FOUND, "LOT")


@pytest.mark.proves("598:C6")
def test_a_first_message_opens_the_conversation_of_the_lot_and_the_second_goes_to_it(lots):
    one = lots.boards.tell("p", "Où en es-tu ?", lot="1.9.0")
    (a,) = mine(lots, "lot:1.9.0")
    assert (a.role, a.read_only, a.cwd.endswith("/boards/p")) == ("gestionnaire", False, True)
    two = lots.boards.tell("p", "Et la suite ?", lot=" 1.9.0")
    assert two.session == one.session and len(mine(lots, "lot:1.9.0")) == 1
    assert [a.key for a in lots.boards.lot_talk("p", "1.9.0").conversations] == [a.key]
    told = lots.ledger.db.execute("SELECT data FROM journal WHERE owner_kind = 'board' AND kind = 'told' ORDER BY id").fetchall()
    assert [json.loads(r[0])["lot"] for r in told] == ["1.9.0", "1.9.0"]


def talks_of(world, lot="1.9.0"):
    return [a.name for a in world.boards.lot_talk("p", lot).conversations]


@pytest.mark.proves("635:C2")
def test_new_opens_another_conversation_of_the_lot_and_a_name_reaches_that_one(lots):
    one = lots.boards.tell("p", "a", lot="1.9.0")
    (first,) = talks_of(lots)
    two = lots.boards.tell("p", "b", lot="1.9.0", new=True)
    second, kept = talks_of(lots)
    assert kept == first and two.session != one.session
    assert [a.thread for a in mine(lots, "lot:1.9.0")] == ["lot:1.9.0"] * 2
    assert lots.boards.tell("p", "c", lot="1.9.0", conversation=first).session == one.session
    assert lots.boards.tell("p", "d", lot="1.9.0").session == two.session
    assert talks_of(lots) == [second, first]


@pytest.mark.proves("635:C2")
def test_the_name_of_another_lots_conversation_is_refused(lots):
    lots.boards.tell("p", "a", lot="Lot été 2")
    (other,) = talks_of(lots, "Lot été 2")
    e = refusal(lambda: lots.boards.tell("p", "b", lot="1.9.0", conversation=other))
    assert (e.kind, e.code) == (Kind.NOT_FOUND, "CONVERSATION")
    assert talks_of(lots) == []


@pytest.mark.proves("598:C6")
def test_two_lots_have_two_conversations_apart_from_a_recruits(lots):
    lots.boards.tell("p", "a", lot="1.9.0")
    lots.boards.tell("p", "b", lot="lot ete 2")
    names = {a.name for a in lots.assignments.owned_by(["board:p"])["board:p"].assignments}
    assert len(mine(lots, "lot:1.9.0")) == len(mine(lots, "lot:Lot été 2")) == 1 and len(names) == 2
    lots.boards.talk("p", "gestionnaire", "salut")
    assert len(mine(lots, "talk")) == 1 and len(mine(lots, "lot:1.9.0")) == 1


def test_the_brief_of_a_lot_is_data_and_pointers_and_names_only_commands_the_cli_has(lots):
    lots.boards.tell("p", "a", lot="1.9.0")
    prompt = lots.agent.launches[-1][0].prompt
    assert "Tu parles au Directeur" in prompt
    assert "debussy card list --board p --lot 1.9.0" in prompt and "debussy board show --id p" in prompt
    assert 'debussy board lot --id p --name 1.9.0 --goal "…"' in prompt
    assert 'debussy card create --board p --title "…" --brief "…"' in prompt and "debussy card lot --id <n> --to 1.9.0" in prompt


@pytest.mark.proves("598:C9")
def test_a_lot_removed_then_born_again_has_a_conversation_of_its_own(lots):
    lots.boards.tell("p", "a", lot="1.9.0")
    (first,) = mine(lots, "lot:1.9.0")
    rest(lots, first.name)
    lots.boards.unlot("p", "1.9.0")
    assert mine(lots, "lot:1.9.0") == []
    lots.boards.lot("p", SetLot(name="1.9.0"))
    lots.boards.tell("p", "b", lot="1.9.0")
    (second,) = mine(lots, "lot:1.9.0")
    assert second.key != first.key


@pytest.mark.proves("598:C9")
def test_a_lot_cannot_be_removed_while_its_steward_works_and_stays(lots):
    lots.boards.tell("p", "a", lot="1.9.0")
    with pytest.raises(DomainError) as e:
        lots.boards.unlot("p", "1.9.0")
    assert e.value.code == "WORKING"
    assert [x.name for x in lots.boards.get("p").board.lots] == ["1.9.0", "Lot été 2"] and mine(lots, "lot:1.9.0")


@pytest.mark.proves("598:C11")
def test_a_landed_lot_refuses_a_message_and_a_reopened_one_takes_it_in_the_same_conversation(lots):
    one = lots.boards.tell("p", "a", lot="1.9.0")
    lots.boards.lot("p", SetLot(name="1.9.0", state="landed"))
    e = refusal(lambda: lots.boards.tell("p", "b", lot="1.9.0"))
    assert (e.kind, e.code) == (Kind.REFUSED, "LOT_NOT_OPEN")
    assert lots.boards.lot_talk("p", "1.9.0").conversations and len(lots.boards.lot_talk("p", "1.9.0").conversations) == 1
    lots.boards.lot("p", SetLot(name="1.9.0", state="open"))
    assert lots.boards.tell("p", "c", lot="1.9.0").session == one.session


@pytest.mark.proves("635:C5")
def test_a_landed_lot_neither_opens_a_conversation_nor_takes_a_named_one(lots):
    lots.boards.tell("p", "a", lot="1.9.0")
    (name,) = talks_of(lots)
    lots.boards.lot("p", SetLot(name="1.9.0", state="landed"))
    for how in [dict[str, Any](), {"new": True}, {"conversation": name}]:
        e = refusal(lambda: lots.boards.tell("p", "b", lot="1.9.0", **how))  # noqa: B023
        assert (e.kind, e.code) == (Kind.REFUSED, "LOT_NOT_OPEN")
    lots.boards.lot("p", SetLot(name="1.9.0", state="open"))
    lots.boards.tell("p", "c", lot="1.9.0", conversation=name)


@pytest.mark.proves("647:C8")
def test_an_abandoned_lot_takes_no_message_and_a_reopened_one_resumes_its_conversation(lots):
    one = lots.boards.tell("p", "a", lot="1.9.0")
    (name,) = talks_of(lots)
    lots.boards.lot("p", SetLot(name="1.9.0", state="abandoned"))
    for how in [dict[str, Any](), {"new": True}, {"conversation": name}]:
        e = refusal(lambda: lots.boards.tell("p", "b", lot="1.9.0", **how))  # noqa: B023
        assert (e.kind, e.code) == (Kind.REFUSED, "LOT_NOT_OPEN") and "abandonné" in e.why
    lots.boards.lot("p", SetLot(name="1.9.0", state="open"))
    assert lots.boards.tell("p", "c", lot="1.9.0").session == one.session


@pytest.mark.proves("647:C8")
def test_a_lots_steward_does_not_abandon_its_lot(board):
    steward = steward_of(board)
    e = refusal(lambda: board.boards.lot("p", SetLot(name="1.9.0", state="abandoned"), steward))
    assert (e.kind, e.code) == (Kind.REFUSED, "DIRECTOR")


@pytest.mark.proves("635:C6")
def test_one_working_conversation_refuses_the_removal_and_none_is_archived(lots):
    lots.boards.tell("p", "a", lot="1.9.0")  # the oldest stays at work: the last the removal would reach
    lots.boards.tell("p", "b", lot="1.9.0", new=True)
    newest, _ = talks_of(lots)
    rest(lots, newest)
    e = refusal(lambda: lots.boards.unlot("p", "1.9.0"))
    assert (e.kind, e.code) == (Kind.REFUSED, "WORKING")
    assert len(mine(lots, "lot:1.9.0")) == 2
    assert lots.boards.lots("p")[0].state == "open"


def reborn(world):
    """The lot removed once its one conversation is at rest, then declared again under the same name; that conversation's name."""
    world.boards.tell("p", "a", lot="1.9.0")
    (old,) = talks_of(world)
    rest(world, old)
    world.boards.unlot("p", "1.9.0")
    world.boards.lot("p", SetLot(name="1.9.0"))
    return old


@pytest.mark.proves("635:C7")
def test_a_lot_born_again_shows_no_conversation_of_the_former_and_refuses_its_name(lots):
    old = reborn(lots)
    assert talks_of(lots) == []
    e = refusal(lambda: lots.boards.tell("p", "b", lot="1.9.0", conversation=old))
    assert (e.kind, e.code) == (Kind.NOT_FOUND, "CONVERSATION")


@pytest.mark.proves("635:C7")
def test_a_former_conversation_still_open_takes_no_message_of_the_new_lot(lots):
    lots.boards.unlot("p", "1.9.0")
    former = steward_of(lots)  # born with the thread before the lot is declared again, and left open
    lots.boards.lot("p", SetLot(name="1.9.0"))
    assert talks_of(lots) == []
    assert lots.boards.tell("p", "b", lot="1.9.0").session != former.ref
    assert len(talks_of(lots)) == 1


@pytest.mark.proves("635:C9")
def test_the_steward_of_a_former_lot_of_the_name_does_not_write_the_new_ones_goal(lots):
    lots.boards.unlot("p", "1.9.0")
    former = steward_of(lots)
    lots.boards.lot("p", SetLot(name="1.9.0", goal="Neuf"))
    e = refusal(lambda: lots.boards.lot("p", SetLot(name="1.9.0", goal="x"), former))
    assert (e.kind, e.code) == (Kind.REFUSED, "DIRECTOR")


@pytest.mark.proves("635:C4")
def test_a_closed_conversation_of_the_lot_is_still_read_with_its_outcome(lots):
    lots.boards.tell("p", "a", lot="1.9.0")
    (name,) = talks_of(lots)
    rest(lots, name)
    lots.assignments.archive(lots.assignments.get(name).assignment.key, outcome="done")
    assert [(a.name, a.archived, a.outcome) for a in lots.boards.lot_talk("p", "1.9.0").conversations] == [(name, True, "done")]


def test_a_lot_talk_says_the_post_its_agent_and_whether_the_lot_landed(lots):
    talk = lots.boards.lot_talk("p", "1.9.0")
    assert (talk.steward, talk.conversations) == ("gestionnaire", [])


def test_a_lot_talk_of_a_board_without_the_post_has_no_steward(board):
    assert board.boards.lot_talk("p", "1.9.0").steward == ""


def test_the_conversations_of_the_home_leave_the_lots_aside(lots):
    lots.boards.tell("p", "a", lot="1.9.0")
    assert [c.kind for c in lots.boards.conversations()] == []


def rename(world, to="1.10.0", was="1.9.0", caller=None):
    args = () if caller is None else (caller,)
    return world.boards.lot("p", SetLot(name=was, rename=to), *args)


@pytest.mark.proves("665:C9")
def test_a_lots_steward_does_not_rename_its_lot(board):
    steward = steward_of(board)
    e = refusal(lambda: rename(board, caller=steward))
    assert (e.kind, e.code) == (Kind.REFUSED, "DIRECTOR")


@pytest.mark.proves("665:C2")
def test_the_conversation_follows_the_new_name_and_is_taken_up_again(lots):
    one = lots.boards.tell("p", "a", lot="1.9.0")
    (name,) = talks_of(lots)
    rest(lots, name)
    rename(lots)
    (a,) = lots.boards.lot_talk("p", "1.10.0").conversations
    assert (a.name, a.thread) == (name, "lot:1.10.0") and "1.10.0" in a.label and "1.9.0" not in a.label
    assert lots.boards.tell("p", "b", lot="1.10.0", conversation=name).session == one.session


@pytest.mark.proves("665:C8")
def test_a_working_conversation_refuses_the_rename_and_nothing_moves(lots):
    lots.boards.tell("p", "a", lot="1.9.0")
    before = lots.journal.page("board:p").model_dump()
    e = refusal(lambda: rename(lots))
    assert (e.kind, e.code) == (Kind.REFUSED, "WORKING") and "travaille sur ce lot" in e.why
    assert next(x.name for x in lots.boards.lots("p")) == "1.9.0" and len(mine(lots, "lot:1.9.0")) == 1
    assert lots.journal.page("board:p").model_dump() == before
    rest(lots, talks_of(lots)[0])
    rename(lots)
    assert len(mine(lots, "lot:1.10.0")) == 1


@pytest.mark.proves("665:C10")
def test_the_former_name_given_again_is_born_bare_and_an_older_lot_of_the_new_name_stays_hidden(lots):
    lots.boards.lot("p", SetLot(name="1.10.0"))
    lots.boards.tell("p", "vieux", lot="1.10.0")
    rest(lots, talks_of(lots, "1.10.0")[0])
    lots.boards.unlot("p", "1.10.0")  # its conversation is archived under `lot:1.10.0`
    lots.boards.tell("p", "a", lot="1.9.0")
    (mine_,) = talks_of(lots)
    rest(lots, mine_)
    rename(lots)
    assert talks_of(lots, "1.10.0") == [mine_]
    lots.boards.lot("p", SetLot(name="1.9.0"))
    assert talks_of(lots) == []
    assert {x.name: x.cards for x in lots.boards.get("p").board.lots}["1.9.0"] == 0
