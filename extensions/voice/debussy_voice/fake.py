"""fake: the engine of the tests: says what it is told, at once, and keeps the files it was asked about (no model, no process)."""

from __future__ import annotations

import threading
from pathlib import Path


class Fake:
    def __init__(self, text: str = "bonjour", *, installed: bool = True, error: Exception | None = None) -> None:
        self.text, self._installed, self.error = text, installed, error
        self.calls: list[tuple[Path, str, bytes]] = []  # (path, language, what the file held)
        self.started, self.release = threading.Event(), threading.Event()
        self.release.set()  # clear it to hold a transcription until `release.set()`

    def installed(self) -> bool:
        return self._installed

    def transcribe(self, path: Path, language: str) -> str:
        self.calls.append((path, language, path.read_bytes()))
        self.started.set()
        self.release.wait(5)
        if self.error:
            raise self.error
        return self.text
