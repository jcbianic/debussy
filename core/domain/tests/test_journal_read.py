"""The module Journal reads at any scope (ADR 0070, which amends ADR 0062 D1): a page of lines, the lines of every owner a scope reaches
merged in the order of their places, cut by UTC day, read forward from a place to refresh. The module knows its owners only through the
readers it is given; these two are made up (`shelf:a`, `ticket:1`), the first read at `shelf:<ref>` and at `*`, the second at `ticket:<n>`,
at the shelf its tickets sit on and at `*`."""

from typing import ClassVar

import pytest

from debussy.journal import ALL, Entry, Journal, Line
from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.errors import DomainError, Kind, not_found

BOT = Caller("session", "id-0001")
DAY = "2026-11-14"


class Shelves:
    kind = "shelf"

    def owners(self, scope):
        if scope == "*":
            return ALL
        kind, _, ref = scope.partition(":")
        if kind != "shelf":
            return []
        if ref == "none":
            raise not_found("UNKNOWN", "no such shelf")
        return [f"shelf:{ref}"]

    def read(self, entries):
        return [
            Line(
                id=e.id,
                at=e.at,
                actor=e.actor.ref or e.actor.kind,
                actor_name="",
                owner=e.owner,
                owner_name="Shelf",
                kind=e.kind,
                text=e.text,
            )
            for e in entries
        ]


class Tickets:
    kind = "ticket"
    on: ClassVar = {"shelf:a": ["ticket:1", "ticket:2"], "shelf:b": ["ticket:3"]}

    def owners(self, scope):
        if scope == "*":
            return ALL
        if scope.startswith("ticket:"):
            return [scope]
        return self.on.get(scope, [])

    def read(self, entries):
        return [
            Line(
                id=e.id,
                at=e.at,
                actor=e.actor.ref or e.actor.kind,
                actor_name="",
                owner=e.owner,
                owner_name=f"Ticket {e.owner.partition(':')[2]}",
                parent="shelf:a",
                kind=e.kind,
                text=e.text,
                state=e.state,
            )
            for e in entries
        ]


@pytest.fixture
def ledger():
    from debussy.schema import open_ledger

    return open_ledger(":memory:")


@pytest.fixture
def journal(ledger):
    return Journal(ledger, readers=(Shelves(), Tickets()))


def put(ledger, owner, at, text="", actor=DIRECTOR, state="", kind="said"):
    with ledger.lock, ledger.transaction():
        return Journal(ledger).write(Entry(owner, at, actor, kind, text, state=state)).id


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def texts(page):
    return [x.text for x in page.lines]


def test_a_scope_merges_the_lines_of_every_owner_it_reaches_in_the_order_of_their_places(ledger, journal):
    put(ledger, "ticket:1", f"{DAY}T10:00:00Z", "one")
    put(ledger, "shelf:a", f"{DAY}T10:00:01Z", "two")
    put(ledger, "ticket:2", f"{DAY}T10:00:02Z", "three")
    put(ledger, "ticket:3", f"{DAY}T10:00:03Z", "elsewhere")  # a ticket of the other shelf
    put(ledger, "shelf:b", f"{DAY}T10:00:04Z", "the other shelf")
    page = journal.page("shelf:a")
    assert texts(page) == ["one", "two", "three"]
    assert [x.owner for x in page.lines] == ["ticket:1", "shelf:a", "ticket:2"]
    assert (page.day, page.more) == (DAY, False)
    assert texts(journal.page("ticket:3")) == ["elsewhere"]


def test_the_whole_scope_reaches_every_owner_of_the_kinds_that_read_it(ledger, journal):
    put(ledger, "ticket:9", f"{DAY}T10:00:00Z", "a ticket no shelf names")
    put(ledger, "shelf:z", f"{DAY}T10:00:01Z", "a shelf")
    put(ledger, "note:1", f"{DAY}T10:00:02Z", "an owner no reader reads")
    assert texts(journal.page("*")) == ["a ticket no shelf names", "a shelf"]


