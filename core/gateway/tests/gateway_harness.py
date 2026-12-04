"""The one harness of the gateway's tests: a client on the bricks of the `world`, and the instance's variants. A pytest plugin, loaded by
the root `conftest.py` (a `conftest.py` of its own would clash with the root's for mypy).

The gateway's tests check its translation (a request reaches the right brick verb as the Director, the brick's view is served as its
JSON, a refusal gets its status), not what a brick does: that is the bricks' own tests (`domain/tests/`)."""

import contextlib
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from debussy.build import Debussy
from debussy.kernel.director import Directors
from debussy.kernel.instance import read as read_instance
from debussy.kernel.settings import Settings
from debussy_gateway import openapi
from debussy_gateway.app import create_app

if TYPE_CHECKING:
    from conftest import World


class Served:
    """The bricks a gateway of the suite serves: those `now` names, the test's that holds it (every other read is theirs)."""

    def __init__(self) -> None:
        self.now: Debussy | None = None

    def __getattr__(self, name: str) -> Any:
        return getattr(self.now, name)


# The suite's gateways without a door or a background loop, each serving the bricks of the test that holds it: an app costs 0.1 s to
# assemble and answer its first request (FastAPI analyses every route), most of a gateway test's time; its routes keep nothing.
GATEWAYS: list[tuple[FastAPI, Served]] = []


@pytest.fixture
def gateway(world: World) -> Iterator[Callable[..., TestClient]]:
    """A client on the gateway for `debussy` (default: the world's), with no background pass or update check unless asked for, and no
    door unless the Directors' logins (`directors`) are given (ADR 0027, 0107). Without them, the gateway is one of the suite's (`GATEWAYS`): the
    first a test asks for, its second…, each serving the `debussy` it was asked for, its client open for the test (a client not
    entered starts a thread and an event loop for each request: 1.5 ms of CPU, for some 1600 requests)."""
    held = 0
    opened = contextlib.ExitStack()

    def make(
        debussy: Debussy | None = None,
        *,
        directors: Directors | None = None,
        sweep_every: float = 0,
        update_every: float = 0,
        repository_every: float = 0,
        watch_every: float = 0,
    ) -> TestClient:
        nonlocal held
        if directors is not None or sweep_every or update_every or repository_every or watch_every:
            served_now = debussy or world.debussy
            return TestClient(
                create_app(
                    served_now,
                    directors=directors,
                    sweep_every=sweep_every,
                    update_every=update_every,
                    repository_every=repository_every,
                    watch_every=watch_every,
                )
            )
        if held == len(GATEWAYS):
            served = Served()
            GATEWAYS.append((create_app(cast(Debussy, served), sweep_every=0, update_every=0, repository_every=0, watch_every=0), served))
        app, served = GATEWAYS[held]
        served.now, held = debussy or world.debussy, held + 1
        opened.callback(setattr, served, "now", None)  # the test's bricks let go with it
        return opened.enter_context(TestClient(app))  # its lifespan starts nothing: no pass, no update check, no watch

    with opened:
        yield make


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


@pytest.fixture(scope="session")
def contract() -> dict[str, Any]:
    """The gateway's OpenAPI document (`debussy_gateway.openapi`, the console's types' source), built once for a worker: it costs a
    second or more, and the tests that read it only read it."""
    return openapi.document()
