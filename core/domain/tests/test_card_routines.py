"""A board's routines at work (ADR 0041): the pass opens a card when the interval has elapsed and the conditions hold, never two of one
routine at once, never catching up, nothing while Debussy is paused or the routine switched off; the Director runs one by hand. Through
the interface, on an in-memory ledger and a clock a test sets (`world.at`)."""

import pytest

from debussy.board import GroupIssues, SetCapacity, SetPause
from debussy.card import Arm, Change, NewCard, RoutineRun
from debussy.card.store import CardStore
from debussy.git import Issue
from debussy.kernel.caller import Caller, director
from debussy.kernel.errors import DomainError, Kind, refused
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger

HYGIENE = """
[board]
name = "Hygiène"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "todo"

[[states]]
id = "done"
end = "success"

[[routines]]
id = "architecture"
label = "Hygiène d'architecture"
every = "30m"
title = "Hygiène d'architecture"
brief = "Cherche la dette."
[routines.when]
quota = "ok"
places = 1
"""


ARMING = """
[board]
name = "Armement"

[[types]]
id = "feature"

[[types]]
id = "armement"
handler = "arming-agent"

[[states]]
id = "todo"

[[states]]
id = "done"
end = "success"

[[routines]]
id = "arm"
every = "1h"
type = "armement"
title = "Armer une issue"
[routines.when]
empty = true
quota = "ok"
"""


def at(minute, hour=10):
    return f"2026-11-10T{hour:02d}:{minute:02d}:00Z"


@pytest.fixture
def hyg(world):
    world.define("hyg", HYGIENE)
    world.at = at(0)
    return world


def opened(w):
    return w.boards.sweep().opened


def state(w, id="architecture"):
    return next(r for r in w.boards.routines.on_board("hyg").routines if r.routine.id == id)


def finish(w, card):
    w.cards.set(str(card), Change.to_state("done"))


def test_the_pass_opens_the_card_of_a_routine_that_never_ran_and_the_card_keeps_its_routine(hyg):
    (id,) = opened(hyg)
    c = hyg.cards.get(str(id))
    assert (c.card.title, c.card.brief, c.card.board, c.card.state, c.card.type, c.card.routine) == (
        "Hygiène d'architecture",
        "Cherche la dette.",
        "hyg",
        "todo",
        "work",
        "architecture",
    )
    assert c.card.requester == "engine:routine"
    created = c.journal[0]
    assert (created.kind, created.actor, created.text) == ("created", "engine:routine", "née de la routine architecture")
    assert hyg.cards.get(str(hyg.cards.create(NewCard(title="À la main", board="hyg")).id)).card.routine == ""


def test_the_card_of_a_routine_is_an_ordinary_card_its_handler_started_on_its_brief(hyg):
    (id,) = opened(hyg)
    assert hyg.cards.get(str(id)).activity.word == "running"


def test_the_pass_repeated_opens_one_card(hyg):
    assert len(opened(hyg)) == 1
    assert opened(hyg) == [] and opened(hyg) == []
    assert hyg.cards.list().total == 1


def test_a_routine_waits_its_interval_and_its_card_to_be_done_and_opens_the_next_then(hyg):
    (first,) = opened(hyg)
    hyg.at = at(29)
    assert opened(hyg) == [] and state(hyg).held == "running"  # in flight, and the interval has not elapsed
    hyg.at = at(31)
    assert opened(hyg) == [] and state(hyg).held == "running" and state(hyg).card == first  # elapsed, still in flight
    finish(hyg, first)
    (second,) = opened(hyg)
    assert second == first + 1 and state(hyg).card == second


def test_a_card_done_before_the_interval_does_not_open_the_next_until_it_has_elapsed(hyg):
    (first,) = opened(hyg)
    finish(hyg, first)
    hyg.at = at(29)
    assert opened(hyg) == []
    s = state(hyg)
    assert (s.held, s.last_at, s.next_at) == ("waiting", at(0), at(30))
    assert s.why == f"prochaine à {at(30)}"
    hyg.at = at(30)
    assert len(opened(hyg)) == 1


