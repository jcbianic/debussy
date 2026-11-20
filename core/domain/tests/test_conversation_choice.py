"""How a message finds its conversation, the one rule the Board Steward's, an agent's and the instance's threads share: a name
`<prefix>-<id>`, `<prefix>-<id>.2`…, the one named (archived or not), none if new, else the newest not archived. Pure."""

from types import SimpleNamespace

import pytest

from debussy.agent import free_conversation, is_conversation_of, pick_conversation
from debussy.agent.model import talk_name
from debussy.kernel.errors import DomainError


def talk(name, archived=False):
    return SimpleNamespace(name=name, archived=archived)


def test_names_follow_the_prefix_and_the_number():
    assert talk_name("air") == "talk-air"
    assert talk_name("air", 3) == "talk-air.3"


def test_a_name_is_of_a_thread_only_for_its_own_prefix_and_id():
    assert is_conversation_of("steward-b", "steward", "b")
    assert is_conversation_of("steward-b.12", "steward", "b")
    assert not is_conversation_of("steward-b.x", "steward", "b")
    assert not is_conversation_of("steward-bb", "steward", "b")
    assert not is_conversation_of("talk-b", "steward", "b")


def test_the_default_is_the_newest_not_archived():
    talks = [talk("t.3", archived=True), talk("t.2"), talk("t")]
    assert pick_conversation(talks, "", False, "x") is talks[1]
    assert pick_conversation([talk("t", archived=True)], "", False, "x") is None


def test_new_picks_none_and_a_name_picks_it_even_archived():
    talks = [talk("t.2"), talk("t", archived=True)]
    assert pick_conversation(talks, "", True, "x") is None
    assert pick_conversation(talks, "t", False, "x") is talks[1]


def test_an_unknown_name_is_not_found_and_says_with_whom():
    with pytest.raises(DomainError) as e:
        pick_conversation([talk("t")], "t.9", False, "le steward de ce board")
    assert (e.value.kind, e.value.code) == ("not_found", "CONVERSATION")
    assert "t.9" in str(e.value) and "le steward de ce board" in str(e.value)


def test_a_new_name_is_the_first_free_one_archived_ones_being_reborn():
    assert free_conversation("talk", "air", []) == "talk-air"
    assert free_conversation("talk", "air", [talk("talk-air")]) == "talk-air.2"
    assert free_conversation("talk", "air", [talk("talk-air", archived=True)]) == "talk-air"
