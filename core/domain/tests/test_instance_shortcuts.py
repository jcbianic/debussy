"""The console's shortcuts the instance chooses (ADR 0031; shortcuts.py, behind `Keeper.shortcuts`, `set_shortcuts`, `start_shortcuts`):
their grammar, their tables in `debussy.toml` read at each ask, written by the Director, and the session of the instance told how to
edit them."""

import tomllib

import pytest

from debussy.instance import ConsoleCommand, chosen_shortcuts
from debussy.instance.shortcuts import read, table, with_table, write
from debussy.instance.upkeep import STEWARD
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE
from debussy.kernel.instance import read as definition
from debussy.kernel.settings import Settings

TOML = '# What Debussy runs for.\n[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n\n[tools]\nx = 1\n'


@pytest.fixture
def demo(tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    return folder


def keeper(world, folder, tmp_path):
    return world.keeper(Settings(home=None, runtime=tmp_path / "state", instance=definition(folder)))


def test_an_instance_chooses_no_shortcut_by_default_and_bare_debussy_none(demo):
    assert read(demo).model_dump() == {"chosen": {}, "problem": ""}
    assert chosen_shortcuts(None).model_dump() == {"chosen": {}, "problem": ""}


def test_the_shortcuts_are_read_by_command_id_normalized_a_nested_table_a_dotted_id(demo):
    (demo / FILE).write_text(
        TOML
        + """
[shortcuts]
palette = ["Meta+K", "?"]
"go.instance" = "G  I"
sidebar = "meta+ctrl+b"
"go.account" = false
search = []

[shortcuts.go]
sessions = "g s"
boards.flux = "alt+1"
"""
    )
    assert read(demo).chosen == {
        "palette": ["meta+k", "?"],
        "go.instance": ["g i"],
        "sidebar": ["ctrl+meta+b"],
        "go.account": [],
        "search": [],
        "go.sessions": ["g s"],
        "go.boards.flux": ["alt+1"],
    }


def test_they_are_read_at_each_ask_without_a_restart(world, demo, tmp_path):
    k = keeper(world, demo, tmp_path)
    assert k.shortcuts().chosen == {}
    (demo / FILE).write_text(TOML + '[shortcuts]\npalette = "meta+p"\n')
    assert k.shortcuts().chosen == {"palette": ["meta+p"]}
    assert k.about().instance is not None and k.state().changes == []  # not the definition: nothing for a restart to apply


@pytest.mark.parametrize(
    "key",
    ["?", "/", "u", "é", "escape", "f5", "pageup", "shift+a", "ctrl+alt+shift+meta+z", "alt+arrowleft", "alt+9", "g s", "g ?", "meta+-"],
)
def test_a_shortcut_is_a_key_and_its_modifiers_or_two_plain_keys(key):
    assert table({"palette": key}) == {"palette": [key]}


@pytest.mark.parametrize(
    "key",
    ["", "+", "meta+", "meta+meta+k", "cmd+k", "meta+space", "alt+?", "alt+home", "g s t", "meta+k g", "g -", "_ s", "ctrl+kk", "enter s"],
)
def test_what_is_no_shortcut_is_invalid_and_says_which(key):
    with pytest.raises(DomainError) as e:
        table({"palette": ["meta+k", key]})
    assert (
        (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_SHORTCUTS") and "shortcuts.palette" in e.value.why and repr(key) in e.value.why
    )


@pytest.mark.parametrize(
    ("value", "why"),
    [
        ("g s", "une table est attendue"),
        ({"Go.Sessions": "g s"}, "un id de commande"),
        ({"palette": True}, "ou false"),
        ({"palette": 1}, "ou false"),
        ({"palette": ["meta+k", 2]}, "ou false"),
        ({"palette": "meta+k", "sidebar": ["meta+b", "Meta+K"]}, "« meta+k » est donné à palette et à sidebar"),
    ],
)
def test_a_bad_table_is_invalid_and_says_why(value, why):
    with pytest.raises(DomainError) as e:
        table(value)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_SHORTCUTS") and why in e.value.why


def test_a_key_said_twice_for_one_command_is_kept_once():
    assert table({"palette": ["meta+k", "META+K"]}) == {"palette": ["meta+k"]}


def test_a_table_that_does_not_read_says_why_and_chooses_nothing_the_definition_still_reads(demo):
    (demo / FILE).write_text(TOML + '[shortcuts]\npalette = "cmd+k"\n')
    s = read(demo)
    assert s.chosen == {} and "debussy.toml : shortcuts.palette" in s.problem
    assert definition(demo).name == "Démo"  # Debussy still starts: the console keeps its own keys
    (demo / FILE).write_text("not = [toml")
    assert read(demo).problem.startswith("debussy.toml : ")


def test_the_director_s_shortcuts_are_written_over_the_former_tables_the_rest_of_the_file_kept(demo):
    (demo / FILE).write_text(TOML + '\n[shortcuts]  # mine\npalette = "meta+p"\n\n[shortcuts.go]\nsessions = "g x"\n\n[other]\ny = 2\n')
    s = write(demo, {"go.instance": ["G D"], "go.account": [], "palette": ["meta+k", "?"], "search": ["é"]})
    assert s.chosen == {"go.instance": ["g d"], "go.account": [], "palette": ["meta+k", "?"], "search": ["é"]}
    text = (demo / FILE).read_text()
    assert text.startswith(TOML) and "[other]\ny = 2" in text and "g x" not in text and "meta+p" not in text
    assert text.endswith('[shortcuts]\n"go.instance" = "g d"\n"go.account" = false\n"palette" = ["meta+k", "?"]\n"search" = "é"\n')
    assert definition(demo).name == "Démo"
    write(demo, {})  # nothing chosen: no table at all
    assert "[shortcuts]" not in (demo / FILE).read_text() and read(demo).chosen == {}
    assert tomllib.loads((demo / FILE).read_text())["other"] == {"y": 2}


def test_a_write_is_refused_when_it_would_not_be_what_the_file_says(demo):
    with pytest.raises(DomainError) as e:
        write(demo, {"palette": ["cmd+k"]})
    assert e.value.code == "BAD_SHORTCUTS"
    (demo / FILE).write_text('shortcuts.palette = "meta+p"\n' + TOML)  # a dotted key at the top: not a table to rewrite
    with pytest.raises(DomainError) as e:
        write(demo, {"palette": ["meta+k"]})
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "SHORTCUTS_ELSEWHERE")
    assert (demo / FILE).read_text().startswith('shortcuts.palette = "meta+p"')  # untouched
    (demo / FILE).write_text("not = [toml")
    with pytest.raises(DomainError) as e:
        write(demo, {})
    assert e.value.code == "BAD_INSTANCE_FILE"


def test_with_table_leaves_a_file_without_shortcuts_as_it_is():
    assert with_table(TOML, {}) == TOML


def test_the_keeper_writes_them_and_bare_debussy_has_nowhere_to(world, demo, tmp_path):
    assert keeper(world, demo, tmp_path).set_shortcuts({"palette": ["meta+p"]}).chosen == {"palette": ["meta+p"]}
    for act in (lambda: world.instance.set_shortcuts({}), lambda: world.instance.start_shortcuts("", [])):
        with pytest.raises(DomainError) as e:
            act()
        assert e.value.code == "NO_INSTANCE"
    assert world.instance.shortcuts().chosen == {}


@pytest.mark.proves("456:C2")
def test_a_session_of_the_instance_on_its_shortcuts_is_told_their_grammar_the_commands_and_the_director_s_text(world, demo, tmp_path):
    (demo / FILE).write_text(TOML + '[shortcuts]\n"go.sessions" = "g x"\n"go.oops" = false\n')
    commands = [
        ConsoleCommand(id="go.sessions", label="Sessions", keys=["g s"]),
        ConsoleCommand(id="session.tree", label="Arbre", page="Session", keys=["a"]),
        ConsoleCommand(id="up", label="Remonter"),
    ]
    told = keeper(world, demo, tmp_path).start_shortcuts("Mets g p pour le board produit", commands)
    s = world.sessions.get(told.session).session
    assert (s.role, s.title) == (STEWARD, "Mets g p pour le board produit") and s.owner.startswith(
        "assignment:"
    )  # a subject of the instance's steward
    [launch, _] = world.agent.launches[0]
    brief, subject, text = launch.prompt.split("\n\n---\n\n")
    assert brief.startswith("L'instance « Démo », c'est son dépôt") and "manage-instance" in brief
    assert "`go.sessions` — Sessions — par défaut : `g s` — choisi par l'instance : `g x`" in subject
    assert "`session.tree` — Arbre (page Session) — par défaut : `a`" in subject and "`up` — Remonter — par défaut : aucun" in subject
    assert "ne connaît pas (une faute de frappe ?) : `go.oops`" in subject and "debussy instance show" in subject
    assert "`manage-instance`" in subject and "committe" not in subject and "AZERTY" not in subject  # the method is the skill's
    assert text == "Mets g p pour le board produit"
    told = keeper(world, demo, tmp_path).start_shortcuts("", commands)  # no text: the subject titles it
    assert world.sessions.get(told.session).session.title == "Les raccourcis clavier"


def test_the_session_is_told_when_the_tables_do_not_read(world, demo, tmp_path):
    (demo / FILE).write_text(TOML + '[shortcuts]\npalette = "cmd+k"\n')
    keeper(world, demo, tmp_path).start_shortcuts("", [ConsoleCommand(id="palette", label="Palette", keys=["meta+k"])])
    assert "Les tables ne se lisent pas aujourd'hui : debussy.toml : shortcuts.palette" in world.agent.launches[0][0].prompt


def test_a_subject_of_the_instance_takes_files_from_each_of_its_doors(world, demo, tmp_path):
    from debussy.session import Attachment

    k = keeper(world, demo, tmp_path)
    shown = [ConsoleCommand(id="up", label="Remonter")]
    for told in (
        k.start("", files=[Attachment(name="a.png", data=b"\x89PNG")]),
        k.start_shortcuts("", shown, files=[Attachment(name="b.png", data=b"\x89PNG")]),
        k.start_extensions("", files=[Attachment(name="c.png", data=b"\x89PNG")]),
    ):
        [view] = world.sessions.get(told.session).messages[-1].files
        assert world.sessions.attachment(told.session, view.name).read_bytes() == b"\x89PNG"