def test_a_machine_off_all_night_opens_one_card_at_its_hour_and_the_interval_counts_from_it(hyg):
    (first,) = opened(hyg)
    finish(hyg, first)
    hyg.at = at(0, 18)  # eight hours of silence: sixteen intervals missed
    (second,) = opened(hyg)
    assert hyg.cards.list().total == 2
    finish(hyg, second)
    hyg.at = at(20, 18)
    assert opened(hyg) == []
    hyg.at = at(30, 18)
    assert len(opened(hyg)) == 1


@pytest.mark.parametrize(("level", "opens"), [("neutral", True), ("ok", True), ("warn", False), ("bad", False)])
def test_a_routine_that_asks_the_quota_waits_for_it(hyg, level, opens):
    hyg.quota = level
    s = state(hyg)
    assert (s.held, s.why) == (("", "") if opens else ("quota", "le quota dépasse « ok »"))
    assert bool(opened(hyg)) is opens
    hyg.quota = "ok"
    hyg.at = at(1)  # the quota writes nothing to the ledger: the pass comes back to it by its age (ADR 0087, D7)
    assert len(opened(hyg)) == (0 if opens else 1)


def test_a_routine_that_asks_places_waits_for_the_boards_capacity(hyg):
    hyg.boards.pace.set_capacity("hyg", SetCapacity(value=1))
    (busy,) = [hyg.cards.create(NewCard(title="Une autre carte", board="hyg")).id]
    assert opened(hyg) == []
    s = state(hyg)
    assert (s.held, s.why) == ("places", "il faut 1 place libre, il en reste 0")
    finish(hyg, busy)
    assert len(opened(hyg)) == 1


def test_the_places_a_routine_asks_count_the_cards_that_wait_in_line_too(hyg):
    hyg.boards.pace.set_capacity("hyg", SetCapacity(value=1))
    hyg.cards.create(NewCard(title="Occupe la place", board="hyg"))
    hyg.cards.create(NewCard(title="Attend", board="hyg"))
    assert opened(hyg) == [] and state(hyg).held == "places"


def test_a_board_without_a_limit_has_always_a_place_to_give(hyg):
    hyg.cards.create(NewCard(title="Une autre carte", board="hyg"))
    assert len(opened(hyg)) == 1


def test_nothing_opens_while_debussy_is_paused_and_the_routine_is_due_when_it_is_resumed(hyg):
    hyg.paused = True
    assert opened(hyg) == [] and state(hyg).held == "paused"
    hyg.paused = False
    hyg.at = at(1)  # resuming writes nothing to the ledger: the pass comes back to it by its age (ADR 0087, D7)
    assert len(opened(hyg)) == 1


def test_nothing_opens_while_the_board_is_paused_and_the_routine_goes_on_when_it_is_resumed(hyg):
    hyg.boards.pace.set_pause("hyg", SetPause(paused=True))
    assert opened(hyg) == []
    s = state(hyg)
    assert (s.held, s.why) == ("paused", "le board est en pause")
    hyg.boards.pace.set_pause("hyg", SetPause(paused=False))
    assert len(opened(hyg)) == 1


def test_a_routine_switched_off_opens_nothing_until_it_is_switched_on_again(hyg):
    s = hyg.boards.routines.switch("hyg", "architecture", False)
    assert (s.on, s.held, s.why) == (False, "off", "coupée par director")
    assert opened(hyg) == [] and state(hyg).on is False
    assert hyg.boards.routines.switch("hyg", "architecture", False).on is False
    assert hyg.boards.routines.switch("hyg", "architecture", True).on is True
    assert len(opened(hyg)) == 1


def test_the_switch_is_kept_by_the_ledger_for_each_routine_of_each_board(hyg):
    hyg.define("autre", HYGIENE)
    hyg.boards.routines.switch("hyg", "architecture", False)
    other = next(r for r in hyg.boards.routines.on_board("autre").routines if r.routine.id == "architecture")
    assert other.on is True


