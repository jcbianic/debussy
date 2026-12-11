"""`Runtime.notes` (card 455, T1): what a version asks of the instance, from the notes the package ships (`runtime/notes.toml`), between two
versions: `since < version <= until`, oldest first. The runtime is played on the tests' world; the file the package ships is read as it is."""

import re
import tomllib
from importlib import resources

import pytest

from debussy import runtime
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings
from debussy.runtime.update import key

FILE = """
[[note]]
version = "0.3.0-nightly.1"
title = "trois"
text = "geste trois"

[[note]]
version = "0.1.0"
title = "un"
text = "geste un"

[[note]]
version = "0.2.0-nightly.4"
title = "deux"
text = "geste deux"
"""


def wired(world, tmp_path, text=FILE, running="0.2.0", published=("0.3.0-nightly.1",), at=None):
    s = Settings(home=None, runtime=tmp_path / "state")
    return runtime.wire(world.ledger, s, tags=lambda url: list(published), running=running, notes=lambda: text, notes_at=at)


def versions(view):
    return [n.version for n in view.notes]


def test_it_keeps_the_notes_above_since_and_up_to_until_oldest_first(world, tmp_path):
    here = wired(world, tmp_path)
    assert versions(here.notes("0.1.0", "0.3.0-nightly.1")) == ["0.2.0-nightly.4", "0.3.0-nightly.1"]  # since excluded, until included
    assert versions(here.notes("0.0.0", "0.2.0-nightly.4")) == ["0.1.0", "0.2.0-nightly.4"]


def test_a_nightly_sits_below_its_stable(world, tmp_path):
    here = wired(world, tmp_path, FILE + '\n[[note]]\nversion = "0.2.0"\ntitle = "s"\ntext = "t"\n')
    assert versions(here.notes("0.2.0-nightly.4", "0.2.0")) == ["0.2.0"]


def test_it_goes_from_the_running_version_to_the_newest_of_the_channel_by_default(world, tmp_path):
    here = wired(world, tmp_path, running="0.1.0", published=("0.2.0", "0.3.0"))  # the stable channel
    view = here.notes()
    assert (view.running, view.since, view.until) == ("0.1.0", "0.1.0", "0.3.0")
    assert versions(view) == ["0.2.0-nightly.4", "0.3.0-nightly.1"]


def test_the_same_version_twice_has_no_note(world, tmp_path):
    assert wired(world, tmp_path).notes("0.2.0", "0.2.0").notes == []


@pytest.mark.parametrize(("since", "until"), [("0.3.0-nightly.1", "0.1.0"), ("pas une version", "0.2.0"), ("0.1.0", "")])
def test_a_range_upside_down_or_not_a_version_is_invalid(world, tmp_path, since, until):
    with pytest.raises(DomainError) as e:
        wired(world, tmp_path).notes(since, until or "x")
    assert e.value.code == "BAD_VERSION"


def test_a_version_is_read_as_a_tag_says_it(world, tmp_path):
    assert versions(wired(world, tmp_path).notes("v0.1.0", "v0.2.0-nightly.4")) == ["0.2.0-nightly.4"]


def test_notes_above_the_running_version_are_not_readable_yet_and_it_says_so(world, tmp_path):
    view = wired(world, tmp_path, running="0.2.0").notes("0.1.0", "0.3.0-nightly.1")
    assert versions(view) == ["0.2.0-nightly.4", "0.3.0-nightly.1"]  # the file has them: it was shipped by a later package
    assert "0.3.0-nightly.1" in view.partial  # …and yet says they are not read before the version is taken
    view = wired(world, tmp_path, running="0.1.0").notes("0.1.0", "0.3.0-nightly.1")
    assert "0.1.0" in view.partial and "0.3.0-nightly.1" in view.partial
    assert wired(world, tmp_path, running="0.3.0-nightly.1").notes("0.1.0", "0.3.0-nightly.1").partial == ""


def shipped() -> list[dict[str, str]]:
    notes: list[dict[str, str]] = tomllib.loads(resources.files("debussy.runtime").joinpath("notes.toml").read_text())["note"]
    return notes


def test_the_package_ships_the_note_of_card_318(world, tmp_path):
    s = Settings(home=None, runtime=tmp_path / "state")
    here = runtime.wire(world.ledger, s, tags=lambda url: [], running="0.3.0-nightly.1")
    note = next(n for n in here.notes("0.2.0", "0.3.0-nightly.1").notes if "318" in n.title)
    assert note.version == "0.3.0-nightly.1"
    for word in ("[persona]", "personas/", "cast.toml", "avatars/", "steward", "handler", "[[repositories]]", "library.toml", "recipe"):
        assert word in note.text, word


def test_the_notes_the_package_ships_are_versions_in_order_and_name_no_git_command():
    found = shipped()
    assert [n["version"] for n in found] == sorted((n["version"] for n in found), key=key)
    assert all(n["title"].strip() and n["text"].strip() for n in found)
    assert not [n["version"] for n in found if re.search(r"\bgit\s", n["text"])]


def test_a_running_version_above_the_channel_s_newest_still_gets_an_answer(world, tmp_path):
    here = wired(world, tmp_path, running="0.3.0-nightly.1", published=("0.2.0",))  # a nightly on the stable channel
    view = here.notes()
    assert (view.since, view.until, view.notes) == ("0.3.0-nightly.1", "0.3.0-nightly.1", [])


def test_a_note_whose_version_is_no_version_is_refused_when_the_file_is_read(world, tmp_path):
    with pytest.raises(DomainError) as e:
        wired(world, tmp_path, '[[note]]\nversion = "0.3.0 nightly"\ntitle = "t"\ntext = "x"\n').notes("0.1.0", "0.2.0")
    assert e.value.code == "BAD_VERSION"


AT_TAG = (
    FILE
    + """
[[note]]
version = "0.4.0"
title = "quatre"
text = "geste quatre"
"""
)


def test_a_version_above_the_running_one_is_read_at_its_tag(world, tmp_path):
    asked = []

    def at(v):
        asked.append(v)
        return AT_TAG

    view = wired(world, tmp_path, at=at).notes("0.2.0", "0.4.0")
    assert versions(view) == ["0.3.0-nightly.1", "0.4.0"]
    assert asked == ["0.4.0"] and view.partial == ""
    wired(world, tmp_path, at=at).notes("0.1.0", "0.2.0")
    assert asked == ["0.4.0"]  # up to the running version, the package's file answers: the tag is not read


def test_a_tag_that_cannot_be_read_leaves_the_package_s_notes_and_says_it(world, tmp_path):
    def at(v):
        raise DomainError(Kind.NOT_FOUND, "UPSTREAM", "injoignable")

    view = wired(world, tmp_path, at=at).notes("0.1.0", "0.4.0")
    assert versions(view) == ["0.2.0-nightly.4", "0.3.0-nightly.1"]  # what the package knows
    assert "0.4.0" in view.partial and "injoignable" in view.partial


def test_the_command_a_refused_persona_cites_gives_the_note_of_card_318(world, tmp_path):
    from debussy.agent import parse_agent

    with pytest.raises(DomainError) as e:
        parse_agent("lead", {"persona": {"name": "Ravel"}}, "agents/lead.toml")
    refusal = e.value.why
    cited = re.search(r"`debussy update notes --from (\S+)`", refusal)
    assert cited, refusal  # without --from the range starts at the running version and is empty once the instance is up to date
    here = runtime.wire(world.ledger, Settings(home=None, runtime=tmp_path / "state"), tags=lambda url: [], running="0.3.0-nightly.1")
    assert "[persona]" in "".join(n.text for n in here.notes(cited.group(1)).notes)
