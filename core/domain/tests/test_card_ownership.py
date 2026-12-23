"""A card's own (ADR 0047): a session whose home is a card writes on that card alone; the Director, the engine and a session of no card
write on any. Through the interface, on an in-memory ledger shared with `Sessions` and `Boards`. What is refused writes nothing: the tests
of a refusal share a world (`once`), and each leaves it as it was, to the byte."""

from typing import get_args, get_origin, get_type_hints

import pytest

from conftest import FAULTS, seen_of, world_in
from debussy import git as debussy_git
from debussy.agent import AssignmentTell, Birth, Conversation
from debussy.board import SetCapacity, SetLot
from debussy.card import (
    Answer,
    Answers,
    Ask,
    Branch,
    Cards,
    Change,
    Comment,
    Comments,
    Decide,
    Measure,
    NewCard,
    Progress,
    Review,
    ReviewComment,
    RoutineRun,
    Split,
    SubCard,
    Walk,
    Write,
)
from debussy.card.model import own_card
from debussy.kernel.caller import DIRECTOR, Caller, director, engine
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell

AUTO = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "demo"
label = "La démo"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser le cadrage", note = true }]

[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]

[[states]]
id = "framing"

[[states]]
id = "build"
from = ["framing", "review"]
when = [{ decision = "framing" }, { children = "ended" }]

[[states]]
id = "review"
from = ["build"]
when = { artifact = "demo" }

[[states]]
id = "delivered"
from = ["review"]
when = { decision = "validation" }

[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"

[[types.journal]]
id = "answer"
label = "Réponse"
by = "director"

[[types]]
id = "fix"
label = "Correction"
"""

LANDING = """
[board]
name = "Livraison"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "build"

[[states]]
id = "landing"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }
"""


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


def session_of(w, card):
    """The card's handler."""
    return Caller("session", w.sessions.get(f"card-{card}").session.id)


def held(world):
    """All a world holds: its ledger, byte for byte, its files, and what its agent was asked."""
    found = [p for p in world.folder.parent.rglob("*") if not p.name.startswith("debussy.sqlite")]  # the ledger's own, when in a file
    files = {p: p.is_dir() or (p.stat().st_mtime_ns, p.stat().st_size) for p in found}
    return world.ledger.db.serialize(), files, len(world.agent.launches), len(world.agent.stopped)


def once(build):
    """The fixture of a world `build` makes once, for the tests that are refused there: each leaves it as it was (`_nothing_written`)."""

    @pytest.fixture(scope="module")
    def made(tmp_path_factory):
        world = build(world_in(tmp_path_factory.mktemp("once")))
        assert not FAULTS, FAULTS  # it is made before `_ledger_rules` watches the test
        world.stood = held(world)
        yield world
        world.close()

    return made


@pytest.fixture(autouse=True)
def _nothing_written(request):
    yield
    for name, world in request.node.funcargs.items():
        if stood := getattr(world, "stood", None):
            world.stood = held(world)  # the next test answers for what it writes itself
            assert world.stood == stood, f"a refusal wrote in {name}, which the tests after this one share"


def two_cards(world):
    """Two cards on the board `auto`, and the file a deposit takes."""
    world.define("auto", AUTO)
    world.cards.create(NewCard(title="Une", board="auto"))
    world.cards.create(NewCard(title="Deux", board="auto"))
    world.file = world.folder.parent / "f.txt"
    world.file.write_text("x")
    return world


@pytest.fixture
def two(world):
    return two_cards(world)


same_two = once(two_cards)


def test_a_row_a_file_and_a_launch_each_change_what_a_shared_world_is_compared_on(two):
    for write in (
        lambda: two.ledger.db.execute("UPDATE cards SET title = 'Autre' WHERE id = 1"),
        lambda: (two.file.parent / "g.txt").write_text(""),
        lambda: two.agent.launches.append(two.agent.launches[0]),
    ):
        stood = held(two)
        assert held(two) == stood
        write()
        assert held(two) != stood


