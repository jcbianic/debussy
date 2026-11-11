"""The Queue brick through its interface: its skeleton, a ledger table of jobs and a service that lists them (the run, the order of
service and the cancelling come in the slices after, ADR 0052)."""

import sqlite3

import pytest

from debussy.queue import JobView, Queue, wire
from debussy.queue.model import STATES
from debussy.schema import open_ledger


def insert(ledger, state="queued", owner="session:ab12"):
    ledger.db.execute(
        "INSERT INTO jobs (owner, command, cwd, state, requested_at, timeout_s) VALUES (?, ?, ?, ?, ?, ?)",
        (owner, "pnpm e2e", "/work", state, "2026-11-11T10:00:00Z", 1800),
    )


def test_a_new_ledger_has_no_job():
    assert wire(open_ledger(":memory:")).list() == []


def test_a_job_is_listed_in_the_order_it_was_asked_with_its_owner_shown_by_key_and_name():
    ledger = open_ledger(":memory:")
    insert(ledger, owner="session:ab12")
    insert(ledger, state="running", owner="director")
    jobs = Queue(ledger).list()
    assert [(j.id, j.state, j.owner, j.owner_name) for j in jobs] == [
        (1, "queued", "session:ab12", "session:ab12"),
        (2, "running", "director", "director"),
    ]
    first = jobs[0]
    assert isinstance(first, JobView)
    assert (first.command, first.cwd, first.timeout_s, first.started_at, first.ended_at, first.returncode) == (
        "pnpm e2e",
        "/work",
        1800,
        None,
        None,
        None,
    )


@pytest.mark.parametrize("state", STATES)
def test_every_state_the_model_names_is_one_the_table_accepts(state):
    ledger = open_ledger(":memory:")
    insert(ledger, state=state)
    assert Queue(ledger).list()[0].state == state


def test_a_state_the_model_does_not_name_is_refused_by_the_table():
    with pytest.raises(sqlite3.IntegrityError):
        insert(open_ledger(":memory:"), state="lost")
