"""A real Debussy on a temporary runtime for the extension's tests (the core's fixtures do not reach `extensions/`)."""

from types import SimpleNamespace

import pytest

import debussy_usage
from debussy.build import Debussy, build, init_ledger
from debussy.kernel.instance import read
from debussy.kernel.settings import Settings


@pytest.fixture
def make(tmp_path):
    """`make(toml)`: a Debussy whose instance declares `toml`, with `usage` provided by the environment; home is none."""

    def _make(toml: str = "[extensions.usage]\n") -> Debussy:
        folder = tmp_path / "demo"
        folder.mkdir(exist_ok=True)
        (folder / "debussy.toml").write_text(f'[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n{toml}')
        settings = Settings(home=None, runtime=tmp_path / "state", instance=read(folder))
        settings.runtime.mkdir(exist_ok=True)
        init_ledger(settings)
        debussy = build(settings)
        debussy.extensions.load(settings.instance, debussy, found=lambda: {"usage": lambda: debussy_usage.wire})
        return debussy

    return _make


def fake(settings) -> SimpleNamespace:
    return SimpleNamespace(settings=settings)
