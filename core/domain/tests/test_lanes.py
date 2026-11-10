"""`Lanes` through its interface, on an in-memory ledger shared with the other bricks: open, get, list, set_state, archive (ADR 0024,
D2, D3, D6, D7)."""

import pytest

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.lane import NewLane
from debussy.session import Start, Tell


def opened(w, id="1.8.0", board="flux", caller=DIRECTOR, **kw):
    return w.lanes.open(NewLane(id=id, board=board, **{"title": f"La lane {id}", **kw}), caller)


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


def kind_of(fn):
    e = refusal(fn)
    return e.kind, e.code


@pytest.fixture
def flux(world):
    return world.add_lane_board("flux")


# ---- open


def test_a_lane_is_born_in_the_first_state_of_its_board_with_its_branch_named_and_its_journal_signed(world, flux):
    lane = opened(world, brief="Les cartes du 1.8.0, en mots.")
    assert (lane.id, lane.board, lane.title, lane.brief) == ("1.8.0", "flux", "La lane 1.8.0", "Les cartes du 1.8.0, en mots.")
    assert (lane.type, lane.state, lane.branch, lane.destination) == ("release", "scope", "release/1.8.0", "")
    detail = world.lanes.get("1.8.0")
    assert [(x.kind, x.actor, x.actor_name, x.text) for x in detail.journal] == [("opened", "director", "director", "La lane 1.8.0")]


def test_the_type_is_the_one_asked_or_the_first_of_its_board_and_names_the_branch(world, flux):
    first = opened(world, "premiere")
    assert (first.type, first.branch) == ("release", "release/premiere")
    feature = opened(world, "tableau", type="feature")
    assert (feature.type, feature.branch) == ("feature", "lane/tableau")  # no prefix declared: `lane`
    assert world.lanes.get("tableau").type.label == "Feature"
    assert kind_of(lambda: opened(world, "autre", type="epic")) == (Kind.INVALID, "TYPE")


def test_a_lane_is_born_at_the_birth_of_its_type_not_always_the_first_state_of_its_board(world, flux):
    world.define("flux", world.folder.joinpath("flux.toml").read_text() + '[[lanes.types]]\nid = "hotfix"\nstates = ["building"]\n')
    assert opened(world, "urgence", type="hotfix").state == "building"  # its path leaves out the board's first state


def test_its_type_and_branch_are_fixed_at_opening_whatever_its_board_declares_later(world, flux):
    opened(world, "1.8.0")
    world.define("flux", world.folder.joinpath("flux.toml").read_text().replace('branch = "release"', 'branch = "livraison"'))
    lane = world.lanes.get("1.8.0").lane
    assert (lane.type, lane.branch) == ("release", "release/1.8.0")
    assert opened(world, "1.9.0").branch == "livraison/1.9.0"


def test_an_id_names_a_branch_and_one_that_could_not_is_refused_with_its_reason(world, flux):
    for good in ["1.8.0", "v1.2_rc-1", "a", "0", "_x", "x" * 40, "a.b.c"]:
        assert opened(world, good).id == good
    for bad in ["1..8", "1.8.", "1.8.0.lock", "lock.lock", "Release", "a b", "-x", ".x", "a/b", "é", "x" * 41, "a@{b", "a:b"]:
        assert kind_of(lambda bad=bad: opened(world, bad)) == (Kind.INVALID, "ID"), bad
    assert "branche" in refusal(lambda: opened(world, "1.8.")).why  # it says why: the id names a branch
    assert "d'abord une minuscule, un chiffre ou _" in refusal(lambda: opened(world, "-x")).why  # and which first character it takes
    assert kind_of(lambda: opened(world, "")) == (Kind.INVALID, "ID")
    assert kind_of(lambda: world.lanes.get("1..8")) == (Kind.NOT_FOUND, "UNKNOWN")  # nothing refused was written
    assert opened(world, "  espace  ").id == "espace"  # the surrounding blanks are not part of the id


def test_an_id_is_taken_once_whatever_the_board(world, flux):
    world.add_lane_board("autre")
    opened(world, "1.8.0")
    assert kind_of(lambda: opened(world, "1.8.0")) == (Kind.REFUSED, "EXISTS")
    assert kind_of(lambda: opened(world, "1.8.0", board="autre")) == (Kind.REFUSED, "EXISTS")


