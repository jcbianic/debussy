"""A run is born with a token of its own (221-2): the launch carries it, the ledger keeps only its SHA-256, the gateway reads it at its door (`bearer`)."""

import hashlib
import sqlite3

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.schema import MIGRATIONS
from debussy.session import SCHEMA_V22, Start, Tell
from debussy.session.harnesses import Harnesses
from debussy.session.remote import Remote
from debussy.session.claude import READER


def tell(world, name):
    return world.sessions.tell(
        Tell(owner=f"ticket:{name}", role="lead", name=name, text="go", start=Start(cwd="/w", instructions="x")), DIRECTOR
    )


def test_a_run_is_given_a_token_and_the_ledger_keeps_only_its_hash(world):
    told = tell(world, "s")
    token = world.agent.launches[-1][0].token
    assert len(token) >= 43  # token_urlsafe(32)
    assert world.agent.env(told.run)["DEBUSSY_TOKEN"] == token
    kept = world.ledger.db.execute("SELECT token_hash FROM runs WHERE id = ?", (told.run,)).fetchone()[0]
    assert kept == hashlib.sha256(token.encode()).hexdigest()


def test_the_token_is_in_the_ledger_file_nowhere(file_world):
    told = tell(file_world, "s")
    token = file_world.agent.launches[-1][0].token
    file_world.ledger.db.commit()
    from pathlib import Path

    here = Path(file_world.ledger.path)
    raw = b"".join(f.read_bytes() for f in here.parent.glob(here.name + "*"))  # the file, its journal and its wal
    assert token.encode() not in raw and told.run


def test_each_run_has_a_token_of_its_own(world):
    one, two = tell(world, "a"), tell(world, "b")
    tokens = [launch.token for launch, _ in world.agent.launches]
    assert len(tokens) == 2 and tokens[0] != tokens[1] and all(tokens)
    hashes = [r[0] for r in world.ledger.db.execute("SELECT token_hash FROM runs WHERE id IN (?, ?)", (one.run, two.run))]
    assert len(set(hashes)) == 2


def test_a_ledger_before_the_token_migrates_and_its_old_runs_have_none(tmp_path):
    from debussy.kernel.sqlite import Ledger

    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(SCHEMA_V22)], migrate=True)
    old.db.execute(
        "INSERT INTO sessions (id, name, started_at, owner_kind, requester_kind, status) VALUES ('s1', 's', '2026-01-01T00:00:00Z', 'director', 'director', 'done')"
    )
    for n in (1, 2):  # two runs of before the token: both NULL, the unique index lets them be
        old.db.execute(
            "INSERT INTO runs (id, session_id, n, status, started_at, by_kind) VALUES (?, 's1', ?, 'done', '2026-01-01T00:00:00Z', 'director')",
            (f"r{n}", n),
        )
    old.db.commit()
    new = Ledger(path, MIGRATIONS, migrate=True)
    assert [tuple(r) for r in new.db.execute("SELECT token_hash FROM runs ORDER BY id")] == [(None,), (None,)]
    try:
        new.db.execute("UPDATE runs SET token_hash = 'h'")
    except sqlite3.IntegrityError:
        return
    raise AssertionError("two runs share a token hash")


def test_a_live_run_s_token_is_borne_by_its_session_and_run_and_an_ended_one_is_nobody(world):
    told = tell(world, "alpha")
    token = world.agent.launches[-1][0].token
    bearer = world.sessions.bearer(token)
    assert bearer is not None and (bearer.session, bearer.run) == (told.session, told.run)
    assert world.sessions.bearer("") is None and world.sessions.bearer("not-a-token") is None
    world.agent.finish(told.run)
    world.sessions.sweep()
    assert world.sessions.bearer(token) is None


@pytest.mark.proves("334:C1")
def test_a_token_says_whether_its_run_works_away_from_the_machine(world):
    here = tell(world, "here")
    assert world.sessions.bearer(world.agent.launches[-1][0].token).away is False and here.run
    world.sessions._runner = Harnesses([world.agent], remote=Remote(world.runners, {"claude": READER}))
    runner = world.runners.join("jc", "laptop").id
    world.sessions.tell(
        Tell(
            owner="ticket:there", role="lead", name="there", text="go", start=Start(cwd="runtime:work/1", instructions="x", runner=runner)
        ),
        DIRECTOR,
    )
    (order,) = world.runners.pending(runner, 0)
    bearer = world.sessions.bearer(world.runners.take(runner, order.id).secret)
    assert bearer is not None and bearer.away is True
