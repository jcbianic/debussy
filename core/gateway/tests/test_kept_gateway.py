"""The answers given again while the ledger's mark stands (kept.py, ADR 0126): read once a mark, apart for each caller of a route that
takes it, let go when the ledger moves or they are old, never kept of a refusal nor before the mark is known; and the last one, given to
the console's server that draws a page, whatever moved but by a Director's act, and read again by the gateway itself before it is too old."""

import asyncio
import inspect
import itertools
import time
from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi import Request, Response
from fastapi.routing import APIRoute, iter_route_contexts

from debussy.card import NewCard
from debussy.instance import Aligned
from debussy.kernel import director as kernel
from debussy.kernel.director import Directors
from debussy.session import Start, Tell
from debussy_gateway import kept
from debussy_gateway.app import create_app
from debussy_gateway.director import caller

BOARD = '[board]\nname = "b"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\n'


def marked(client):
    """`client`, once its watch has read the mark: nothing is kept before."""
    with client.stream("GET", "/changes") as r:
        assert next(line for line in r.iter_lines() if line.startswith("data: "))
    return client


@pytest.fixture
def reads(world, monkeypatch):
    """The board `b`, and each reading of its cards by state (`/cards/counts`, which takes its caller: them), of the queue's ceilings
    (`/queue/ceilings`, the same for all) or of the machine (`/host`, of which no mark tells)."""
    world.define("b", BOARD)
    asked: list[object] = []

    def noted(brick, verb):
        read = getattr(brick, verb)

        def noting(*who):
            asked.append(who[0] if who else verb)
            return read(*who)

        monkeypatch.setattr(brick, verb, noting)

    noted(world.cards.reads, "counts")
    noted(world.queue, "ceilings")
    noted(world.host, "now")
    return asked


@pytest.fixture
def now(monkeypatch) -> list[float]:
    """The time the kept answers read, a list of one, and nobody else: the loop's goes on."""
    at = [0.0]
    monkeypatch.setattr(kept, "time", SimpleNamespace(monotonic=lambda: at[0]))
    return at


def test_an_answer_is_given_again_while_the_ledger_stands_and_read_again_once_it_moves(world, gateway, reads):
    with gateway(watch_every=60) as client:
        marked(client)
        first, again = client.get("/cards/counts"), client.get("/cards/counts")
        assert len(reads) == 1 and first.content == again.content
        said = [[(k, v) for k, v in r.headers.multi_items() if k != "server-timing"] for r in (first, again)]
        assert said[0] == said[1] and len(again.headers.get_list("server-timing")) == len(again.headers.get_list("x-debussy-mark")) == 1
        assert client.get("/cards/counts?of=another").status_code == 200 and len(reads) == 2, "another query is another answer"
        world.cards.create(NewCard(title="Une carte", board="b"))  # the watch, asleep, sees none
        assert client.get("/cards/counts").json()["boards"] == {"b": {"todo": 1}} and len(reads) == 3
        assert client.post("/cards", json={"title": "Deux", "board": "b"}).status_code == 201
        assert client.get("/cards/counts").json()["boards"] == {"b": {"todo": 2}}, "whoever wrote reads what they wrote"


def test_an_answer_is_read_again_once_it_is_old(gateway, reads, now):
    with gateway(watch_every=60) as client:
        marked(client)
        for n in range(3):
            now[0] = n * kept.AGE
            assert client.get("/queue/ceilings").status_code == 200 and reads == ["ceilings"] * (n + 1)


def test_nothing_is_kept_until_the_mark_is_known(client, reads):
    assert [client.get("/queue/ceilings").status_code for _ in range(2)] == [200] * 2 and reads == ["ceilings"] * 2
    assert [client.get("/host", headers={kept.RENDER: "1"}).status_code for _ in range(2)] == [200] * 2 and reads[2:] == ["now"] * 2


def test_a_write_that_moves_an_instance_s_file_alone_lets_go_of_what_is_kept(world, gateway, reads):
    """The ledger's mark says nothing of it: whoever wrote it reads it at once, not at the watch's next turn."""
    file = ["1"]
    with gateway(replace(world.debussy, mark=lambda: file[0], ledger_mark=lambda: "1"), watch_every=60) as client:
        marked(client)
        assert [client.get("/queue/ceilings").status_code for _ in range(2)] == [200] * 2 and reads == ["ceilings"]
        file[0] = "2"
        assert client.post("/cards", json={"title": "Une carte", "board": "b"}).status_code == 201
        assert client.get("/queue/ceilings").status_code == 200 and reads == ["ceilings"] * 2


