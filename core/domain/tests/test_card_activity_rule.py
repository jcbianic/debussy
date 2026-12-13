"""The rule of a card's activity (`journal.activity`, card 234): pure, handed what the reader gathered (`ActivityFacts`), with no ledger."""

from dataclasses import dataclass
from typing import Any

from debussy.board import grammar
from debussy.card import journal as j
from debussy.card import timeline as tl
from debussy.card.model import CardEntry, Job
from debussy.cycle import Cycles, Post, Watch
from debussy.journal import Entry
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.clock import shifted

NOW = "2026-11-28T10:00:00Z"
THEN = "2026-11-28T09:00:00Z"

BOARD = """
[board]
name = "Livraison"

[[types]]
id = "change"
label = "Changement"
handler = "builder"

[[types.artifacts]]
id = "diff"
label = "Le changement"

[[types.artifacts]]
id = "link"
label = "Un lien"

[[states]]
id = "todo"

[[states]]
id = "doing"
start = true
from = ["todo"]

[[states]]
id = "done"
from = ["doing"]

[[columns]]
id = "all"
states = ["todo", "doing", "done"]
"""
CYCLES = Cycles.of(grammar.parse(BOARD).cards)
WATCHED = Cycles.of(grammar.parse(BOARD).cards, watch=Watch(Post("task", "gardien"), 1, 5))  # stalled after a minute


@dataclass(frozen=True)
class Seat:
    """A session as the rule reads one (`Lent`)."""

    id: str = "s1"
    name: str = "card-1.1"
    label: str = "Session 1"
    owner: str = "assignment:a"
    role: str = "builder"
    status: str = "running"
    started_at: str = THEN
    ended_at: str | None = None
    pending: int = 0
    pending_since: str = ""
    tree_active: int = 0
    tree_pending: int = 0
    tree_cost_usd: float = 0.0
    failure: str = ""
    cut_at: str = ""


def card(**kw) -> CardEntry:
    return CardEntry(**{"title": "T", "created_at": THEN, "id": 1, "board": "b", "state": "doing", "state_at": THEN, **kw})


def deposit(place: int, type: str = "diff") -> Entry:
    return Entry("card:1", THEN, DIRECTOR, "artifact", id=place, data={"type": type})


@dataclass(frozen=True)
class Held:
    """What a deposit holds, as the rule reads it: a type and an address (`Artifact.deposit`)."""

    type: str
    url: str
    interactive: bool = False
    questions: tuple[Any, ...] = ()
    nodes: tuple[Any, ...] = ()


@dataclass(frozen=True)
class Row:
    deposit: Held


def link(url: str, type: str = "link") -> Any:
    return Row(Held(type, url))


def read(journal: Any = (), held: Any = None, **kw: Any) -> j.ActivityFacts:
    held = held or {}
    found = j.facts("doing", journal, held, "")
    base = {
        "journal": list(journal),
        "held": held,
        "facts": found,
        "awaited": [],
        "asked": [],
        "said": None,
        "owned": [],
        "handler": None,
        "below": [],
        "agent": "",
        "agent_names": {},
        "jobs": [],
        "cost": 0.0,
        "missed": [],
        "turn": 0,
        "queued_paused": False,
        "aside": None,
        "spoke": "",
        "kept": "",
        "told": None,
        "stage": "",
    }
    return j.ActivityFacts(**{**base, **kw})


def test_a_card_on_no_board_shows_an_empty_activity():
    a = j.activity(card(board=""), read(), None, NOW)
    assert (a.word, a.handler, a.handler_name, a.deposited, a.at_work, a.jobs, a.kept_by, a.failure) == (
        "manual",
        "",
        "",
        [],
        [],
        [],
        "",
        "",
    )
    assert (a.active, a.turn, a.paused, a.cost_usd, a.progress) == (0, 0, False, 0.0, "")


def test_a_rank_makes_a_card_queued_and_says_its_turn():
    a = j.activity(card(), read(turn=2), CYCLES, NOW)
    assert (a.word, a.turn) == ("queued", 2)


def test_a_state_s_pause_makes_a_card_paused():
    assert j.activity(card(), read(queued_paused=True), CYCLES, NOW).paused is True


def test_a_card_put_aside_says_since_when_and_why():
    a = j.activity(card(), read(aside=(THEN, "attendre")), CYCLES, NOW)
    assert (a.paused_since, a.paused_reason) == (THEN, "attendre")


