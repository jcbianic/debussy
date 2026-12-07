"""« À qui la main » (`AssignmentView.hand`): the state of a conversation, worked out once by a pure rule of the brick
(`agent.model.hand`) and read the same by `list` and `get`. Six words: `director`, `agent`, `queued`, `failed`, `idle`, `closed`."""

import pytest

from debussy.agent import AssignmentTell, Birth, Delegation
from debussy.agent.model import hand
from debussy.kernel.caller import Caller
from debussy.session import SessionView, SetCeilings, Tell

BORN = "2026-11-20T08:00:00Z"
KEEPER = Birth(role="keeper", owner="ticket:9", cwd="/w", brief="Tu veilles le ticket 9.")


def session(**kw) -> SessionView:
    base = {"id": "s1", "name": "s", "status": "done", "started_at": "2026-11-20T09:00:00Z"}
    return SessionView(**{**base, **kw})


# ------------------------------------------------------------------------------------------------------------ the pure rule

RULE = [
    (
        "closed first",
        {"archived": True, "current": session(archived_at="2026-11-22T10:00:00Z", awaits=True, heard="director")},
        "closed",
        "2026-11-22T10:00:00Z",
        "",
    ),
    ("no session", {"current": None}, "idle", BORN, ""),
    ("failed", {"current": session(status="failed", ended_at="2026-11-21T10:00:00Z")}, "failed", "2026-11-21T10:00:00Z", ""),
    ("lost", {"current": session(status="lost", ended_at="2026-11-21T11:00:00Z")}, "failed", "2026-11-21T11:00:00Z", ""),
    (
        "failed but a message waits",
        {"current": session(status="failed", pending=1, pending_since="2026-11-21T12:00:00Z"), "working": True},
        "agent",
        "2026-11-21T12:00:00Z",
        "",
    ),
    (
        "held by a barrier",
        {"current": session(status="held", pending=1, pending_since="2026-11-21T13:00:00Z"), "working": True},
        "queued",
        "2026-11-21T13:00:00Z",
        "",
    ),
    ("held by the quota", {"current": session(status="held", cut_at="2026-11-21T14:00:00Z")}, "queued", "2026-11-21T14:00:00Z", ""),
    (
        "working",
        {"current": session(status="running", started_at="2026-11-21T15:00:00Z"), "working": True},
        "agent",
        "2026-11-21T15:00:00Z",
        "",
    ),
    (
        "a message waits",
        {"current": session(pending=1, pending_since="2026-11-21T16:00:00Z", awaits=False), "working": True},
        "agent",
        "2026-11-21T16:00:00Z",
        "",
    ),
    (
        "awaits the director",
        {"current": session(awaits=True, heard="director", said="Quelle option ?", ended_at="2026-11-21T17:00:00Z")},
        "director",
        "2026-11-21T17:00:00Z",
        "Quelle option ?",
    ),
    (
        "answers the engine",
        {"current": session(awaits=True, heard="engine", said="Compris.", ended_at="2026-11-21T18:00:00Z")},
        "idle",
        "2026-11-21T18:00:00Z",
        "",
    ),
    (
        "answers another session",
        {"current": session(awaits=True, heard="abc", said="Fait.", ended_at="2026-11-21T19:00:00Z")},
        "idle",
        "2026-11-21T19:00:00Z",
        "",
    ),
    ("at rest, said nothing", {"current": session(ended_at="2026-11-21T20:00:00Z")}, "idle", "2026-11-21T20:00:00Z", ""),
]


@pytest.mark.parametrize(("case", "given", "who", "since", "said"), RULE, ids=[r[0] for r in RULE])
def test_the_rule_gives_one_word_in_its_order(case, given, who, since, said):
    got = hand(archived=given.get("archived", False), current=given["current"], working=given.get("working", False), born_at=BORN)
    assert (got.who, got.since, got.said) == (who, since, said)


# ------------------------------------------------------------------------------------------------- through Assignments


@pytest.fixture(autouse=True)
def agents(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ("keeper", "satie"):
        (folder / f"{id}.toml").write_text('model = "opus"\n')


def kept(w, name="keeper-9"):
    return w.assignments.tell(AssignmentTell(name=name, text="Commence.", birth=KEEPER))


def both(w, key="keeper-9"):
    """The hand `get` says, which `list` must say too."""
    got = w.assignments.get(key).assignment.hand
    listed = next(a for a in w.assignments.list(owner="ticket:9").assignments if a.name == key).hand
    assert got == listed
    return got


def test_a_run_going_gives_the_hand_to_the_agent(world):
    kept(world)
    assert both(world).who == "agent"


def test_a_session_that_ended_on_a_question_to_the_director_gives_him_the_hand_with_the_question(world):
    told = kept(world)
    world.agent.finish(told.run, result="Je prends A ou B ?")
    world.sessions.sweep()
    got = both(world)
    assert (got.who, got.said) == ("director", "Je prends A ou B ?") and got.since


def test_a_session_that_answers_the_engine_is_idle_not_the_directors(world):
    told = kept(world)
    world.agent.finish(told.run, result="Compris.")
    world.sessions.sweep()
    notice = world.sessions.tell(Tell(name="keeper-9", text="Avis du moteur."), Caller("engine", ""))  # the engine's notice...
    world.agent.finish(notice.run, result="Reçu.")  # ...and the session's answer to it
    world.sessions.sweep()
    assert both(world).who == "idle"


def test_a_failed_run_gives_failed(world):
    told = kept(world)
    world.agent.finish(told.run, result="boum", rc=1, error=True)
    world.sessions.sweep()
    assert both(world).who == "failed"


def test_a_closed_conversation_is_closed_since_its_closing(world):
    told = kept(world)
    world.agent.finish(told.run, result="Fini.")
    world.sessions.sweep()
    world.assignments.archive("keeper-9", outcome="done")
    got = world.assignments.get("keeper-9").assignment
    assert got.hand.who == "closed" and got.hand.since == got.current.archived_at


def test_a_delegation_at_work_has_the_hand_with_its_agent(world):
    first = kept(world)
    world.agent.finish(first.run, result="Je délègue ?")
    world.sessions.sweep()
    sub = world.assignments.tell(Delegation(to="satie", brief="Relis.", text="Dis-moi."), Caller("session", first.session))
    assert world.assignments.get(sub.name).assignment.hand.who == "agent"
    assert next(a for a in world.assignments.list(owner="assignment:1").assignments if a.name == sub.name).hand.who == "agent"


def test_a_session_held_by_a_gate_is_queued(world):
    world.sessions.set_ceilings(SetCeilings(cap=1))
    kept(world, "keeper-8")  # takes the only place
    kept(world, "keeper-9")
    assert both(world).who == "queued"
