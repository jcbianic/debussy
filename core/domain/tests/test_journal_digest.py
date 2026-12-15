"""The module Journal's digest (ADR 0070): what a scope did, by UTC day, counted from its lines and the waits its readers say. The module
knows its owners only through the readers it is given; these are made up (`ticket:<n>`, `shelf:a`): the ticket's reader reads a state from
the column, an end from its name, a tone from the kind, and says the waits it is told to; the shelf's reader has no `waits` at all."""

from typing import Any

import pytest

from debussy.journal import ALL, Entry, Journal, Line, Wait
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError

NOW = "2026-11-14T15:00:00Z"
ENDS: dict[str, Any] = {"done": "success", "dropped": "failure"}
ROLES: dict[str, Any] = {"pass": "judges", "fail": "judges", "ask": "asks"}


TONES: dict[str, Any] = {"pass": "green", "fail": "not_green"}


class Tickets:
    kind = "ticket"

    def __init__(self):
        self.said: list[Wait] = []
        self.asked: list[tuple[Any, str, str]] = []
        self.moved: list[list[str]] = []

    def owners(self, scope):
        return ALL if scope == "*" else [scope]

    def read(self, entries):
        return [
            Line(
                id=e.id,
                at=e.at,
                actor="director",
                actor_name="",
                owner=e.owner,
                owner_name=f"Ticket {e.owner.partition(':')[2]}",
                parent="shelf:a",
                kind=e.kind,
                text=e.text,
                weight="trace" if e.kind == "note" else "fact",
                role=ROLES.get(e.kind, "says"),
                tone=TONES.get(e.kind, ""),
                state=e.state,
                state_label=e.state.upper(),
                state_end=ENDS.get(e.state, ""),
            )
            for e in entries
        ]

    def waits(self, owners, since, until, moved):
        self.asked.append((owners, since, until))
        self.moved.append(sorted(moved))
        return self.said


class Shelves:
    kind = "shelf"

    def owners(self, scope):
        return ALL if scope == "*" else [scope] if scope.startswith("shelf:") else []

    def read(self, entries):
        return [
            Line(id=e.id, at=e.at, actor="director", actor_name="", owner=e.owner, kind=e.kind, text=e.text, state=e.state) for e in entries
        ]


@pytest.fixture
def ledger():
    from debussy.schema import open_ledger

    return open_ledger(":memory:")


@pytest.fixture
def tickets():
    return Tickets()


@pytest.fixture
def journal(ledger, tickets):
    return Journal(ledger, readers=(tickets, Shelves()), clock=lambda: NOW)


def put(ledger, owner, at, kind="said", state="", text=""):
    with ledger.lock, ledger.transaction():
        return Journal(ledger).write(Entry(owner, at, DIRECTOR, kind, text, state=state)).id


def day(digest, d):
    return next(x for x in digest.days if x.day == d)


def test_a_day_counts_its_lines_by_hour_weight_and_role(ledger, journal):
    put(ledger, "ticket:1", "2026-11-14T00:00:00Z", "said")
    put(ledger, "ticket:1", "2026-11-14T09:10:00Z", "pass")
    put(ledger, "ticket:2", "2026-11-14T09:59:59Z", "note")
    put(ledger, "shelf:a", "2026-11-14T14:00:00Z", "said")
    today = day(journal.digest("*", days=1), "2026-11-14")
    assert len(today.hours) == 24
    assert {h: n for h, n in enumerate(today.hours) if n} == {0: 1, 9: 2, 14: 1}
    assert (today.facts, today.traces) == (3, 1)
    assert today.roles == {"says": 3, "judges": 1}


def test_days_run_from_today_back_one_entry_each_even_when_empty(ledger, journal):
    put(ledger, "ticket:1", "2026-11-12T10:00:00Z")
    digest = journal.digest("*", days=3)
    assert [x.day for x in digest.days] == ["2026-11-14", "2026-11-13", "2026-11-12"]
    assert [x.facts for x in digest.days] == [0, 0, 1]
    assert digest.days[0].hours == [0] * 24


@pytest.mark.parametrize("n", [1, 7, 31])
def test_a_digest_spans_one_to_thirty_one_days(journal, n):
    assert len(journal.digest("*", days=n).days) == n


@pytest.mark.parametrize("n", [0, 32, -1])
def test_a_digest_of_fewer_than_one_or_more_than_thirty_one_days_is_refused(journal, n):
    with pytest.raises(DomainError) as e:
        journal.digest("*", days=n)
    assert e.value.code == "DAYS"


