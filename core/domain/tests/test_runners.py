"""The module Runners, through its interface (ADR 0106): the register of the places where runs happen, the Hub's among them. The words
of a runner's work are made up and no brick is named: the module reads none."""

import pytest

from debussy.kernel.errors import DomainError, Kind
from debussy.runners import PROTOCOL, Runners
from debussy.schema import open_ledger


@pytest.fixture
def ledger():
    return open_ledger(":memory:")


@pytest.fixture
def runners(ledger, tmp_path):
    return Runners(ledger, tmp_path / "runners")


def test_the_hub_s_runner_is_in_the_register_and_is_shared(runners):
    [hub] = runners.list()
    assert (hub.id, hub.director, hub.retired_at) == ("", "", "")
    assert runners.of("") == ""


def test_a_second_join_from_the_same_folder_renews_its_token_and_keeps_its_id(runners):
    first = runners.join("jc", "laptop")
    again = runners.join("jc", "laptop", id=first.id, token=first.token)
    assert again.id == first.id and again.token != first.token
    assert runners.of("jc") == first.id
    assert [r.director for r in runners.list()] == ["", "jc"]
    # the former token proves nothing: presenting it is another folder's join
    assert runners.join("jc", "laptop", id=first.id, token=first.token).id != first.id


def test_a_join_from_another_folder_retires_the_runner_its_director_had(runners):
    first = runners.join("jc", "laptop")
    other = runners.join("jc", "laptop")
    assert other.id != first.id and runners.of("jc") == other.id
    retired = {r.id: r.retired_at for r in runners.list()}
    assert retired[first.id] != "" and retired[other.id] == "" and retired[""] == ""


def test_a_join_at_another_protocol_is_refused_and_says_both_numbers(runners):
    with pytest.raises(DomainError) as refusal:
        runners.join("jc", "laptop", protocol=PROTOCOL + 1)
    assert refusal.value.code == "PROTOCOL" and refusal.value.kind == Kind.REFUSED
    assert str(PROTOCOL + 1) in refusal.value.why and str(PROTOCOL) in refusal.value.why
    assert runners.of("jc") == ""


def test_a_director_with_no_runner_has_the_hub_s(runners):
    runners.join("ana", "desk")
    assert runners.of("jc") == "" and runners.of("") == ""


def test_the_hub_s_runner_cannot_be_joined(runners):
    with pytest.raises(DomainError) as refusal:
        runners.join("", "laptop")
    assert refusal.value.kind == Kind.INVALID
    assert [r.id for r in runners.list()] == [""]
