"""config: what the instance writes in `[extensions.voice]`, read and refused here (pure).

    [extensions.voice]
    language = "fr"      # the language spoken: a two or three letter code, or "auto" (the engine guesses); default "fr"
    model = "small"      # the model to fetch and run: base | small; default "small"
    path = "/models/x"   # optional: a folder that holds a model already (model.bin…); nothing is then fetched
    engine = "local"     # who understands the voice: local (faster-whisper, on this machine) | browser (the browser's own, audio leaves
                         # this machine for its vendor); default "local", never a silent fall back to the browser

`read(table)` returns `Config` or raises `ValueError` with the cause in French, which `wire` lets through: Debussy starts without the
extension and `debussy instance show` says why."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from debussy_voice.catalog import MODELS

DEFAULT_LANGUAGE = "fr"
DEFAULT_MODEL = "small"
DEFAULT_ENGINE = "local"
ENGINES = ("local", "browser")
OPTIONS = {"language", "model", "path", "engine"}


@dataclass(frozen=True)
class Config:
    language: str = DEFAULT_LANGUAGE
    model: str = DEFAULT_MODEL
    path: str | None = None
    engine: str = DEFAULT_ENGINE


def read(table: Mapping[str, Any]) -> Config:
    if unknown := sorted(set(table) - OPTIONS):
        raise ValueError(f"clé inconnue {unknown[0]!r}")
    language, model, path = table.get("language", DEFAULT_LANGUAGE), table.get("model", DEFAULT_MODEL), table.get("path")
    engine = table.get("engine", DEFAULT_ENGINE)
    if not isinstance(language, str) or not re.fullmatch(r"auto|[a-z]{2,3}", language):
        raise ValueError("language : un code de langue (fr, en…) ou auto")
    if model not in MODELS:
        raise ValueError(f"model : {' ou '.join(MODELS)}")
    if path is not None and (not isinstance(path, str) or not path):
        raise ValueError("path : un dossier")
    if engine not in ENGINES:
        raise ValueError(f"engine : {' ou '.join(ENGINES)}")
    return Config(language, model, path, engine)