def test_a_day_is_a_utc_day_and_the_window_stops_at_its_edges(ledger, journal):
    put(ledger, "ticket:1", "2026-11-12T23:59:59Z")  # before a two-day window
    put(ledger, "ticket:1", "2026-11-13T00:00:00Z")  # its first second
    put(ledger, "ticket:1", "2026-11-13T23:59:59Z")  # its last of the day
    put(ledger, "ticket:1", "2026-11-14T00:00:00Z")
    digest = journal.digest("*", days=2)
    assert [(x.day, x.facts) for x in digest.days] == [("2026-11-14", 1), ("2026-11-13", 2)]
    assert [day(digest, "2026-11-13").hours[h] for h in (0, 23)] == [1, 1]


def test_an_owner_moved_when_a_line_of_the_day_has_another_state_than_its_previous_line_even_from_before_the_window(ledger, journal):
    put(ledger, "ticket:1", "2026-11-01T10:00:00Z", state="todo")  # long before
    put(ledger, "ticket:1", "2026-11-14T10:00:00Z", state="todo")  # the same state: no move
    put(ledger, "ticket:2", "2026-11-01T10:00:00Z", state="todo")
    put(ledger, "ticket:2", "2026-11-14T10:00:00Z", state="build")  # moved
    put(ledger, "ticket:3", "2026-11-14T11:00:00Z", state="todo")  # born at a state: moved
    put(ledger, "ticket:4", "2026-11-14T11:00:00Z")  # no state at all: never moved
    put(ledger, "shelf:a", "2026-11-14T12:00:00Z")
    today = day(journal.digest("*", days=1), "2026-11-14")
    assert today.moved == ["ticket:2", "ticket:3"]


def test_an_owner_that_moves_back_and_forth_in_a_day_is_one_owner_listed_once(ledger, journal):
    put(ledger, "ticket:1", "2026-11-14T08:00:00Z", state="todo")
    put(ledger, "ticket:1", "2026-11-14T09:00:00Z", state="build")
    put(ledger, "ticket:1", "2026-11-14T10:00:00Z", state="todo")
    digest = journal.digest("*", days=1)
    assert day(digest, "2026-11-14").moved == ["ticket:1"]
    assert [o.owner for o in digest.owners] == ["ticket:1"]


def test_verdicts_name_the_owners_judged_green_or_not_each_once(ledger, journal):
    put(ledger, "ticket:1", "2026-11-14T08:00:00Z", "pass")
    put(ledger, "ticket:1", "2026-11-14T09:00:00Z", "pass")
    put(ledger, "ticket:2", "2026-11-14T10:00:00Z", "fail")
    put(ledger, "ticket:3", "2026-11-14T11:00:00Z", "fail")
    put(ledger, "ticket:3", "2026-11-14T12:00:00Z", "pass")
    today = day(journal.digest("*", days=1), "2026-11-14")
    assert (today.green, today.not_green) == (["ticket:1", "ticket:3"], ["ticket:2", "ticket:3"])


def test_an_owner_ended_is_counted_once_at_its_first_passage_in_an_end_state_that_day(ledger, journal):
    put(ledger, "ticket:1", "2026-11-14T08:00:00Z", state="build")
    put(ledger, "ticket:1", "2026-11-14T09:00:00Z", state="done")
    put(ledger, "ticket:1", "2026-11-14T09:30:00Z", state="done")  # a line more in the end state: not a second passage
    put(ledger, "ticket:2", "2026-11-13T09:00:00Z", state="dropped")  # ended the day before
    put(ledger, "ticket:2", "2026-11-14T09:00:00Z", state="dropped")  # still there: not today's
    put(ledger, "ticket:3", "2026-11-01T09:00:00Z", state="build")
    put(ledger, "ticket:3", "2026-11-14T13:00:00Z", state="dropped")  # from before the window
    digest = journal.digest("*", days=2)
    assert [(e.owner, e.end) for e in day(digest, "2026-11-14").ended] == [("ticket:1", "success"), ("ticket:3", "failure")]
    assert [(e.owner, e.end) for e in day(digest, "2026-11-13").ended] == [("ticket:2", "failure")]


