"""The real engine's shape without the real model: a child process (`worker`) over stand-ins for faster-whisper and numpy, killed at the
delay, with its own children; and the job that fetches a model, over a made-up catalog and a made-up download."""

import hashlib
import io
import json
import os
import time
from pathlib import Path

import pytest

import debussy_voice
from debussy.kernel.errors import DomainError
from debussy_voice import catalog, engine, fetch, wav, worker
from debussy_voice.engine import FasterWhisper

FASTER_WHISPER = """
import os, subprocess, sys, time
class Segment:
    def __init__(self, text): self.text = text
class WhisperModel:
    def __init__(self, folder, **options):
        mode = os.environ.get("STUB")
        if mode == "fail": raise RuntimeError("no model: secret words")
        if mode == "die": os._exit(3)
        if mode == "garbage": print("not json"); sys.exit(0)
        self.options = options
    def transcribe(self, samples, language=None, beam_size=1):
        if os.environ.get("STUB") == "hang":
            child = subprocess.Popen(["sleep", "60"])
            open(os.environ["STUB_PIDS"], "w").write(f"{os.getpid()} {child.pid}")
            time.sleep(60)
        return [Segment(" bonjour "), Segment("à tous ")], language
"""
NUMPY = """
float32 = "float32"
class Array:
    def astype(self, kind): return self
    def __truediv__(self, other): return self
def frombuffer(data, dtype): return Array()
"""


@pytest.fixture
def stubs(tmp_path, monkeypatch):
    """faster_whisper and numpy stand-ins on the path of this process and of its children, and a WAV and a model folder to give them."""
    folder = tmp_path / "stubs"
    folder.mkdir()
    (folder / "faster_whisper.py").write_text(FASTER_WHISPER)
    (folder / "numpy.py").write_text(NUMPY)
    ours = str(Path(debussy_voice.__file__).parent.parent)
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join([str(folder), ours]))
    monkeypatch.setenv("STUB_PIDS", str(tmp_path / "pids"))
    monkeypatch.syspath_prepend(str(folder))
    audio = tmp_path / "in.wav"
    audio.write_bytes(wav.silence(1))
    return audio


def test_the_child_transcribes_and_prints_one_json_line(stubs, capsys):
    assert worker.main(["models/small", str(stubs), "fr"]) == 0
    assert json.loads(capsys.readouterr().out) == {"text": "bonjour à tous"}


def test_the_child_names_a_failure_by_its_class_and_never_by_its_message(stubs, capsys, monkeypatch):
    monkeypatch.setenv("STUB", "fail")
    assert worker.main(["models/small", str(stubs), "auto"]) == 1
    assert capsys.readouterr().out == '{"error": "RuntimeError"}\n'


def test_the_child_leaves_when_its_parent_is_gone(monkeypatch):
    parents, left = iter([10, 10, 1]), []
    monkeypatch.setattr(os, "getppid", lambda: next(parents))
    monkeypatch.setattr(os, "_exit", left.append)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    worker._watch_parent()
    assert left == [1]


def test_the_engine_runs_the_worker_in_a_child_and_gives_its_text(stubs):
    assert FasterWhisper(Path("models/small")).transcribe(stubs, "fr") == "bonjour à tous"


@pytest.mark.parametrize(("mode", "why"), [("fail", "RuntimeError"), ("die", "code 3"), ("garbage", "code 0")])
def test_a_child_that_fails_is_a_refusal_naming_no_text(stubs, monkeypatch, mode, why):
    monkeypatch.setenv("STUB", mode)
    with pytest.raises(DomainError) as refusal:
        FasterWhisper(Path("models/small")).transcribe(stubs, "fr")
    assert refusal.value.code == "ENGINE_FAILED" and why in refusal.value.why and "secret" not in refusal.value.why


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return Path(f"/proc/{pid}/stat").read_text().split()[2] != "Z" if Path("/proc").exists() else True


