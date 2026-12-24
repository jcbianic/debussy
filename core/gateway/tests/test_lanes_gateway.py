"""The turns the gateway's reads take (lanes.py, ADR 0095 D4): a GET of the ledger one at a time in the readers' lane, one held a lease
beside it, a read outside the ledger and a write beside them; one that costs less than its hop answered on the loop; every other sync route
in one hop, drawn by FastAPI when it is first read; the default limiter bounded."""

import asyncio
import inspect
import subprocess
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor, wait
from typing import cast

import anyio.to_thread
import httpx
import pytest
from fastapi import APIRouter, FastAPI
from fastapi.dependencies.utils import get_dependant
from fastapi.exceptions import FastAPIError
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient
from starlette.routing import Match
from starlette.types import Scope

from conftest import touching
from debussy.kernel.director import Directors
from debussy.session import Start, Tell
from debussy_gateway import lanes
from debussy_gateway.app import create_app
from debussy_gateway.director import cookie


class Visits:
    """Routes of the lanes' class that say how many of them ran at once, in which lane and in which threads; `/hold/{n}` waits for its gate."""

    def __init__(self) -> None:
        self.inside, self.most, self.lanes, self.threads = 0, 0, set[str](), list[int]()
        self.entered = {n: threading.Event() for n in range(3)}
        self.gates = {n: threading.Event() for n in range(3)}
        self._lock = threading.Lock()
        r = APIRouter(route_class=lanes.Route)
        r.get("/cards/{n}")(self.visit(lambda n: time.sleep(0.005)))
        r.get("/hold/{n}")(self.visit(self.hold))
        r.get("/outside/{n}")(self.visit(lambda n: None))
        r.get("/small/{n}")(self.visit(lambda n: None))
        r.post("/cards/{n}")(self.visit(lambda n: None))
        self.app = FastAPI()
        self.app.include_router(r)

    def hold(self, n: int) -> None:
        self.entered[n].set()
        self.gates[n].wait(5)

    def visit(self, then: Callable[[int], object]) -> Callable[[int], int]:
        def route(n: int) -> int:
            with self._lock:
                self.inside += 1
                self.most = max(self.most, self.inside)
                self.lanes.add(lanes.in_lane.get())
                self.threads.append(threading.get_ident())
            try:
                then(n)
            finally:
                with self._lock:
                    self.inside -= 1
            return n

        return route

    async def until_inside(self, n: int) -> None:
        assert await asyncio.to_thread(self.entered[n].wait, 5), f"/hold/{n} never ran"


def asked(visits: Visits, play: Callable[[httpx.AsyncClient], object]) -> None:
    asked_of(visits.app, play)


def asked_of(app: FastAPI, play: Callable[[httpx.AsyncClient], object]) -> None:
    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://gateway") as client:
            await play(client)  # type: ignore[misc]

    asyncio.run(run())


