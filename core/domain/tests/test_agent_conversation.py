"""The Director talks with any agent, from its page (ADR 0050): a conversation is an assignment of the agent's role owned by the
Director, named `talk-<id>`, `talk-<id>.2`…, working in the instance's repository. Through `Assignments`' interface, on the World's
ledger (a FakeAgent runs nothing)."""

import pytest

from debussy.agent import AssignmentTell, Birth, Conversation
from debussy.kernel.caller import DIRECTOR, Caller, engine
from debussy.kernel.errors import DomainError


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def declare(world, id="air", extra=""):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / f"{id}.toml").write_text(f'instructions = "Tu crées des agents."\n{extra}')


def test_a_first_message_opens_a_conversation_owned_by_the_director_in_the_instances_repository(world):
    declare(world)
    told = world.assignments.tell(Conversation(agent="air", text="Crée un agent"), DIRECTOR)
    assert told.outcome == "started"
    [talk] = world.assignments.agent("air").conversations
    assert (talk.name, talk.role, talk.owner, talk.cwd) == ("talk-air", "air", "director", str(world.folder.parent))
    assert talk.current is not None
    assert world.sessions.get(talk.current.id).messages[0].body.endswith("Crée un agent")


def test_the_next_message_goes_to_the_newest_conversation_not_archived(world):
    declare(world)
    world.assignments.tell(Conversation(agent="air", text="un"), DIRECTOR)
    world.assignments.tell(Conversation(agent="air", text="deux"), DIRECTOR)
    [talk] = world.assignments.agent("air").conversations
    assert talk.current is not None
    assert [m.body.rsplit("\n", 1)[-1] for m in world.sessions.get(talk.current.id).messages] == ["un", "deux"]
    assert world.assignments.agent("air").conversation == talk


def test_new_opens_another_conversation_and_names_follow(world):
    declare(world)
    world.assignments.tell(Conversation(agent="air", text="un"), DIRECTOR)
    world.assignments.tell(Conversation(agent="air", text="deux", new=True), DIRECTOR)
    world.assignments.tell(Conversation(agent="air", text="trois", new=True), DIRECTOR)
    assert [c.name for c in world.assignments.agent("air").conversations] == ["talk-air.3", "talk-air.2", "talk-air"]


def test_a_conversation_is_named_to_speak_to_it_and_an_unknown_one_is_not_found(world):
    declare(world)
    world.assignments.tell(Conversation(agent="air", text="un"), DIRECTOR)
    world.assignments.tell(Conversation(agent="air", text="deux", new=True), DIRECTOR)
    world.assignments.tell(Conversation(agent="air", text="trois", conversation="talk-air"), DIRECTOR)
    first = next(c for c in world.assignments.agent("air").conversations if c.name == "talk-air")
    assert first.current is not None
    assert [m.body.rsplit("\n", 1)[-1] for m in world.sessions.get(first.current.id).messages] == ["un", "trois"]
    assert refusal(lambda: world.assignments.tell(Conversation(agent="air", text="x", conversation="talk-air.9"), DIRECTOR)) == (
        "not_found",
        "CONVERSATION",
    )


def test_an_archived_conversation_frees_the_default_and_its_name(world):
    declare(world)
    world.assignments.tell(Conversation(agent="air", text="un"), DIRECTOR)
    [talk] = world.assignments.agent("air").conversations
    assert talk.current is not None
    world.sessions.archive(talk.current.id)
    world.assignments.tell(Conversation(agent="air", text="deux"), DIRECTOR)
    newest, former = world.assignments.agent("air").conversations
    assert (newest.name, newest.archived, former.name) == ("talk-air", False, "talk-air")


def test_the_conversations_of_an_agent_are_not_those_of_another(world):
    declare(world)
    declare(world, "air-2")
    world.assignments.tell(Conversation(agent="air", text="un"), DIRECTOR)
    world.assignments.tell(Conversation(agent="air-2", text="deux"), DIRECTOR)
    assert [c.name for c in world.assignments.agent("air").conversations] == ["talk-air"]
    assert [c.name for c in world.assignments.agent("air-2").conversations] == ["talk-air-2"]


def test_only_the_director_converses_a_session_is_refused(world):
    declare(world)
    assert refusal(lambda: world.assignments.tell(Conversation(agent="air", text="x"), Caller("session", "s1"))) == ("refused", "DIRECTOR")


