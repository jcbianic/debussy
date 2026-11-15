"""A lane's orchestrator and its pass (ADR 0024, D4, D5): an agent the lane owns, started by the first message it is told and by nothing
else; the pass tells it, in one message, what its cards and the lanes landing in it did, for the states its type wakes it for. The core
says facts only: what happens in a lane is its instance's. Through `Lanes`, on a FakeAgent."""

import pytest

from conftest import LANE_BOARD
from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.lane import NewLane

BOARD = (
    LANE_BOARD.format(name="flux")
    .replace('[[states]]\nid = "building"\n', '[[states]]\nid = "building"\n[[states]]\nid = "fixing"\n[[states]]\nid = "integrated"\n', 1)
    .replace('id = "release"\nlabel = "Release"\n', 'id = "release"\nlabel = "Release"\nwake = ["integrated"]\norchestrator = "chef"\n', 1)
    .replace('id = "feature"\nlabel = "Feature"\n', 'id = "feature"\nlabel = "Feature"\norchestrator = "chef"\n', 1)
    + """
[[lanes.types]]
id = "vrac"
label = "Vrac"
[agents.chef]
function = "lane-master"
instructions = "Tu fais avancer ta lane."
"""
)


@pytest.fixture
def flux(world):
    world.define("flux", BOARD)
    return world


def lane(w, id="1.8.0", **kw):
    return w.lanes.open(NewLane(id=id, board="flux", title=f"La lane {id}", **kw), DIRECTOR)


def card(w, title="Un tableau"):
    return w.cards.create(NewCard(title=title, board="flux"), DIRECTOR).id


def orchestrator(w, id="1.8.0"):
    return w.assignments.owned(f"lane:{id}").assignment()


def said(w, id="1.8.0"):
    """What the lane's orchestrator was told, in order: the first message's text, then each one after."""
    return [m.body for m in w.sessions.get(f"lane-{id}").messages]


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


# ---- the first message starts it, nothing else does


def test_a_lane_has_no_orchestrator_until_it_is_told_something(flux):
    lane(flux)
    a = card(flux)
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    flux.cards.set_state(str(a), "integrated")
    flux.debussy.sweep()
    flux.lanes.archive("1.8.0", DIRECTOR, "finie")
    assert orchestrator(flux) is None  # parked cards, the pass, an archiving: none of them costs a session


def test_the_first_message_starts_the_orchestrator_on_what_its_board_and_its_lane_say(flux):
    lane(flux, brief="Tout ce qui part en juin")
    a = card(flux, "Le tableau")
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    told = flux.lanes.tell("1.8.0", "Prépare le scope", DIRECTOR)
    assert told.outcome == "started" and told.name == "lane-1.8.0"
    o = orchestrator(flux)
    assert (o.role, o.owner) == ("chef", "lane:1.8.0")  # the agent its type's post draws (ADR 0042)
    first = said(flux)[0]
    assert "Prépare le scope" in first and "Tout ce qui part en juin" in first
    assert f"{a} « Le tableau »" in first and "`release/1.8.0`" in first and "le tronc" in first
    assert "`debussy lane show --id 1.8.0`" in first and "lane state" not in first and "Les commandes" not in first  # its template's
    assert "`scope`" in first and "`integrated`" in first  # the board's own cycle and states, as it declares them


def test_a_second_message_goes_to_the_same_session(flux):
    lane(flux)
    flux.lanes.tell("1.8.0", "Un", DIRECTOR)
    told = flux.lanes.tell("1.8.0", "Deux", DIRECTOR)
    assert told.outcome in ("queued", "resumed") and said(flux)[-1] == "Deux"


def test_the_first_message_says_only_what_the_core_guarantees(flux):
    """Who merges, when, on what validation: the instance's instructions say it, never the core."""
    lane(flux)
    flux.lanes.tell("1.8.0", "Bonjour", DIRECTOR)
    first = said(flux)[0].lower()
    assert not any(w in first for w in ("fusionne", "merge", "valide", "qui fusionne"))


def test_opening_a_lane_with_a_first_message_starts_its_orchestrator(flux):
    lane(flux, message="Prépare le scope")
    assert said(flux)[0].endswith("Prépare le scope") or "Prépare le scope" in said(flux)[0]