def test_the_last_steps_of_a_run_are_read_anew_from_its_stream_which_moves_no_mark(world, gateway, monkeypatch):
    told, read, asked = world.sessions.tell(Tell(name="s", text="Travaille.", start=Start(cwd="/w"))), world.sessions.get, []

    def noting(key, steps):
        asked.append(steps)
        return read(key, steps=steps)

    monkeypatch.setattr(world.sessions, "get", noting)
    with gateway(watch_every=60) as client:
        marked(client)
        for step in ("Premier pas.", "Second pas."):
            world.agent.say(told.run, step)
            said = client.get(f"/sessions/{told.session}?steps=1").json()["steps"]
            assert [s["text"] for s in said] == [step] and client.get(f"/sessions/{told.session}?steps=0").json()["steps"] == []
    assert asked == [1, 0, 1], "the session alone, which the ledger says, is given again"


def test_a_page_is_drawn_on_the_last_answer_though_the_ledger_moved_but_by_a_director_s_act(world, gateway, reads, now):
    with gateway(watch_every=60) as client:
        marked(client)

        def drawn():  # what the console's server is answered, and whether it was read for it
            r = client.get("/cards/counts", headers={"x-debussy-render": "1"})  # as the console writes it (`utils/serverRead.ts`)
            assert r.headers["x-debussy-mark"] == client.get("/health").headers["x-debussy-mark"], "where the ledger stands now"
            return r.json()["boards"].get("b", {}).get("todo", 0), "x-debussy-past" not in r.headers

        assert drawn() == (0, True), "never answered yet: read"
        world.cards.create(NewCard(title="Une carte", board="b"))  # the watch, asleep, sees none
        assert client.post("/director", json={"login": "jc", "password": "x"}).status_code == 204, "no act: another moved the ledger"
        assert drawn() == (0, False), "and told so: the page reads it again once it lives"
        assert client.get("/cards/counts").json()["boards"] == {"b": {"todo": 1}}, "whoever draws none reads"
        assert drawn() == (1, True) and len(reads) == 2
        assert client.post("/cards", json={"title": "Deux", "board": "b"}).status_code == 201
        assert drawn() == (2, True), "who acted never sees what was before"
        world.cards.create(NewCard(title="Trois", board="b"))
        now[0] = kept.AGE
        assert drawn() == (3, True), "too old: read"
        now[0] = 9 * kept.AGE
        assert drawn() == (3, False) and len(reads) == 4, "nothing moved: the last one, read again for what the clock alone says"


def test_a_page_is_drawn_on_what_the_machine_said_a_moment_ago_which_no_one_else_is_given(world, gateway, reads, now, monkeypatch):
    monkeypatch.setattr(world.debussy.instance, "align", lambda caller: Aligned(start="a", end="b"))
    with gateway(watch_every=60) as client:
        marked(client)

        def drawn() -> bool:  # whether the console's server is given an answer of before
            r = client.get("/host", headers={kept.RENDER: "1"})
            assert r.status_code == 200 and r.json()["cores"]
            return kept.PAST in r.headers

        assert client.get("/host").status_code == 200 and reads == ["now"]
        assert drawn() and len(reads) == 1, "whoever asked for it, and told so: the page reads it again once it lives"
        assert client.get("/host").status_code == 200 and len(reads) == 2, "nothing says that it stands"
        now[0] = kept.AGE
        assert not drawn() and len(reads) == 3, "too old"
        assert client.post("/cards", json={"title": "Une carte", "board": "b"}).status_code == 201
        assert not drawn() and len(reads) == 4, "who acted never sees what was before"
        assert client.post("/instance/align").status_code == 200
        assert not drawn() and len(reads) == 5, "a pull moves no mark, but where the instance stands"
        assert client.get("/host?fresh=1").status_code == 200 and len(reads) == 6
        assert not drawn() and len(reads) == 7, "nor does who had it checked"


