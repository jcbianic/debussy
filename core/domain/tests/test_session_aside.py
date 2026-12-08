"""A session whose owner says it is put aside (`LaunchTerms.paused`, ADR 0059, D3; ADR 0094, D5): Session launches nothing for it. A
message is held and kept, a message queued during a run waits, the end of a sub-session wakes no one, and back from aside the pass
delivers all that waited in one run. A run under way finishes. Session knows nothing of what put the owner aside."""

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError
from debussy.schema import open_ledger
from debussy.session import FakeAgent, LaunchTerms, Start, Tell
from debussy.session import Sessions as Brick

OWNER = "ticket:7"


class Aside:
    """What the test's callback says: the owners put aside."""

    def __init__(self, tmp_path, at=1.0):
        self.aside, self.at, self.paused = set[str](), at, False
        self.refused: dict[str, str] = {}
        self.agent = FakeAgent()
        self.sessions = Brick(open_ledger(":memory:"), self.agent, media=tmp_path, terms=self.terms, paused=lambda: self.paused)

    def terms(self, owner, role):
        return LaunchTerms(at=self.at, paused=owner in self.aside, refused=self.refused.get(owner, ""))

    def start(self, name, owner=OWNER, text="x"):
        return self.sessions.tell(Tell(name=name, text=text, start=Start(cwd="/w", model="sonnet", owner=owner, role="r")))

    def say(self, name, text):
        return self.sessions.tell(Tell(name=name, text=text), DIRECTOR)

    def runs(self, name):
        return len(self.sessions.get(name).runs)

    def rest(self, name):
        self.agent.finish(self.sessions.get(name).runs[-1].id)
        self.sessions.sweep()


@pytest.fixture
def a(tmp_path):
    return Aside(tmp_path)


def test_a_tell_to_a_session_whose_owner_is_aside_is_held_and_starts_no_run(a):
    a.start("s")
    a.rest("s")
    a.aside.add(OWNER)
    told = a.say("s", "réveille-toi")
    assert (told.outcome, told.why) == ("held", "propriétaire mis de côté : le message attend sa reprise")
    assert a.runs("s") == 1 and a.sessions.get("s").messages[-1].body == "réveille-toi"  # kept, no run
    a.sessions.sweep()
    assert a.runs("s") == 1


def test_a_message_queued_during_a_run_is_not_delivered_after_it_while_its_owner_is_aside(a):
    a.start("s")
    assert a.say("s", "pendant le run").outcome == "queued"
    a.aside.add(OWNER)
    a.rest("s")
    assert a.runs("s") == 1


def test_the_end_of_a_sub_session_wakes_no_owner_put_aside(a):
    boss = a.start("boss").session  # owned by OWNER
    a.rest("boss")
    a.start("sub", owner=f"session:{boss}")
    a.aside.add(OWNER)
    told = a.say("boss", "la sous-session a fini")  # what a brick above does when a delegation ends
    assert told.outcome == "held" and a.runs("boss") == 1


def test_back_from_aside_the_pass_delivers_everything_that_waited_in_one_run(a):
    a.start("s")
    a.rest("s")
    a.aside.add(OWNER)
    a.say("s", "un")
    a.say("s", "deux")
    a.sessions.sweep()
    assert a.runs("s") == 1
    a.aside.clear()
    assert a.sessions.sweep().delivered == 1
    assert a.runs("s") == 2
    body = "\n".join(m.body for m in a.sessions.get("s").messages)
    assert body.index("un") < body.index("deux")


def test_a_session_aside_past_its_threshold_is_neither_renewed_nor_held_for_relief(tmp_path):
    a = Aside(tmp_path, at=0.5)
    a.start("s")
    run = a.sessions.get("s").runs[-1].id
    a.agent.usage(run, used=180_000, window=200_000)
    a.agent.finish(run)
    a.sessions.sweep()
    a.aside.add(OWNER)
    told = a.say("s", "x")
    assert (told.outcome, told.why.startswith("propriétaire")) == ("held", True)  # ASIDE, not RELIEF
    assert [s.name for s in a.sessions.list().sessions if s.archived] == []  # not renewed
    assert a.runs("s") == 1


def test_debussy_paused_still_refuses_a_tell_to_a_session_aside(a):
    a.start("s")
    a.rest("s")
    a.aside.add(OWNER)
    a.paused = True
    with pytest.raises(DomainError) as e:
        a.say("s", "x")
    assert e.value.code == "PAUSE"  # the hard barrier refuses before ASIDE holds


@pytest.mark.proves("428:C3")
def test_an_owner_that_refuses_a_launch_holds_the_message_with_its_reason_and_the_pass_launches_when_it_lifts(a):
    a.start("s")
    a.rest("s")
    a.refused[OWNER] = "le hook 'x' n'est pas défini"
    told = a.say("s", "va")
    assert (told.outcome, told.why) == ("held", "le hook 'x' n'est pas défini")
    assert a.runs("s") == 1 and a.sessions.get("s").messages[-1].body == "va"
    a.sessions.sweep()
    assert a.runs("s") == 1
    a.refused.clear()
    assert a.sessions.sweep().delivered == 1 and a.runs("s") == 2
