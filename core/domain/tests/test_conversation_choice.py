"""How a message finds its conversation, the one rule the Board Master's, an agent's and the instance's threads share: a name
`<prefix>-<id>`, `<prefix>-<id>.2`…, the one named (archived or not), none if new, else the newest not archived. Pure."""

from types import SimpleNamespace

import pytest

from debussy.agent import conversation
from debussy.kernel.errors import DomainError


def talk(name, archived=False):
    return SimpleNamespace(name=name, archived=archived)


def test_names_follow_the_prefix_and_the_number():
    assert conversation.name("talk", "air") == "talk-air"
    assert conversation.name("talk", "air", 3) == "talk-air.3"
    assert conversation.name("agent", "air", 2) == "agent-air.2"


def test_a_name_is_of_a_thread_only_for_its_own_prefix_and_id():
    assert conversation.is_of("master-b", "master", "b")
    assert conversation.is_of("master-b.12", "master", "b")
    assert not conversation.is_of("master-b.x", "master", "b")
    assert not conversation.is_of("master-bb", "master", "b")
    assert not conversation.is_of("talk-b", "master", "b")


def test_the_default_is_the_newest_not_archived():
    talks = [talk("t.3", archived=True), talk("t.2"), talk("t")]
    assert conversation.pick(talks, "", False, "x") is talks[1]
    assert conversation.pick([talk("t", archived=True)], "", False, "x") is None


def test_new_picks_none_and_a_name_picks_it_even_archived():
    talks = [talk("t.2"), talk("t", archived=True)]
    assert conversation.pick(talks, "", True, "x") is None
    assert conversation.pick(talks, "t", False, "x") is talks[1]


def test_an_unknown_name_is_not_found_and_says_with_whom():
    with pytest.raises(DomainError) as e:
        conversation.pick([talk("t")], "t.9", False, "le master de ce board")
    assert (e.value.kind, e.value.code) == ("not_found", "CONVERSATION")
    assert "t.9" in str(e.value) and "le master de ce board" in str(e.value)


def test_a_new_name_is_the_first_free_one_archived_ones_being_reborn():
    assert conversation.free("talk", "air", []) == "talk-air"
    assert conversation.free("talk", "air", [talk("talk-air")]) == "talk-air.2"
    assert conversation.free("talk", "air", [talk("talk-air", archived=True)]) == "talk-air"
