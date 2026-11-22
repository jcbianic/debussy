"""`/changes` (ADR 0087): the console is told when the ledger moved, by a stream, and what moved is not said."""

import asyncio

from debussy.card import NewCard
from debussy_gateway.changes import Watch, stream


def test_the_watch_moves_when_the_ledger_has_a_commit_and_stays_when_nothing_is_written(world):
    async def run() -> None:
        watch = Watch(world.debussy.mark)
        await watch.read()
        first = watch.now
        assert first and not await watch.moved(0.05), "nothing written: it stays"
        world.cards.create(NewCard(title="Une carte", board="b"))
        waiting = asyncio.create_task(watch.moved(5))
        await watch.read()
        assert await waiting and watch.now != first

    world.define("b", '[board]\nname = "b"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\n')
    asyncio.run(run())


def test_a_watch_born_of_another_start_is_another_mark_on_the_same_ledger(world):
    async def marks() -> tuple[str, str]:
        one, two = Watch(world.debussy.mark), Watch(world.debussy.mark)
        await one.read()
        await two.read()
        return one.now, two.now

    one, two = asyncio.run(marks())
    assert one != two, "a gateway that restarted is a change for the console that kept its stream"


def test_the_stream_says_how_long_to_wait_then_the_mark_then_keeps_the_line_open_until_it_moves(world):
    async def run() -> list[str]:
        watch = Watch(world.debussy.mark)
        events = stream(watch, beat=0.05)
        said = [await anext(events)]
        await watch.read()
        said += [await anext(events), await anext(events)]
        world.cards.create(NewCard(title="Une carte", board="b"))
        await watch.read()
        said.append(await anext(events))
        await events.aclose()
        return said

    world.define("b", '[board]\nname = "b"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\n')
    retry, mark, still, moved = asyncio.run(run())
    assert retry == "retry: 2000\n\n"
    assert mark.startswith("data: ") and mark.endswith("\n\n")
    assert still == ": still\n\n", "a comment while nothing moves: what changed is never said"
    assert moved.startswith("data: ") and moved != mark


def test_the_gateway_serves_the_stream_as_events(gateway):
    with gateway(watch_every=0.05) as client, client.stream("GET", "/changes") as r:
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream") and r.headers["cache-control"] == "no-cache"
        lines = r.iter_lines()
        assert next(lines) == "retry: 2000"
        assert next(line for line in lines if line).startswith("data: ")
