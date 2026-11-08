"""The instance Debussy runs for (ADR 0015): its definition read from `debussy.toml`, found from a folder up, and where its state
lives by default."""

from pathlib import Path

import pytest

from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE, about, debussy_version, find, read
from debussy.kernel.settings import Settings

TOML = """
[instance]
id = "mauricio"
name = "Mauricio"
version = "0.1.0"
icon = "imagery/logo.svg"
"""


def define(folder: Path, text: str = TOML) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / FILE).write_text(text)
    return folder


def test_read_gives_the_definition(tmp_path):
    i = read(define(tmp_path))
    assert (i.folder, i.id, i.name, i.version, i.icon) == (tmp_path, "mauricio", "Mauricio", "0.1.0", "imagery/logo.svg")


def test_the_icon_is_optional(tmp_path):
    assert read(define(tmp_path, TOML.replace('icon = "imagery/logo.svg"', ""))).icon is None


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("not = [toml", "BAD_INSTANCE_FILE"),
        ("[other]\nid = 'x'", "BAD_INSTANCE"),
        (TOML.replace('id = "mauricio"', 'id = "Mau Ricio"'), "BAD_INSTANCE"),
        (TOML.replace('name = "Mauricio"', ""), "BAD_INSTANCE"),
        (TOML.replace('version = "0.1.0"', 'version = "one"'), "BAD_INSTANCE"),
        (TOML.replace("imagery/logo.svg", "/etc/logo.svg"), "BAD_INSTANCE"),
        (TOML.replace("imagery/logo.svg", "../logo.svg"), "BAD_INSTANCE"),
    ],
)
def test_a_bad_definition_is_invalid_and_says_why(tmp_path, text, code):
    with pytest.raises(DomainError) as e:
        read(define(tmp_path, text))
    assert (e.value.kind, e.value.code) == (Kind.INVALID, code) and str(tmp_path / FILE) in str(e.value)


def test_a_folder_without_a_definition_is_not_found(tmp_path):
    with pytest.raises(DomainError) as e:
        read(tmp_path)
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "NO_INSTANCE")


def test_find_climbs_to_the_first_folder_with_a_definition(tmp_path):
    define(tmp_path / "mauricio")
    deep = tmp_path / "mauricio" / "a" / "b"
    deep.mkdir(parents=True)
    assert find(deep) == tmp_path / "mauricio"
    assert find(tmp_path) is None


def test_about_says_which_debussy_runs_and_for_which_instance(tmp_path):
    assert debussy_version() == "0.0.0"
    a = about(read(define(tmp_path)))
    assert a.debussy == "0.0.0" and a.instance is not None and a.instance.id == "mauricio"
    assert about(None).instance is None


def test_settings_find_the_instance_from_the_working_folder_and_keep_its_state_out_of_it(tmp_path):
    folder = define(tmp_path / "mauricio")
    s = Settings.from_env({"HOME": str(tmp_path / "me")}, cwd=folder / "sub")
    assert s.instance is not None and s.instance.folder == folder
    assert s.runtime == tmp_path / "me" / ".local" / "state" / "debussy" / "mauricio"
    assert Settings.from_env({"XDG_STATE_HOME": "/st"}, cwd=folder).runtime == Path("/st/debussy/mauricio")
    assert Settings.from_env({"DEBUSSY_RUNTIME": "/r"}, cwd=folder).runtime == Path("/r")


def test_settings_take_the_instance_the_environment_names_over_the_working_folder(tmp_path):
    named, here = define(tmp_path / "named"), define(tmp_path / "here", TOML.replace("mauricio", "guildery"))
    s = Settings.from_env({"DEBUSSY_INSTANCE": str(named), "XDG_STATE_HOME": "/st"}, cwd=here)
    assert s.instance is not None and s.instance.id == "mauricio"
    with pytest.raises(DomainError):
        Settings.from_env({"DEBUSSY_INSTANCE": str(tmp_path / "none")}, cwd=here)


def test_without_an_instance_debussy_runs_bare_its_state_under_its_home(tmp_path):
    s = Settings.from_env({"DEBUSSY_HOME": "/h"}, cwd=tmp_path)
    assert s.instance is None and s.runtime == Path("/h/runtime")
