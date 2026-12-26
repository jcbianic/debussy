"""A lot renamed (card 663; ADR 0123): the same lot under another name, in one transaction. Its cards, goal, state and conversations follow,
and its steward is told the new name at the Director's next message. Through `Boards`, on an in-memory ledger."""

import pytest

from debussy.board import SetLot
from debussy.board.prompts import lot as lot_block
from debussy.board.prompts import relotted
from debussy.card import Change, NewCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell

BOARD = """
[board]
name = "Produit"

[[types]]
id = "idea"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"

[lots]
steward = "gestionnaire"
"""

PREFACE = "Le lot de cette conversation s'appelle « {} »"


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


@pytest.fixture
def board(world):
    world.define("p", BOARD)
    world.boards.lots.set("p", SetLot(name="1.9.0", goal="Les exercices"))
    return world


def talks(w, lot):
    return [a.name for a in w.boards.lots.talk("p", lot).conversations]


def rest(w, name, used=0):
    """The run of the conversation `name` ends, its context at `used` tokens when said."""
    a = w.assignments.get(name).assignment
    run = w.sessions.get(a.current.id).runs[-1].id
    if used:
        w.agent.init(run, model="claude-sonnet-5-5")  # a model whose window is known
        w.agent.usage(run, used=used)
    w.agent.finish(run)
    w.sessions.sweep()


def told(w, lot, text="Et ?", used=0, to=""):
    """A message to the lot's steward (the conversation `to`, else the newest), its run ended at once; what the harness was launched with."""
    w.boards.tell("p", text, lot=lot, conversation=to)
    prompt = w.agent.launches[-1][0].prompt
    rest(w, to or talks(w, lot)[0], used)
    return prompt


# The two traps first: the conversations of a removed lot, and the steward already briefed.


@pytest.mark.proves("663:C8")
@pytest.mark.parametrize(("former", "was"), [("1.10.0", "1.9.0"), ("Été", "été")])
def test_a_lot_that_takes_the_name_of_a_removed_one_shows_none_of_its_conversations(world, former, was):
    world.define("p", BOARD)
    world.boards.lots.set("p", SetLot(name=former))
    told(world, former)
    world.boards.lots.remove("p", former)
    world.boards.lots.set("p", SetLot(name=was))
    told(world, was)
    mine = talks(world, was)

    world.boards.lots.rename("p", was, former)

    assert talks(world, former)[1:] == mine and len(mine) == 1


@pytest.mark.proves("663:C8")
def test_a_lot_declared_before_the_removed_one_shows_only_its_own_conversations(board):
    board.boards.lots.set("p", SetLot(name="1.10.0"))
    told(board, "1.10.0")
    told(board, "1.9.0")
    mine = talks(board, "1.9.0")
    board.boards.lots.remove("p", "1.10.0")

    board.boards.lots.rename("p", "1.9.0", "1.10.0")

    assert talks(board, "1.10.0")[1:] == mine and len(mine) == 1


@pytest.mark.proves("663:C7")
def test_the_renaming_leaves_the_former_conversation_asleep_and_its_next_message_alone_says_the_new_name(board):
    assert PREFACE.format("1.9.0") not in told(board, "1.9.0")
    (old,) = talks(board, "1.9.0")

    board.boards.lots.rename("p", "1.9.0", "1.10.0")

    a = board.boards.lots.talk("p", "1.10.0").conversations[-1]
    assert a.name == old and not a.working and not a.current.pending
    assert PREFACE.format("1.10.0") in told(board, "1.10.0", to=old)
    assert PREFACE.format("1.10.0") not in told(board, "1.10.0", to=old)


@pytest.mark.proves("663:C7")
def test_a_name_renamed_there_and_back_is_said_again(board):
    told(board, "1.9.0")
    (old,) = talks(board, "1.9.0")
    board.boards.lots.rename("p", "1.9.0", "1.10.0")
    told(board, "1.10.0", to=old)
    board.boards.lots.rename("p", "1.10.0", "1.9.0")
    assert PREFACE.format("1.9.0") in told(board, "1.9.0", to=old)


@pytest.mark.proves("663:C7")
def test_a_conversation_due_starts_from_its_former_brief_and_is_told_the_name_again(board):
    told(board, "1.9.0")
    (old,) = talks(board, "1.9.0")
    board.boards.lots.rename("p", "1.9.0", "1.10.0")
    told(board, "1.10.0", used=900_000, to=old)
    assert board.boards.lots.talk("p", "1.10.0").conversations[-1].due
    assert PREFACE.format("1.10.0") in told(board, "1.10.0", to=old)
    assert PREFACE.format("1.10.0") not in told(board, "1.10.0", to=old)


