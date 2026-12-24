"""The answers given again while the ledger's mark stands (kept.py, ADR 0126): read once a mark, apart for each caller of a route that
takes it, let go when the ledger moves or they are old, never kept of a refusal nor before the mark is known."""

import asyncio
import inspect
import itertools
from dataclasses import replace

import pytest
from fastapi import Request, Response
from fastapi.routing import APIRoute, iter_route_contexts

from debussy.card import NewCard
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
    """The board `b`, and each reading of its cards by state (`/cards/counts`, which takes its caller: them) or of the queue's ceilings
    (`/queue/ceilings`, the same for all)."""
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
    return asked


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


def test_an_answer_is_read_again_once_it_is_old(gateway, reads, monkeypatch):
    clock = itertools.count(step=kept.AGE)  # each request comes an age after the one before
    monkeypatch.setattr("debussy_gateway.kept.time.monotonic", lambda: next(clock))
    with gateway(watch_every=60) as client:
        marked(client)
        assert [client.get("/queue/ceilings").status_code for _ in range(3)] == [200] * 3 and reads == ["ceilings"] * 3


def test_nothing_is_kept_until_the_mark_is_known_nor_while_the_ledger_cannot_say_it(world, gateway, client, reads):
    assert [client.get("/queue/ceilings").status_code for _ in range(2)] == [200] * 2 and reads == ["ceilings"] * 2
    held = replace(world.debussy, ledger_mark=lambda wait: None)  # as while a pass or a write holds its lock
    with gateway(held, watch_every=60) as watched:
        marked(watched)
        assert [watched.get("/queue/ceilings").status_code for _ in range(2)] == [200] * 2 and reads == ["ceilings"] * 4


def test_a_write_answered_while_the_lock_was_held_keeps_nothing_until_the_watch_reads_what_it_left(world, gateway, reads):
    """It may have written an instance's file alone, which the ledger's mark says nothing of: whoever wrote it reads it at once."""
    held = [False]
    busy = replace(world.debussy, mark=lambda wait: None if held[0] and not wait else "1", ledger_mark=lambda wait: "1")
    with gateway(busy, watch_every=60) as client:
        marked(client)
        assert [client.get("/queue/ceilings").status_code for _ in range(2)] == [200] * 2 and reads == ["ceilings"]
        held[0] = True
        assert client.post("/cards", json={"title": "Une carte", "board": "b"}).status_code == 201
        held[0] = False
        assert [client.get("/queue/ceilings").status_code for _ in range(2)] == [200] * 2 and reads == ["ceilings"] * 3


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


def request(path: str = "/x", query: bytes = b"") -> Request:
    return Request({"type": "http", "method": "GET", "path": path, "query_string": query, "headers": []})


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


def test_the_answers_kept_are_so_many_at_most_and_the_one_read_first_goes(monkeypatch):
    monkeypatch.setattr(kept, "MOST", 2)

    async def run() -> list[str]:
        answers, asked = kept.Kept(lambda: "1"), list[str]()

        async def read(r: Request) -> Response:
            asked.append(r.url.path)
            return Response(b"read")

        for path in ("/a", "/b", "/c", "/b", "/a"):
            await answers.answer(request(path), "", read)
        return asked

    assert asyncio.run(run()) == ["/a", "/b", "/c", "/a"]


def test_a_kept_answer_says_nothing_of_its_request_but_its_path_its_query_and_the_caller_its_route_takes(world):
    """What tells one answer from another is all that a kept route takes: a header, a cookie or the request itself would be answered for another."""
    app = create_app(world.debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0)
    routes = {r.path: r.original_route for r in iter_route_contexts(app.routes) if r.path in kept.KEPT and r.methods == {"GET"}}
    assert routes.keys() == kept.KEPT, "each path is a GET the gateway has"
    for path, route in routes.items():
        assert isinstance(route, APIRoute) and route.response_model is not None, f"{path}: a view, written once and sent as it is"
        takes = route.dependant
        assert not [*takes.header_params, *takes.cookie_params, *takes.body_params], path
        assert not (takes.request_param_name or takes.response_param_name or takes.background_tasks_param_name), path
        assert [d.call for d in takes.dependencies] in ([], [caller]), path
        assert ("who" in inspect.signature(route.endpoint).parameters) == bool(takes.dependencies), f"{path}: its caller is `who`"
