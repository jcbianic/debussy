"""The signature a gesture's commit carries (card 677): who wrote each file it touches."""

from debussy.kernel.caller import DIRECTOR, Caller, director, engine
from debussy.kernel.signature import signed


def test_a_message_is_signed_one_line_a_file_after_a_blank_line():
    said = signed("board edit x", Caller("session", "s-1"), ["boards/x.toml", "agents/a.toml"])
    assert said == "board edit x\n\nDebussy-By: session:s-1 boards/x.toml\nDebussy-By: session:s-1 agents/a.toml"


def test_each_caller_is_written_with_its_kind():
    for caller, key in ((DIRECTOR, "director"), (director("alice"), "director:alice"), (engine("sweep"), "engine:sweep")):
        assert signed("x", caller, ["f"]) == f"x\n\nDebussy-By: {key} f"