def test_a_type_without_an_orchestrator_takes_no_message(flux):
    refused = refusal(lambda: lane(flux, type="vrac", message="Bonjour"))
    assert (refused.kind, refused.code) == (Kind.NOT_FOUND, "NO_ORCHESTRATOR")
    assert flux.lanes.list(board="flux").lanes == []  # nothing was opened
    lane(flux, type="vrac")
    assert refusal(lambda: flux.lanes.tell("1.8.0", "Bonjour", DIRECTOR)).code == "NO_ORCHESTRATOR"


def test_a_blank_message_is_refused(flux):
    lane(flux)
    assert refusal(lambda: flux.lanes.tell("1.8.0", "  ", DIRECTOR)).code == "TEXT"
    assert orchestrator(flux) is None


# ---- the pass


def started(w, id="1.8.0", **kw):
    lane(w, id, **kw)
    w.lanes.tell(id, "Bonjour", DIRECTOR)
    return id


def test_a_card_that_enters_a_state_the_type_wakes_it_for_is_told(flux):
    started(flux)
    a = card(flux, "Le tableau")
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    n = len(said(flux))
    flux.cards.set_state(str(a), "integrated")
    assert flux.lanes.sweep().told == ["1.8.0"]
    assert said(flux)[n:] == [said(flux)[-1]] and f"La carte {a} « Le tableau » est entrée dans l'état `integrated`" in said(flux)[-1]
    assert flux.lanes.sweep().told == [] and len(said(flux)) == n + 1  # settled: not told again


def test_a_state_the_type_does_not_wake_it_for_does_not_wake_it_and_is_not_told_later(flux):
    started(flux)
    a, b = card(flux), card(flux)
    flux.lanes.join("1.8.0", [a, b], DIRECTOR)
    n = len(said(flux))
    flux.cards.set_state(str(a), "fixing")
    assert flux.lanes.sweep().told == [] and len(said(flux)) == n
    flux.cards.set_state(str(b), "integrated")  # b wakes it, a's earlier state is not news
    flux.lanes.sweep()
    assert f"La carte {b}" in said(flux)[-1] and f"La carte {a}" not in said(flux)[-1]


def test_a_type_without_wake_is_woken_by_every_state(flux):
    started(flux, "tableau", type="feature")
    a = card(flux)
    flux.lanes.join("tableau", [a], DIRECTOR)
    flux.cards.set_state(str(a), "fixing")
    assert flux.lanes.sweep().told == ["tableau"]


def test_what_several_cards_did_in_one_pass_is_one_message(flux):
    started(flux)
    a, b = card(flux), card(flux)
    flux.lanes.join("1.8.0", [a, b], DIRECTOR)
    n = len(said(flux))
    flux.cards.set_state(str(a), "integrated")
    flux.cards.set_state(str(b), "integrated")
    flux.lanes.sweep()
    assert len(said(flux)) == n + 1 and f"La carte {a}" in said(flux)[-1] and f"La carte {b}" in said(flux)[-1]


def test_an_archived_card_is_told_once(flux):
    started(flux)
    a = card(flux)
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    flux.cards.archive(str(a), DIRECTOR, "abandonnée")
    assert flux.lanes.sweep().told == ["1.8.0"] and f"La carte {a}" in said(flux)[-1] and "archivée" in said(flux)[-1]
    assert flux.lanes.sweep().told == []


def test_a_lane_landing_in_it_is_told_when_it_changes_state_or_is_archived(flux):
    started(flux)
    lane(flux, "tableau", type="feature", destination="1.8.0")
    assert flux.lanes.sweep().told == []  # born there: not news
    flux.lanes.set_state("tableau", "building", DIRECTOR)
    assert flux.lanes.sweep().told == ["1.8.0"]
    assert "La lane tableau « La lane tableau », qui atterrit dans la tienne, est entrée dans l'état `building`" in said(flux)[-1]
    flux.lanes.archive("tableau", DIRECTOR, "abandonnée")
    assert flux.lanes.sweep().told == ["1.8.0"] and "est archivée" in said(flux)[-1]
    assert flux.lanes.sweep().told == []


def test_a_feature_that_wakes_its_release(flux):
    started(flux)  # the release
    lane(flux, "tableau", type="feature", destination="1.8.0")
    flux.lanes.set_state("tableau", "building", DIRECTOR)
    flux.lanes.set_state("tableau", "ready", DIRECTOR)
    assert flux.lanes.sweep().told == ["1.8.0"] and "`ready`" in said(flux)[-1]