def test_an_agent_nobody_declares_is_not_found(world):
    assert refusal(lambda: world.assignments.tell(Conversation(agent="nobody", text="x"), DIRECTOR)) == ("not_found", "UNKNOWN")


def test_an_empty_message_is_invalid(world):
    declare(world)
    assert refusal(lambda: world.assignments.tell(Conversation(agent="air", text="  "), DIRECTOR))[0] == "invalid"


def test_while_debussy_is_paused_nothing_is_born(world):
    declare(world)
    world.paused = True
    assert refusal(lambda: world.assignments.tell(Conversation(agent="air", text="x"), DIRECTOR)) == ("refused", "PAUSED")
    assert world.assignments.agent("air").conversations == []


def test_every_agent_converses_whatever_its_file_writes_or_not(world):
    declare(world)
    assert world.assignments.tell(Conversation(agent="air", text="x"), DIRECTOR).outcome == "started"
    declare(world, "lead", "")
    assert world.assignments.tell(Conversation(agent="lead", text="y"), DIRECTOR).outcome == "started"
    assert not hasattr(world.assignments.agent("lead").agent, "conversation")  # no flag to read


def test_a_file_that_still_writes_the_former_conversation_flag_is_refused_saying_to_remove_it(world):
    for id, line in (("old", "conversation = true\n"), ("off", "conversation = false\n")):
        declare(world, id, line)
        error = world.assignments.agent(id).agent.error
        assert ".conversation" in error and "retirez la clé" in error  # said, not silently ignored (ADR 0067's way for a former key)
    declare(world, "odd", "weather = true\n")
    assert ".weather" in world.assignments.agent("odd").agent.error


def test_a_conversation_takes_files_and_a_message_may_be_only_files(world):
    from debussy.session import Attachment

    declare(world)
    told = world.assignments.tell(Conversation(agent="air", text="", files=[Attachment(name="n.txt", data=b"notes")]), DIRECTOR)
    [view] = world.sessions.get(told.session).messages[-1].files
    assert world.sessions.attachment(told.session, view.name).read_bytes() == b"notes"
    again = world.assignments.tell(Conversation(agent="air", text="et ceci", files=[Attachment(name="m.txt", data=b"autre")]), DIRECTOR)
    assert again.session == told.session
    assert [f.name.endswith("m.txt") for f in world.sessions.get(told.session).messages[-1].files] == [True]
    assert refusal(lambda: world.assignments.tell(Conversation(agent="air", text=" "), DIRECTOR))[0].value == "invalid"


def test_a_new_conversation_is_briefed_to_title_itself_once_from_its_subject(world):
    declare(world)
    world.assignments.tell(Conversation(agent="air", text="Crée un agent"), DIRECTOR)
    [talk] = world.assignments.agent("air").conversations
    assert talk.title == "Crée un agent"
    assert talk.current is not None
    first = world.sessions.get(talk.current.id).messages[0].body
    assert first.endswith("Crée un agent")
    assert "session annotate --help" in first and "qu'une fois" in first and "dérive" in first
    assert "titre par défaut" not in first


def test_a_conversation_about_a_document_is_titled_by_the_directors_line_not_by_the_preface(world):
    declare(world)
    world.assignments.tell(Conversation(agent="air", text="Relis-le\navec soin", preface="Contexte : un pointeur"), DIRECTOR)
    [talk] = world.assignments.agent("air").conversations
    assert talk.title == "Relis-le"
    first = world.sessions.get(talk.current.id).messages[0].body
    assert first.endswith("Contexte : un pointeur\n\nRelis-le\navec soin")


def test_a_conversation_of_only_files_keeps_the_fallback_title(world):
    from debussy.session import Attachment

    declare(world)
    world.assignments.tell(Conversation(agent="air", text="", files=[Attachment(name="n.txt", data=b"notes")]), DIRECTOR)
    [talk] = world.assignments.agent("air").conversations
    assert talk.title == "Conversation avec air"


def test_a_conversation_is_found_by_its_thread_and_a_directors_assignment_named_like_one_is_not(world):
    declare(world)
    world.assignments.tell(Conversation(agent="air", text="un"), DIRECTOR)
    world.assignments.tell(AssignmentTell(name="talk-air.7", text="x", birth=Birth(role="air")), DIRECTOR)  # the Director's, no thread
    assert [(c.name, c.thread) for c in world.assignments.agent("air").conversations] == [("talk-air", "talk")]
    world.ledger.db.execute("UPDATE assignments SET name = 'renamed' WHERE name = 'talk-air'")
    assert [c.name for c in world.assignments.agent("air").conversations] == ["renamed"]
    world.assignments.tell(Conversation(agent="air", text="deux"), DIRECTOR)
    assert [c.name for c in world.assignments.agent("air").conversations] == ["renamed"]  # the same one, still the live one