@pytest.mark.proves("663:C7")
def test_a_session_born_of_a_relief_after_the_renaming_is_briefed_with_the_new_name(board):
    """A message sent while the steward works, whose run then fills its context: the session that takes it over is born after the send."""
    (board.folder.parent / "agents" / "gestionnaire.toml").write_text('owns = ["instance:notes"]\n')
    told(board, "1.9.0")
    (old,) = talks(board, "1.9.0")
    board.boards.lots.rename("p", "1.9.0", "1.10.0")
    rest(board, talks(board, "1.10.0")[0])  # the alignment's own conversation
    board.boards.tell("p", "Un", lot="1.10.0", conversation=old)
    board.boards.tell("p", "Deux", lot="1.10.0", conversation=old)  # the run is going: it waits
    launched = len(board.agent.launches)
    rest(board, old, used=900_000)
    board.debussy.sweep()

    (launch,) = board.agent.launches[launched:]
    prompt = launch[0].prompt
    assert "debussy card list --board p --lot 1.10.0" in prompt and "Deux" in prompt
    assert "1.9.0" not in prompt
    # what Agent wrote after the lot's block at birth is still said: the documents kept and the way to the help
    assert "Documents que tu gardes" in prompt and "instance:notes" in prompt and "debussy help" in prompt


@pytest.mark.proves("663:C1", "663:C2")
def test_the_goal_the_state_the_cards_and_the_conversations_follow_the_name(board):
    for title in ("Une", "Archivée"):
        card = str(board.cards.create(NewCard(title=title, board="p")).id)
        board.cards.set(card, Change.lotted("1.9.0"))
    board.cards.set("2", Change.archived())
    told(board, "1.9.0")
    mine = talks(board, "1.9.0")
    before = {n: board.cards.get(n).card.updated_at for n in ("1", "2")}

    got = board.boards.lots.rename("p", " 1.9.0 ", "  1.10.0 ")

    (x,) = got.lots
    assert (x.name, x.goal, x.state, x.cards) == ("1.10.0", "Les exercices", "open", 2)
    assert [c.id for c in board.cards.list(board="p", lot="1.10.0").cards] == [1]
    assert board.cards.list(board="p", lot="1.9.0").cards == []
    assert board.cards.get("2").card.lot == "1.10.0"
    assert {n: board.cards.get(n).card.updated_at for n in ("1", "2")} == before
    assert talks(board, "1.10.0")[1:] == mine


@pytest.mark.proves("663:C1")
def test_the_lots_steward_still_writes_its_goal_under_the_new_name(board):
    board.boards.tell("p", "a", lot="1.9.0")
    (a,) = board.boards.lots.talk("p", "1.9.0").conversations
    steward = Caller("session", a.current.id)
    board.boards.lots.rename("p", "1.9.0", "1.10.0")
    assert board.boards.lots.set("p", SetLot(name="1.10.0", goal="Autre but"), steward).lots[0].goal == "Autre but"


@pytest.mark.proves("663:C3")
def test_a_session_renames_no_lot_not_even_its_steward(board):
    board.boards.tell("p", "a", lot="1.9.0")
    (a,) = board.boards.lots.talk("p", "1.9.0").conversations
    card = str(board.cards.create(NewCard(title="Une", board="p")).id)
    board.cards.set(card, Change.lotted("1.9.0"))
    journal = board.journal.page("board:p").model_dump()
    for who in (Caller("session", a.current.id), Caller("session", "x1")):
        e = refusal(lambda: board.boards.lots.rename("p", "1.9.0", "1.10.0", who))  # noqa: B023
        assert (e.kind, e.code) == (Kind.REFUSED, "DIRECTOR")
    assert [x.name for x in board.boards.lots.on_board("p")] == ["1.9.0"]
    assert board.cards.get(card).card.lot == "1.9.0"
    assert board.journal.page("board:p").model_dump() == journal


@pytest.mark.proves("663:C4")
@pytest.mark.parametrize("state", ["landed", "abandoned"])
def test_a_closed_lot_is_renamed_and_keeps_its_state(board, state):
    board.boards.lots.set("p", SetLot(name="1.9.0", state=state))
    (x,) = board.boards.lots.rename("p", "1.9.0", "1.10.0", DIRECTOR).lots
    assert (x.name, x.state, x.goal) == ("1.10.0", state, "Les exercices")


