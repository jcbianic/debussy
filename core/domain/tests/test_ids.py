"""The module Ids, through its interface (ADR 0076): an id is emitted by the system, in one format, and written to the registry as it
is born; a draw that meets an id already taken (in the registry or among those to avoid) is drawn again; a registry adopts the ids a
caller says it holds. The kinds are made up (`thing`, `other`): the module reads neither."""

import re

import pytest

from debussy.ids import Ids, is_issued
from debussy.schema import open_ledger

# The format (ADR 0076, D4): six characters of Crockford's base32, in lower case, the first a letter.
LETTERS, SYMBOLS = "abcdefghjkmnpqrstvwxyz", "0123456789abcdefghjkmnpqrstvwxyz"
FORMAT = re.compile(rf"[{LETTERS}][{SYMBOLS}]{{5}}")


@pytest.fixture
def ledger():
    return open_ledger(":memory:")


def forced(*drawn):
    """A draw that gives these ids in turn."""
    it = iter(drawn)
    return lambda: next(it)


def test_an_id_emitted_is_six_characters_of_crockfords_base32_the_first_a_letter(ledger):
    ids = {Ids(ledger).emit("thing") for _ in range(500)}
    assert all(len(i) == 6 and i[0] in LETTERS and set(i[1:]) <= set(SYMBOLS) for i in ids)
    assert all(FORMAT.fullmatch(i) and is_issued(i) for i in ids)
    assert len(ids) == 500  # drawn at random, none twice


def test_the_format_tells_an_id_from_a_word_a_number_or_a_longer_one():
    assert is_issued("k7m2qx") and is_issued("a00000") and is_issued("zzzzzz")
    for not_one in ("", "k7m2q", "k7m2qxx", "7k2mqx", "k7m2qi", "k7m2ql", "k7m2qo", "k7m2qu", "K7m2qx", "livraison", "123456"):
        assert not is_issued(not_one), not_one
    assert is_issued("agents")  # a word may be of the format: what a draw must avoid is the caller's to name (`avoid`)


def test_an_id_emitted_is_in_the_registry_from_its_birth(ledger):
    ids = Ids(ledger)
    one = ids.emit("thing")
    assert is_issued(one) and ids.known(one, "thing")
    assert not ids.known(one, "other")  # an id of another kind is not found: no more than an unknown one
    assert not ids.known("k7m2qx", "thing")


def test_two_ids_emitted_are_two(ledger):
    ids = Ids(ledger)
    assert len({ids.emit("thing") for _ in range(50)}) == 50


def test_a_draw_that_meets_an_id_taken_is_drawn_again(ledger):
    ids = Ids(ledger, draw=forced("k7m2qx", "k7m2qx", "m2k7qx"))
    assert ids.emit("thing") == "k7m2qx"
    assert ids.emit("other") == "m2k7qx"  # taken, whatever the kind: an id is one for the whole registry


def test_a_draw_avoids_the_ids_the_caller_names(ledger):
    ids = Ids(ledger, draw=forced("k7m2qx", "m2k7qx"))
    assert ids.emit("thing", avoid={"k7m2qx"}) == "m2k7qx"
    assert not ids.known("k7m2qx", "thing")  # what is avoided is not inscribed


def test_a_registry_that_gives_nothing_new_is_a_mistake_not_a_loop(ledger):
    ids = Ids(ledger, draw=lambda: "k7m2qx")
    ids.emit("thing")
    with pytest.raises(RuntimeError, match="k7m2qx"):
        ids.emit("thing")


def test_an_emission_inside_the_callers_transaction_is_kept_or_lost_with_it(ledger):
    ids = Ids(ledger, draw=forced("k7m2qx"))
    with pytest.raises(KeyError), ledger.lock, ledger.transaction():
        ids.emit("thing")
        raise KeyError
    assert not ids.known("k7m2qx", "thing")


def test_a_registry_adopts_the_ids_a_caller_holds_whatever_their_form_and_adopting_twice_changes_nothing(ledger):
    ids = Ids(ledger)
    ids.adopt(["ravel", "self"], "thing")
    ids.adopt(["ravel"], "thing")
    assert ids.known("ravel", "thing") and ids.known("self", "thing") and not ids.known("ravel", "other")
    assert ledger.db.execute("SELECT COUNT(*) FROM ids").fetchone()[0] == 2


def test_an_id_adopted_under_one_kind_is_not_taken_by_another(ledger):
    ids = Ids(ledger)
    ids.adopt(["ravel"], "thing")
    with pytest.raises(ValueError, match="ravel"):
        ids.adopt(["ravel"], "other")


def test_the_emissions_of_one_instance_never_meet_on_the_ledger(ledger):
    ids = Ids(ledger)
    emitted = [ids.emit("thing") for _ in range(200)]
    assert len(set(emitted)) == 200 and all(re.fullmatch(FORMAT, i) for i in emitted)
    assert sorted(i for (i,) in ledger.db.execute("SELECT id FROM ids")) == sorted(emitted)
    assert all(row["kind"] == "thing" and row["at"] for row in ledger.db.execute("SELECT * FROM ids"))


@pytest.mark.proves("322:C4")
def test_an_id_admitted_is_never_emitted(ledger):
    ids = Ids(ledger, draw=forced("k7m2qx", "m2k7qx"))
    assert ids.admits("k7m2qx", "thing")  # a file carries it: inscribed now
    assert ids.emit("thing") == "m2k7qx"  # the draw met it first and went on
    assert ids.known("k7m2qx", "thing")


def test_a_word_is_not_admitted_and_nothing_is_inscribed(ledger):
    ids = Ids(ledger)
    assert not ids.admits("ravel", "thing") and not ids.admits("k7m2q", "thing")
    assert ledger.db.execute("SELECT count(*) FROM ids").fetchone()[0] == 0


def test_an_id_held_for_another_kind_is_not_admitted(ledger):
    ids = Ids(ledger)
    ids.adopt(["k7m2qx"], "other")
    assert not ids.admits("k7m2qx", "thing") and ids.admits("k7m2qx", "other")
    assert not ids.known("k7m2qx", "thing")


def test_admits_inscribes_inside_the_caller_s_transaction(ledger):
    ids = Ids(ledger)
    with pytest.raises(RuntimeError), ledger.transaction():
        assert ids.admits("k7m2qx", "thing")
        raise RuntimeError("the caller's transaction goes back")
    assert not ids.known("k7m2qx", "thing")  # inscribed with it, gone with it
    assert ids.admits("k7m2qx", "thing") and ids.known("k7m2qx", "thing")