# ---- a conversation held somewhere other than the instance (ADR 0079): `at` gives its owner, its folder, its brief and its mark


def at_place(place="b", **extra):
    from debussy.agent import Birth

    return Birth(role="air", owner=f"ticket:{place}", title="Air · b", cwd="/work/b", brief="Tu parles du lieu b.", read_only=True, **extra)


def test_a_conversation_at_a_place_takes_its_owner_folder_brief_and_mark_from_it_and_is_named_by_its_ref(world):
    declare(world)
    told = world.assignments.tell(Conversation(agent="air", text="Où en est-on ?", at=at_place()), DIRECTOR)
    assert told.outcome == "started"
    [talk] = world.assignments.owned_by(["ticket:b"])["ticket:b"].assignments
    assert (talk.name, talk.role, talk.owner, talk.cwd, talk.title) == ("talk-b-air", "air", "ticket:b", "/work/b", "Air · b")
    assert talk.current is not None
    first = world.sessions.get(talk.current.id).messages[0]
    assert first.body.endswith("Où en est-on ?")
    assert "Tu parles du lieu b." in first.body
    assert world.agent.launches[-1][0].cwd == "local:work/b"


def test_the_conversations_at_a_place_are_found_by_owner_and_follow_the_same_rules_as_the_directors(world):
    declare(world)
    world.assignments.tell(Conversation(agent="air", text="un", at=at_place()), DIRECTOR)
    world.assignments.tell(Conversation(agent="air", text="deux", at=at_place()), DIRECTOR)  # the newest, not archived
    world.assignments.tell(Conversation(agent="air", text="trois", at=at_place(), new=True), DIRECTOR)
    world.assignments.tell(Conversation(agent="air", text="ailleurs", at=at_place("c")), DIRECTOR)
    assert [c.name for c in world.assignments.owned_by(["ticket:b"])["ticket:b"].assignments] == ["talk-b-air.2", "talk-b-air"]
    first = world.assignments.owned_by(["ticket:b"])["ticket:b"].assignment(name="talk-b-air")
    assert first is not None and first.current is not None
    assert [m.body.rsplit("\n", 1)[-1] for m in world.sessions.get(first.current.id).messages] == ["un", "deux"]
    assert refusal(
        lambda: world.assignments.tell(Conversation(agent="air", text="x", at=at_place(), conversation="talk-b-air.9"), DIRECTOR)
    ) == (
        "not_found",
        "CONVERSATION",
    )


def test_a_conversation_at_a_place_leaves_the_directors_untouched(world):
    declare(world)
    world.assignments.tell(Conversation(agent="air", text="ici"), DIRECTOR)
    world.assignments.tell(Conversation(agent="air", text="là", at=at_place()), DIRECTOR)
    detail = world.assignments.agent("air")
    assert sorted(c.name for c in detail.conversations) == ["talk-air", "talk-b-air"]  # the page lists both, each at its owner
    assert detail.conversation is not None and detail.conversation.name == "talk-air"  # the one to converse in is the instance's
    [talk] = world.assignments.owned_by(["director"])["director"].assignments
    assert (talk.name, talk.cwd) == ("talk-air", str(world.folder.parent))


def test_a_conversation_of_a_post_is_open_to_a_session_and_the_engine(world):
    declare(world)
    post = Birth(role="air", owner="post:b", title="Steward", cwd="/w", thread="steward")
    told = world.assignments.tell(Conversation(agent="", text="un", at=post, director_only=False), Caller("session", "s1"))
    world.assignments.tell(Conversation(agent="", text="deux", at=post, director_only=False), engine("sweep"))
    [talk] = world.assignments.owned_by(["post:b"])["post:b"].assignments
    assert (told.outcome, talk.name, talk.role, talk.thread) == ("started", "steward-b", "air", "steward")  # the agent is `at.role`
    assert talk.current is not None
    assert [m.body.rsplit("\n", 1)[-1] for m in world.sessions.get(talk.current.id).messages] == ["un", "deux"]  # found by owner and thread
    assert refusal(lambda: world.assignments.tell(Conversation(agent="", text="x", at=post), Caller("session", "s1"))) == (
        "refused",
        "DIRECTOR",
    )