@pytest.mark.proves("663:C5")
@pytest.mark.parametrize(
    ("taken", "asked", "state", "word"),
    [
        ("Été", "Été", "open", "ouvert"),
        ("Été", "ete", "landed", "atterri"),
        ("Été", "ÉTÉ", "abandoned", "abandonné"),
    ],
)
def test_a_name_another_lot_holds_is_refused_naming_it_and_both_stay(board, taken, asked, state, word):
    board.boards.lots.set("p", SetLot(name=taken, goal="Autre"))
    if state != "open":
        board.boards.lots.set("p", SetLot(name=taken, state=state))
    before = board.boards.lots.on_board("p")
    e = refusal(lambda: board.boards.lots.rename("p", "1.9.0", asked))
    assert (e.kind, e.code) == (Kind.REFUSED, "LOT_TAKEN")
    assert f"« {taken} »" in e.why and word in e.why
    assert board.boards.lots.on_board("p") == before


@pytest.mark.proves("663:C5")
def test_case_and_accents_alone_may_change_and_the_same_spelling_writes_nothing(board):
    board.boards.lots.set("p", SetLot(name="été"))
    assert "Été" in [x.name for x in board.boards.lots.rename("p", "été", "Été").lots]
    journal = board.journal.page("board:p").model_dump()
    board.boards.lots.rename("p", "ete", " Été ")
    assert board.journal.page("board:p").model_dump() == journal


@pytest.mark.parametrize(
    ("name", "to", "kind", "code"),
    [
        ("9.9.9", "x", Kind.NOT_FOUND, "LOT"),
        ("1.9.0", "  ", Kind.INVALID, "LOT"),
        ("1.9.0", "1/2", Kind.INVALID, "TEXT"),
        ("1.9.0", "x" * 41, Kind.INVALID, "TEXT"),
        ("1.9.0", "a\nb", Kind.INVALID, "TEXT"),
    ],
)
def test_an_unknown_lot_is_not_found_and_a_name_follows_the_rule_of_creation(board, name, to, kind, code):
    e = refusal(lambda: board.boards.lots.rename("p", name, to))
    assert (e.kind, e.code) == (kind, code)
    assert [x.name for x in board.boards.lots.on_board("p")] == ["1.9.0"]


@pytest.mark.proves("663:C6")
def test_the_board_gains_one_line_and_the_cards_and_their_handlers_nothing(board):
    card = str(board.cards.create(NewCard(title="Une", board="p")).id)
    board.cards.set(card, Change.lotted("1.9.0"))
    of_card = board.journal.of(f"card:{card}")
    of_board = board.journal.of("board:p")

    board.boards.lots.rename("p", "1.9.0", "1.10.0")

    line, said = board.journal.of("board:p")[len(of_board) :]
    assert (line.kind, line.text, line.data) == ("lot", "1.9.0 → 1.10.0", {"act": "renamed"})
    assert (said.kind, said.data["lot"]) == ("told", "1.10.0")
    assert board.journal.of(f"card:{card}") == of_card


@pytest.mark.proves("663:C9")
def test_a_landed_lot_whose_cards_are_done_has_none_open_under_either_name(board):
    card = str(board.cards.create(NewCard(title="Une", board="p")).id)
    board.cards.set(card, Change.lotted("1.9.0"))
    board.cards.set(card, Change.to_state("done"))
    board.boards.lots.set("p", SetLot(name="1.9.0", state="landed"))
    assert "1.9.0" not in board.cards.reads.on_board("p").open_by_lot
    board.boards.lots.rename("p", "1.9.0", "1.10.0")
    assert board.cards.reads.on_board("p").open_by_lot == {}


# The renaming of an open lot is told to its steward (card 665).

ALIGN = "1.9.0 devient 1.10.0. Aligne ce que ce board définit pour un lot, puis préviens les cartes ouvertes de ce lot."


@pytest.mark.proves("665:C11")
def test_the_lots_steward_is_told_both_names_in_a_new_conversation_and_the_former_one_sleeps(board):
    told(board, "1.9.0")
    (old,) = talks(board, "1.9.0")
    launched = len(board.agent.launches)

    got = board.boards.lots.rename("p", "1.9.0", "1.10.0")

    assert got.untold == ""
    new, former = board.boards.lots.talk("p", "1.10.0").conversations
    assert former.name == old and not former.working
    (launch,) = board.agent.launches[launched:]
    assert ALIGN in launch[0].prompt and new.working
    line = board.journal.of("board:p")[-1]
    assert (line.kind, line.actor, line.text) == ("told", DIRECTOR, ALIGN)


@pytest.mark.proves("665:C11")
def test_a_second_renaming_while_the_steward_aligns_waits_in_the_same_conversation(board):
    board.boards.lots.rename("p", "1.9.0", "1.10.0")
    (aligning,) = talks(board, "1.10.0")
    launched = len(board.agent.launches)

    assert board.boards.lots.rename("p", "1.10.0", "2.0.0").untold == ""

    assert talks(board, "2.0.0") == [aligning] and len(board.agent.launches) == launched
    rest(board, aligning)
    board.debussy.sweep()
    (launch,) = board.agent.launches[launched:]
    assert PREFACE.format("2.0.0") in launch[0].prompt and "1.10.0 devient 2.0.0." in launch[0].prompt


