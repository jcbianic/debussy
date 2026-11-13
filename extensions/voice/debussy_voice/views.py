"""views: what the extension's routes answer, every field always there (pure)."""

from __future__ import annotations

from typing import Literal

from debussy.kernel.views import View


class Status(View):
    """Whether dictation can run: `ready`, `no-engine` (faster-whisper is not installed) or `no-model` (the model is not fetched), with
    the language and the model the instance configured."""

    state: Literal["ready", "no-engine", "no-model"]
    language: str
    model: str


class Transcription(View):
    """The text said in the audio, the language it was read in (`auto`: the engine's guess is not kept) and the audio's length."""

    text: str
    language: str
    duration_s: float


class Download(View):
    """The job of the queue that fetches the model, to follow in the queue's page."""

    job: int
    model: str
