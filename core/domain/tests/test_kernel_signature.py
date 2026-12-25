"""The signature a gesture's commit carries (card 677): who wrote each file it touches."""

from debussy.kernel.caller import DIRECTOR, Caller, director, engine
from debussy.kernel.signature import signed, signers, unsigned

session = Caller("session", "s-1")


def test_a_message_is_signed_one_line_a_file_after_a_blank_line():
    said = signed("board edit x", Caller("session", "s-1"), ["boards/x.toml", "agents/a.toml"])
    assert said == "board edit x\n\nDebussy-By: session:s-1 boards/x.toml\nDebussy-By: session:s-1 agents/a.toml"


def test_each_caller_is_written_with_its_kind():
    for caller, key in ((DIRECTOR, "director"), (director("alice"), "director:alice"), (engine("sweep"), "engine:sweep")):
        assert signed("x", caller, ["f"]) == f"x\n\nDebussy-By: {key} f"


def test_the_signers_of_a_file_are_read_back_and_those_of_another_file_are_not():
    said = signed("board edit x", session, ["boards/x.toml"]) + "\n" + signed("", DIRECTOR, ["boards/y.toml"]).strip()
    assert signers(said, "boards/x.toml") == [session]
    assert signers(said, "boards/y.toml") == [DIRECTOR]


def test_signers_reads_a_line_a_squash_wrapped_and_each_author_once_in_order():
    said = "* a\n\nDebussy-By: session:abc\nboards/x.toml\n\n* b\n\nDebussy-By: director:alice boards/x.toml\nDebussy-By: session:abc boards/x.toml"
    assert signers(said, "boards/x.toml") == [Caller("session", "abc"), Caller("director", "alice")]


def test_signers_ignores_a_kind_of_author_it_does_not_know():
    assert signers("Debussy-By: robot:1 boards/x.toml", "boards/x.toml") == []


def test_unsigned_drops_the_signatures_and_githubs_additions():
    said = "a subject\n\nwhy\n\n---------\n\nCo-authored-by: A <a@b>\n" + signed("", DIRECTOR, ["boards/x.toml"]).strip()
    assert unsigned(said) == "a subject\n\nwhy"