def test_what_a_page_was_drawn_on_is_read_again_before_it_is_too_old_once_the_ledger_moved(world, gateway, reads, now):
    with gateway(watch_every=60) as client:
        marked(client)

        def looked(after: float) -> int:
            now[0] += after
            client.portal.call(client.app.state.kept.refresh, client.app)
            return len(reads)

        assert client.get("/queue/ceilings").status_code == 200 and looked(kept.AGE) == 1, "no page was drawn on it"
        assert client.get("/cards/counts", headers={kept.RENDER: "1"}).status_code == 200
        assert looked(9 * kept.AGE) == 2, "nothing moved, however old it is"
        world.cards.create(NewCard(title="Une carte", board="b"))  # the watch, asleep, sees none
        assert looked(0) == 3
        world.cards.create(NewCard(title="Deux", board="b"))
        assert looked(0) == 3, "read a moment ago: the next look is soon enough"
        assert looked(kept.AGE - kept.LOOK) == 4
        now[0] += kept.AGE - 1
        world.cards.create(NewCard(title="Trois", board="b"))
        drawn = client.get("/cards/counts", headers={kept.RENDER: "1"})
        assert drawn.json()["boards"] == {"b": {"todo": 2}} and len(reads) == 4, "no page waits for its reading"
        assert client.post("/cards", json={"title": "Quatre", "board": "b"}).status_code == 201
        assert looked(0) == 5, "a Director's act let it go"


def test_what_pages_are_drawn_on_is_looked_at_by_the_gateway_itself_and_what_fails_is_said_and_asked_no_more(
    world, gateway, reads, monkeypatch, caplog
):
    monkeypatch.setattr(kept, "LOOK", 0.01)
    monkeypatch.setattr(kept, "AGE", 0.01)

    def until(holds) -> bool:
        for _ in range(500):
            if holds():
                return True
            time.sleep(0.01)
        return False

    with gateway(watch_every=60) as client:
        marked(client)
        assert client.get("/cards/counts", headers={kept.RENDER: "1"}).status_code == 200
        world.cards.create(NewCard(title="Une carte", board="b"))
        assert until(lambda: len(reads) == 2)
        monkeypatch.setattr(world.cards.reads, "counts", lambda who: 1 / 0)
        world.cards.create(NewCard(title="Deux", board="b"))
        assert until(lambda: "what a page is drawn on could not be read again" in caplog.text)
        assert client.get("/queue/ceilings", headers={kept.RENDER: "1"}).status_code == 200
        world.cards.create(NewCard(title="Trois", board="b"))
        assert until(lambda: reads.count("ceilings") == 2) and caplog.text.count("could not be read again") == 1


def test_so_many_answers_are_kept_ready_at_most_those_of_the_last_pages_asked_as_they_were(monkeypatch):
    monkeypatch.setattr(kept, "READY", 2)
    monkeypatch.setattr(kept, "LOOK", kept.AGE)
    marks = itertools.count(1)

    async def run() -> list[tuple[str, bytes, list[tuple[bytes, bytes]]]]:
        answers, asked = kept.Kept(lambda: str(next(marks))), list[tuple[str, bytes, list[tuple[bytes, bytes]]]]()

        async def read(_: Request) -> Response:
            return Response(b"read")

        async def app(scope, receive, send) -> None:
            asked.append((scope["path"], scope["query_string"], scope["headers"]))
            assert "state" not in scope and await receive() == {"type": "http.request"}
            await send({"type": "http.response.start", "status": 401 if scope["path"] == "/b" else 200, "headers": []})
            await send({"type": "http.response.body", "body": b""})

        for path in ("/a", "/b", "/c"):
            page = request(path, b"q=1")
            page.scope["headers"] = [(b"x-debussy-render", b"1"), (b"cookie", b"badge=1")]
            page.state.caller = "whoever the door knew"
            await answers.answer(page, "", read, drawn=True)
        for _ in range(2):
            await answers.refresh(app)
        return asked

    as_it_came = (b"q=1", [(b"cookie", b"badge=1")])
    assert asyncio.run(run()) == [("/b", *as_it_came), ("/c", *as_it_came), ("/c", *as_it_came)], "refused: asked no more"


def test_a_page_is_given_no_last_answer_of_what_it_reads_fresh(world, gateway, reads):
    with gateway(watch_every=60) as client:
        marked(client)
        card = world.cards.create(NewCard(title="Une carte", board="b")).id
        for path in (f"/cards/{card}", "/assignments"):
            for _ in range(2):
                answer = client.get(path, headers={kept.RENDER: "1"})
                assert answer.status_code == 200 and kept.PAST not in answer.headers, path
                world.cards.create(NewCard(title="Une autre", board="b"))


