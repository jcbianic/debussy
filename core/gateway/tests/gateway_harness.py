"""The one harness of the gateway's tests: a client on the bricks of the `world`, and the instance's variants. A pytest plugin, loaded by
the root `conftest.py` (a `conftest.py` of its own would clash with the root's for mypy).

The gateway's tests check its translation (a request reaches the right brick verb as the Director, the brick's view is served as its
JSON, a refusal gets its status), not what a brick does: that is the bricks' own tests (`domain/tests/`)."""

import asyncio
import contextlib
import contextvars
import fcntl
import json
import warnings
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import httpx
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


class Asked(httpx.BaseTransport):
    """An app asked in the test's own thread: on the test's one event loop, each request in a context of its own as a server gives it, with no
    lifespan; what the route leaves to do after its answer is done when the test has it. `TestClient` starts a thread and a loop, which cost
    a gateway test more than the route it asks."""

    def __init__(self, app: FastAPI, loop: asyncio.Runner) -> None:
        self._app, self._loop = httpx.ASGITransport(app), loop

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        async def answered() -> httpx.Response:
            got = await self._app.handle_async_request(request)
            if left := asyncio.all_tasks() - {asyncio.current_task()}:
                await asyncio.wait_for(asyncio.gather(*left), 5)
            return httpx.Response(got.status_code, headers=got.headers, content=await got.aread())

        return self._loop.run(answered(), context=contextvars.copy_context())


# The suite's gateways without a door or a background loop, each serving the bricks of the test that holds it: an app costs some 20 ms to
# assemble, and a few more for each route it answers first (FastAPI draws it then, `lanes.Route`); its routes keep nothing.
GATEWAYS: list[tuple[FastAPI, Served]] = []


@pytest.fixture
def gateway(world: World) -> Iterator[Callable[..., httpx.Client]]:
    """A client on the gateway for `debussy` (default: the world's), with no background pass or update check unless asked for, and no
    door unless the Directors' logins (`directors`) are given (ADR 0027, 0107). Without them, the gateway is one of the suite's (`GATEWAYS`): the
    first a test asks for, its second…, each serving the `debussy` it was asked for, in the test's own thread (`Asked`)."""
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
    ) -> httpx.Client:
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
        opened.callback(setattr, served, "now", None)
        return httpx.Client(transport=Asked(app, loop), base_url="http://testserver", follow_redirects=True)

    with asyncio.Runner() as loop, opened:
        yield make


@pytest.fixture
def client(gateway: Callable[..., httpx.Client]) -> httpx.Client:
    return gateway()


@pytest.fixture
def instance_of(world: World, gateway: Callable[..., httpx.Client], tmp_path: Path) -> Callable[..., httpx.Client]:
    """A client for the instance defined in `tmp_path/demo` (state in `tmp_path/state`); `toml` is the rest of its `debussy.toml`."""

    def make(toml: str = "") -> httpx.Client:
        folder = tmp_path / "demo"
        folder.mkdir(exist_ok=True)
        (folder / "debussy.toml").write_text(f'[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n{toml}')
        return gateway(world.debussy_for(Settings(home=None, runtime=tmp_path / "state", instance=read_instance(folder))))

    return make


@pytest.fixture
def demo(instance_of: Callable[..., httpx.Client]) -> httpx.Client:
    return instance_of()


@pytest.fixture
def demo_folder(tmp_path: Path) -> Path:
    """The folder of the instance `instance_of` defines."""
    return tmp_path / "demo"


@pytest.fixture(scope="session")
def contract(pytestconfig: pytest.Config, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """The gateway's OpenAPI document (`debussy_gateway.openapi`, the console's types' source), drawn once for the workers of a run, a warning
    an error: it costs a second or more and 50 MB, and the tests that read it only read it."""
    folder = tmp_path_factory.getbasetemp()
    if hasattr(pytestconfig, "workerinput"):  # a worker of xdist: its folder is in the run's
        folder = folder.parent
    with (folder / "contract.json").open("a+") as kept, warnings.catch_warnings():
        fcntl.flock(kept, fcntl.LOCK_EX)  # the first that asks for it draws it, the next ones wait for it
        kept.seek(0)
        if not (text := kept.read()):
            warnings.simplefilter("error")
            kept.write(text := json.dumps(openapi.document()))
    return cast(dict[str, Any], json.loads(text))
