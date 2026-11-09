"""The one harness of the gateway's tests: a client on the bricks of the `world`, and the instance's variants.

The gateway's tests check its translation (a request reaches the right brick verb as the Director, the brick's view is served as its
JSON, a refusal gets its status), not what a brick does: that is the bricks' own tests (`domain/tests/`)."""

from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from debussy.build import Debussy
from debussy.kernel.instance import read as read_instance
from debussy.kernel.settings import Settings
from debussy_gateway.app import create_app


@pytest.fixture
def gateway(world) -> Callable[..., TestClient]:
    """A client on the gateway for `debussy` (default: the world's), with no background pass or update check unless asked for."""

    def make(debussy: Debussy | None = None, *, sweep_every: float = 0, update_every: float = 0) -> TestClient:
        return TestClient(create_app(debussy or world.debussy, sweep_every=sweep_every, update_every=update_every))

    return make


@pytest.fixture
def client(gateway) -> TestClient:
    return gateway()


@pytest.fixture
def instance_of(world, gateway, tmp_path) -> Callable[..., TestClient]:
    """A client for the instance defined in `tmp_path/demo` (state in `tmp_path/state`); `toml` is the rest of its `debussy.toml`."""

    def make(toml: str = "") -> TestClient:
        folder = tmp_path / "demo"
        folder.mkdir(exist_ok=True)
        (folder / "debussy.toml").write_text(f'[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n{toml}')
        return gateway(world.debussy_for(Settings(home=None, runtime=tmp_path / "state", instance=read_instance(folder))))

    return make


@pytest.fixture
def demo(instance_of) -> TestClient:
    return instance_of()


@pytest.fixture
def demo_folder(tmp_path) -> Path:
    """The folder of the instance `instance_of` defines."""
    return tmp_path / "demo"