def test_the_pass_settles_a_lane_with_no_orchestrator_and_its_first_message_says_the_states(flux):
    lane(flux)
    a = card(flux, "Le tableau")
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    flux.cards.set_state(str(a), "integrated")
    assert flux.lanes.sweep().told == []
    flux.lanes.tell("1.8.0", "Bonjour", DIRECTOR)
    assert f"{a} « Le tableau », état `integrated`" in said(flux)[0]
    n = len(said(flux))
    flux.lanes.sweep()
    assert len(said(flux)) == n  # what was settled is not told as news


def test_under_the_pause_the_pass_wakes_nobody_and_writes_nothing(flux):
    started(flux)
    a = card(flux)
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    flux.cards.set_state(str(a), "integrated")
    n, trail = len(said(flux)), flux.sessions.trail("lane-1.8.0")
    flux.paused = True
    assert flux.lanes.sweep().told == []
    assert len(said(flux)) == n and flux.sessions.trail("lane-1.8.0") == trail  # no `refused` line either
    flux.paused = False
    assert flux.lanes.sweep().told == ["1.8.0"]  # told, once the pause is lifted


def test_a_message_refused_is_told_again_by_the_next_pass(flux, monkeypatch):
    started(flux)
    a = card(flux)
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    flux.cards.set_state(str(a), "integrated")
    tell = flux.assignments.tell

    def refuse(*args, **kw):
        raise DomainError(Kind.REFUSED, "BUSY", "occupé")

    monkeypatch.setattr(flux.assignments, "tell", refuse)
    assert flux.lanes.sweep().told == []
    monkeypatch.setattr(flux.assignments, "tell", tell)
    assert flux.lanes.sweep().told == ["1.8.0"] and f"La carte {a}" in said(flux)[-1]


def test_a_board_that_no_longer_reads_stops_nothing(flux):
    started(flux)
    a = card(flux)
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    flux.cards.set_state(str(a), "integrated")
    flux.outdate("flux", "[board\n")  # adopted under a grammar Debussy no longer reads
    assert flux.lanes.sweep().told == []  # no error out of the pass; the lane waits for its board


def test_the_lanes_pass_is_the_last_of_the_engines(flux):
    assert list(flux.debussy.sweep())[-1] == "lanes"


# ---- the other wake-ups


def test_a_card_that_joins_or_leaves_is_told_to_the_orchestrator_with_its_state(flux):
    started(flux)
    a = card(flux, "Le tableau")
    flux.cards.set_state(str(a), "fixing")
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    assert f"La carte {a} « Le tableau » (état `fixing`) entre dans ta lane 1.8.0" in said(flux)[-1]
    assert flux.lanes.sweep().told == []  # the joining told its state: settled
    flux.lanes.leave("1.8.0", [a], DIRECTOR)
    assert f"La carte {a} « Le tableau » sort de ta lane 1.8.0" in said(flux)[-1]


def test_a_card_that_moves_between_lanes_tells_both_orchestrators(flux):
    started(flux)
    started(flux, "1.9.0")
    a = card(flux, "Le tableau")
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    flux.lanes.join("1.9.0", [a], DIRECTOR, move=True)
    assert "Elle quitte la lane 1.8.0" in said(flux, "1.9.0")[-1]
    assert "entre dans ta lane 1.9.0" in said(flux, "1.9.0")[-1]


def test_the_director_archiving_a_lane_tells_its_orchestrator_once(flux):
    started(flux)
    n = len(said(flux))
    flux.lanes.archive("1.8.0", DIRECTOR, "livrée")
    assert len(said(flux)) == n + 1 and "archivé ta lane 1.8.0 : livrée" in said(flux)[-1]
    flux.lanes.archive("1.8.0", DIRECTOR, "livrée")
    assert len(said(flux)) == n + 1


def test_an_archived_lane_is_not_swept(flux):
    started(flux)
    a = card(flux)
    flux.lanes.join("1.8.0", [a], DIRECTOR)
    flux.lanes.archive("1.8.0", DIRECTOR, "finie")
    flux.cards.set_state(str(a), "integrated")
    n = len(said(flux))
    assert flux.lanes.sweep().told == [] and len(said(flux)) == n