def test_the_director_runs_a_routine_now_whatever_holds_it_back_and_is_the_author_of_its_card(hyg):
    (first,) = opened(hyg)
    hyg.quota = "bad"
    hyg.paused = True
    hyg.boards.routines.switch("hyg", "architecture", False)
    card = hyg.cards.create(RoutineRun("hyg", "architecture"))
    assert (card.id, card.routine, card.requester) == (first + 1, "architecture", "director")
    journal = hyg.cards.get(str(card.id)).journal[0]
    assert (journal.actor, journal.text) == ("director", "née de la routine architecture")
    assert state(hyg).card == card.id


def test_the_card_of_a_routine_a_named_director_runs_is_born_shared(hyg):
    card = hyg.cards.create(RoutineRun("hyg", "architecture"), director("alice"))
    assert (hyg.cards.get(str(card.id)).card.director, card.routine) == ("", "architecture")


def test_running_a_routine_that_is_not_declared_is_refused(hyg):
    with pytest.raises(DomainError) as e:
        hyg.cards.create(RoutineRun("hyg", "nowhere"))
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "ROUTINE")
    with pytest.raises(DomainError) as e:
        hyg.boards.routines.switch("hyg", "nowhere", False)
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "ROUTINE")
    with pytest.raises(DomainError) as e:
        hyg.boards.routines.on_board("nowhere")
    assert e.value.kind is Kind.NOT_FOUND


def test_a_routines_state_says_what_it_declares_and_when_it_ran_last(hyg):
    s = state(hyg)
    assert (s.routine.every, s.routine.quota, s.routine.places, s.on, s.held, s.last_at, s.next_at, s.card) == (
        30,
        "ok",
        1,
        True,
        "",
        "",
        "",
        0,
    )
    (id,) = opened(hyg)
    s = state(hyg)
    assert (s.card, s.last_at, s.next_at, s.held) == (id, at(0), at(30), "running")


def test_an_archived_card_is_no_longer_in_flight_but_the_interval_still_counts_from_it(hyg):
    (first,) = opened(hyg)
    hyg.cards.set(str(first), Change.archived())
    assert opened(hyg) == [] and state(hyg).held == "waiting"
    hyg.at = at(30)
    assert len(opened(hyg)) == 1


def test_two_routines_of_one_board_that_ask_the_last_place_do_not_both_open(hyg):
    twice = HYGIENE + '\n[[routines]]\nid = "second"\nevery = "30m"\ntitle = "Une autre"\n[routines.when]\nplaces = 1\n'
    hyg.define("deux", twice)
    hyg.boards.pace.set_capacity("deux", SetCapacity(value=1))
    opened(hyg)
    assert hyg.cards.list(board="deux").total == 1
    assert {r.routine.id: r.held for r in hyg.boards.routines.on_board("deux").routines} == {"architecture": "running", "second": "places"}


def test_a_failing_routine_does_not_stop_the_pass(hyg, monkeypatch):
    def refuse(*args, **kwargs):
        raise refused("X", "non")

    monkeypatch.setattr(hyg.cards._creation, "_add", refuse)
    assert hyg.boards.sweep().opened == []


def test_a_board_that_no_longer_reads_opens_nothing_and_the_others_go_on(hyg):
    hyg.define("autre", HYGIENE)
    hyg.outdate("hyg", "[[nope")
    assert len(opened(hyg)) == 1
    assert hyg.cards.list(board="autre").total == 1


def test_the_boards_pass_reports_what_its_routines_opened_and_cards_pass_what_it_started(hyg):
    assert hyg.boards.sweep().model_dump() == {"opened": [1]}
    assert hyg.cards.sweep().model_dump() == {"started": []}


