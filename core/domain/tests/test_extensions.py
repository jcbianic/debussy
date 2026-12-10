"""Extensions: an instance declares them in `[extensions.<name>]`, Debussy discovers each by entry point and loads it, and one that is
absent or at fault stops nothing: `debussy instance show` says why (ADR 0057)."""

from __future__ import annotations

from importlib.metadata import EntryPoint
from pathlib import Path
from typing import Any

import pytest

from debussy.build import build
from debussy.kernel import extension
from debussy.kernel.extension import Extension, Extensions, config, console_layers, discover_layers
from debussy.kernel.instance import read
from debussy.kernel.settings import Settings


def instance_with(folder: Path, extensions: str = "") -> Any:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "debussy.toml").write_text(f'{extensions}\n[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    return read(folder)


def states(extensions: Extensions) -> dict[str, tuple[str, str]]:
    return {e.name: (e.state, e.why) for e in extensions.report}


def test_a_declared_extension_is_discovered_and_wired_with_debussy_and_its_settings(tmp_path):
    inst = instance_with(tmp_path / "acme", '[extensions.echo]\nlanguage = "fr"\n')
    d = build(Settings(home=None, runtime=tmp_path / "state", instance=inst))
    seen: list[Any] = []
    d.extensions.load(inst, d, found=lambda: {"echo": lambda: seen.append})
    assert states(d.extensions) == {"echo": ("loaded", "")}
    assert seen == [d] and d.settings.runtime == tmp_path / "state"
    assert config(d.settings.instance, "echo") == {"language": "fr"}  # what the extension validates: `enabled` is not its own


def test_enabled_false_turns_it_off_and_nothing_of_it_is_loaded(tmp_path):
    inst = instance_with(tmp_path / "acme", "[extensions.echo]\nenabled = false\n")
    loaded: list[str] = []
    extensions = Extensions()
    extensions.load(inst, object(), found=lambda: {"echo": lambda: loaded.append})
    assert states(extensions) == {"echo": ("off", "")} and loaded == []


def test_an_extension_installed_but_not_declared_is_not_loaded(tmp_path):
    loaded: list[str] = []
    extensions = Extensions()
    extensions.load(instance_with(tmp_path / "acme"), object(), found=lambda: {"echo": lambda: loaded.append})
    assert extensions.report == () and loaded == []


def test_a_bare_debussy_loads_nothing():
    extensions = Extensions()
    extensions.load(None, object(), found=lambda: {"echo": lambda: None})
    assert extensions.report == ()


def test_an_extension_nothing_provides_is_absent_and_says_how_to_install_it(tmp_path):
    extensions = Extensions()
    extensions.load(instance_with(tmp_path / "acme", "[extensions.echo]\n"), object(), found=dict)
    [e] = extensions.report
    assert e.state == "absent" and "debussy.extensions" in e.why and "echo" in e.why


def test_an_extension_at_fault_does_not_stop_the_others(tmp_path):
    def broken_import() -> Any:
        raise ImportError("No module named 'debussy_echo'")

    def broken_wire(_: object) -> None:
        raise ValueError("language : fr ou en")

    wired: list[object] = []
    inst = instance_with(tmp_path / "acme", "[extensions.a]\n[extensions.b]\n[extensions.c]\n")
    extensions = Extensions()
    extensions.load(inst, "d", found=lambda: {"a": lambda: broken_import(), "b": lambda: broken_wire, "c": lambda: wired.append})
    assert states(extensions) == {
        "a": ("failed", "ne se charge pas : No module named 'debussy_echo'"),
        "b": ("failed", "ne démarre pas : language : fr ou en"),
        "c": ("loaded", ""),
    }
    assert wired == ["d"]


def test_a_declaration_that_does_not_read_is_reported_not_raised(tmp_path):
    for written, name in (
        ("extensions = 3\n", "extensions"),
        ("[extensions]\nEcho = {}\n", "Echo"),
        ("[extensions]\necho = 1\n", "echo"),
        ('[extensions.echo]\nenabled = "no"\n', "echo"),
    ):
        inst = instance_with(tmp_path / "acme", written)
        extensions = Extensions()
        extensions.load(inst, object(), found=lambda: {"echo": lambda: lambda _: None})
        [e] = extensions.report
        assert (e.name, e.state) == (name, "failed"), written
    assert Extension(name="x", state="off").why == ""


def test_the_instance_still_reads_with_such_a_table(tmp_path):
    assert instance_with(tmp_path / "acme", "extensions = 3\n").id == "acme"  # not INVALID: the file's other tables are not lost


def test_build_without_a_declaration_loads_nothing_and_with_one_nobody_provides_it_says_why(tmp_path):
    d = build(Settings(home=None, runtime=tmp_path / "a", instance=instance_with(tmp_path / "acme")))
    assert d.instance.about().extensions == ()
    inst = instance_with(tmp_path / "other", "[extensions.nothing-provides-this]\n")
    d = build(Settings(home=None, runtime=tmp_path / "b", instance=inst))
    [e] = d.instance.about().extensions
    assert (e.name, e.state) == ("nothing-provides-this", "absent")


def test_the_console_is_built_with_the_layers_of_the_extensions_turned_on_and_no_other(tmp_path):
    inst = instance_with(
        tmp_path / "acme",
        '[extensions.on]\n[extensions.off]\nenabled = false\n[extensions.plain]\n[extensions.absent]\n[extensions."Bad Name"]\n',
    )
    provided = {"on": tmp_path / "on", "off": tmp_path / "off", "stranger": tmp_path / "stranger"}
    # `plain` has no layer, `absent` is declared and installed nowhere, `stranger` is installed and not declared: none adds a layer
    assert console_layers(inst, found=lambda: provided) == (tmp_path / "on",)
    assert console_layers(None, found=lambda: provided) == ()


def test_a_layer_is_the_console_folder_of_the_package_an_entry_point_names(tmp_path, monkeypatch):
    for name, console in (("debussy_with", True), ("debussy_without", False), ("debussy_broken", False)):
        (tmp_path / name / ("console" if console else "")).mkdir(parents=True, exist_ok=True)
        (tmp_path / name / "__init__.py").write_text("raise RuntimeError('never imported to find its layer')")
    monkeypatch.syspath_prepend(str(tmp_path))
    points = [EntryPoint(n, f"debussy_{n}", extension.CONSOLE_GROUP) for n in ("with", "without", "missing")]
    monkeypatch.setattr(extension, "entry_points", lambda group: points)
    assert discover_layers() == {"with": tmp_path / "debussy_with" / "console"}


@pytest.mark.proves("446:C2")
def test_an_extension_s_folder_is_made_under_extensions_and_refuses_a_name_outside_the_id(tmp_path):
    assert extension.folder(tmp_path, "usage") == tmp_path / "extensions" / "usage"
    assert (tmp_path / "extensions" / "usage").is_dir()
    for bad in ("../x", "X", "a/b", ""):
        with pytest.raises(ValueError, match=r"le nom d.une extension"):
            extension.folder(tmp_path, bad)
    assert not (tmp_path.parent / "x").exists()


@pytest.mark.proves("446:C3")
def test_an_extension_the_console_build_condemned_is_failed_with_its_cause_and_is_not_wired(tmp_path):
    inst = instance_with(tmp_path / "acme", "[extensions.echo]\n[extensions.other]\n")
    wired: list[str] = []
    extensions = Extensions()
    extensions.load(
        inst,
        object(),
        found=lambda: {"echo": lambda: lambda d: wired.append("echo"), "other": lambda: lambda d: wired.append("other")},
        faults={"echo": "its layer broke the build"},
    )
    assert states(extensions) == {"echo": ("failed", "its layer broke the build"), "other": ("loaded", "")}
    assert wired == ["other"]


@pytest.mark.proves("446:C3")
def test_the_record_of_the_build_is_kept_beside_the_extensions_and_read_back(tmp_path):
    assert extension.condemned(tmp_path) == {}
    extension.condemn(tmp_path, "abc", {"echo": "why"})
    assert extension.condemned(tmp_path) == {"for": "abc", "failed": {"echo": "why"}}
    extension.forgive(tmp_path)
    assert extension.condemned(tmp_path) == {}
    (tmp_path / "extensions").mkdir(exist_ok=True)
    (tmp_path / "extensions" / ".console.json").write_text("not json")  # a record that does not read is none
    assert extension.condemned(tmp_path) == {}
