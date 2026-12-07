"""The four ways to act on an agent (`tell`, `relieve`, `delegate`, `converse`) refuse in a fixed order, each with its code (385, T7).
A table, written before the four are folded into `tell`: it holds on the base and after, so the fold moves no refusal."""

from typing import Any

import pytest

from debussy.agent import AssignmentTell, Birth, Conversation, Delegation, Relief
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError
from debussy.session import Start, Tell

AGENTS = ("air", "ravel", "satie", "poulenc", "faure")  # files with no line between them
LEAD = Birth(role="ravel", owner="ticket:7", cwd="/w")


@pytest.fixture
def line(world):
    folder = world.folder.parent / "agents"
    folder.mkdir()
    for id in AGENTS:
        (folder / f"{id}.toml").write_text("")
    return world


def session_of(w, agent="ravel"):
    told = w.assignments.tell(AssignmentTell(name=f"{agent}-7", text="go", birth=Birth(role=agent, owner="ticket:7", cwd="/w")))
    return Caller("session", told.session)


def alone(w):
    return Caller("session", w.sessions.tell(Tell(name="seule", text="x", start=Start())).session)


# each case: the way, what it is asked, what is wrong with the world, then the refusal (kind, code) that comes first
CASES: dict[str, tuple[str, dict[str, Any], str, tuple[str, str | None]]] = {
    # converse: DIRECTOR, then the agent, then PAUSED, then the conversation
    "converse: not the Director, agent unknown, paused": (
        "converse",
        {"id": "nobody", "caller": "session"},
        "paused",
        ("refused", "DIRECTOR"),
    ),
    "converse: agent unknown, paused": ("converse", {"id": "nobody"}, "paused", ("not_found", "UNKNOWN")),
    "converse: paused": ("converse", {"id": "air"}, "paused", ("refused", "PAUSED")),
    "converse: conversation unknown": ("converse", {"id": "air", "conversation": "talk-air.9"}, "", ("not_found", "CONVERSATION")),
    "converse: bad id": ("converse", {"id": "Not An Id"}, "paused", ("invalid", None)),
    "converse: empty text": ("converse", {"id": "air", "text": " "}, "paused", ("invalid", None)),
    # relieve: BIRTH, then PAUSED, then the assignment
    "relieve: no birth, paused": ("relieve", {"birth": False}, "paused", ("invalid", "BIRTH")),
    "relieve: paused, assignment unknown": ("relieve", {"key": "nobody"}, "paused", ("refused", "PAUSED")),
    "relieve: assignment unknown": ("relieve", {"key": "nobody"}, "", ("not_found", None)),
    # delegate: NOT_A_SESSION, NO_ASSIGNMENT, UNKNOWN_AGENT, IN_CHAIN, CWD, OUT_OF_TEAM
    "delegate: the Director": ("delegate", {"to": "nobody", "caller": "director"}, "", ("refused", "NOT_A_SESSION")),
    "delegate: a session with no assignment": ("delegate", {"to": "nobody", "caller": "alone"}, "", ("refused", "NO_ASSIGNMENT")),
    "delegate: agent unknown, in no chain, cwd relative": (
        "delegate",
        {"to": "nobody", "cwd": "rel"},
        "team",
        ("refused", "UNKNOWN_AGENT"),
    ),
    "delegate: in the chain, cwd relative, out of team": ("delegate", {"to": "ravel", "cwd": "rel"}, "team", ("refused", "IN_CHAIN")),
    "delegate: cwd relative, out of team": ("delegate", {"to": "faure", "cwd": "rel"}, "team", ("invalid", "CWD")),
    "delegate: out of team": ("delegate", {"to": "faure"}, "team", ("refused", "OUT_OF_TEAM")),
    # tell
    "tell: no such assignment, no birth": ("tell", {"name": "nobody"}, "", ("not_found", None)),
    "tell: paused": ("tell", {"name": "ravel-7"}, "paused", ("refused", "PAUSE")),
}


def ask(w, way, a):
    """The way asked, through the one door."""
    who = {"session": lambda: Caller("session", "s1"), "director": lambda: DIRECTOR, "alone": lambda: alone(w)}.get(a.get("caller"))
    who = who() if who else None
    if way == "converse":
        return w.assignments.tell(
            Conversation(agent=a["id"], text=a.get("text", "go"), conversation=a.get("conversation", "")), who or DIRECTOR
        )
    if way == "relieve":
        birth = LEAD if a.get("birth", True) else None
        return w.assignments.tell(Relief(key=a.get("key", "ravel-7"), tell=AssignmentTell(text="go", birth=birth), why="why"), DIRECTOR)
    if way == "delegate":
        return w.assignments.tell(Delegation(to=a["to"], text="x", cwd=a.get("cwd", "")), who or session_of(w))
    return w.assignments.tell(AssignmentTell(name=a["name"], text="go"), DIRECTOR)


@pytest.mark.parametrize("name", CASES)
def test_every_refusal_of_the_four_ways_to_tell_keeps_its_code(line, name):
    way, asked, world, (kind, code) = CASES[name]
    if way == "relieve" or name == "tell: paused":
        session_of(line)  # an assignment to relieve, to tell
    if world == "team":
        line.team = lambda owner: ["ravel", "satie"]
    if world != "team" and way == "delegate" and asked.get("caller") is None:
        session_of(line)
    line.paused = world == "paused"
    with pytest.raises(DomainError) as e:
        ask(line, way, asked)
    assert (e.value.kind.value, e.value.code if code else None) == (kind, code)