# A change of each field `Cards.set` takes, both ways for a flag: `test_every_field_a_change_names_is_among_the_writes` wants them all.
CHANGES = {
    "state": Change.to_state("build"),
    "type": Change.to_type("fix"),
    "title": Change.titled("Autre titre"),
    "theme": Change.themed("La conversation"),
    "lot": Change.lotted(""),
    "archived": Change.archived(),
    "back in the lists": Change.archived(on=False),
    "aside": Change.aside(),
    "back at work": Change.aside(on=False),
    "follow": Change.following("2"),
    "unfollow": Change.following("2", on=False),
    "block": Change.blocked("2"),
    "unblock": Change.blocked("2", on=False),
    # aimed at a third card: between a card and its parent card the link is theirs to pose (card 642)
    "attach": Change.parented("99"),
    "detach": Change.parented(on=False),
}

# A line of each kind `Cards.write` takes: `test_every_kind_of_line_is_among_the_writes` wants them all.
LINES = {
    "decide": Decide(seen=1, decision="framing", option="go"),
    "demand": Ask(required=["demo"]),
    "write": Write(kind="question", text="Et ?"),
    "progress": Progress(text="En route"),
    "branch": Branch(head="fix/x"),
    "measure": Measure(debussy_git.Tree("abc1234", False, "", (), {})),
    "answer": Answer(artifact=1, question="q", option="a"),
    "answer batch": Answers(answers=[Answer(artifact=1, question="q", option="a")], closing="Merci"),
    "comment": Comment(artifact=1, text="Vu"),
    "comment line": Comment(artifact=1, line=1, text="Vu"),
    "comment batch": Comments(comments=[Comment(artifact=1, text="Vu"), Comment(artifact=1, mark="conform")]),
    "review": ReviewComment(path="a.py", line=1, text="Vu"),
    "review batch": Review(comments=[ReviewComment(path="a.py", line=1, text="Vu")]),
    "walk": Walk(artifact=1, step=1),
}

# The Director's alone: refused to every session before its card is asked, its own's included
DIRECTORS = {"set aside", "set back at work", "decide", "demand", "walk"}


def changing(change):
    return lambda w, k, c: w.cards.set(k, change, c)


def writing(line):
    """A write of `line`; a decision is taken on a reading of the card, as the Director who has just read it takes it."""
    return lambda w, k, c: w.cards.write(k, line.model_copy(update={"seen": seen_of(w.cards, k)}) if isinstance(line, Decide) else line, c)


WRITES = {
    **{f"set {name}": changing(change) for name, change in CHANGES.items()},
    "deposit": lambda w, k, c: w.cards.deposits.deposit(k, "framing", [w.file], c),
    **{name: writing(line) for name, line in LINES.items()},
    "tell": lambda w, k, c: w.cards.tell(k, "Où en es-tu ?", c),
    "relaunch": lambda w, k, c: w.cards.relaunch(k, c),
    "recipe": lambda w, k, c: w.cards.deposits.recipe(k, "framing", c),
    "produce": lambda w, k, c: w.cards.deposits.produce(k, "framing", 1, c),
}


def held_to_its_card(w, card, caller, verb="progress"):
    """Whether the write `verb` on `card` is refused for the card's own rule (the board's rules refuse with `NOT_YOURS` too)."""
    try:
        WRITES[verb](w, card, caller)
    except DomainError as e:
        return e.code == "NOT_YOURS" and "n'écrit que sur sa carte" in e.why
    return False


def test_a_session_of_a_card_may_write_on_it_and_on_no_other():
    own_card(1, 1)
    e = refusal(lambda: own_card(1, 2))
    assert (e.kind, e.code) == (Kind.REFUSED, "NOT_YOURS")
    assert "carte 1" in e.why and "carte 2" in e.why
    assert "sécurité" not in e.why and "protection" not in e.why


def test_a_session_of_no_card_is_not_held_to_one():
    own_card(0, 2)


def test_every_field_a_change_names_is_among_the_writes():
    assert {c.field for c in CHANGES.values()} == set(get_args(get_type_hints(Change)["field"]))


