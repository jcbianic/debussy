"""`/changes` (ADR 0087): the console is told when the ledger moved, by a stream, and what moved is not said."""

import asyncio
import threading

from debussy.card import NewCard
from debussy.kernel import director as kernel
from debussy.kernel.director import Directors
from debussy_gateway.changes import MARK, Watch, stream


def test_the_watch_moves_when_the_ledger_has_a_commit_and_stays_when_nothing_is_written(world):
    async def run() -> None:
        watch = Watch(world.debussy.mark)
        await watch.read()
        first = watch.now
        assert first and not await watch.moved(0.05), "nothing written: it stays"
        world.cards.create(NewCard(title="Une carte", board="b"))
        waiting = asyncio.create_task(watch.moved(5))
        await asyncio.sleep(0)  # it waits already, as a stream does: the read below, in the loop, awaits nothing
        await watch.read()
        assert await waiting and watch.now != first

    world.define("b", '[board]\nname = "b"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\n')
    asyncio.run(run())


def test_the_watch_reads_the_mark_in_the_loop_while_the_lock_is_free_and_waits_for_it_in_a_thread_while_it_is_held():
    held, asked = [False], []

    def mark(wait: bool) -> str | None:
        asked.append(("waits" if wait else "at once", "loop" if threading.current_thread() is threading.main_thread() else "thread"))
        return None if held[0] and not wait else "1.0"

    async def run() -> None:
        watch = Watch(mark)
        assert watch.left() == "", "nothing read yet: a write says none, and opens no ledger in the loop"
        await watch.read()  # the first opens the ledger
        await watch.read()
        held[0] = True
        await watch.read()
        assert watch.left() == "" and watch.behind, "an answer waits for no pass: what the write left is not known yet"
        await watch.read()
        assert not watch.behind

    asyncio.run(run())
    held_turn = [("at once", "loop"), ("waits", "thread")]
    assert asked == [("waits", "thread"), ("at once", "loop"), *held_turn, ("at once", "loop"), *held_turn]


def test_a_write_gone_by_while_the_watch_was_reading_is_known_at_its_next_reading_alone():
    async def run() -> None:
        watch = Watch(lambda wait: "1.0" if wait else None)  # the ledger's lock is held all along
        await watch.read()
        reading = asyncio.create_task(watch.read())
        await asyncio.sleep(0)  # it waits for the lock, in its thread
        assert watch.left() == ""
        await reading
        assert watch.behind, "begun before the write, it may not say it"
        await watch.read()
        assert not watch.behind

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


def test_a_read_says_the_mark_the_stream_sends_a_write_the_one_it_leaves_and_none_is_said_without_a_watch(world, gateway, client):
    world.define("b", '[board]\nname = "b"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\n')
    with gateway(watch_every=60) as watched:
        with watched.stream("GET", "/changes") as r:
            mark = next(line for line in r.iter_lines() if line.startswith("data: ")).removeprefix("data: ")
        assert watched.get("/cards/counts").headers[MARK] == mark, "the console's first mark is no move when it is this one"
        wrote = watched.post("/cards", json={"title": "Une carte", "board": "b"})
        assert wrote.status_code == 201 and wrote.headers[MARK] != mark, "a write says where it left the ledger"
        assert watched.get("/cards/counts").headers[MARK] == wrote.headers[MARK], "told to all at once, not at the loop's next turn"
        assert MARK not in watched.post("/cards", json={}).headers, "refused, it left nothing"
    assert MARK not in client.get("/cards/counts").headers, "no mark read yet: none said"


def test_the_mark_is_said_to_a_caller_the_door_knew_never_past_it(world, gateway, tmp_path, monkeypatch):
    monkeypatch.setattr(kernel, "SCRYPT", (2**4, 8, 1))
    (tmp_path / "director").mkdir()
    (tmp_path / "director" / "director.key").write_text("la-cle\n")
    directors = Directors(tmp_path / "director")
    directors.found("jc", "JC", "un mot de passe assez long")
    with gateway(directors=directors, watch_every=0.05) as door:
        assert door.post("/director", json={"login": "jc", "password": "un mot de passe assez long"}).status_code == 204
        with door.stream("GET", "/changes") as r:
            mark = next(line for line in r.iter_lines() if line.startswith("data: ")).removeprefix("data: ")
        assert door.get("/cards/counts").headers[MARK] == mark == door.get("/health").headers[MARK]
        door.cookies.clear()  # the badge gone, the mark is still read
        refused, open_ = door.get("/cards/counts"), door.get("/health")
        assert refused.status_code == 401 and MARK not in refused.headers, "/changes is behind the door: its mark too"
        assert open_.status_code == 200 and MARK not in open_.headers, "an open route answered without a badge says none"
