"""The account the instance expects (`Accounts.expect`, ADR 0020 D8): kept in the brick's table with the one Claude Code was last seen
logged in to, a warning when they differ, never a barrier. Claude Code is played by fake-claude-auth.py (`world.claude`)."""

import pytest

from debussy.account.model import Expected, expected_of, look_due
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

JEAN = "jean.dupont@example.org"  # who the played Claude Code is logged in to (conftest.LOGGED_IN)
MARIE = {"loggedIn": True, "authMethod": "claude.ai", "email": "marie@example.org", "subscriptionType": "pro"}


class Clock:
    def __init__(self, at="2026-11-09T09:00:00Z"):
        self.at = at

    def __call__(self):
        return self.at


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def accounts(world, tmp_path, clock):
    return world._accounts(tmp_path / "claude", clock=clock)


def test_none_is_expected_at_first_and_who_was_seen_is_kept(accounts, clock):
    assert accounts.quota().expected == Expected()
    assert accounts.show().expected == Expected(seen=JEAN, seen_at=clock.at)


def test_an_expected_account_differs_when_claude_code_is_logged_in_to_another(world, accounts):
    a = accounts.expect("  Jean.Dupont@Example.org ")
    assert a.expected.email == "Jean.Dupont@Example.org" and not a.expected.differs  # an email is read without its case
    world.claude(account=MARIE)
    a = accounts.show()
    assert a.expected.differs and a.expected.seen == "marie@example.org" and a.email == "marie@example.org"
    assert accounts.quota().expected.differs
    assert not accounts.expect("").expected.differs  # none expected: no warning


def test_logged_out_is_not_another_account(world, accounts):
    accounts.expect(JEAN)
    world.claude(account={"loggedIn": False, "authMethod": "none"})
    assert accounts.show().expected == Expected(email=JEAN, seen="", seen_at=accounts.show().expected.seen_at)


def test_the_expected_account_is_the_ledger_s_every_process_reads_it(world, accounts, tmp_path):
    accounts.expect(JEAN)
    assert world._accounts(tmp_path / "other").quota().expected.email == JEAN


def test_the_pass_asks_claude_code_again_only_when_an_account_is_expected_and_it_is_due(world, accounts, clock):
    world.claude(account=MARIE)
    clock.at = "2026-11-09T12:00:00Z"
    accounts.sample()
    assert accounts.quota().expected == Expected()  # none expected: Claude Code is not asked
    clock.at = "2026-11-09T09:00:00Z"
    world.claude(account={**MARIE, "email": JEAN})
    accounts.expect(JEAN)
    world.claude(account=MARIE)  # logged in to another, in a terminal
    clock.at = "2026-11-09T09:20:00Z"
    accounts.sample()
    e = accounts.quota().expected
    assert (e.seen, e.seen_at, e.differs) == (JEAN, "2026-11-09T09:00:00Z", False)  # seen 20 min ago: not asked again
    clock.at = "2026-11-09T09:30:00Z"
    assert accounts.quota().expected.seen == JEAN  # reading the quota asks no one
    accounts.sample()
    e = accounts.quota().expected
    assert (e.seen, e.seen_at, e.differs) == ("marie@example.org", "2026-11-09T09:30:00Z", True)


def test_a_person_who_looks_asks_claude_code_when_it_is_due(world, accounts, clock):
    accounts.expect(JEAN)
    world.claude(account=MARIE)
    clock.at = "2026-11-09T09:30:00Z"
    e = accounts.probe().expected
    assert (e.seen, e.differs) == ("marie@example.org", True)


def test_a_claude_code_that_does_not_answer_keeps_the_last_one_seen(world, accounts, clock):
    accounts.expect(JEAN)
    world.claude(broken=True)
    clock.at = "2026-11-09T10:00:00Z"
    accounts.sample()
    assert accounts.quota().expected == Expected(email=JEAN, seen=JEAN, seen_at="2026-11-09T10:00:00Z")  # asked again in 30 min


@pytest.mark.parametrize("bad", ["jean", "a@b@c", "@example.org", "jean@", "jean dupont@example.org", "j" * 200 + "@example.org"])
def test_an_email_that_is_not_one_is_invalid_and_nothing_is_kept(accounts, bad):
    with pytest.raises(DomainError) as e:
        accounts.expect(bad)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "EMAIL") and accounts.quota().expected.email == ""


def test_choosing_the_expected_account_is_the_director_s(accounts):
    with pytest.raises(DomainError) as e:
        accounts.expect(JEAN, Caller("session", "id-0001"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR_ONLY") and accounts.quota().expected.email == ""


def test_expected_of_and_look_due():
    assert not expected_of("", "a@b.c", None).differs and not expected_of("a@b.c", "", None).differs
    assert expected_of("a@b.c", "d@e.f", None).differs and not expected_of("A@b.c", "a@B.c", None).differs
    now = "2026-11-09T10:00:00Z"
    assert not look_due(Expected(), now) and look_due(Expected(email="a@b.c"), now)
    assert not look_due(Expected(email="a@b.c", seen_at="2026-11-09T09:30:01Z"), now)
    assert look_due(Expected(email="a@b.c", seen_at="2026-11-09T09:30:00Z"), now)