def test_every_kind_of_line_is_among_the_writes():
    kinds = get_origin(get_type_hints(Cards.write)["lines"]).__subclasses__()
    assert {type(line) for line in LINES.values()} == set(kinds)


@pytest.mark.parametrize("verb", WRITES)
def test_every_write_is_refused_to_the_handler_of_another_card_and_leaves_the_journal_as_it_was(same_two, verb):
    mine = session_of(same_two, 1)
    before = same_two.journal.page("card:2").model_dump()
    e = refusal(lambda: WRITES[verb](same_two, "2", mine))
    assert (e.kind, e.code) == (Kind.REFUSED, "DIRECTOR_ONLY" if verb in DIRECTORS else "NOT_YOURS")
    assert same_two.journal.page("card:2").model_dump() == before  # no trace of the attempt (the refusal is the caller's alone)


@pytest.mark.parametrize("verb", WRITES)
def test_a_write_on_its_own_card_is_not_refused_as_not_its_own_whatever_else_it_comes_to(two, verb):
    assert not held_to_its_card(two, "1", session_of(two, 1), verb)


@pytest.mark.parametrize("verb", ["progress", "set archived", "set back in the lists", "set follow", "tell", "relaunch"])
def test_a_write_on_its_own_card_succeeds(two, verb):
    WRITES[verb](two, "1", session_of(two, 1))


@pytest.mark.parametrize("verb", WRITES)
def test_the_director_and_the_engine_write_on_any_card(two, verb):
    for caller in (DIRECTOR, engine("routine")):
        assert not held_to_its_card(two, "2", caller, verb)


def test_the_handler_of_a_card_reads_every_other(two):
    assert two.cards.get("2").card.id == 2 and two.cards.timeline("2").card == 2 and two.cards.list().total == 2
    assert [x.kind for x in two.journal.page("card:2").lines] == ["created", "state"]  # reads take no caller: nothing to refuse
    assert not held_to_its_card(two, "2", DIRECTOR)


def test_a_session_given_to_a_card_by_hand_and_its_sub_sessions_write_on_that_card_alone(two):
    helper = two.sessions.tell(Tell(name="aide", text="x", start=Start(owner="card:1", cwd="/w")))
    deeper = two.sessions.tell(Tell(name="sous-aide", text="x", start=Start(owner=f"session:{helper.session}", cwd="/w")))
    for s in (helper.session, deeper.session):
        assert not held_to_its_card(two, "1", Caller("session", s), "progress")
        assert held_to_its_card(two, "2", Caller("session", s), "progress")


def test_a_session_of_no_card_writes_on_any(two):
    free = two.sessions.tell(Tell(name="libre", text="x", start=Start(cwd="/w")))
    steward = two.sessions.tell(Tell(name="maitre", text="x", start=Start(owner="board:auto", cwd="/w")))
    for s in (free.session, steward.session):
        assert not held_to_its_card(two, "2", Caller("session", s), "progress")


def delegate(w, owner, role="impl"):
    """A session of an agent born under `owner`, as the caller it is when it runs the CLI."""
    told = w.assignments.tell(AssignmentTell(name=f"{role}-1", text="go", birth=Birth(role=role, owner=owner, cwd="/w")))
    return Caller("session", told.session)


def test_an_agent_delegated_by_the_handler_writes_on_its_card_alone_down_the_whole_chain_of_assignments(two):
    handler = two.cards.get("1").handler.owner
    first = delegate(two, handler, "impl")
    second = delegate(two, two.assignments.get("impl-1").assignment.key, "review")
    for caller in (first, second):
        assert two.cards.home(caller.ref).card == 1
        assert not held_to_its_card(two, "1", caller)
        assert held_to_its_card(two, "2", caller)


def test_an_assignment_of_another_brick_is_no_card_and_writes_free(two):
    caller = delegate(two, "ticket:3", "merge")
    assert two.cards.home(caller.ref).card == 0
    assert not held_to_its_card(two, "2", caller)