def test_a_lane_needs_a_title_of_one_line(world, flux):
    for title in ["", "  ", "deux\nlignes", "x" * 121]:
        assert kind_of(lambda title=title: opened(world, title=title)) == (Kind.INVALID, "TITLE")


def test_opening_a_lane_is_the_directors_act_a_session_is_refused(world, flux):
    session = Caller("session", "id-0001")
    e = refusal(lambda: opened(world, caller=session))
    assert (e.kind, e.code) == (Kind.REFUSED, "DIRECTOR_ONLY") and "Directeur" in e.why
    assert kind_of(lambda: opened(world, "1..8", caller=session)) == (Kind.REFUSED, "DIRECTOR_ONLY")  # the right comes first
    assert kind_of(lambda: world.lanes.get("1.8.0")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_board_that_declares_no_lane_type_opens_no_lane_and_says_why(world, flux):
    world.add_board("sans", "todo")  # cards only: no `lanes` section
    e = refusal(lambda: opened(world, board="sans"))
    assert (e.kind, e.code) == (Kind.REFUSED, "NO_TYPE") and "type de lane" in e.why and "sans" in e.why
    assert kind_of(lambda: opened(world, board="inconnu")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: opened(world, board="Pas Un Nom")) == (Kind.INVALID, "ID")


# ---- the destination


def test_a_lane_lands_in_the_trunk_unless_it_names_another_lane_of_its_board(world, flux):
    assert opened(world, "1.8.0").destination == ""  # the default branch of its board's repository: Debussy names none
    feature = opened(world, "tableau", type="feature", destination="1.8.0")
    assert (feature.destination, feature.branch) == ("1.8.0", "lane/tableau")


def test_a_destination_is_a_lane_of_the_same_board_whose_own_destination_is_not_a_lane(world, flux):
    world.add_lane_board("autre")
    opened(world, "1.8.0")
    opened(world, "tableau", type="feature", destination="1.8.0")
    assert kind_of(lambda: opened(world, "detail", type="feature", destination="tableau")) == (Kind.REFUSED, "DESTINATION")
    assert "un niveau" in refusal(lambda: opened(world, "detail", type="feature", destination="tableau")).why
    assert kind_of(lambda: opened(world, "x", destination="inconnue")) == (Kind.NOT_FOUND, "DESTINATION")
    assert kind_of(lambda: opened(world, "x", board="autre", destination="1.8.0")) == (Kind.REFUSED, "DESTINATION")  # of another board
    assert kind_of(lambda: opened(world, "x", destination="x")) == (Kind.NOT_FOUND, "DESTINATION")  # not itself: it is not there yet


# ---- get, list


def test_a_lane_is_read_with_its_type_as_its_board_declares_it_and_unknown_ones_are_not_found(world, flux):
    opened(world, "1.8.0")
    d = world.lanes.get("1.8.0")
    assert (d.type.id, d.type.label, d.type.branch) == ("release", "Release", "release") and d.type.birth == "scope"
    assert [kind_of(lambda id=id: world.lanes.get(id)) for id in ["7.7.7", "Pas Une Lane"]] == [(Kind.NOT_FOUND, "UNKNOWN")] * 2


def test_a_lane_is_still_read_when_its_board_no_longer_reads(world, flux):
    opened(world, "1.8.0")
    world.outdate("flux", "[board\n")  # its definition, adopted under a grammar Debussy no longer reads
    d = world.lanes.get("1.8.0")
    assert d.type is None  # the lane's words are shown as it carries them
    assert (d.lane.id, d.lane.type, d.lane.branch) == ("1.8.0", "release", "release/1.8.0")
    assert [x.kind for x in d.journal] == ["opened"]


def test_lanes_are_listed_newest_first_and_narrowed_to_a_board(world, flux):
    world.add_lane_board("autre")
    for id, board in [("1.7.0", "flux"), ("2.0.0", "autre"), ("1.8.0", "flux")]:
        opened(world, id, board=board)
    assert [x.id for x in world.lanes.list().lanes] == ["1.8.0", "2.0.0", "1.7.0"]
    assert [x.id for x in world.lanes.list(board="flux").lanes] == ["1.8.0", "1.7.0"]
    assert world.lanes.list(board="rien").lanes == []


def test_the_listing_of_a_board_offers_what_opening_a_lane_there_takes(world, flux):
    world.add_lane_board("autre")
    opened(world, "1.8.0")
    opened(world, "tableau", type="feature", destination="1.8.0")
    opened(world, "2.0.0", board="autre")
    there = world.lanes.list(board="flux")
    assert [(t.id, t.label) for t in there.types] == [("release", "Release"), ("feature", "Feature")]  # the first is the default
    assert there.destinations == ["1.8.0"]  # not "tableau", which lands in a lane; not "2.0.0", of another board
    for id in there.destinations:  # what is offered is what opening accepts
        assert opened(world, f"sur-{id}", destination=id).destination == id
    assert (world.lanes.list().types, world.lanes.list().destinations) == ([], [])  # every board's lanes: nothing to offer
    assert world.lanes.list(board="rien").types == []


def test_a_board_that_no_longer_reads_still_lists_its_lanes(world, flux):
    opened(world, "1.8.0")
    world.outdate("flux", "[board\n")
    listing = world.lanes.list(board="flux")
    assert [x.id for x in listing.lanes] == ["1.8.0"] and listing.types == [] and listing.destinations == ["1.8.0"]


# ---- the state of a lane, judged by its board

CYCLE = """
[board]
name = "flux"
[[types]]
id = "carte"
[[states]]
id = "building"
[[lanes.states]]
id = "scope"
label = "Scope"
[[lanes.states]]
id = "building"
label = "En construction"
from = ["scope"]
[[lanes.states]]
id = "gated"
label = "Soumise"
from = ["building"]
when = { decision = "go" }
[[lanes.states]]
id = "ready"
label = "Prête"
from = ["building"]
when = { lanes = "landed" }
[[lanes.states]]
id = "landed"
label = "Atterrie"
from = ["ready"]
end = "success"
[[lanes.types]]
id = "release"
label = "Release"
branch = "release"
[[lanes.types.artifacts]]
id = "scope"
label = "Le scope"
[[lanes.types.decisions]]
id = "go"
label = "Go"
on = ["scope"]
by = "director"
options = [{ id = "go", label = "Go", green = true }]
[[lanes.types]]
id = "feature"
label = "Feature"
states = ["scope", "building", "ready", "landed"]
"""


@pytest.fixture
def cycle(world):
    return world.define("flux", CYCLE)


def moved(w, to, id="1.8.0", caller=DIRECTOR):
    return w.lanes.set_state(id, to, caller)


def state_lines(w, id="1.8.0"):
    return [(x.actor, x.text) for x in w.lanes.get(id).journal if x.kind == "state"]


def test_a_lane_moves_to_a_state_its_board_admits_and_the_journal_says_who_and_when(world, cycle):
    opened(world)
    world.at = "2026-11-10T09:30:00Z"
    lane = moved(world, "building")
    assert (lane.state, lane.id) == ("building", "1.8.0")
    assert world.lanes.get("1.8.0").lane.state == "building"
    line = world.lanes.get("1.8.0").journal[-1]
    assert (line.kind, line.text, line.actor, line.actor_name, line.at) == (
        "state",
        "building",
        "director",
        "director",
        "2026-11-10T09:30:00Z",
    )


def test_a_session_moves_a_lane_too_it_is_how_its_orchestrator_makes_it_advance(world, cycle):
    opened(world)
    orch = world.sessions.tell(Tell(name="orch", text="x", start=Start())).session
    assert moved(world, "building", caller=Caller("session", orch)).state == "building"
    line = world.lanes.get("1.8.0").journal[-1]
    assert (line.kind, line.actor, line.actor_name) == ("state", orch, "orch")


def test_a_lane_asked_for_the_state_it_is_at_stays_and_writes_nothing(world, cycle):
    opened(world)
    assert moved(world, "scope").state == "scope"
    assert state_lines(world) == []


def test_the_board_refuses_what_it_does_not_admit_and_says_why_and_nothing_is_written(world, cycle):
    opened(world)
    e = refusal(lambda: moved(world, "ready"))
    assert (e.kind, e.code) == (Kind.REFUSED, "FROM") and "scope" in e.why and "building" in e.why  # whence it may come
    moved(world, "building")
    e = refusal(lambda: moved(world, "gated"))
    assert (e.kind, e.code) == (Kind.REFUSED, "CONDITION") and "décision verte" in e.why  # a lane has no decision yet: the board says so
    assert kind_of(lambda: moved(world, "no-such-state")) == (Kind.INVALID, "STATE")
    assert kind_of(lambda: moved(world, "Pas Un Etat")) == (Kind.INVALID, "STATE")  # its form
    assert world.lanes.get("1.8.0").lane.state == "building" and state_lines(world) == [("director", "building")]


def test_a_lane_follows_the_path_of_its_type(world, cycle):
    opened(world, "tableau", type="feature")
    assert kind_of(lambda: moved(world, "gated", "tableau")) == (Kind.REFUSED, "PATH")  # the feature's path leaves `gated` out
    assert moved(world, "building", "tableau").state == "building"


def test_a_lane_waits_for_the_lanes_that_land_in_it_not_for_the_archived_ones(world, cycle):
    opened(world)
    moved(world, "building")
    opened(world, "tableau", type="feature", destination="1.8.0")
    opened(world, "detail", type="feature", destination="1.8.0")
    e = refusal(lambda: moved(world, "ready"))
    assert (e.kind, e.code) == (Kind.REFUSED, "CONDITION") and "atterrissent" in e.why  # its features have not landed
    for id in ("tableau", "detail"):
        for to in ("building", "ready"):
            moved(world, to, id)
    moved(world, "landed", "tableau")
    assert kind_of(lambda: moved(world, "ready")) == (Kind.REFUSED, "CONDITION")  # `detail` has not
    world.lanes.archive("detail")  # an archived lane no longer counts
    assert moved(world, "ready").state == "ready"


def test_an_archived_lane_no_longer_changes_state(world, cycle):
    opened(world)
    world.lanes.archive("1.8.0", DIRECTOR, "abandonnée")
    e = refusal(lambda: moved(world, "building"))
    assert (e.kind, e.code) == (Kind.REFUSED, "ARCHIVED") and "archivée" in e.why
    assert kind_of(lambda: moved(world, "scope")) == (Kind.REFUSED, "ARCHIVED")  # not even to the state it is at
    assert world.lanes.get("1.8.0").lane.state == "scope"


def test_an_unknown_lane_has_no_state_to_change(world, cycle):
    assert kind_of(lambda: moved(world, "building", "7.7.7")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: moved(world, "building", "Pas Une Lane")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_lane_whose_board_no_longer_reads_does_not_move_and_stays_as_it_is(world, cycle):
    opened(world)
    world.outdate("flux", "[board\n")
    assert kind_of(lambda: moved(world, "building")) == (Kind.REFUSED, "UNREADABLE")  # no board, no judge
    assert world.lanes.get("1.8.0").lane.state == "scope" and state_lines(world) == []


# ---- where a lane can go


def test_a_lane_says_where_it_can_go_each_other_state_with_its_label_and_why_not(world, cycle):
    opened(world)
    there = {m.state: (m.label, m.refused) for m in world.lanes.get("1.8.0").moves}
    assert list(there) == ["building", "gated", "ready", "landed"]  # every state but its own, in the board's order
    assert there["building"] == ("En construction", "")  # admitted: no reason
    assert there["ready"][0] == "Prête" and "scope" in there["ready"][1] and "building" in there["ready"][1]
    moved(world, "building")
    why = {m.state: m.refused for m in world.lanes.get("1.8.0").moves}
    assert list(why) == ["scope", "gated", "ready", "landed"]
    assert (why["scope"], why["ready"]) == ("", "")
    assert "décision verte" in why["gated"] and why["landed"] != ""


def test_what_a_lane_is_offered_is_what_set_state_lets_through(world, cycle):
    opened(world)
    moved(world, "building")
    for m in world.lanes.get("1.8.0").moves:
        if m.refused:
            assert refusal(lambda m=m: moved(world, m.state)).why == m.refused
    ready = next(m for m in world.lanes.get("1.8.0").moves if m.state == "ready")
    assert ready.refused == "" and moved(world, "ready").state == "ready"


def test_an_archived_lane_or_one_whose_board_no_longer_reads_goes_nowhere(world, cycle):
    opened(world, "1.8.0")
    opened(world, "1.9.0")
    world.lanes.archive("1.8.0")
    assert world.lanes.get("1.8.0").moves == []
    world.outdate("flux", "[board\n")
    assert world.lanes.get("1.9.0").moves == []


# ---- archive


def test_the_director_archives_a_lane_with_a_reason_and_the_journal_says_who_when_and_why(world, cycle):
    opened(world)
    world.at = "2026-11-10T09:30:00Z"
    lane = world.lanes.archive("1.8.0", DIRECTOR, "  abandonnée : le scope a changé  ")
    assert lane.archived_at == "2026-11-10T09:30:00Z"
    detail = world.lanes.get("1.8.0")  # still read, archived
    assert detail.lane.archived_at == "2026-11-10T09:30:00Z" and detail.lane.state == "scope"
    line = detail.journal[-1]
    assert (line.kind, line.text, line.actor, line.at) == ("archived", "abandonnée : le scope a changé", "director", "2026-11-10T09:30:00Z")


def test_the_reason_is_not_required(world, cycle):
    opened(world)
    assert world.lanes.archive("1.8.0").archived_at
    assert world.lanes.get("1.8.0").journal[-1].text == ""


def test_archiving_is_the_directors_act_a_session_is_refused_and_nothing_is_written(world, cycle):
    opened(world)
    session = Caller("session", "id-0001")
    e = refusal(lambda: world.lanes.archive("1.8.0", session, "x"))
    assert (e.kind, e.code) == (Kind.REFUSED, "DIRECTOR_ONLY") and "Directeur" in e.why
    assert kind_of(lambda: world.lanes.archive("7.7.7", session)) == (Kind.REFUSED, "DIRECTOR_ONLY")  # the right comes first
    assert world.lanes.get("1.8.0").lane.archived_at is None and [x.kind for x in world.lanes.get("1.8.0").journal] == ["opened"]


def test_archiving_twice_keeps_the_first_archiving(world, cycle):
    opened(world)
    world.at = "2026-11-10T09:30:00Z"
    world.lanes.archive("1.8.0", DIRECTOR, "finie")
    world.at = "2026-11-10T10:00:00Z"
    again = world.lanes.archive("1.8.0", DIRECTOR, "encore")
    assert again.archived_at == "2026-11-10T09:30:00Z"
    assert [(x.kind, x.text) for x in world.lanes.get("1.8.0").journal] == [("opened", "La lane 1.8.0"), ("archived", "finie")]
    assert kind_of(lambda: world.lanes.archive("7.7.7")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_lane_is_archived_even_when_its_board_no_longer_reads(world, cycle):
    opened(world)
    world.outdate("flux", "[board\n")
    assert world.lanes.archive("1.8.0", DIRECTOR, "board perdu").archived_at


# ---- the lists leave the archived lanes out, and an archived lane is no destination


def test_the_lists_leave_the_archived_lanes_out_unless_asked(world, cycle):
    for id in ("1.7.0", "1.8.0", "1.9.0"):
        opened(world, id)
    world.lanes.archive("1.8.0")
    assert [x.id for x in world.lanes.list().lanes] == ["1.9.0", "1.7.0"]
    assert [x.id for x in world.lanes.list(board="flux").lanes] == ["1.9.0", "1.7.0"]
    everything = world.lanes.list(board="flux", include_archived=True)
    assert [(x.id, bool(x.archived_at)) for x in everything.lanes] == [("1.9.0", False), ("1.8.0", True), ("1.7.0", False)]
    assert [x.id for x in world.lanes.list(include_archived=True).lanes] == ["1.9.0", "1.8.0", "1.7.0"]


def test_an_archived_lane_is_no_destination_it_is_neither_offered_nor_accepted(world, cycle):
    opened(world, "1.7.0")
    opened(world, "1.8.0")
    world.lanes.archive("1.8.0")
    for listing in (world.lanes.list(board="flux"), world.lanes.list(board="flux", include_archived=True)):
        assert listing.destinations == ["1.7.0"]  # what is offered, whether or not the archived ones are listed
    e = refusal(lambda: opened(world, "tableau", type="feature", destination="1.8.0"))
    assert (e.kind, e.code) == (Kind.REFUSED, "DESTINATION") and "archivée" in e.why and "1.8.0" in e.why
    assert kind_of(lambda: world.lanes.get("tableau")) == (Kind.NOT_FOUND, "UNKNOWN")  # nothing was opened
    assert opened(world, "tableau", type="feature", destination="1.7.0").destination == "1.7.0"


def test_a_lane_already_landing_in_a_lane_that_is_archived_later_keeps_its_destination(world, cycle):
    opened(world)
    opened(world, "tableau", type="feature", destination="1.8.0")
    world.lanes.archive("1.8.0")
    assert world.lanes.get("tableau").lane.destination == "1.8.0"


# ---- what the board calls the state of a lane


def test_every_view_of_a_lane_says_what_its_board_calls_its_state(world, cycle):
    assert opened(world).state_label == "Scope"
    assert world.lanes.get("1.8.0").lane.state_label == "Scope"
    assert world.lanes.set_state("1.8.0", "building").state_label == "En construction"  # the state it moved to, as its board calls it
    assert world.lanes.set_state("1.8.0", "building").state_label == "En construction"  # and when it stays
    assert world.lanes.get("1.8.0").lane.state_label == "En construction"
    assert [x.state_label for x in world.lanes.list(board="flux").lanes] == ["En construction"]
    assert [x.state_label for x in world.lanes.list().lanes] == ["En construction"]
    assert world.lanes.archive("1.8.0").state_label == "En construction"


def test_the_state_is_shown_by_its_id_while_its_board_no_longer_reads(world, cycle):
    opened(world)
    moved(world, "building")
    world.outdate("flux", "[board\n")
    assert world.lanes.get("1.8.0").lane.state_label == "building"
    assert [x.state_label for x in world.lanes.list(board="flux").lanes] == ["building"]
    assert [x.state_label for x in world.lanes.list().lanes] == ["building"]
    assert world.lanes.set_state("1.8.0", "building").state_label == "building"  # it stays: nothing to judge
    assert world.lanes.archive("1.8.0", DIRECTOR, "board perdu").state_label == "building"


def test_the_lists_read_the_rules_of_each_board_once_whatever_the_lanes(world, cycle, monkeypatch):
    world.define("autre", CYCLE.replace('name = "flux"', 'name = "autre"'))
    for id, board in [("1.7.0", "flux"), ("1.8.0", "flux"), ("2.0.0", "autre"), ("2.1.0", "autre"), ("2.2.0", "autre")]:
        opened(world, id, board=board)
    asked: list[str] = []
    rules = world.boards.rules

    def counting(board):
        asked.append(board)
        return rules(board)

    monkeypatch.setattr(world.boards, "rules", counting)
    assert len(world.lanes.list().lanes) == 5
    assert sorted(asked) == ["autre", "flux"]
    asked.clear()
    assert len(world.lanes.list(board="autre").lanes) == 3
    assert asked == ["autre"]


# ---- a state guarded by what a lane does not hold yet: transitory, to read again with the cards (#268) and the artifacts (#270)

GUARDED = """
[[lanes.states]]
id = "integrated"
label = "Intégrée"
from = ["building"]
when = { cards = "building" }
[[lanes.states]]
id = "briefed"
label = "Cadrée"
from = ["building"]
when = { artifact = "scope" }
"""


def test_a_state_guarded_by_cards_is_admitted_while_the_lane_has_none(world, cycle):
    """`{ cards }` is true when there is nothing to wait for (ADR 0024, D3), and a lane has no card until the cards join it (#268)."""
    world.define("flux", CYCLE + GUARDED)
    opened(world)
    moved(world, "building")
    assert {m.state: m.refused for m in world.lanes.get("1.8.0").moves}["integrated"] == ""
    assert moved(world, "integrated").state == "integrated"


def test_a_state_guarded_by_an_artifact_is_refused_with_the_boards_reason_while_the_lane_has_none(world, cycle):
    """Nothing deposits an artifact on a lane until its artifacts come (#270): the board's reason says what is missing."""
    world.define("flux", CYCLE + GUARDED)
    opened(world)
    moved(world, "building")
    e = refusal(lambda: moved(world, "briefed"))
    assert (e.kind, e.code) == (Kind.REFUSED, "CONDITION") and "un artefact « Le scope »" in e.why
    assert {m.state: m.refused for m in world.lanes.get("1.8.0").moves}["briefed"] == e.why
    assert world.lanes.get("1.8.0").lane.state == "building"
