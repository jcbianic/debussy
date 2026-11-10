"""`Lanes` through its interface, on an in-memory ledger shared with the other bricks: open, get (ADR 0024, D2, D6, D7)."""

import pytest

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.lane import NewLane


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