def test_a_page_is_a_utc_day_and_the_default_one_is_the_last_day_that_has_lines(ledger, journal):
    put(ledger, "ticket:1", "2026-11-13T23:59:59Z", "last second")
    put(ledger, "ticket:1", "2026-11-14T00:00:00Z", "first second")
    put(ledger, "ticket:1", "2026-11-14T23:59:59Z", "end of day")
    page = journal.page("ticket:1")
    assert (texts(page), page.day, page.more) == (["first second", "end of day"], "2026-11-14", True)
    page = journal.page("ticket:1", day="2026-11-13")
    assert (texts(page), page.day, page.more) == (["last second"], "2026-11-13", False)
    page = journal.page("ticket:1", day="2026-11-12")
    assert (texts(page), page.day, page.more) == ([], "2026-11-12", False)


def test_a_day_with_no_line_has_no_older_ones_to_say_when_none_remain_and_says_more_when_some_do(ledger, journal):
    put(ledger, "ticket:1", "2026-11-10T09:00:00Z", "old")
    page = journal.page("ticket:1", day="2026-11-12")
    assert (texts(page), page.more) == ([], True)


def test_an_empty_scope_has_an_empty_page(ledger, journal):
    page = journal.page("ticket:1")
    assert (page.lines, page.more, page.day) == ([], False, "")


def test_before_goes_back_to_the_day_of_the_line_before_a_place_and_skips_the_empty_days(ledger, journal):
    put(ledger, "ticket:1", "2026-11-01T08:00:00Z", "early")
    put(ledger, "ticket:1", "2026-11-01T09:00:00Z", "later")
    put(ledger, "ticket:1", "2026-11-10T09:00:00Z", "today")
    today = journal.page("ticket:1")
    assert (texts(today), today.more) == (["today"], True)
    page = journal.page("ticket:1", before=today.lines[0].id)
    assert (texts(page), page.day, page.more) == (["early", "later"], "2026-11-01", False)
    assert journal.page("ticket:1", before=page.lines[0].id).lines == []


def test_before_cuts_a_day_at_the_place_it_is_given(ledger, journal):
    a = put(ledger, "ticket:1", "2026-11-10T08:00:00Z", "a")
    b = put(ledger, "ticket:1", "2026-11-10T09:00:00Z", "b")
    put(ledger, "ticket:1", "2026-11-10T10:00:00Z", "c")
    page = journal.page("ticket:1", before=b + 1)
    assert (texts(page), page.day) == (["a", "b"], "2026-11-10")
    assert texts(journal.page("ticket:1", before=b)) == ["a"]
    assert journal.page("ticket:1", before=a).lines == []


def test_a_page_holds_at_most_500_lines_and_before_continues_a_day_of_more(ledger, journal):
    with ledger.lock, ledger.transaction():
        w = Journal(ledger)
        for i in range(520):
            w.write(Entry("ticket:1", f"{DAY}T10:{i // 60:02d}:{i % 60:02d}Z", DIRECTOR, "said", str(i)))
    page = journal.page("ticket:1")
    assert (len(page.lines), page.more, page.day, page.lines[0].text, page.lines[-1].text) == (500, True, DAY, "20", "519")
    rest = journal.page("ticket:1", before=page.lines[0].id)
    assert (texts(rest), rest.day, rest.more) == ([str(i) for i in range(20)], DAY, False)


def test_after_gives_the_lines_written_since_a_place_and_each_only_once(ledger, journal):
    first = put(ledger, "ticket:1", "2026-11-09T10:00:00Z", "yesterday")
    seen = put(ledger, "ticket:1", f"{DAY}T10:00:00Z", "seen")
    page = journal.page("ticket:1", after=seen)
    assert (page.lines, page.more, page.day) == ([], False, "")  # nothing new
    put(ledger, "shelf:a", f"{DAY}T10:00:01Z", "new")
    put(ledger, "ticket:3", f"{DAY}T10:00:02Z", "of another scope")
    page = journal.page("shelf:a", after=seen)
    assert (texts(page), page.day) == (["new"], "")
    assert journal.page("shelf:a", after=page.lines[-1].id).lines == []
    assert texts(journal.page("ticket:1", after=first)) == ["seen"]  # across days: it is the places that count


