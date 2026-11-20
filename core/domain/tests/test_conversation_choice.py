"""How a message finds its conversation, the one rule the Board Master's, an agent's and the instance's threads share
(`Assignments.conversations`): a name `<prefix>-<id>`, `<prefix>-<id>.2`…, the one named (archived or not), none if new, else the newest
not archived; a new one under the first name free, never one another owner holds live."""

import pytest

from debussy.agent import AssignmentTell, Birth, is_conversation_of
from debussy.agent.model import talk_name
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError


def born(world, name, owner="ticket:7", role="lead"):
    world.assignments.tell(AssignmentTell(name=name, text="go", birth=Birth(role=role, owner=owner)), DIRECTOR)


def names(threads):
    return [a.name for a in threads]


def test_names_follow_the_prefix_and_the_number():
    assert talk_name("air") == "talk-air"
    assert talk_name("air", 3) == "talk-air.3"


def test_a_name_is_of_a_thread_only_for_its_own_prefix_and_id():
    assert is_conversation_of("master-b", "master", "b")
    assert is_conversation_of("master-b.12", "master", "b")
    assert not is_conversation_of("master-b.x", "master", "b")
    assert not is_conversation_of("master-bb", "master", "b")
    assert not is_conversation_of("talk-b", "master", "b")


def test_an_owner_s_threads_are_its_own_named_for_the_id_newest_first(world):
    born(world, "t-b")
    born(world, "t-b.2")
    born(world, "t-bb")
    born(world, "t-b.3", owner="ticket:8")
    found = world.assignments.conversations("ticket:7", "t", "b")
    assert names(found.threads) == ["t-b.2", "t-b"]


def test_the_default_is_the_newest_not_archived_and_with_none_a_name_to_be_born(world):
    born(world, "t-b")
    born(world, "t-b.2")
    world.sessions.archive("t-b.2")
    found = world.assignments.conversations("ticket:7", "t", "b")
    assert found.held is not None and (found.held.name, found.name) == ("t-b", "")
    world.sessions.archive("t-b")
    none = world.assignments.conversations("ticket:7", "t", "b")
    assert (none.held, none.name) == (None, "t-b")  # an archived one's name is born again


def test_new_picks_none_and_a_name_picks_it_even_archived(world):
    born(world, "t-b")
    world.sessions.archive("t-b")
    born(world, "t-b.2")
    fresh = world.assignments.conversations("ticket:7", "t", "b", new=True)
    assert (fresh.held, fresh.name) == (None, "t-b")
    named = world.assignments.conversations("ticket:7", "t", "b", conversation="t-b")
    assert named.held is not None and named.held.name == "t-b"


def test_an_unknown_name_is_not_found_and_says_with_whom(world):
    born(world, "t-b")
    with pytest.raises(DomainError) as e:
        world.assignments.conversations("ticket:7", "t", "b", conversation="t-b.9", whom="le master de ce board")
    assert (e.value.kind, e.value.code) == ("not_found", "CONVERSATION")
    assert "t-b.9" in str(e.value) and "le master de ce board" in str(e.value)


def test_a_new_name_skips_one_another_owner_holds_live(world):
    born(world, "t-b")
    born(world, "t-b.2", owner="ticket:8")  # another owner's first thread for `b.2`
    assert world.assignments.conversations("ticket:7", "t", "b").held is not None
    assert world.assignments.conversations("ticket:7", "t", "b", new=True).name == "t-b.3"
    world.sessions.archive("t-b.2")
    assert world.assignments.conversations("ticket:7", "t", "b", new=True).name == "t-b.2"  # archived, its name is free again


def test_a_role_narrows_the_threads(world):
    born(world, "t-b")
    born(world, "t-b.2", role="other")
    assert names(world.assignments.conversations("ticket:7", "t", "b", role="lead").threads) == ["t-b"]