def test_a_ledger_from_before_routines_keeps_its_cards_and_they_have_none(tmp_path):
    path = tmp_path / "old.sqlite"
    old = Ledger(path, MIGRATIONS[:26], migrate=True)
    with old.lock, old.transaction():
        old.db.execute("INSERT INTO cards (title, created_at, updated_at, requester_kind) VALUES ('Avant', 't', 't', 'director')")
    old.db.close()
    card = CardStore(open_ledger(path, migrate=True)).card(1)
    assert card is not None and (card.title, card.routine) == ("Avant", "")


def test_a_routine_switched_off_before_the_migration_still_is(tmp_path):
    path = tmp_path / "old.sqlite"
    old = Ledger(path, MIGRATIONS[:67], migrate=True)
    with old.lock, old.transaction():
        old.db.execute("INSERT INTO card_routine_off (board, routine, since) VALUES ('hyg', 'architecture', '2026-11-01T08:00:00Z')")
    old.db.close()
    ledger = open_ledger(path, migrate=True)
    assert [tuple(r) for r in ledger.db.execute("SELECT board, routine, since FROM board_routine_switch")] == [
        ("hyg", "architecture", "2026-11-01T08:00:00Z")
    ]
    tables = {r[0] for r in ledger.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "card_off" not in tables and "card_routine_off" not in tables  # card_off itself went with the stewards' switches


@pytest.fixture
def arming(world):
    world.define("arm", ARMING)
    world.at = at(0)
    return world


def arm_state(w):
    return next(r for r in w.boards.routines.on_board("arm").routines if r.routine.id == "arm")


def feature(w):
    return w.cards.create(NewCard(title="Une issue armée", board="arm", type="feature")).id


@pytest.mark.parametrize("how", ["rest", "aside"])
def test_a_routine_that_asks_an_empty_board_waits_while_one_card_lives_on_it(arming, how):
    card = feature(arming)  # at `todo`: no handler, so it holds no place, as a card that waits for a verdict
    if how == "aside":
        arming.cards.set(str(card), Change.aside())
    arming.at = at(0, hour=11)
    assert opened(arming) == []
    s = arm_state(arming)
    assert (s.held, s.why) == ("nonempty", "le board compte 1 carte ni finie ni archivée")


def test_the_empty_board_is_asked_before_the_quota_and_says_how_many_cards_live(arming):
    feature(arming)
    feature(arming)
    arming.quota = "bad"
    s = arm_state(arming)
    assert (s.held, s.why) == ("nonempty", "le board compte 2 cartes ni finies ni archivées")


def test_a_routine_that_asks_an_empty_board_opens_its_card_once_every_card_is_done_or_archived(arming):
    done, gone = feature(arming), feature(arming)
    arming.cards.set(str(done), Change.to_state("done"))
    arming.cards.set(str(gone), Change.archived())
    (card,) = opened(arming)
    c = arming.cards.get(str(card))
    assert (c.card.type, c.card.routine) == ("armement", "arm")
    assert c.journal[0].actor == "engine:routine"


def test_a_routine_that_asks_an_empty_board_is_quiet_while_its_card_or_the_card_it_armed_lives(arming):
    (first,) = opened(arming)
    arming.at = at(0, hour=12)
    assert opened(arming) == [] and arm_state(arming).held == "running"  # its own card lives on the board: it is not empty
    armed = feature(arming)  # stands for the card the agent armed: the condition reads the cards, not where they come from
    arming.cards.set(str(first), Change.to_state("done"))
    arming.at = at(0, hour=14)
    assert opened(arming) == [] and arm_state(arming).held == "nonempty"
    arming.cards.set(str(armed), Change.to_state("done"))
    assert len(opened(arming)) == 1


def test_a_hidden_board_still_runs(hyg):
    hyg.boards.hide("hyg", True, director("alice"))  # a Director's sidebar, not the board's life
    assert hyg.boards.pace.paused("hyg") is False
    assert "hyg" in [w.id for w in hyg.boards.working()]
    assert len(opened(hyg)) == 1


def run(w, board="hyg"):
    return w.cards.create(RoutineRun(board, "architecture")).id


@pytest.mark.proves("470:C8")
def test_the_cards_of_a_routine_are_listed_newest_first_archived_ones_too_and_counted_whole(hyg):
    hyg.define("autre", HYGIENE)
    oldest, middle, newest = run(hyg), run(hyg), run(hyg)
    hyg.cards.create(NewCard(title="À la main", board="hyg"))
    run(hyg, "autre")
    hyg.cards.set(str(oldest), Change.archived())
    page = hyg.cards.list(board="hyg", routine="architecture", archived=None, limit=2)
    assert ([c.id for c in page.cards], page.total) == ([newest, middle], 3)
    whole = hyg.cards.list(board="hyg", routine="architecture")
    assert ([c.id for c in whole.cards], whole.total) == ([newest, middle], 2)


@pytest.mark.proves("470:C8")
def test_the_cards_of_a_routine_are_asked_of_a_board(hyg):
    with pytest.raises(DomainError) as refusal:
        hyg.cards.list(routine="architecture")
    assert (refusal.value.kind, refusal.value.code) == (Kind.INVALID, "BOARD")


@pytest.mark.proves("470:C8")
def test_a_routine_no_longer_declared_still_lists_its_cards(hyg):
    card = run(hyg)
    hyg.define("hyg", HYGIENE.split("[[routines]]")[0])
    assert [c.id for c in hyg.cards.list(board="hyg", routine="architecture").cards] == [card]


BOUNDED = """
[board]
name = "Relance"

[[types]]
id = "feature"

[[types]]
id = "armement"
handler = "arming-agent"

[[states]]
id = "todo"

[[states]]
id = "done"
end = "success"

[[routines]]
id = "relance"
every = "1h"
type = "armement"
title = "Armer une issue"
arms = { group = "framed", type = "feature" }
[routines.when]
quota = "ok"
places = 1
"""


def bound(w, text="[routines]\nlive = 20\n"):
    (w.folder.parent / "debussy.toml").write_text(text)


@pytest.fixture
def relance(world):
    world.define("rel", BOUNDED)
    world.boards.issue_groups.set("rel", GroupIssues(id="framed", labels=["framed"], assignee=""))
    world.boards.routines.switch("rel", "relance", True)  # one that arms is born off
    bound(world)
    world.at = at(0)
    return world


def relance_state(w):
    (s,) = w.boards.routines.on_board("rel").routines
    return s


def fill(w, n):
    return [w.cards.create(NewCard(title=f"Carte {i}", board="rel", type="feature")).id for i in range(n)]


def checks(s):
    return {c.id: (c.held, c.have, c.need) for c in s.checks}


def test_a_routine_that_arms_opens_at_19_live_cards_and_is_held_at_20_with_the_count(relance):
    fill(relance, 19)
    assert relance_state(relance).held == ""
    fill(relance, 1)
    s = relance_state(relance)
    assert (s.held, s.why) == ("live", "20 / 20 cartes vivantes")
    assert checks(s)["live"] == (True, 20, 20)
    assert opened(relance) == []


def test_the_pass_opens_it_at_19(relance):
    fill(relance, 19)
    assert len(opened(relance)) == 1


def test_neither_its_own_cards_nor_a_finished_card_count_and_a_sub_card_does(relance):
    first, second = (relance.cards.create(RoutineRun("rel", "relance")).id for _ in range(2))
    finish(relance, second)
    done, parent = fill(relance, 2)
    finish(relance, done)
    relance.cards.create(NewCard(title="Sous-carte", board="rel", type="feature", parent=parent))
    s = relance_state(relance)
    assert relance.cards.get(str(first)).card.archived_at is None
    assert checks(s)["live"] == (False, 2, 20)


def test_without_a_bound_a_routine_that_arms_opens_nothing_on_its_own_but_runs_when_asked(relance):
    bound(relance, "")
    s = relance_state(relance)
    assert s.held == "live" and "[routines] live" in s.why
    assert opened(relance) == []
    assert relance.cards.create(RoutineRun("rel", "relance")).routine == "relance"


def test_a_bound_changed_in_the_file_holds_at_the_next_pass(relance):
    fill(relance, 2)
    bound(relance, "[routines]\nlive = 2\n")
    assert opened(relance) == [] and relance_state(relance).held == "live"
    bound(relance, "[routines]\nlive = 3\n")
    relance.at = at(1)  # the file writes nothing to the ledger: the pass comes back to it by its age (ADR 0087, D7)
    assert len(opened(relance)) == 1


def test_run_now_passes_the_bound(relance):
    fill(relance, 20)
    assert relance.cards.create(RoutineRun("rel", "relance")).routine == "relance"


def test_a_routine_whose_group_the_board_does_not_hold_is_held_and_names_it(relance):
    relance.boards.issue_groups.remove("rel", "framed")
    s = relance_state(relance)
    assert (s.held, s.why) == ("group", "le board n'a pas de groupe d'issues « framed »")
    assert opened(relance) == []


def test_a_routine_that_arms_nothing_ignores_the_bound(hyg):
    bound(hyg, "[routines]\nlive = 1\n")
    hyg.cards.create(NewCard(title="Une autre carte", board="hyg"))
    assert len(opened(hyg)) == 1


def test_every_condition_is_said_at_a_read_even_when_another_holds_the_routine(relance):
    relance.boards.pace.set_capacity("rel", SetCapacity(value=3))
    relance.boards.routines.switch("rel", "relance", False)
    relance.quota = "bad"
    s = relance_state(relance)
    assert s.held == "off"
    assert checks(s) == {"live": (False, 0, 20), "places": (False, 3, 1), "quota": (True, None, None)}


def test_the_pass_does_not_ask_the_quota_of_a_routine_the_bound_holds(relance, monkeypatch):
    asked: list[str] = []
    monkeypatch.setattr(relance.boards.routines, "_quota", asked.append)
    fill(relance, 20)
    assert opened(relance) == [] and asked == []


PICKING = HYGIENE.replace('brief = "Cherche la dette."', 'brief = "Cherche la dette."\narms = { group = "framed", type = "work" }')


def test_the_card_a_routine_armed_is_not_the_routine_s_last_card_and_counts_among_the_live_ones(hyg):
    hyg.define("hyg", PICKING)
    hyg.boards.routines.switch("hyg", "architecture", True)  # one that arms is born off
    hyg.boards.issue_groups.set("hyg", GroupIssues(id="framed", assignee=""))
    hyg.on_github["acme/produit"] = [Issue(12, "Marquée")]
    bound(hyg, "[routines]\nlive = 1\n")
    (chooser,) = opened(hyg)
    session = Caller("session", hyg.cards.get(str(chooser)).handler.id)
    hyg.cards.create(Arm(board="hyg", issue=12, why="La seule."), session)
    finish(hyg, chooser)
    hyg.at = at(31)
    s = state(hyg)
    assert (s.card, s.held, s.why) == (chooser, "live", "1 / 1 cartes vivantes")
    bound(hyg, "[routines]\nlive = 2\n")
    (second,) = opened(hyg)  # the card it armed still works, and the routine opens again
    assert state(hyg).card == second


def test_a_session_neither_switches_on_nor_runs_a_routine_that_arms_and_may_switch_it_off(hyg):
    hyg.define("hyg", PICKING)
    session = Caller("session", "id-0001")
    assert hyg.boards.routines.switch("hyg", "architecture", False, session).on is False
    for act in (
        lambda: hyg.boards.routines.switch("hyg", "architecture", True, session),
        lambda: hyg.cards.create(RoutineRun("hyg", "architecture"), session),
    ):
        with pytest.raises(DomainError) as e:
            act()
        assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR")
    assert hyg.boards.routines.switch("hyg", "architecture", True, director("alice")).on is True