def test_a_chain_broken_above_the_caller_fails_and_does_not_open_the_guard(two):
    caller = delegate(two, two.cards.get("1").handler.owner, "impl")
    two.ledger.db.execute("UPDATE assignments SET owner_kind = 'assignment', owner_ref = '9999' WHERE name = 'impl-1'")
    assert refusal(lambda: WRITES["progress"](two, "2", caller)).kind == Kind.NOT_FOUND
    assert refusal(lambda: WRITES["progress"](two, "1", caller)).kind == Kind.NOT_FOUND


def test_a_session_the_ledger_does_not_know_belongs_to_no_card_and_is_held_to_none(two):
    assert not held_to_its_card(two, "2", Caller("session", "id-0099"))


def test_the_home_of_a_session_owned_by_another_brick_is_no_card_and_does_not_fail(two):
    direct = two.sessions.tell(Tell(name="merge", text="x", start=Start(owner="ticket:3", cwd="/w")))
    sub = two.sessions.tell(Tell(name="sous-merge", text="x", start=Start(owner=f"session:{direct.session}", cwd="/w")))
    for s in (direct.session, sub.session):
        assert two.cards.home(s).card == 0
        assert not held_to_its_card(two, "2", Caller("session", s), "progress")


def test_an_handler_creates_a_card_arms_and_runs_routines_without_being_held_to_its_own(two):
    mine = session_of(two, 1)
    made = two.cards.create(NewCard(title="Fille", board="auto"), mine)
    assert made.requester == mine.ref
    assert (
        refusal(lambda: two.cards.create(RoutineRun("auto", "nope"), mine)).kind == Kind.NOT_FOUND
    )  # an unknown routine, not a stranger's card
    assert refusal(lambda: two.boards.switch_routine("auto", "nope", True, mine)).kind == Kind.NOT_FOUND


def test_an_handler_tells_its_own_card_and_not_another(two):
    mine = session_of(two, 1)
    assert two.cards.tell("1", "Une note.", mine).outcome
    assert refusal(lambda: two.cards.tell("2", "Une note.", mine)).code == "NOT_YOURS"


def test_moving_a_card_out_of_a_full_state_still_tells_the_next_one_in_line_its_turn(world):
    world.define("land", LANDING)
    world.boards.set_capacity("land", SetCapacity(value=1, state="landing"))
    a, b = (world.cards.create(NewCard(title="C", board="land")).id for _ in range(2))
    world.cards.set(str(a), Change.to_state("landing"))
    world.cards.set(str(b), Change.to_state("landing"))
    world.cards.set(str(a), Change.to_state("done"), session_of(world, a))
    world.cards.sweep()
    assert "À toi" in world.sessions.get(f"card-{b}").messages[-1].body


def refused_as_read_only(w, card, caller, verb):
    try:
        WRITES[verb](w, card, caller)
    except DomainError as e:
        return (e.kind, e.code) == (Kind.REFUSED, "READ_ONLY")
    return False


def talked(world):
    """The two cards, and a conversation of their board."""
    world.talk = Caller("session", two_cards(world).boards.talk("auto", "card-handler", "Où en est-on ?", DIRECTOR).session)
    return world


same_talk = once(talked)


@pytest.mark.parametrize("verb", WRITES)
def test_a_conversation_of_a_board_writes_on_no_card_not_even_one_of_its_board(same_talk, verb):
    talk = same_talk.talk
    before = same_talk.journal.page("card:1").model_dump()
    assert same_talk.cards.home(talk.ref).board == "auto" and same_talk.cards.home(talk.ref).card == 0
    for card in ("1", "2"):
        if verb in DIRECTORS:  # refused all the same, a session before it is a conversation
            assert refusal(lambda card=card: WRITES[verb](same_talk, card, talk)).code == "DIRECTOR_ONLY"
        else:
            assert refused_as_read_only(same_talk, card, talk, verb)
    assert same_talk.journal.page("card:1").model_dump() == before