def test_a_page_waits_for_no_reading_under_way_and_is_given_none_that_began_before_a_director_s_act():
    async def run() -> None:
        at, gate, said = ["1"], asyncio.Event(), iter((b"first", b"second", b"third"))
        answers = kept.Kept(lambda: at[0])

        async def read(_: Request) -> Response:
            say = next(said)
            await gate.wait()
            return Response(say)

        async def asked(**o: bool) -> bytes:
            return bytes((await answers.answer(request(), "", read, **o)).body)

        gate.set()
        assert await asked() == b"first"
        at[0] = "2"
        gate.clear()
        reading = asyncio.create_task(asked())
        await asyncio.sleep(0)
        assert await asyncio.wait_for(asked(drawn=True), 5) == b"first"
        answers.acted()
        gate.set()
        assert await reading == b"second"
        at[0] = "3"
        assert await asked(drawn=True) == b"third"

    asyncio.run(run())


def test_a_route_that_takes_its_caller_answers_each_director_apart_and_the_others_all_at_once(world, gateway, reads, tmp_path, monkeypatch):
    monkeypatch.setattr(kernel, "SCRYPT", (2**4, 8, 1))
    (tmp_path / "director").mkdir()
    (tmp_path / "director" / "director.key").write_text("la-cle\n")
    directors, password = Directors(tmp_path / "director"), "un mot de passe assez long"
    directors.found("alice", "Alice", password)
    directors.welcome(directors.invite("bob", "Bob"), password)
    with gateway(directors=directors, watch_every=60) as door:
        for login in ("alice", "bob"):
            assert door.post("/director", json={"login": login, "password": password}).status_code == 204
            marked(door)
            for _ in range(2):
                assert door.get("/cards/counts").status_code == door.get("/queue/ceilings").status_code == 200
        assert [who if who == "ceilings" else who.ref for who in reads] == ["alice", "ceilings", "bob"]
        world.cards.create(NewCard(title="Une carte", board="b"))
        door.cookies.clear()
        assert door.post("/director", json={"login": "bob", "password": password}).status_code == 204
        drawn = door.get("/cards/counts", headers={kept.RENDER: "1"})
        assert kept.PAST in drawn.headers, "a write of one the door does not know is no Director's act"
        monkeypatch.setattr(kept, "LOOK", kept.AGE)
        door.portal.call(door.app.state.kept.refresh, door.app)
        assert [who.ref for who in reads[3:]] == ["bob"], "read again as its reader"


def request(path: str = "/x", query: bytes = b"") -> Request:
    return Request({"type": "http", "method": "GET", "path": path, "query_string": query, "headers": []})


def test_a_page_is_given_the_last_answer_of_its_own_reader_and_none_of_a_reading_that_failed():
    async def run() -> None:
        marks = itertools.count(1)
        answers = kept.Kept(lambda: str(next(marks)))  # the ledger moves at each request

        async def page(who: str, fails: bool = False) -> bytes:
            async def read(_: Request) -> Response:
                if fails:
                    raise ValueError("a refusal")
                return Response(who.encode())

            return bytes((await answers.answer(request(), who, read, drawn=True)).body)

        with pytest.raises(ValueError, match="a refusal"):
            await page("alice", fails=True)
        assert [await page(who) for who in ("alice", "bob", "alice")] == [b"alice", b"bob", b"alice"]

    asyncio.run(run())


def test_who_asks_what_is_being_read_waits_for_it_and_a_reading_that_fails_is_kept_for_no_one():
    async def run() -> None:
        answers, gate, asked = kept.Kept(lambda: "1"), asyncio.Event(), list[int]()

        async def read(_: Request) -> Response:
            asked.append(len(asked))
            await gate.wait()
            if len(asked) == 1:
                raise ValueError("a refusal")
            return Response(b"read")

        waiting = [asyncio.create_task(answers.answer(request(), "", read)) for _ in range(3)]
        await asyncio.sleep(0)
        assert asked == [0], "one reads, the others wait for it"
        gate.set()
        refused, *said = await asyncio.gather(*waiting, return_exceptions=True)
        assert isinstance(refused, ValueError) and [getattr(r, "body", r) for r in said] == [b"read"] * 2
        n = len(asked)
        assert (await answers.answer(request(), "", read)).body == b"read" and len(asked) == n

    asyncio.run(run())


