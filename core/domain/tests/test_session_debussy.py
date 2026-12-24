"""A run says which Debussy launched it: its version and, when it was installed from a commit, that commit, kept at launch
so a later update does not rewrite it; a run of before the column says nothing. Through `Sessions`, on a FakeAgent."""

from debussy.kernel.instance import debussy_build
from debussy.session import SCHEMA_V14, Start, Tell

START = Start(cwd="/w", model="opus", title="Le ticket 12", instructions="Tu mènes.")


def launched() -> str:
    version, commit = debussy_build()
    return f"{version}@{commit}" if commit else version


def test_a_run_launched_carries_the_debussy_that_launched_it(world):
    told = world.sessions.tell(Tell(name="lead-12", text="un", owner="ticket:12", role="lead", start=START))

    run = world.sessions.get(told.session).runs[-1]
    assert run.debussy == launched() and run.debussy.startswith(debussy_build()[0])


def test_an_installed_debussy_is_kept_with_its_commit(world, monkeypatch):
    monkeypatch.setattr("debussy.session.service.debussy_build", lambda: ("0.2.0-nightly.3", "acf5069"))
    told = world.sessions.tell(Tell(name="lead-12", text="un", owner="ticket:12", role="lead", start=START))

    assert world.sessions.get(told.session).runs[-1].debussy == "0.2.0-nightly.3@acf5069"


def test_the_debussy_that_runs_is_read_once_whatever_an_update_installs_since(world, monkeypatch):
    installed = [("0.2.0", ""), ("0.3.0", "")]
    monkeypatch.setattr("debussy.session.service.debussy_build", lambda: installed.pop(0))
    told = [world.sessions.tell(Tell(name=f"lead-{n}", text="un", owner=f"ticket:{n}", role="lead", start=START)) for n in (12, 13)]

    assert [world.sessions.get(t.session).runs[-1].debussy for t in told] == ["0.2.0", "0.2.0"] and installed == [("0.3.0", "")]


def test_a_run_of_before_the_column_has_none(world):
    told = world.sessions.tell(Tell(name="lead-12", text="un", owner="ticket:12", role="lead", start=START))
    world.ledger.db.execute("UPDATE runs SET debussy = ''")

    assert world.sessions.get(told.session).runs[-1].debussy == ""


def test_the_migration_adds_the_column_with_an_empty_default(world):
    assert "runs ADD COLUMN debussy TEXT NOT NULL DEFAULT ''" in " ".join(SCHEMA_V14.split())