@pytest.mark.parametrize("verb", WRITES)
def test_the_steward_of_a_board_is_not_held_read_only(two, verb):
    steward = Caller("session", two.boards.tell("auto", "Bonjour").session)
    assert not refused_as_read_only(two, "2", steward, verb)


def a_post_conversation(w, name, **birth):
    """A conversation owned by the board `auto`, born as the brick above would give it: its session."""
    told = w.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role="card-handler", owner="board:auto", **birth)), DIRECTOR)
    return Caller("session", told.session)


def test_a_read_only_conversation_writes_on_no_card_whatever_its_name(two):
    talk = a_post_conversation(two, "notes", read_only=True)
    assert refused_as_read_only(two, "1", talk, "progress")


def test_a_conversation_of_the_board_named_like_a_talk_but_not_marked_may_write(two):
    named = a_post_conversation(two, "talk-auto-card-handler")
    assert not refused_as_read_only(two, "1", named, "progress")


TALKS = {
    "agent": lambda w, c: w.assignments.tell(Conversation(agent="card-handler", text="x"), c),
    "board": lambda w, c: w.boards.talk("auto", "card-handler", "x", c),
    "card": lambda w, c: w.cards.converse("1", "card-handler", "x", c),
}


@pytest.mark.parametrize("at", TALKS)
def test_the_director_and_pause_refusals_say_the_same_words_at_an_agent_a_board_and_a_card(two, at):
    assert (e := refusal(lambda: TALKS[at](two, Caller("session", "s1")))) and (e.code, e.why) == (
        "DIRECTOR",
        "seul le Directeur converse avec un agent (ADR 0050)",
    )
    two.paused = True
    assert (e := refusal(lambda: TALKS[at](two, DIRECTOR))) and (e.code, e.why) == (
        "PAUSED",
        "Debussy est en pause : la conversation reprendra avec lui",
    )


def provisional_card(w):
    return str(w.cards.create(NewCard(title="", brief="Une page qui liste\nles sessions.", board="auto")).id)


def test_the_handler_replaces_a_provisional_title_once_and_the_card_is_no_longer_provisional(two):
    c = provisional_card(two)
    assert two.cards.get(c).title_provisional
    two.cards.set(c, Change.titled("Liste des sessions"), session_of(two, c))
    d = two.cards.get(c)
    assert (d.card.title, d.title_provisional) == ("Liste des sessions", False)
    [renamed] = [e for e in d.journal if e.kind == "renamed"]
    assert renamed.text == "Liste des sessions"
    assert two.cards.reads.on_board("auto").columns[0].states[0].cards[-1].title_provisional is False


def test_the_placed_card_says_it_is_provisional_until_it_is_renamed(two):
    c = provisional_card(two)

    def placed():
        cards = [p for col in two.cards.reads.on_board("auto").columns for s in col.states for p in s.cards if p.card.id == int(c)]
        return cards[0].title_provisional

    assert placed() is True
    two.cards.set(c, Change.titled("Liste des sessions"), session_of(two, c))
    assert placed() is False


