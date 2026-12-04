"""The lock of a pin moved in the draft: `uv lock` run in the draft's folder (it resolves the tag: the network)."""

import pytest

from debussy.kernel.errors import DomainError
from debussy.runtime import locked


def uv(tmp_path, monkeypatch, script):
    bin = tmp_path / "bin"
    bin.mkdir()
    (bin / "uv").write_text(f"#!/bin/sh\n{script}\n")
    (bin / "uv").chmod(0o755)
    monkeypatch.setenv("PATH", str(bin))


def test_the_lock_is_made_by_uv_in_the_folder_it_is_given(tmp_path, monkeypatch):
    uv(tmp_path, monkeypatch, 'test "$1" = lock && echo made > uv.lock')
    folder = tmp_path / "draft"
    folder.mkdir()
    locked(folder)
    assert (folder / "uv.lock").read_text() == "made\n"


def test_a_lock_that_fails_is_refused_with_what_uv_said(tmp_path, monkeypatch):
    uv(tmp_path, monkeypatch, "echo 'tag not found' >&2; exit 2")
    with pytest.raises(DomainError) as e:
        locked(tmp_path)
    assert e.value.code == "LOCK_FAILED" and "tag not found" in e.value.why


def test_no_uv_is_refused_too(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "")
    with pytest.raises(DomainError) as e:
        locked(tmp_path)
    assert e.value.code == "LOCK_FAILED"