def test_after_holds_at_most_500_lines_from_the_place_on(ledger, journal):
    with ledger.lock, ledger.transaction():
        w = Journal(ledger)
        for i in range(510):
            w.write(Entry("ticket:1", f"{DAY}T10:00:00Z", DIRECTOR, "said", str(i)))
    page = journal.page("ticket:1", after=1)
    assert (len(page.lines), page.more, page.lines[0].text) == (500, True, "1")
    rest = journal.page("ticket:1", after=page.lines[-1].id)
    assert (texts(rest), rest.more) == ([str(i) for i in range(501, 510)], False)


def test_the_actor_and_the_state_keep_the_lines_that_match_and_the_days_with_none_are_skipped(ledger, journal):
    put(ledger, "ticket:1", "2026-11-01T10:00:00Z", "mine", DIRECTOR, "open")
    put(ledger, "ticket:1", "2026-11-05T10:00:00Z", "his", BOT, "open")
    put(ledger, "ticket:1", "2026-11-09T10:00:00Z", "mine too", DIRECTOR, "shut")
    page = journal.page("ticket:1", actor="director")
    assert (texts(page), page.day) == (["mine too"], "2026-11-09")
    assert texts(journal.page("ticket:1", actor="director", before=page.lines[0].id)) == ["mine"]
    assert texts(journal.page("ticket:1", actor="id-0001")) == ["his"]
    assert texts(journal.page("ticket:1", state="open", day="2026-11-05")) == ["his"]
    assert texts(journal.page("ticket:1", state="shut")) == ["mine too"]
    assert journal.page("ticket:1", actor="engine").lines == []


def test_a_scope_no_reader_reads_is_refused(ledger):
    assert kind_of(lambda: Journal(ledger).page("ticket:1")) == (Kind.INVALID, "SCOPE")
    only_shelves = Journal(ledger, readers=(Shelves(),))
    assert kind_of(lambda: only_shelves.page("ticket:1")) == (Kind.INVALID, "SCOPE")
    assert kind_of(lambda: only_shelves.page("whatever")) == (Kind.INVALID, "SCOPE")
    assert only_shelves.page("shelf:a").lines == []


