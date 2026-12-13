"""Who asks, and what (card 188): the card on its board, and the card the Director is awaited on (`awaiting`), carry each question he may
answer with its author and its whole text, whoever wrote it: a stage steward or the card's handler. Through `Cards`, on an in-memory ledger."""

import pytest

from debussy.card import Change, NewCard, Write
from debussy.kernel.caller import Caller
from debussy.session import Start, Tell

BOARD = """
[board]
name = "Question"

[[types]]
id = "work"
handler = "card-handler"

[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"

[[types.journal]]
id = "answer"
label = "Réponse"
by = "director"
answers = "question"

[[states]]
id = "build"

[[states]]
id = "landing"
steward = "lander"
"""
LONG = ("Une page ou deux ? " * 40).strip()


def placed(w, card):
    on = w.cards.reads.on_board("qu")
    return next(p for col in on.columns for s in col.states for p in s.cards if p.card.id == int(card))


def test_the_question_of_a_stage_steward_says_who_asked_and_what_in_full(world):
    world.define("qu", BOARD)
    card = str(world.cards.create(NewCard(title="Une carte", board="qu")).id)
    world.cards.set(card, Change.to_state("landing"))
    world.cards.sweep()
    lander = Caller("session", world.assignments.get("stage-qu-landing").assignment.current.id)
    line = world.cards.write(card, Write(kind="question", text=LONG), lander).entry
    (ask,) = placed(world, card).waiting
    assert (ask.id, ask.actor, ask.text) == (line.id, lander.ref, LONG)
    assert ask.actor_name == line.actor_name and ask.actor_name
    (listed,) = world.cards.reads.awaiting("qu").cards
    assert listed.waiting == [ask]


def test_the_question_of_the_handler_changes_only_its_author(world):
    world.define("qu", BOARD)
    card = str(world.cards.create(NewCard(title="Une carte", board="qu")).id)
    handler = Caller("session", world.cards.get(card).handler.id)
    line = world.cards.write(card, Write(kind="question", text="Et le reste ?"), handler).entry
    (ask,) = placed(world, card).waiting
    assert (ask.id, ask.actor, ask.text, ask.at) == (line.id, handler.ref, "Et le reste ?", line.at)
    assert ask.answerable and ask.actor_name == line.actor_name


def faced(w, agent):
    """`agent` plays a persona that has a face (`cast.toml`, `personas/`, an image of the instance)."""
    root = w.folder.parent
    (root / "personas").mkdir(exist_ok=True)
    (root / "personas" / "farrenc.toml").write_text('name = "Farrenc"\nface = "avatars/farrenc.png"\n')
    (root / "avatars").mkdir(exist_ok=True)
    (root / "avatars" / "farrenc.png").write_bytes(b"png")
    (root / "cast.toml").write_text(f'{agent} = "farrenc"\n')


@pytest.mark.proves("510:C3")
def test_a_question_says_which_agent_asked_and_whether_it_has_a_face(world):
    world.define("qu", BOARD)
    faced(world, "lander")
    card = str(world.cards.create(NewCard(title="Une carte", board="qu")).id)
    world.cards.set(card, Change.to_state("landing"))
    world.cards.sweep()
    lander = Caller("session", world.assignments.get("stage-qu-landing").assignment.current.id)
    handler = Caller("session", world.cards.get(card).handler.id)
    world.cards.write(card, Write(kind="question", text="Du steward ?"), lander)
    world.cards.write(card, Write(kind="question", text="Du handler ?"), handler)
    loose = Caller("session", world.sessions.tell(Tell(name="loose", text="go", start=Start(cwd="/w"))).session)
    world.cards.write(card, Write(kind="question", text="D'un autre ?"), loose)

    def says(lines):
        return {ask.text: (ask.agent, ask.has_face) for ask in lines}

    expected = {"Du steward ?": ("lander", True), "Du handler ?": ("card-handler", False), "D'un autre ?": ("", False)}
    assert says(placed(world, card).waiting) == expected  # the tile
    assert says(world.cards.get(card).waiting) == expected  # the page
    assert says(world.cards.reads.awaiting("qu").cards[0].waiting) == expected  # the home
