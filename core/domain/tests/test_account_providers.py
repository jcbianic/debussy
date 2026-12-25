"""The providers added to an instance (`Accounts.providers`, `add`, `remove`; card 463, T3a): a provider not added has no quota, so nothing is
probed for it and nothing is held on its account; a ledger that had served before the table is seeded, once, by the pass, with the providers
that are connected. Claude Code and Mistral Vibe are played (fake-claude-auth.py, fake-vibe-account.py)."""

import pytest

from debussy.account.store import SCHEMA_V6
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS
from debussy.session import RateWindowView, Start, Tell


@pytest.fixture
def fresh(world, tmp_path):
    """The account module of an instance that has added no provider."""
    return world._accounts(tmp_path / "claude", added=False)


def added(accounts):
    return [p.harness for p in accounts.providers() if p.added]


def probes(world):
    return world.claude_said().get("probes", 0)


def migrated(world, tmp_path):
    """The account module on a ledger that had served at the version before the providers (a probe's row), migrated now."""
    path = tmp_path / "old" / "debussy.sqlite"
    path.parent.mkdir()
    before = MIGRATIONS[: MIGRATIONS.index(SCHEMA_V6)]
    old = Ledger(path, before, migrate=True)
    old.db.execute("INSERT INTO quota_probe (harness, reading, probed_at, problem) VALUES ('claude', NULL, '2026-11-09T09:00:00Z', 'x')")
    old.db.commit()
    old.db.close()
    return world._accounts(tmp_path / "claude", ledger=Ledger(path, MIGRATIONS, migrate=True), added=False)


def last(accounts):
    return next(p.last for p in accounts.providers() if p.harness == "claude")


def test_a_provider_is_said_with_what_its_cli_last_said_which_is_not_asked_for_it(world, fresh, tmp_path):
    """What a page is drawn on: the CLI is a process, which a page would wait for (0.2 to 1.3 s)."""
    fresh.add("claude")
    assert last(fresh) is None
    said = fresh.show()
    asked = world.claude_said()["status_calls"]
    world.claude(account={"loggedIn": False, "authMethod": "none"})
    assert said.logged_in and said.plan and last(fresh) == said and world.claude_said()["status_calls"] == asked
    out = fresh.show()
    assert not out.logged_in and last(fresh) == out
    assert next(p.last for p in fresh.providers() if p.harness == "vibe") is None  # a file says it at once
    assert last(world._accounts(tmp_path / "other", added=False)) == out  # the ledger's: a Debussy started since reads it


def test_what_a_cli_last_said_stands_while_it_does_not_answer_and_who_is_expected_is_said_as_it_is_now(world, fresh):
    fresh.add("claude")
    fresh.expect("marie@example.org")
    said = last(fresh)
    assert said.logged_in and said.expected.differs
    world.claude(broken=True)
    with pytest.raises(DomainError):
        fresh.show()
    fresh.sample()
    assert last(fresh) == said


@pytest.mark.proves("463:C11")
def test_a_new_ledger_has_no_provider_and_nothing_is_probed(world, fresh):
    run = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    world.agent.rate_limits(run, RateWindowView(kind="seven_day", used=1.0, resets_at="2099-01-01T00:00:00Z", status="rejected"))
    world.sessions.sweep()
    assert added(fresh) == []
    assert fresh.probe(force=True).reading is None and probes(world) == 0
    assert fresh.quota().reading is None and fresh.holds() == "" and fresh.within("ok")
    fresh.sample()
    assert world.claude_said().get("status_calls", 0) == 0 and probes(world) == 0


@pytest.mark.proves("463:C11")
def test_an_old_ledger_adds_the_connected_providers_at_its_first_pass(world, tmp_path):
    accounts = migrated(world, tmp_path)
    assert added(accounts) == ["claude", "vibe"]
    accounts.sample()
    assert added(accounts) == ["claude"]
    accounts.sample()
    assert added(accounts) == ["claude"]


@pytest.mark.proves("463:C11")
def test_a_harness_that_does_not_answer_counts_as_not_connected_and_the_seed_falls(world, tmp_path):
    accounts = migrated(world, tmp_path)
    world.claude(broken=True)
    accounts.sample()
    assert added(accounts) == []
    world.claude(broken=False)
    accounts.sample()
    assert added(accounts) == []  # the seed ran once: a later answer does not add it back


@pytest.mark.proves("463:C11")
def test_a_code_that_logs_in_adds_the_provider(world, fresh):
    fresh.login()
    fresh.code("bon")
    assert added(fresh) == ["claude"]


@pytest.mark.proves("463:C12")
def test_add_then_remove_disconnects_and_forgets_the_probe(world, fresh):
    fresh.add("claude")
    assert added(fresh) == ["claude"]
    world.claude(probe_fails=True)
    fresh.probe(force=True)
    assert fresh.quota().problem != ""
    fresh.remove("claude")
    assert added(fresh) == [] and not fresh.show().logged_in
    assert fresh.quota().problem == ""


@pytest.mark.proves("463:C12")
def test_remove_is_refused_while_a_session_runs_and_from_a_session(world, fresh):
    fresh.add("claude")
    world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=".")))
    with pytest.raises(DomainError) as running:
        fresh.remove("claude")
    assert running.value.code == "RUNNING"
    with pytest.raises(DomainError) as session:
        fresh.remove("claude", Caller("session", "alpha"))
    assert session.value.code == "DIRECTOR_ONLY" and added(fresh) == ["claude"]


@pytest.mark.proves("463:C12")
def test_remove_does_not_depend_on_the_cli_of_the_provider_answering(world, tmp_path):
    accounts = migrated(world, tmp_path)
    world.claude(broken=True)
    accounts.add("vibe")
    accounts.remove("claude")
    accounts.remove("vibe")
    assert added(accounts) == []


@pytest.mark.proves("463:C12")
def test_add_while_a_harness_does_not_answer_keeps_the_provider(world, tmp_path):
    accounts = migrated(world, tmp_path)
    world.claude(broken=True)
    accounts.add("vibe")  # Vibe has no key: the seed alone would leave it out
    world.claude(broken=False)
    accounts.sample()
    assert added(accounts) == ["vibe"]


def test_what_a_cli_last_said_kept_by_another_version_is_as_if_it_had_not_been_asked(world, fresh):
    fresh.show()
    world.ledger.db.execute("""UPDATE account SET said = '{"logged_in": true, "gone": "since"}'""")
    assert last(fresh) is None
    said = fresh.show()
    assert last(fresh) == said