def test_the_task_steward_keeps_a_stalled_card_only_once_told_of_its_stop():
    seat = Seat(status="failed", ended_at=THEN)
    told = j.activity(card(), read(owned=[seat], handler=seat, kept="gardien", told=("doing", "1", THEN)), WATCHED, NOW)
    untold = j.activity(card(), read(owned=[seat], handler=seat, kept="gardien"), WATCHED, NOW)
    assert (told.stalled, told.kept_by, untold.kept_by) == (True, "gardien", "")


def test_a_card_handed_to_a_stage_steward_says_which():
    a = j.activity(card(), read(stage="steward-b.doing"), CYCLES, NOW)
    assert (a.word, a.kept_by) == ("handed", "steward-b.doing")


def test_deposits_are_counted_by_type_and_a_link_once_by_address():
    journal = [deposit(1), deposit(2), deposit(3, "link"), deposit(4, "link")]
    held = {3: link("https://x.io/a"), 4: link("https://x.io/a")}
    counts = {x.id: x.count for x in j.activity(card(), read(journal, held), CYCLES, NOW).deposited}
    assert counts == {"diff": 2, "link": 1}


ASKING = (
    BOARD.replace(
        '[[states]]\nid = "done"',
        '[[states]]\nid = "review"\nfrom = ["doing"]\ndemandable = ["diff", "link", "shots"]\n\n[[states]]\nid = "done"',
    )
    .replace('from = ["doing"]\n\n[[columns]]', 'from = ["review"]\n\n[[columns]]')
    .replace('states = ["todo", "doing", "done"]', 'states = ["todo", "doing", "review", "done"]')
    .replace('[[states]]\nid = "todo"', '[[types.artifacts]]\nid = "shots"\nlabel = "Les captures"\n\n[[states]]\nid = "todo"', 1)
)
ASKS = Cycles.of(grammar.parse(ASKING).cards)


def demand(place: int, required: str = "", optional: str = "") -> Entry:
    return Entry("card:1", THEN, DIRECTOR, "demand", id=place, data={"for": "review", "required": required, "optional": optional})


def shown(journal: Any) -> list[tuple[str, int, str]]:
    return [(x.id, x.count, x.asked) for x in j.activity(card(), read(journal), ASKS, NOW).deposited]


def test_only_the_types_deposited_are_shown_the_others_stay_out():
    assert shown([deposit(1, "link")]) == [("link", 1, "")]  # criterion 1
    assert shown([]) == []  # criterion 3


def test_deposits_and_pending_demands_come_in_the_order_the_type_declares_them():
    got = shown([deposit(1, "link"), deposit(2, "diff"), demand(3, required="shots")])
    assert got == [("diff", 1, ""), ("link", 1, ""), ("shots", 0, "required")]  # criterion 6


def test_a_demand_alone_shows_its_type_and_a_deposit_after_it_makes_it_an_ordinary_one():
    assert shown([demand(1, optional="shots")]) == [("shots", 0, "optional")]
    assert shown([demand(1, required="shots"), deposit(2, "shots")]) == [("shots", 1, "")]
    assert shown([deposit(1, "shots"), demand(2, required="shots")]) == [("shots", 1, "required")]


def test_a_card_that_is_archived_shows_no_pending_demand():
    got = j.activity(card(archived_at=THEN), read([demand(1, required="shots")]), ASKS, NOW).deposited
    assert got == []


def test_jobs_come_in_order_and_a_long_wait_is_dated_from_the_request():
    jobs = [Job(2, "s1", "make", "2026-11-28T09:30:00Z", place=1), Job(1, "s1", "pytest", THEN, started=THEN)]
    got = j.activity(card(), read(jobs=jobs), CYCLES, NOW).jobs
    assert [(x.id, x.running) for x in got] == [(1, True), (2, False)]
    assert got[1].long_at == shifted("2026-11-28T09:30:00Z", tl.LONG_WAIT_S)
    assert got[0].requested_at == THEN


def test_a_failure_is_told_only_when_the_card_is_failed():
    seat = Seat(status="failed", failure="boom", ended_at=THEN)
    failed = j.activity(card(), read(owned=[seat], handler=seat), CYCLES, NOW)
    working = Seat(failure="old")
    fine = j.activity(card(), read(owned=[working], handler=working), CYCLES, NOW)
    assert (failed.word, failed.failure) == ("failed", "boom")
    assert fine.failure == ""


def test_agents_at_work_are_named_by_their_names():
    seat = Seat(role="reviewer")
    a = j.activity(card(), read(owned=[seat], handler=Seat(), agent="builder", agent_names={"reviewer": "Relecteur"}), CYCLES, NOW)
    assert [(x.agent, x.agent_name, x.session) for x in a.at_work] == [("reviewer", "Relecteur", "s1")]
    assert a.active == 1