def test_nobody_but_the_director_changes_the_title_the_director_gave_at_creation(two):
    before = [(e.kind, e.text) for e in two.cards.get("1").journal]
    with pytest.raises(DomainError) as e:
        two.cards.set("1", Change.titled("Autre"), session_of(two, "1"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR_TITLE")
    assert [(x.kind, x.text) for x in two.cards.get("1").journal] == before
    assert two.cards.get("1").card.title == "Une"
    two.cards.set("1", Change.titled("Autre"))


def test_nobody_but_the_director_changes_a_title_the_director_wrote_by_hand(two):
    c = provisional_card(two)
    two.cards.set(c, Change.titled("Mon titre"))
    with pytest.raises(DomainError) as e:
        two.cards.set(c, Change.titled("Autre"), session_of(two, c))
    assert e.value.code == "DIRECTOR_TITLE"
    assert two.cards.get(c).card.title == "Mon titre"


def test_a_card_titled_by_a_session_stays_renamable_by_it(two):
    c = provisional_card(two)
    two.cards.set(c, Change.titled("Premier"), session_of(two, c))
    two.cards.set(c, Change.titled("Second"), session_of(two, c))
    assert two.cards.get(c).card.title == "Second"


def test_the_handler_is_told_a_provisional_title_in_its_opening_message(two):
    c = provisional_card(two)
    first = two.sessions.get(f"card-{c}").messages[0].body
    assert "Son titre est provisoire : la première ligne de la demande." in first
    assert "Son titre est provisoire" not in two.sessions.get("card-1").messages[0].body


def test_a_card_renamed_by_the_director_while_it_waited_is_not_said_provisional_when_it_starts(world):
    world.define("auto", AUTO)
    world.boards.set_capacity("auto", SetCapacity(value=1))
    first = world.cards.create(NewCard(title="Première", board="auto"))
    c = world.cards.create(NewCard(title="", brief="Une demande", board="auto"))
    world.cards.set(str(c.id), Change.titled("Donné par le Directeur"))
    world.cards.set(str(first.id), Change.archived())
    world.cards.sweep()
    assert "provisoire" not in world.sessions.get(f"card-{c.id}").messages[0].body


def test_an_handler_renaming_tells_nobody_and_changes_nothing_it_awaits(two):
    c = provisional_card(two)

    def sessions():
        return [(s.id, len(two.sessions.get(s.id).messages)) for s in two.cards.get(c).sessions]

    before, awaited = sessions(), two.cards.get(c).awaited
    two.cards.set(c, Change.titled("Liste des sessions"), session_of(two, c))
    assert sessions() == before and two.cards.get(c).awaited == awaited


def test_nobody_but_a_director_changes_the_title_a_named_director_gave(two):
    c = provisional_card(two)
    two.cards.set(c, Change.titled("Le titre d'alice"), director("alice"))
    with pytest.raises(DomainError) as e:
        two.cards.set(c, Change.titled("Autre"), session_of(two, c))
    assert e.value.code == "DIRECTOR_TITLE"
    assert two.cards.get(c).card.title == "Le titre d'alice"


# A split: the parent card and its sub-cards write to each other by `tell`, and by nothing else (ADR 0109).


def cut_card(world):
    """Card 1 cut into the sub-cards 3 and 4; card 2 stands apart."""
    two_cards(world).cards.split("1", Split(cards=[SubCard(title="A"), SubCard(title="B")]))
    return world


@pytest.fixture
def cut(world):
    return cut_card(world)


same_cut = once(cut_card)


def test_own_card_lets_a_message_pass_within_a_split_and_no_further():
    own_card(1, 3, kin=(0, 1))
    own_card(3, 1, kin=(1, 0))
    assert refusal(lambda: own_card(3, 4, kin=(1, 1))).code == "NOT_YOURS"
    assert refusal(lambda: own_card(3, 2, kin=(1, 0))).code == "NOT_YOURS"
    assert refusal(lambda: own_card(1, 3)).code == "NOT_YOURS"
    assert refusal(lambda: own_card(3, 5, kin=(1, 2))).code == "NOT_YOURS"


def test_a_parent_card_tells_each_of_its_sub_cards_and_each_tells_it(cut):
    mother = session_of(cut, 1)
    for n in (3, 4):
        assert cut.cards.tell(str(n), "Cap corrigé.", mother).outcome
        assert cut.cards.tell("1", "Fait.", session_of(cut, n)).outcome


def test_a_sub_card_tells_no_sister_and_the_refusal_names_the_parent_card(same_cut):
    e = refusal(lambda: same_cut.cards.tell("4", "Salut.", session_of(same_cut, 3)))
    assert (e.kind, e.code) == (Kind.REFUSED, "NOT_YOURS")
    assert "carte mère 1" in e.why


# the parent card also poses the link of its sub-cards (card 642): from above, `tell` and the two link gestures are its own
FROM_ABOVE = {"tell", "set attach", "set detach"}


@pytest.mark.parametrize(
    ("way", "verb"), [(way, v) for way in ("down", "up") for v in WRITES if v not in (FROM_ABOVE if way == "down" else {"tell"})]
)
def test_every_write_but_tell_stays_refused_between_a_parent_card_and_its_sub_cards(same_cut, verb, way):
    home, card = (1, 3) if way == "down" else (3, 1)
    before = same_cut.journal.page(f"card:{card}").model_dump()
    e = refusal(lambda: WRITES[verb](same_cut, str(card), session_of(same_cut, home)))
    assert (e.kind, e.code) == (Kind.REFUSED, "DIRECTOR_ONLY" if verb in DIRECTORS else "NOT_YOURS")  # the order of refusals of `next`
    assert same_cut.journal.page(f"card:{card}").model_dump() == before


def test_a_retold_answer_stays_refused_between_a_parent_card_and_its_sub_cards(same_cut):
    assert refusal(lambda: same_cut.cards.tell("3", "Encore.", session_of(same_cut, 1), line=1)).code == "NOT_YOURS"
    assert refusal(lambda: same_cut.cards.tell("1", "Encore.", session_of(same_cut, 3), line=1)).code == "NOT_YOURS"


def test_a_message_within_a_split_is_no_lateral_signal_in_the_card_s_relations(cut):
    cut.cards.tell("3", "Cap corrigé.", session_of(cut, 1))
    cut.cards.tell("1", "Fait.", session_of(cut, 3))
    for n in (1, 3):
        assert sum(e.lateral for e in cut.cards.relations(str(n)).exchanges) == 0


# Two cards linked by `card block` write to each other by `tell`, and by nothing else (card 641).


def linked_cards(world):
    """Card 2 is blocked by card 1, card 3 by card 2; card 4 has no link."""
    two_cards(world)
    for title in ("Trois", "Quatre"):
        world.cards.create(NewCard(title=title, board="auto"))
    world.cards.set("2", Change.blocked("1"), DIRECTOR)
    world.cards.set("3", Change.blocked("2"), DIRECTOR)
    return world


@pytest.fixture
def linked(world):
    return linked_cards(world)


same_linked = once(linked_cards)


@pytest.mark.proves("641:C8")
def test_two_linked_cards_tell_each_other_both_ways_even_once_the_blocker_has_arrived(world):
    world.define("livraison", LANDING)
    for title in ("Amont", "Aval"):
        world.cards.create(NewCard(title=title, board="livraison"))
    world.cards.set("2", Change.blocked("1"), DIRECTOR)
    blocker, blocked = session_of(world, 1), session_of(world, 2)
    assert world.cards.tell("2", "Voici le champ.", blocker).outcome
    assert world.cards.tell("1", "Il me faut un champ.", blocked).outcome
    world.cards.set("1", Change.to_state("done"), DIRECTOR)
    assert world.cards.tell("1", "Merci.", blocked).outcome
    assert world.cards.tell("2", "De rien.", blocker).outcome


@pytest.mark.proves("641:C8")
@pytest.mark.parametrize(("home", "card"), [(1, 4), (4, 1), (1, 3), (3, 1)])
def test_a_card_tells_no_card_it_has_no_direct_link_with(same_linked, home, card):
    e = refusal(lambda: same_linked.cards.tell(str(card), "Salut.", session_of(same_linked, home)))
    assert (e.kind, e.code) == (Kind.REFUSED, "NOT_YOURS")


@pytest.mark.proves("641:C8")
def test_a_card_tells_no_card_whose_link_was_taken_off(linked):
    linked.cards.set("2", Change.blocked("1", on=False), DIRECTOR)
    assert refusal(lambda: linked.cards.tell("1", "Salut.", session_of(linked, 2))).code == "NOT_YOURS"


@pytest.mark.proves("641:C8")
def test_two_sisters_that_are_linked_tell_each_other(cut):
    cut.cards.set("4", Change.blocked("3"), DIRECTOR)
    assert cut.cards.tell("4", "Voici.", session_of(cut, 3)).outcome
    assert cut.cards.tell("3", "Reçu.", session_of(cut, 4)).outcome


@pytest.mark.proves("641:C8")
@pytest.mark.parametrize("verb", [v for v in WRITES if v != "tell"])
@pytest.mark.parametrize(("home", "card"), [(1, 2), (2, 1)])
def test_every_write_but_tell_stays_refused_between_two_linked_cards(same_linked, verb, home, card):
    before = same_linked.journal.page(f"card:{card}").model_dump()
    e = refusal(lambda: WRITES[verb](same_linked, str(card), session_of(same_linked, home)))
    assert (e.kind, e.code) == (Kind.REFUSED, "DIRECTOR_ONLY" if verb in DIRECTORS else "NOT_YOURS")
    assert same_linked.journal.page(f"card:{card}").model_dump() == before


@pytest.mark.proves("641:C8")
def test_a_retold_answer_stays_refused_between_two_linked_cards(same_linked):
    assert refusal(lambda: same_linked.cards.tell("2", "Encore.", session_of(same_linked, 1), line=1)).code == "NOT_YOURS"


def test_a_message_between_linked_cards_is_no_lateral_signal_in_the_card_s_relations(linked):
    linked.cards.tell("2", "Voici.", session_of(linked, 1))
    linked.cards.tell("1", "Reçu.", session_of(linked, 2))
    for n in (1, 2):
        assert sum(e.lateral for e in linked.cards.relations(str(n)).exchanges) == 0


def boxed(w, thread="boxed"):
    """A session of a conversation born with `thread` for the board `auto`, and the rule that says that thread is confined."""
    w.confining = lambda t: t == "boxed"
    told = w.assignments.tell(
        AssignmentTell(name=f"talk-{thread}", text="x", birth=Birth(role="lead", owner="board:auto", thread=thread, cwd="/w"))
    )
    return Caller("session", told.session)


def confined(world):
    """The two cards, and a conversation confined to their lots and messages."""
    world.boxed = boxed(two_cards(world))
    return world


same_confined = once(confined)


@pytest.mark.proves("598:C8")
@pytest.mark.parametrize("verb", ["set state", "set title", "set archived", "progress", "write", "relaunch", "deposit"])
def test_a_confined_conversation_moves_nothing_and_writes_nothing_on_a_card_and_leaves_the_journal_as_it_was(same_confined, verb):
    caller = same_confined.boxed
    before = same_confined.journal.page("card:2").model_dump()
    e = refusal(lambda: WRITES[verb if verb in WRITES else f"set {verb}"](same_confined, "2", caller))
    assert (e.kind, e.code) == (Kind.REFUSED, "NOT_YOURS")
    assert same_confined.journal.page("card:2").model_dump() == before


@pytest.mark.proves("598:C7")
def test_a_confined_conversation_still_sets_a_lot_and_tells_a_message_and_a_thread_that_is_not_confined_is_not_held(two):
    caller = boxed(two)
    two.cards.set("2", Change.lotted(""), caller)
    assert two.cards.tell("2", "Où en es-tu ?", caller).outcome
    other = two.assignments.tell(
        AssignmentTell(name="talk-free", text="x", birth=Birth(role="lead", owner="board:auto", thread="talk", cwd="/w"))
    )
    assert not held_to_its_card(two, "2", Caller("session", other.session), "set state")


@pytest.mark.proves("635:C11")
def test_a_confined_conversation_creates_a_card_and_attaches_it_and_still_moves_it_nowhere(two):
    caller = boxed(two)
    two.boards.lot("auto", SetLot(name="1.9.0"))
    made = two.cards.create(NewCard(title="Trois", board="auto"), caller)
    two.cards.set(str(made.id), Change.lotted("1.9.0"), caller)
    assert two.cards.get(str(made.id)).lot.name == "1.9.0"
    e = refusal(lambda: WRITES["set state"](two, str(made.id), caller))
    assert (e.kind, e.code) == (Kind.REFUSED, "NOT_YOURS")