@pytest.fixture
def outside(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(lanes.OUTSIDE, "/outside/{n}", "a test's")


def test_the_reads_of_the_ledger_take_turns():
    visits = Visits()

    async def play(client: httpx.AsyncClient) -> None:
        assert all(r.status_code == 200 for r in await asyncio.gather(*(client.get(f"/cards/{n}") for n in range(8))))

    asked(visits, play)
    assert visits.most == 1 and visits.lanes == {"/cards/{n}"}


def test_a_read_outside_the_ledger_and_a_write_go_beside_a_read_that_holds_the_lane(outside, monkeypatch):
    monkeypatch.setattr(lanes, "LEASE", 60.0)  # the read held never moves beside
    visits = Visits()

    async def play(client: httpx.AsyncClient) -> None:
        held = asyncio.ensure_future(client.get("/hold/0"))
        await visits.until_inside(0)
        beside = await asyncio.wait_for(asyncio.gather(client.get("/outside/1"), client.post("/cards/2")), 5)
        assert [r.json() for r in beside] == [1, 2]
        visits.gates[0].set()
        assert (await held).json() == 0

    asked(visits, play)
    assert visits.lanes == {"/hold/{n}", ""}


def test_a_read_answered_at_once_waits_for_no_turn_and_runs_on_the_loop(monkeypatch):
    monkeypatch.setitem(lanes.AT_ONCE, "/small/{n}", "a test's")
    monkeypatch.setattr(lanes, "LEASE", 60.0)
    visits = Visits()

    async def play(client: httpx.AsyncClient) -> None:
        held = asyncio.ensure_future(client.get("/hold/0"))
        await visits.until_inside(0)
        assert (await client.get("/small/1")).json() == 1
        assert visits.threads[0] != visits.threads[1] == threading.get_ident()
        visits.gates[0].set()
        assert (await held).json() == 0

    asked(visits, play)
    assert visits.lanes == {"/hold/{n}", ""}


def test_what_is_answered_at_once_starts_no_process_reads_no_row_and_opens_three_files_at_most(world, tmp_path, monkeypatch):
    """On the loop, a read holds every other request: what each takes is held here. Three files: the key, for the door then for the route, and
    an image. And what one of them asks git once, the commit that runs, the start has asked, in a thread."""
    about, asked, directors = world.debussy.instance.about, list[int](), Directors(tmp_path)

    def noted():
        asked.append(threading.get_ident())
        return about()

    monkeypatch.setattr(world.debussy.instance, "about", noted)
    badge = directors.found("ada", "Ada", "un mot de passe")
    directors.set_avatar("ada", b"\x89PNG\r\n\x1a\n", "image/png")
    still = {"sweep_every": 0, "update_every": 0, "repository_every": 0, "watch_every": 0, "timing_every": 0}
    with TestClient(
        create_app(world.debussy, directors=directors, **still, found=dict), cookies={cookie(directors.key()): badge}
    ) as gateway:
        assert gateway.portal is not None
        assert len(asked) == 1 and asked[0] != gateway.portal.call(threading.get_ident)
        for path in lanes.AT_ONCE:
            with touching() as first:
                assert gateway.get(path).status_code == 200  # which draws the route, and reads what is kept from then on
            assert [t for t in first if t.startswith(("subprocess.", "os.posix_spawn", "os.system"))] == [], (path, first)
            with touching() as touched, world.debussy.metered() as took:
                gateway.get(path)
            assert [t for t in touched if not t.startswith("open ")] == [] and len(touched) <= 3, (path, touched)
            assert took.statements <= (path in {"/instance", "/instance/extensions"}), path  # one `PRAGMA`: the ledger's version
        with world.debussy.metered() as took:
            assert gateway.get("/boards").status_code == 200
        assert took.statements > 1  # what a read of the ledger takes is seen from here
    assert not lanes.AT_ONCE.keys() & lanes.OUTSIDE.keys()


def test_a_read_that_held_the_lane_a_lease_moves_beside_it_and_two_reads_run_at_most(monkeypatch):
    monkeypatch.setattr(lanes, "LEASE", 0.01)
    visits = Visits()

    async def play(client: httpx.AsyncClient) -> None:
        first, second = asyncio.ensure_future(client.get("/hold/0")), asyncio.ensure_future(client.get("/hold/1"))
        await visits.until_inside(0)
        await visits.until_inside(1)  # the first moved beside, the second has the lane
        third = asyncio.ensure_future(client.get("/cards/2"))
        await asyncio.sleep(0.05)  # leases go by: the slot beside is taken, the second keeps the lane
        visits.gates[0].set()
        visits.gates[1].set()
        assert [r.json() for r in await asyncio.gather(first, second, third)] == [0, 1, 2]

    asked(visits, play)
    assert visits.most == 2


def test_the_reads_of_the_ledger_answer_while_the_history_of_the_skills_is_read(world, monkeypatch):
    """The first GET /skills/sources/usage of an instance reads the stream of every run it ever had."""
    monkeypatch.setattr(lanes, "LEASE", 60.0)  # nothing moves beside: what would hold the lane would hold it to the end
    run = world.sessions.tell(Tell(name="one", text="go", owner="ticket:1", role="lead", start=Start(cwd="/w"))).run
    world.agent.finish(run, result="ok")
    world.sweep()
    reading, gate, skills = threading.Event(), threading.Event(), world.agent.skills

    def held(ref: object) -> object:
        reading.set()
        assert gate.wait(5)
        return skills(ref)

    world.agent.skills = held

    async def play(client: httpx.AsyncClient) -> None:
        usage = asyncio.ensure_future(client.get("/skills/sources/usage"))
        assert await asyncio.to_thread(reading.wait, 5)
        reads = await asyncio.wait_for(asyncio.gather(client.get("/boards"), client.get("/sessions"), client.get("/cards")), 5)
        assert [r.status_code for r in reads] == [200, 200, 200] and not usage.done()
        gate.set()
        assert (await usage).status_code == 200

    asked_of(create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0, found=dict), play)


def test_a_read_in_the_lane_that_starts_a_process_is_a_fault():
    from conftest import FAULTS

    r = APIRouter(route_class=lanes.Route)

    @r.get("/started")
    def started() -> None:
        subprocess.run(["true"], check=True)

    app = FastAPI()
    app.include_router(r)
    assert TestClient(app).get("/started").status_code == 200
    faults, FAULTS[:] = list(FAULTS), []
    assert faults == ["GET /started, in the readers' lane, reached subprocess.Popen true: it belongs in debussy_gateway.lanes.OUTSIDE"]


