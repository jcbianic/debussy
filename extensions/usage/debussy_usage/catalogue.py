"""catalogue: the words the console's sources allow an event to be named by (D4 of ADR 0086): each literal `data-test` and each literal
`name` of a `<BaseFold`. `catalogue` is pure, on (file, text) pairs; `read` is the adapter that reads the sources."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from debussy.kernel.extension import console_layers
from debussy.kernel.settings import console_dir

if TYPE_CHECKING:
    from debussy.kernel.settings import Settings

INTERACTIVE = {"button", "a", "UButton", "ULink", "NuxtLink", "UCheckbox", "USwitch", "UTabs", "input", "select", "summary"}
WORD = r"[a-z][a-z0-9-]{0,63}"
DATA_TEST = re.compile(rf'(?<![:\w-])data-test="({WORD})"')  # `:data-test` and `v-bind:data-test` are dynamic: never read
FOLD = re.compile(rf'<BaseFold\b[^>]*?(?<![:\w-])name="({WORD})"', re.DOTALL)
TAG = re.compile(r"<([A-Za-z][\w.-]*)")
SKIPPED = {"node_modules", ".nuxt", ".output"}


@dataclass
class Element:
    files: set[str] = field(default_factory=set)
    interactive: bool = False


@dataclass
class Catalogue:
    elements: dict[str, Element] = field(default_factory=dict)
    blocks: set[str] = field(default_factory=set)


def catalogue(sources: Iterable[tuple[str, str]]) -> Catalogue:
    """The literal `data-test`s (with their files and whether one is on an interactive tag) and the fold names of `sources`."""
    found = Catalogue()
    for name, text in sources:
        for m in DATA_TEST.finditer(text):
            tags = TAG.findall(text[: m.start()])
            element = found.elements.setdefault(m.group(1), Element())
            element.files.add(name)
            element.interactive = element.interactive or (bool(tags) and tags[-1] in INTERACTIVE)
        found.blocks.update(m.group(1) for m in FOLD.finditer(text))
    return found


def read(settings: Settings) -> Catalogue:
    """The catalogue of the console this instance is built with: `app/` and `layers/` of its sources, and the extensions' layers."""
    base = console_dir(settings.home, settings.runtime)
    roots = [base / "app", base / "layers", *console_layers(settings.instance)]
    files = sorted({f for root in roots for f in root.rglob("*.vue") if not SKIPPED & set(f.parts)})
    return catalogue((str(f), f.read_text(encoding="utf-8")) for f in files)
