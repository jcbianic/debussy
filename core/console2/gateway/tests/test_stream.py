import asyncio
import json

from conftest import DAY, HOME, message, stamp

from guildery_gateway import stream
from guildery_gateway.state import Source


def frames(n: int, **kw):
    async def run():
        out = []
        async for f in stream.events(Source(ttl=0), **kw):
            out.append(f)
            if len(out) == n:
                return out
    return run


def test_first_frame_is_the_snapshot():
    f = asyncio.run(asyncio.wait_for(frames(1, keep_alive=5, poll=0.05)(), 10))[0]
    assert f.startswith("event: snapshot\ndata: ") and f.endswith("\n\n")
    s = json.loads(f.split("data: ", 1)[1])
    assert s["v"] == 1 and len(s["cards"]) >= 5


def test_keep_alive_then_a_frame_when_the_content_changes():
    async def run():
        out = []
        async for f in stream.events(Source(ttl=0), keep_alive=0.2, poll=0.05):
            out.append(f)
            if len(out) == 2:
                message("stream-later", {"from": "director", "proposal": f"{DAY}-a1", "answer": "later", "at": stamp(1)}, "Pas maintenant.")
            if len(out) == 4:
                return out
    try:
        out = asyncio.run(asyncio.wait_for(run(), 10))
    finally:
        (HOME / "bridge/inbox/processed/stream-later.md").unlink(missing_ok=True)
    assert out[1] == ": keep-alive\n\n"
    revs = [json.loads(f.split("data: ", 1)[1])["rev"] for f in out if f.startswith("event:")]
    assert len(revs) >= 2 and revs == sorted(set(revs))