def test_every_route_of_the_gateway_runs_in_one_hop_and_every_read_outside_is_one_of_its_gets(world):
    routes = [r for r in iter_route_contexts(create_app(world.debussy, found=dict).routes) if r.endpoint]
    assert all(inspect.iscoroutinefunction(r.endpoint) for r in routes)  # FastAPI hops to a thread for a plain def, then again to check
    asked = {d.call for r in routes if isinstance(r.original_route, APIRoute) for d in r.original_route.dependant.dependencies}
    assert asked and all(inspect.iscoroutinefunction(call) for call in asked)  # and once more for a dependency (`Who`)
    gets = {
        r.path for r in routes if r.endpoint and "GET" in (r.methods or ()) and not inspect.iscoroutinefunction(inspect.unwrap(r.endpoint))
    }
    assert {*lanes.OUTSIDE, *lanes.AT_ONCE} <= gets


def test_a_request_tries_once_each_the_patterns_of_the_routes_that_open_as_its_path(world, monkeypatch):
    """The gateway has some 275 routes, and a request asks each until its own: their patterns cost more than most of its reads."""
    tried, matches = list[APIRoute](), APIRoute.matches

    def trying(route: APIRoute, scope: Scope) -> tuple[Match, Scope]:
        tried.append(route)
        return matches(route, scope)

    monkeypatch.setattr(APIRoute, "matches", trying)
    gateway = TestClient(create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0, found=dict))
    for path, status in {"/plan/recruits": 200, "/account": 200, "/boards/nope/workflow": 404, "/queue/jobs": 200}.items():
        tried.clear()
        assert gateway.get(path).status_code == status
        assert {r.path.split("/")[1] for r in tried} == {"health", path.split("/")[1]}  # /health: the app's own, of FastAPI's class
        assert len(tried) == len(set(map(id, tried)))
    # what turns a path away leaves the rest to FastAPI: a method no route of the path has, a path nobody serves, a slash too many
    assert [gateway.delete("/limits").status_code, gateway.get("/plans").status_code] == [405, 404]
    assert gateway.get("/boards/", follow_redirects=False).headers["location"].endswith("/boards")


def test_the_default_limiter_is_bounded_while_the_gateway_serves(world):
    with TestClient(create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0, found=dict)) as c:
        assert c.portal is not None
        assert c.portal.call(anyio.to_thread.current_default_thread_limiter).total_tokens == lanes.THREADS


def drawn(monkeypatch: pytest.MonkeyPatch, meanwhile: Callable[[], object] = lambda: None) -> list[str]:
    """The path of each route FastAPI draws from its signature from now on, one entry a time; `meanwhile` runs within each drawing."""
    paths: list[str] = []

    def counted(*, path: str, **kwargs):
        paths.append(path)
        meanwhile()
        return get_dependant(path=path, **kwargs)

    monkeypatch.setattr("fastapi.routing.get_dependant", counted)
    return paths


def test_a_route_is_drawn_once_when_it_is_first_read(world, monkeypatch):
    paths = drawn(monkeypatch)
    with TestClient(create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0, found=dict)) as c:
        assert not {"/boards", "/cards/{id}"} & set(paths)
        assert [c.get("/boards").status_code for _ in range(2)] == [200, 200]
    assert paths.count("/boards") == 1 and "/cards/{id}" not in paths


def test_a_route_read_while_it_is_drawn_waits_for_its_drawing(monkeypatch):
    r = APIRouter(route_class=lanes.Route)
    r.get("/met/{n}")(lambda n: n)
    route, met = cast(lanes.Route, r.routes[0]), list[Future[object]]()
    with ThreadPoolExecutor(1) as pool:

        def another_thread_reads_it() -> None:
            met.append(pool.submit(getattr, route, "app"))
            wait(met, 0.05)  # time to fail, were it not to wait

        paths = drawn(monkeypatch, another_thread_reads_it)
        assert route.app is met[0].result(5)
    assert paths == ["/met/{n}"]


def test_a_route_that_cannot_be_drawn_says_why_to_each_who_reads_it():
    def odd(x: Visits) -> None: ...

    r = APIRouter(route_class=lanes.Route)
    r.get("/odd")(odd)
    for _ in range(2):
        with pytest.raises(FastAPIError, match="Invalid args for response field"):
            _ = cast(lanes.Route, r.routes[0]).app
