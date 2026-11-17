"""service: `Voice`, the extension's behaviour: its status, a transcription, the fetch of its model. No HTTP, no ledger (it never opens
one, so it never holds its lock while it transcribes); the gateway module calls it.

    Voice(settings, queue, engines).status()           ready | no-engine | no-model, read now (never polled)
    Voice(...).transcribe(body)                        a `Transcription`: the audio's check, one at a time, a private file, the engine
    Voice(...).download()                              the model's fetch as a job of the queue, asked by `engine:voice`

Refusals are `DomainError`s: NOT_FOUND ENGINE / MODEL (what it needs is not there; ENGINE also when the instance chose the browser), INVALID FORMAT / TOO_LONG (the audio), REFUSED BUSY
(a transcription runs), TIMEOUT, ENGINE_FAILED, MODEL_PRESENT, DOWNLOADING. Neither the audio nor its text is logged or kept: the file
is written 0600 in `<runtime>/extensions/voice/tmp` and removed whatever happens."""

from __future__ import annotations

import os
import sys
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from debussy.kernel.caller import engine as engine_caller
from debussy.kernel.errors import not_found, refused
from debussy.kernel.extension import config as extension_config
from debussy.kernel.settings import Settings
from debussy.queue import Queue
from debussy_voice import wav
from debussy_voice.config import Config, read
from debussy_voice.engine import Engine, FasterWhisper
from debussy_voice.views import Download, Status, Transcription

NAME = "voice"
Engines = Callable[[Path], Engine]  # the engine for a model folder


class Voice:
    def __init__(self, settings: Callable[[], Settings], queue: Callable[[], Queue], engines: Engines = FasterWhisper) -> None:
        self._settings, self._queue, self._engines = settings, queue, engines
        self._one = threading.Lock()

    def _config(self) -> Config:
        return read(extension_config(self._settings().instance, NAME))

    def _home(self) -> Path:
        return self._settings().runtime / "extensions" / NAME

    def _model(self, config: Config) -> Path:
        return Path(config.path) if config.path else self._home() / "models" / config.model

    def status(self) -> Status:
        config = self._config()
        state: Literal["ready", "no-engine", "no-model"] = "ready"
        if config.engine == "browser":
            pass  # the browser listens: no engine, no model here
        elif not self._engines(self._model(config)).installed():
            state = "no-engine"
        elif not (self._model(config) / "model.bin").is_file():
            state = "no-model"
        return Status(state=state, language=config.language, model=config.model, engine=config.engine)

    def transcribe(self, body: bytes) -> Transcription:
        config = self._config()
        if config.engine != "local":
            raise not_found("ENGINE", _MISSING["browser"])
        if (status := self.status().state) != "ready":
            raise not_found("ENGINE" if status == "no-engine" else "MODEL", _MISSING[status])
        seconds = wav.check(body)
        if not self._one.acquire(blocking=False):
            raise refused("BUSY", "une transcription est déjà en cours")
        try:
            tmp = self._home() / "tmp"
            tmp.mkdir(parents=True, exist_ok=True, mode=0o700)
            descriptor, name = tempfile.mkstemp(suffix=".wav", dir=tmp)  # 0600
            path = Path(name)
            try:
                with os.fdopen(descriptor, "wb") as out:
                    out.write(body)
                text = self._engines(self._model(config)).transcribe(path, config.language)
            finally:
                path.unlink(missing_ok=True)
        finally:
            self._one.release()
        return Transcription(text=text, language=config.language, duration_s=seconds)

    def download(self) -> Download:
        """Fetch the configured model as a job of the queue; never at start, only when asked."""
        config = self._config()
        if config.engine != "local":
            raise refused("MODEL_NOT_USED", "le moteur est le navigateur : aucun modèle à télécharger")
        if config.path:
            raise refused("MODEL_PATH", "le modèle vient d'un dossier de l'instance (path) : rien à télécharger")
        if (self._model(config) / "model.bin").is_file():
            raise refused("MODEL_PRESENT", f"le modèle {config.model} est déjà installé")
        models, command = self._home() / "models", f"-m debussy_voice.fetch {config.model} "
        if any(j.owner == f"engine:{NAME}" and j.state in ("queued", "running") and command in j.command for j in self._queue().list(0)):
            raise refused("DOWNLOADING", f"le modèle {config.model} est déjà en cours de téléchargement : voir la file")
        models.mkdir(parents=True, exist_ok=True)
        job = self._queue().submit(
            [sys.executable, "-m", "debussy_voice.fetch", config.model, str(models)], str(models), engine_caller(NAME), env=os.environ
        )
        return Download(job=job.id, model=config.model)


_MISSING = {
    "browser": "le moteur est le navigateur (engine = \"browser\") : l'audio n'est pas envoyé au serveur",
    "no-engine": "le moteur de reconnaissance n'est pas installé (faster-whisper) : installez l'extension avec ses dépendances",
    "no-model": "le modèle de reconnaissance n'est pas installé : demandez son téléchargement",
}
