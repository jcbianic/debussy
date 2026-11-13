"""The extension's tests: on the core's public verbs, with its fake agent and an in-memory ledger, no process, no network."""

import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

import debussy_template
from debussy.kernel.instance import read
from debussy.schema import open_ledger
from debussy.session import FakeAgent, Sessions


def sessions():
    return Sessions(open_ledger(":memory:"), FakeAgent(), media=Path(tempfile.mkdtemp()))


def test_the_extension_speaks_as_itself():
    s = sessions()
    told = debussy_template.example(s, "bonjour")
    assert (told.outcome, told.name) == ("started", f"{debussy_template.NAME}-example")
    d = s.get(told.name)
    assert d.session.requester == f"engine:{debussy_template.NAME}" and d.messages[0].sender == f"engine:{debussy_template.NAME}"


def test_telling_again_reaches_the_same_session():
    s = sessions()
    first = debussy_template.example(s, "un")
    assert debussy_template.example(s, "deux").outcome == "queued" and s.get(first.name).session.pending == 1


def debussy_declaring(folder: Path, table: str) -> SimpleNamespace:
    (folder / "debussy.toml").write_text(f'{table}\n[instance]\nid = "a"\nname = "A"\nversion = "0.1.0"\n')
    return SimpleNamespace(settings=SimpleNamespace(instance=read(folder)))


def test_wire_takes_its_own_table_and_refuses_a_key_it_does_not_know(tmp_path):
    debussy_template.wire(debussy_declaring(tmp_path, f"[extensions.{debussy_template.NAME}]"))
    with pytest.raises(ValueError, match="surprise"):
        debussy_template.wire(debussy_declaring(tmp_path, f"[extensions.{debussy_template.NAME}]\nsurprise = 1"))
