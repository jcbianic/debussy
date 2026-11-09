"""The one harness of the gateway's tests: a client on the bricks of the `world`, and the instance's variants. A pytest plugin, loaded by
the root `conftest.py` (a `conftest.py` of its own would clash with the root's for mypy).

The gateway's tests check its translation (a request reaches the right brick verb as the Director, the brick's view is served as its
JSON, a refusal gets its status), not what a brick does: that is the bricks' own tests (`domain/tests/`)."""

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from debussy.build import Debussy
from debussy.kernel.director import Credentials
from debussy.kernel.instance import read as read_instance
from debussy.kernel.settings import Settings
from debussy_gateway.app import create_app

if TYPE_CHECKING:
    from conftest import World


@pytest.fixture
def gateway(world: World) -> Callable[..., TestClient]:
    """A client on the gateway for `debussy` (default: the world's), with no background pass or update check unless asked for, and no
    door unless the Director's `credentials` are given (ADR 0027)."""

    def make(
        debussy: Debussy | None = None, *, credentials: Credentials | None = None, sweep_every: float = 0, update_every: float = 0
    ) -> TestClient:
        app = create_app(debussy or world.debussy, credentials=credentials, sweep_every=sweep_every, update_every=update_every)
        return TestClient(app)

    return make


@pytest.fixture
def client(gateway: Callable[..., TestClient]) -> TestClient:
    return gateway()


@pytest.fixture
def instance_of(world: World, gateway: Callable[..., TestClient], tmp_path: Path) -> Callable[..., TestClient]:
    """A client for the instance defined in `tmp_path/demo` (state in `tmp_path/state`); `toml` is the rest of its `debussy.toml`."""

    def make(toml: str = "") -> TestClient:
        folder = tmp_path / "demo"
        folder.mkdir(exist_ok=True)
        (folder / "debussy.toml").write_text(f'[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n{toml}')
        return gateway(world.debussy_for(Settings(home=None, runtime=tmp_path / "state", instance=read_instance(folder))))

    return make


@pytest.fixture
def demo(instance_of: Callable[..., TestClient]) -> TestClient:
    return instance_of()


@pytest.fixture
def demo_folder(tmp_path: Path) -> Path:
    """The folder of the instance `instance_of` defines."""
    return tmp_path / "demo"