def test_the_waits_its_readers_say_are_passed_as_they_are_and_counted_on_the_day_they_began(ledger, journal, tickets):
    put(ledger, "ticket:1", "2026-11-14T08:00:00Z", state="build")
    put(ledger, "ticket:2", "2026-11-13T08:00:00Z", state="build")
    tickets.said = [
        Wait(owner="ticket:1", start="2026-11-14T08:30:00Z", end="2026-11-14T10:40:00Z", open=False, what=["Validation"]),
        Wait(owner="ticket:1", start="2026-11-14T12:00:00Z", end="2026-11-14T12:10:00Z", open=False, what=["Verdict"]),
        Wait(owner="ticket:2", start="2026-11-13T09:00:00Z", end=NOW, open=True, what=["Une question ?"]),
    ]
    digest = journal.digest("*", days=2)
    today, yesterday = day(digest, "2026-11-14"), day(digest, "2026-11-13")
    assert (today.waits, today.longest) == (2, 7800)  # 2 h 10
    assert (yesterday.waits, yesterday.longest) == (1, 30 * 3600)  # still open: measured to now
    owner = next(o for o in digest.owners if o.owner == "ticket:1")
    assert [(w.start, w.end, w.open, w.what) for w in owner.waits] == [
        ("2026-11-14T08:30:00Z", "2026-11-14T10:40:00Z", False, ["Validation"]),
        ("2026-11-14T12:00:00Z", "2026-11-14T12:10:00Z", False, ["Verdict"]),
    ]
    assert [(w.owner, w.owner_name, w.since, w.what) for w in digest.waiting_now] == [
        ("ticket:2", "Ticket 2", "2026-11-13T09:00:00Z", ["Une question ?"])
    ]


def test_the_readers_are_asked_the_owners_of_their_kind_and_the_window(ledger, journal, tickets):
    journal.digest("*", days=2)
    assert tickets.asked == [(ALL, "2026-11-13T00:00:00Z", "2026-11-15T00:00:00Z")]
    tickets.asked.clear()
    journal.digest("ticket:7", days=1)
    assert tickets.asked == [(["ticket:7"], "2026-11-14T00:00:00Z", "2026-11-15T00:00:00Z")]


def test_a_reader_is_told_the_owners_of_its_kind_with_a_line_in_the_window_which_the_digest_has_read(ledger, journal, tickets):
    put(ledger, "ticket:1", "2026-11-14T09:00:00Z")
    put(ledger, "ticket:2", "2026-11-12T09:00:00Z")  # before the window
    put(ledger, "ticket:3", "2026-11-13T09:00:00Z")
    put(ledger, "shelf:a", "2026-11-14T10:00:00Z")  # not its kind
    journal.digest("*", days=2)
    journal.digest("ticket:3", days=2)
    assert tickets.moved == [["ticket:1", "ticket:3"], ["ticket:3"]]


def test_an_owner_that_waits_with_no_line_in_the_window_is_named_from_its_last_line(ledger, journal, tickets):
    put(ledger, "ticket:5", "2026-10-01T08:00:00Z", state="build")
    tickets.said = [Wait(owner="ticket:5", start="2026-10-02T08:00:00Z", end=NOW, open=True, what=["Go"])]
    digest = journal.digest("*", days=1)
    assert [(w.owner, w.owner_name) for w in digest.waiting_now] == [("ticket:5", "Ticket 5")]
    assert [o.owner for o in digest.owners] == ["ticket:5"]
    assert day(digest, "2026-11-14").waits == 0  # it began long before


def test_a_reader_with_no_waits_leaves_none(ledger, journal):
    put(ledger, "shelf:a", "2026-11-14T08:00:00Z")
    digest = journal.digest("shelf:a", days=1)
    assert (digest.waiting_now, day(digest, "2026-11-14").waits, day(digest, "2026-11-14").longest) == ([], 0, 0)
    assert digest.owners == []  # a line that moves, judges and ends nothing, and no wait, cites no owner


def test_a_scope_no_reader_reads_is_refused(journal):
    with pytest.raises(DomainError) as e:
        journal.digest("nothing:1")
    assert e.value.code == "SCOPE"


def test_the_owners_are_those_a_day_or_a_wait_cites_and_each_carries_its_waits(ledger, journal, tickets):
    put(ledger, "ticket:1", "2026-11-14T08:00:00Z", state="todo")  # moved: cited
    put(ledger, "ticket:2", "2026-11-14T08:00:00Z")  # a line only: not cited
    put(ledger, "ticket:3", "2026-11-14T09:00:00Z")  # a line only, but waited on: cited
    wait = Wait(owner="ticket:3", start="2026-11-14T09:30:00Z", end=NOW, open=False, what=["Go"])
    tickets.said = [wait]
    digest = journal.digest("*", days=1)
    assert {o.owner: o.waits for o in digest.owners} == {"ticket:1": [], "ticket:3": [wait]}
    assert "course" not in digest.owners[0].model_dump()