def test_a_first_message_that_cannot_be_told_leaves_the_lane_open_and_says_so(flux, monkeypatch):
    def refuse(*args, **kw):
        raise DomainError(Kind.REFUSED, "BUSY", "occupé")

    monkeypatch.setattr(flux.assignments, "tell", refuse)
    refused = refusal(lambda: lane(flux, message="Bonjour"))
    assert (refused.kind, refused.code) == (Kind.REFUSED, "TELL") and "est ouverte" in refused.why and "occupé" in refused.why
    assert [x.id for x in flux.lanes.list(board="flux").lanes] == ["1.8.0"]


# ---- what the lane shows: its orchestrator, its sessions, its activity


def test_a_lane_with_no_orchestrator_shows_none_and_the_activity_of_a_lane_nobody_works_on(flux):
    lane(flux)
    d = flux.lanes.get("1.8.0")
    assert d.orchestrator is None and d.sessions == []
    assert (d.activity.word, d.activity.orchestrator, d.activity.active, d.activity.cost_usd) == ("unstarted", "", 0, 0.0)
    lane(flux, "vrac", type="vrac")
    assert flux.lanes.get("vrac").activity.word == "manual"  # its type gives it no orchestrator: it advances by hand


def test_a_lane_shows_its_orchestrator_its_sessions_and_what_it_is_doing(flux):
    lane(flux)
    flux.lanes.tell("1.8.0", "Bonjour", DIRECTOR)
    d = flux.lanes.get("1.8.0")
    assert d.orchestrator is not None and d.orchestrator.name == "lane-1.8.0"
    assert [s.name for s in d.sessions] == ["lane-1.8.0"]
    assert (d.activity.orchestrator, d.activity.orchestrator_name) == (d.orchestrator.id, "lane-1.8.0")
    assert d.activity.word in ("queued", "running")
    flux.lanes.archive("1.8.0", DIRECTOR)
    assert flux.lanes.get("1.8.0").orchestrator is not None  # archived, its orchestrator and its sessions stay on its page


def test_a_session_the_lane_owns_directly_is_one_of_its_sessions(flux):
    from debussy.session import Start, Tell

    lane(flux)
    flux.sessions.tell(Tell(name="aide", text="x", start=Start(owner="lane:1.8.0")))
    assert [s.name for s in flux.lanes.get("1.8.0").sessions] == ["aide"]


def test_progress_is_a_line_of_the_journal_and_the_last_one_is_shown(flux):
    lane(flux)
    line = flux.lanes.progress("1.8.0", "  Le scope est posé ", DIRECTOR)
    assert (line.kind, line.text, line.actor) == ("progress", "Le scope est posé", "director")
    flux.lanes.progress("1.8.0", "Les cartes avancent", DIRECTOR)
    a = flux.lanes.get("1.8.0").activity
    assert a.progress == "Les cartes avancent" and a.progress_at


def test_progress_is_one_line_never_empty_and_refused_on_an_archived_lane(flux):
    lane(flux)
    assert refusal(lambda: flux.lanes.progress("1.8.0", "  ", DIRECTOR)).kind == Kind.INVALID
    assert refusal(lambda: flux.lanes.progress("1.8.0", "a\nb", DIRECTOR)).kind == Kind.INVALID
    flux.lanes.archive("1.8.0", DIRECTOR)
    assert refusal(lambda: flux.lanes.progress("1.8.0", "Encore", DIRECTOR)).code == "ARCHIVED"


def test_a_card_put_aside_without_an_orchestrator_is_refused_the_lanes_message_with_the_reason_and_the_join_stands(flux):
    lane(flux)
    a = card(flux)
    flux.cards.pause(str(a))
    [told] = flux.lanes.join("1.8.0", [a], DIRECTOR).told
    assert (told.card, told.outcome) == (a, "") and "en pause" in told.why  # nothing to keep it for, said; the join is not undone


def test_files_go_to_the_lanes_orchestrator_and_a_message_may_be_only_files(flux):
    from debussy.session import Attachment

    lane(flux)
    told = flux.lanes.tell("1.8.0", "", DIRECTOR, [Attachment(name="n.txt", data=b"notes")])
    [view] = flux.sessions.get(told.session).messages[-1].files
    assert flux.sessions.attachment(told.session, view.name).read_bytes() == b"notes"
    again = flux.lanes.tell("1.8.0", "suite", DIRECTOR, [Attachment(name="m.txt", data=b"x")])
    assert [f.name.endswith("m.txt") for f in flux.sessions.get(again.session).messages[-1].files] == [True]
