"""What a process of the suite does before its first test (`core/conftest.py`): the test modules of a fresh checkout rewritten once for a run,
not once in each of its workers, and the tests collected left out of the collector's rounds."""

import gc
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from _pytest.assertion import rewrite

from conftest import pytest_sessionstart


@pytest.fixture
def modules(tmp_path, monkeypatch) -> list[Path]:
    """Five test modules, one of them in a folder below, beside a file that is none."""
    monkeypatch.setattr(sys, "dont_write_bytecode", False)
    (tmp_path / "below").mkdir()
    (tmp_path / "helper.py").write_text("HELP = 1\n")
    files = [tmp_path / f"test_{n}.py" for n in range(4)] + [tmp_path / "below" / "test_4.py"]
    for n, file in enumerate(files):
        file.write_text(f"def test_{n}():\n    assert {n} == {n}\n")
    return files


def kept(file: Path) -> Any:
    """The module rewritten, as pytest reads it back when it imports `file`: None when it has to rewrite it."""
    return rewrite._read_pyc(file, rewrite.get_cache_dir(file) / f"{file.stem}{rewrite.PYC_TAIL}")


def starts(config: pytest.Config, *asked: Path | str, worker: dict[str, Any] | None) -> None:
    said = {"args": [str(at) for at in asked], "stash": config.stash, "getini": config.getini}
    pytest_sessionstart(cast(Any, SimpleNamespace(config=SimpleNamespace(**said, **({"workerinput": worker} if worker else {})))))


def test_each_worker_rewrites_its_share_and_the_shares_make_the_whole(pytestconfig, modules, tmp_path):
    shares = []
    for n in range(2):
        before = {file for file in modules if kept(file)}
        starts(pytestconfig, tmp_path, worker={"workerid": f"gw{n}", "workercount": 2})
        shares.append({file for file in modules if kept(file)} - before)
    assert sorted(map(len, shares)) == [2, 3] and shares[0] | shares[1] == set(modules)
    assert not kept(tmp_path / "helper.py")


def test_only_the_modules_asked_for_and_only_those_out_of_date_are_rewritten(pytestconfig, modules, monkeypatch):
    alone, asked = {"workerid": "gw0", "workercount": 1}, [f"{modules[0]}::test_0", modules[1], "no/such/file.py"]
    starts(pytestconfig, *asked, worker=alone)
    assert [bool(kept(file)) for file in modules] == [True, True, False, False, False]
    os.utime(modules[0])  # touched, or cloned again: its source is the same
    modules[1].write_text("def test_1():\n    assert True\n")
    again, rewrites = [], rewrite._rewrite_test

    def counted(file: Path, config: Any) -> Any:
        again.append(file)
        return rewrites(file, config)

    monkeypatch.setattr(rewrite, "_rewrite_test", counted)
    starts(pytestconfig, *asked, worker=alone)
    assert again == [modules[1]] and kept(modules[1])


def test_a_module_that_does_not_compile_or_warns_is_left_to_its_collection_which_says_it(pytestconfig, modules, tmp_path):
    modules[0].write_text("def test_0(:\n")
    modules[1].write_text("def test_1():\n    assert (1 == 2, 'always true')\n")
    starts(pytestconfig, tmp_path, worker={"workerid": "gw0", "workercount": 1})
    assert [bool(kept(file)) for file in modules] == [False, False, True, True, True]


def test_a_run_of_one_process_and_one_that_writes_no_bytecode_rewrite_nothing_ahead(pytestconfig, modules, tmp_path, monkeypatch):
    starts(pytestconfig, tmp_path, worker=None)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    starts(pytestconfig, tmp_path, worker={"workerid": "gw0", "workercount": 1})
    assert not any(map(kept, modules))


def test_the_collector_sees_nothing_of_what_stood_once_the_tests_were_collected(request):
    assert gc.isenabled() and not any(it is request.node for it in gc.get_objects())