def test_an_owner_a_reader_does_not_know_is_not_found(journal):
    assert kind_of(lambda: journal.page("shelf:none")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_one_window_at_a_time_and_a_valid_one(journal):
    assert kind_of(lambda: journal.page("*", day=DAY, after=1)) == (Kind.INVALID, "PAGE")
    assert kind_of(lambda: journal.page("*", before=5, after=1)) == (Kind.INVALID, "PAGE")
    assert kind_of(lambda: journal.page("*", day=DAY, before=5)) == (Kind.INVALID, "PAGE")
    assert kind_of(lambda: journal.page("*", day="yesterday")) == (Kind.INVALID, "PAGE")
    assert kind_of(lambda: journal.page("*", before=-1)) == (Kind.INVALID, "PAGE")
    assert kind_of(lambda: journal.page("*", after=-1)) == (Kind.INVALID, "PAGE")


@pytest.mark.parametrize("actor", ["director:Alice", "director:", "director:a b"])
def test_an_actor_that_is_no_key_is_invalid_not_a_crash(journal, actor):
    assert kind_of(lambda: journal.page("*", actor=actor)) == (Kind.INVALID, "ACTOR")


def test_a_page_of_some_kinds_holds_those_lines_at_the_scope_and_no_other(ledger, journal):
    put(ledger, "ticket:1", f"{DAY}T10:00:00Z", "a said")
    put(ledger, "ticket:1", f"{DAY}T10:00:01Z", "a flag", kind="flag")
    put(ledger, "shelf:a", f"{DAY}T10:00:02Z", "another flag", kind="flag")
    put(ledger, "shelf:b", f"{DAY}T10:00:03Z", "a flag elsewhere", kind="flag")
    put(ledger, "ticket:2", f"{DAY}T10:00:04Z", "a told", kind="told", actor=BOT)
    assert texts(journal.page("shelf:a", kinds=["flag"])) == ["a flag", "another flag"]
    assert texts(journal.page("*", kinds=["flag"])) == ["a flag", "another flag", "a flag elsewhere"]
    assert texts(journal.page("shelf:a", kinds=["flag", "told"])) == ["a flag", "another flag", "a told"]
    assert texts(journal.page("shelf:a", kinds=["flag"], actor=BOT.ref)) == []
    assert texts(journal.page("shelf:a", kinds=[])) == ["a said", "a flag", "another flag", "a told"]


def test_the_default_day_and_the_cursors_of_a_page_are_read_among_the_kinds_asked(ledger, journal):
    put(ledger, "ticket:1", "2026-11-10T10:00:00Z", "an old flag", kind="flag")
    put(ledger, "ticket:1", "2026-11-12T10:00:00Z", "a said", kind="said")
    put(ledger, "ticket:1", "2026-11-14T10:00:00Z", "a flag", kind="flag")
    put(ledger, "ticket:1", "2026-11-14T11:00:00Z", "a said later", kind="said")
    page = journal.page("ticket:1", kinds=["flag"])
    assert (texts(page), page.day, page.more) == (["a flag"], "2026-11-14", True)  # the day of the last flag, not of the last line
    older = journal.page("ticket:1", kinds=["flag"], before=page.lines[0].id)  # the day with no flag is skipped
    assert (texts(older), older.day, older.more) == (["an old flag"], "2026-11-10", False)
    after = journal.page("ticket:1", kinds=["flag"], after=older.lines[0].id)
    assert (texts(after), after.more) == (["a flag"], False)
    assert journal.page("ticket:1", kinds=["nothing"]).lines == []  # no line of these kinds: an empty page
    assert journal.page("ticket:1", kinds=["nothing"]).day == ""


def test_a_long_day_of_one_kind_is_paged_by_its_lines_alone(ledger, journal):
    for n in range(600):
        put(ledger, "ticket:1", f"{DAY}T10:{n // 60:02d}:{n % 60:02d}Z", f"flag {n}", kind="flag")
        put(ledger, "ticket:1", f"{DAY}T10:{n // 60:02d}:{n % 60:02d}Z", f"said {n}")
    first = journal.page("ticket:1", kinds=["flag"])
    assert len(first.lines) == 500 and first.more and {x.kind for x in first.lines} == {"flag"}
    rest = journal.page("ticket:1", kinds=["flag"], before=first.lines[0].id)
    assert len(rest.lines) == 100 and not rest.more and {x.kind for x in rest.lines} == {"flag"}
    news = journal.page("ticket:1", kinds=["flag"], after=first.lines[-100].id)
    assert len(news.lines) == 99 and not news.more and {x.kind for x in news.lines} == {"flag"}


def test_a_kind_that_is_not_one_word_is_refused(ledger, journal):
    for bad in ("Flag", "two words", "", "1x", "a;b"):
        assert kind_of(lambda bad=bad: journal.page("*", kinds=["flag", bad])) == (Kind.INVALID, "KIND")
    assert journal.page("*", kinds=["a-kind_2"]).lines == []  # one word of the grammar is read, whether or not a line has it


def test_a_signed_line_makes_the_round_trip_and_the_director_filter_reads_every_director(ledger, journal):
    alice = director("alice")
    put(ledger, "ticket:1", "2026-11-05T10:00:00Z", "hers", alice, "open")
    put(ledger, "ticket:1", "2026-11-05T11:00:00Z", "anonymous", DIRECTOR, "open")
    put(ledger, "ticket:1", "2026-11-05T12:00:00Z", "his", director("bob"), "open")
    put(ledger, "ticket:1", "2026-11-05T13:00:00Z", "bot", BOT, "open")
    assert texts(journal.page("ticket:1", actor="director")) == ["hers", "anonymous", "his"]
    assert texts(journal.page("ticket:1", actor="director:alice")) == ["hers"]
    assert [e.actor for e in Journal(ledger).of_each(["ticket:1"], actor=DIRECTOR)["ticket:1"]] == [alice, DIRECTOR, director("bob")]