@pytest.mark.proves("665:C11")
def test_a_second_renaming_while_the_first_message_is_held_back_waits_in_the_same_conversation(board):
    busy = [  # the machine is full
        board.sessions.tell(Tell(name=f"busy-{n}", text="x", start=Start(cwd="/w", model="sonnet"))) for n in range(4)
    ]
    board.boards.lots.rename("p", "1.9.0", "1.10.0")
    (held,) = talks(board, "1.10.0")
    assert not board.boards.lots.talk("p", "1.10.0").conversations[0].working

    assert board.boards.lots.rename("p", "1.10.0", "2.0.0").untold == ""

    assert talks(board, "2.0.0") == [held]
    board.agent.finish(busy[0].run)
    board.sessions.sweep()
    board.debussy.sweep()
    prompt = board.agent.launches[-1][0].prompt
    assert prompt.index("1.9.0 devient 1.10.0.") < prompt.index("1.10.0 devient 2.0.0.")


@pytest.mark.proves("665:C12")
def test_a_board_without_a_lots_steward_renames_and_tells_no_one(world):
    world.define("p", BOARD.replace('[lots]\nsteward = "gestionnaire"\n', ""))
    world.boards.lots.set("p", SetLot(name="1.9.0"))
    launched = len(world.agent.launches)
    got = world.boards.lots.rename("p", "1.9.0", "1.10.0")
    assert (got.untold, got.lots[0].name) == ("", "1.10.0")
    assert talks(world, "1.10.0") == [] and len(world.agent.launches) == launched


@pytest.mark.proves("665:C13")
def test_a_message_that_does_not_go_is_said_and_the_renaming_holds(board):
    board.paused = True
    got = board.boards.lots.rename("p", "1.9.0", "1.10.0")
    assert got.lots[0].name == "1.10.0" and "pause" in got.untold
    assert talks(board, "1.10.0") == [] and board.agent.launches == []


@pytest.mark.parametrize(("state", "to"), [("landed", "1.10.0"), ("abandoned", "1.10.0"), ("open", "1.9.0")])
def test_a_closed_lot_or_the_same_name_tells_no_one(board, state, to):
    board.boards.lots.set("p", SetLot(name="1.9.0", state=state))
    assert board.boards.lots.rename("p", "1.9.0", to).untold == ""
    assert board.agent.launches == []


def test_a_failure_midway_undoes_the_lot_and_its_cards(board, monkeypatch):
    card = str(board.cards.create(NewCard(title="Une", board="p")).id)
    board.cards.set(card, Change.lotted("1.9.0"))
    journal = board.journal.page("board:p").model_dump()

    def broken(*a, **k):
        raise RuntimeError("panne")

    monkeypatch.setattr(board.assignments, "rethread", broken)
    with pytest.raises(RuntimeError, match="panne"):
        board.boards.lots.rename("p", "1.9.0", "1.10.0")
    assert [x.name for x in board.boards.lots.on_board("p")] == ["1.9.0"]
    assert board.cards.get(card).card.lot == "1.9.0"
    assert board.journal.page("board:p").model_dump() == journal


@pytest.mark.parametrize(
    "write",
    [lambda w: w.cards.relot("p", "1.9.0", "x"), lambda w: w.assignments.rethread("board:p", "lot:1.9.0", "lot:x")],
)
def test_relot_and_rethread_refuse_outside_their_callers_transaction(board, write):
    with pytest.raises(RuntimeError, match="transaction"):
        write(board)


@pytest.mark.proves("663:C7")
def test_a_brief_born_with_a_shorter_block_keeps_what_follows_it():
    """Conversations born before card 635 have a block of fewer lines, the same three paragraphs."""
    former = "\n".join(
        [
            "## Conversation sur le lot « 1.9.0 » du board « Produit » (`p`)",
            "",
            "Tu parles au Directeur, depuis la page de ce lot : ce n'est pas le travail d'une carte.",
            "",
            "Les cartes du lot : `debussy card list --board p --lot 1.9.0`.",
            "Son objectif et son état, le board et son journal : `debussy board show --id p`.",
        ]
    )
    brief = relotted(f"Consigne du poste.\n\n{former}\n\nDocuments que tu gardes :\n- a\n\nAide.", "p", "Produit", "1.10.0")
    assert brief == f"Consigne du poste.\n\n{lot_block('p', 'Produit', '1.10.0')}\n\nDocuments que tu gardes :\n- a\n\nAide."
