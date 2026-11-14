"""engine: what turns a WAV into text, behind one interface with two adapters (the real one here, `fake.Fake` in the tests).

    Engine.installed()                     whether what it runs on is there (faster-whisper, found without importing it)
    Engine.transcribe(path, language)      the text said in the WAV file at `path`; `language` is a code, or "auto"

`FasterWhisper` never runs in this process: the heavy libraries (CTranslate2…) load in a child, `worker.py`, one per dictation, in a
process group of its own that is killed at the timeout, at exit, and by the child itself when its parent is gone (ADR 0058). Only a
failure's class name comes back from a child: never the audio's text but in the answer, never in a log."""

from __future__ import annotations

import atexit
import contextlib
import json
import os
import signal
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path
from typing import Protocol

from debussy.kernel.errors import refused

TIMEOUT_S = 60

_live: set[subprocess.Popen[bytes]] = set()


class Engine(Protocol):
    def installed(self) -> bool: ...
    def transcribe(self, path: Path, language: str) -> str: ...


def _kill(child: subprocess.Popen[bytes]) -> None:
    with contextlib.suppress(ProcessLookupError):  # the group may be gone already
        os.killpg(child.pid, signal.SIGKILL)


@atexit.register
def _stop() -> None:
    """The gateway stops: no child outlives it."""
    for child in list(_live):
        _kill(child)


class FasterWhisper:
    def __init__(self, model: Path, timeout_s: float = TIMEOUT_S) -> None:
        self.model, self.timeout_s = model, timeout_s

    def installed(self) -> bool:
        return find_spec("faster_whisper") is not None

    def transcribe(self, path: Path, language: str) -> str:
        child = subprocess.Popen(
            [sys.executable, "-m", "debussy_voice.worker", str(self.model), str(path), language],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "HF_HUB_OFFLINE": "1"},  # a model is never fetched but by `fetch`
            start_new_session=True,
        )
        _live.add(child)
        try:
            out, _ = child.communicate(timeout=self.timeout_s)
        except BaseException as error:  # the delay, or the gateway interrupted: the group goes, whatever it holds, before it is reaped
            _kill(child)
            child.wait()
            if isinstance(error, subprocess.TimeoutExpired):
                raise refused("TIMEOUT", f"la transcription dépasse {self.timeout_s:g} secondes : elle est arrêtée") from None
            raise
        finally:
            _live.discard(child)
        try:
            answer = json.loads(out.decode().strip().splitlines()[-1])
        except ValueError, IndexError:
            answer = {"error": f"code {child.returncode}"}
        if child.returncode != 0 or "text" not in answer:
            raise refused("ENGINE_FAILED", f"le moteur a échoué ({answer.get('error', 'inconnu')})")
        return str(answer["text"])
