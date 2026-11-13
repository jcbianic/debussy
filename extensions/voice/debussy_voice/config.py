"""config: what the instance writes in `[extensions.voice]`, read and refused here (pure).

    [extensions.voice]
    language = "fr"      # the language spoken: a two or three letter code, or "auto" (the engine guesses); default "fr"
    model = "small"      # the model to fetch and run: base | small; default "small"
    path = "/models/x"   # optional: a folder that holds a model already (model.bin…); nothing is then fetched

`read(table)` returns `Config` or raises `ValueError` with the cause in French, which `wire` lets through: Debussy starts without the
extension and `debussy instance show` says why."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

DEFAULT_LANGUAGE = "fr"
DEFAULT_MODEL = "small"
MODELS = ("base", "small")  # the sizes of faster-whisper the instance may name
OPTIONS = {"language", "model", "path"}


@dataclass(frozen=True)
class Config:
    language: str = DEFAULT_LANGUAGE
    model: str = DEFAULT_MODEL
    path: str | None = None


def read(table: Mapping[str, Any]) -> Config:
    if unknown := sorted(set(table) - OPTIONS):
        raise ValueError(f"clé inconnue {unknown[0]!r}")
    language, model, path = table.get("language", DEFAULT_LANGUAGE), table.get("model", DEFAULT_MODEL), table.get("path")
    if not isinstance(language, str) or not re.fullmatch(r"auto|[a-z]{2,3}", language):
        raise ValueError("language : un code de langue (fr, en…) ou auto")
    if model not in MODELS:
        raise ValueError(f"model : {' ou '.join(MODELS)}")
    if path is not None and (not isinstance(path, str) or not path):
        raise ValueError("path : un dossier")
    return Config(language, model, path)