@pytest.mark.parametrize("path", ["/instance/update", *kept.ALSO])
def test_what_no_mark_tells_is_read_once_for_all_who_ask_meanwhile_and_fails_for_them_all(path):
    """GitHub, when it does not answer, holds a thread 30 s. What reads the ledger too is shared at its mark alone."""

    async def run() -> None:
        at, gate, read_at = ["1"], asyncio.Event(), list[str]()
        answers, asked = kept.Kept(lambda: at[0]), list[asyncio.Task[Response]]()

        async def read(_: Request) -> Response:
            read_at.append(at[0])
            await gate.wait()
            raise ValueError("no answer")

        async def asks() -> None:
            asked.append(asyncio.create_task(answers.ago(request(path), "", read, drawn=False)))
            for _ in range(3):
                await asyncio.sleep(0)

        await asks()
        await asks()
        at[0] = "2"
        await asks()
        assert read_at == ["1", *("2" for _ in kept.ALSO & {path})]
        answers.acted()
        at[0] = "3"
        await asks()
        assert read_at[-1] == "3", "one begun before a Director's act is shared with no one who comes after it"
        n = len(read_at)
        gate.set()
        assert [str(e) for e in await asyncio.gather(*asked, return_exceptions=True)] == ["no answer"] * 4 and len(read_at) == n
        with pytest.raises(ValueError, match="no answer"):
            await answers.ago(request(path), "", read, drawn=False)
        assert len(read_at) == n + 1, "a failure is kept for no one"

    asyncio.run(run())


def test_what_was_being_read_as_the_director_acted_is_given_to_who_asked_and_to_no_page_after():
    """It says what stood before the act: a page drawn on it a moment later would show the Director their act undone."""

    async def run() -> None:
        answers, gate, said = kept.Kept(lambda: "1"), asyncio.Event(), iter([b"before", b"after"])

        async def read(_: Request) -> Response:
            body = next(said)
            await gate.wait()
            return Response(body)

        asked = asyncio.create_task(answers.ago(request("/host"), "", read, drawn=False))
        await asyncio.sleep(0.01)
        answers.acted()
        gate.set()
        assert (await asked).body == b"before"
        page = request("/host")
        assert (await answers.ago(page, "", read, drawn=True)).body == b"after" and not hasattr(page.state, "past")

    asyncio.run(run())


@pytest.mark.parametrize("drawn", [False, True])
def test_the_answers_kept_are_so_many_at_most_and_the_one_read_first_goes(monkeypatch, drawn):
    """The last ones too, given to pages while the mark moves at each request."""
    monkeypatch.setattr(kept, "MOST", 2)
    marks = itertools.count(1)

    async def run() -> list[str]:
        answers, asked = kept.Kept(lambda: str(next(marks)) if drawn else "1"), list[str]()

        async def read(r: Request) -> Response:
            asked.append(r.url.path)
            return Response(b"read")

        for path in ("/a", "/b", "/c", "/b", "/a"):
            await answers.answer(request(path), "", read, drawn=drawn)
        return asked

    assert asyncio.run(run()) == ["/a", "/b", "/c", "/a"]


def test_a_kept_answer_says_nothing_of_its_request_but_its_path_its_query_and_the_caller_its_route_takes(world):
    """What tells one answer from another is all that a kept route takes: a header, a cookie or the request itself would be answered for another."""
    app = create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0)
    given = kept.KEPT | kept.AGO
    routes = {r.path: r.original_route for r in iter_route_contexts(app.routes) if r.path in given and r.methods == {"GET"}}
    assert routes.keys() == given and not kept.KEPT & kept.AGO, "each path is a GET the gateway has, given again by one rule"
    for path, route in routes.items():
        assert isinstance(route, APIRoute) and route.response_model is not None, f"{path}: a view, written once and sent as it is"
        takes = route.dependant
        assert not [*takes.header_params, *takes.cookie_params, *takes.body_params], path
        assert path in kept.KEPT or {p.name for p in takes.query_params} <= {"fresh"}, f"{path}: its one query has it checked"
        assert not (takes.request_param_name or takes.response_param_name or takes.background_tasks_param_name), path
        assert [d.call for d in takes.dependencies] in ([], [caller]), path
        assert ("who" in inspect.signature(route.endpoint).parameters) == bool(takes.dependencies), f"{path}: its caller is `who`"