def test_at_the_delay_the_whole_group_is_killed(stubs, monkeypatch, tmp_path):
    """The delay runs out once the child is blocked (it has written its pids), not by the clock of a loaded machine."""
    monkeypatch.setenv("STUB", "hang")
    waiting = engine.subprocess.Popen.communicate

    def communicate(self, timeout=None):
        deadline = time.monotonic() + 30
        while not (tmp_path / "pids").exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        time.sleep(0.2)  # the pids are written before the child sleeps
        return waiting(self, timeout=0.2)

    monkeypatch.setattr(engine.subprocess.Popen, "communicate", communicate)
    with pytest.raises(DomainError) as refusal:
        FasterWhisper(Path("models/small"), timeout_s=60).transcribe(stubs, "fr")
    assert refusal.value.code == "TIMEOUT" and "60" in refusal.value.why
    pids = [int(p) for p in (tmp_path / "pids").read_text().split()]
    deadline = time.monotonic() + 5
    while any(alive(p) for p in pids) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not any(alive(p) for p in pids) and not engine._live


def test_an_interrupted_wait_kills_the_child_too(stubs, monkeypatch, tmp_path):
    monkeypatch.setenv("STUB", "hang")
    monkeypatch.setattr(engine.subprocess.Popen, "communicate", lambda self, timeout=None: (_ for _ in ()).throw(KeyboardInterrupt()))
    with pytest.raises(KeyboardInterrupt):
        FasterWhisper(Path("models/small")).transcribe(stubs, "fr")
    assert not engine._live


def test_at_exit_what_is_still_running_is_killed(stubs):
    import subprocess
    import sys

    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True)
    engine._live.add(child)
    engine._stop()
    assert child.wait(5) < 0
    engine._live.discard(child)
    engine._kill(child)  # a group already gone is no error


def test_the_engine_is_installed_when_its_library_is_found(monkeypatch):
    monkeypatch.setattr(engine, "find_spec", lambda name: object())
    assert FasterWhisper(Path("m")).installed()
    monkeypatch.setattr(engine, "find_spec", lambda name: None)
    assert not FasterWhisper(Path("m")).installed()


# --- fetch


def tiny(monkeypatch, **overrides):
    """A made-up model of two files in the catalog, and what the made-up download serves for each."""
    served = {"a.bin": b"abc" * 1000, "b.json": b"{}"}
    served.update(overrides)
    files = {n: (len(b), hashlib.sha256(b).hexdigest()) for n, b in {"a.bin": b"abc" * 1000, "b.json": b"{}"}.items()}
    monkeypatch.setitem(catalog.MODELS, "tiny", catalog.Model("r/tiny", "abc123", files))

    def opener(address):
        assert address.startswith("https://huggingface.co/r/tiny/resolve/abc123/")
        return io.BytesIO(served[address.rsplit("/", 1)[1]])

    return opener


def test_a_model_is_fetched_checked_and_renamed_only_when_whole(monkeypatch, tmp_path, capsys):
    fetch.fetch("tiny", tmp_path, tiny(monkeypatch))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["tiny"] and (tmp_path / "tiny" / "a.bin").read_bytes() == b"abc" * 1000
    assert "installé" in capsys.readouterr().out
    fetch.fetch("tiny", tmp_path, lambda address: pytest.fail("fetched twice"))
    assert "déjà là" in capsys.readouterr().out


@pytest.mark.parametrize("wrong", [b"abd" * 1000, b"abc" * 999], ids=["same size, other bytes", "short"])
def test_a_file_that_does_not_match_the_catalog_is_refused_and_nothing_is_left(monkeypatch, tmp_path, wrong):
    (tmp_path / "tiny.part").mkdir()  # the rest of an earlier try
    with pytest.raises(ValueError, match=r"a\.bin"):
        fetch.fetch("tiny", tmp_path, tiny(monkeypatch, **{"a.bin": wrong}))
    assert list(tmp_path.iterdir()) == []


def test_the_job_exits_zero_on_success_and_one_with_its_reason(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(fetch, "_open", tiny(monkeypatch, **{"b.json": b"[]"}))
    assert fetch.main(["tiny", str(tmp_path)]) == 1
    assert "échec" in capsys.readouterr().out and list(tmp_path.iterdir()) == []
    monkeypatch.setattr(fetch, "_open", tiny(monkeypatch))
    assert fetch.main(["tiny", str(tmp_path)]) == 0


def test_the_download_goes_through_urllib_with_a_delay(monkeypatch):
    seen = []
    monkeypatch.setattr("urllib.request.urlopen", lambda address, timeout: seen.append((address, timeout)) or "answer")
    assert fetch._open("https://x/y") == "answer" and seen == [("https://x/y", 60)]
