"""The PACE barrier of the Session brick: a soft barrier after CAPACITY and BUDGET, read through a callback the composition root hands
(`Accounts.holds`): "" nothing to say, else the reason to hold what would start (ADR 0049 amended). Pure barriers, then `Sessions`
on a callback of the test's, then the World's played Claude Code."""

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.schema import open_ledger
from debussy.session import FakeAgent, RateWindowView, SetCeilings, Start, Tell
from debussy.session import Sessions as Brick
from debussy.session.barriers import Facts, Go, Held, Refused, admit

START = Start(cwd="/w", model="sonnet")
WHY = "rythme dépassé : 7 j à 62 % pour une cible de 48 % : en attente"
AT = "2026-11-05T15:00:00Z"  # 3 days into the seven-day window that resets at 2026-11-09T15:00:00Z: its target is 43 %


def tell(sessions, name, text="x", caller=DIRECTOR):
    return sessions.tell(Tell(name=name, text=text, start=START), caller)


# ---------------------------------------------------------------------------------------------------------------- the pure barriers


def test_the_pace_holds_with_its_reason():
    assert admit(Facts(pace=WHY)) == Held("PACE", WHY)


def test_no_pace_to_say_lets_the_run_go():
    assert admit(Facts(pace="")) == Go()


def test_the_capacity_and_the_budget_come_before_the_pace_and_the_pause_before_all():
    assert admit(Facts(running=4, cap=4, pace=WHY)).code == "CAPACITY"  # type: ignore[union-attr]
    assert admit(Facts(budget=1.0, spent=2.0, pace=WHY)).code == "BUDGET"  # type: ignore[union-attr]
    assert admit(Facts(paused=True, pace=WHY)) == Refused("PAUSE", "Debussy est en pause (<runtime>/PAUSE)")


# ------------------------------------------------------------------------------------------------------------------ the callback


class Said:
    """The callback of a test: what it says, how often it was asked, and whether the ledger's lock was held when it was."""

    def __init__(self, ledger, why=""):
        self.ledger, self.why, self.calls, self.locked = ledger, why, 0, False
        self.sessions: Brick

    def __call__(self, runner=""):
        self.calls += 1
        self.locked = self.locked or bool(self.ledger.lock._is_owned())
        return self.why


@pytest.fixture
def said(tmp_path):
    ledger = open_ledger(":memory:")
    said = Said(ledger)
    said.sessions = Brick(ledger, FakeAgent(), media=tmp_path, pace=said)
    return said


def test_a_message_of_the_director_is_held_with_the_reason(said):
    said.why = WHY
    held = tell(said.sessions, "a")
    assert (held.outcome, held.why) == ("held", WHY)
    assert said.sessions.get("a").session.status == "held"


def test_the_callback_is_asked_once_by_tell_and_never_under_the_lock(said):
    said.why = WHY
    tell(said.sessions, "a")
    assert (said.calls, said.locked) == (1, False)


def test_the_callback_is_asked_once_by_hand_over_and_never_under_the_lock(said):
    first = tell(said.sessions, "a")
    said.calls = 0
    said.sessions.hand_over(first.session, Tell(name="b", text="relève", start=START), "relevée")
    assert (said.calls, said.locked) == (1, False)


def test_the_callback_is_asked_once_by_capacity_which_says_what_is_held(said):
    said.why = WHY
    assert said.sessions.capacity().pace_held == WHY
    said.why = ""
    assert said.sessions.capacity().pace_held == ""
    assert (said.calls, said.locked) == (2, False)


def test_the_pass_asks_nothing_when_nothing_waits(said):
    said.sessions.sweep()
    assert said.calls == 0


def test_the_pass_asks_once_when_a_message_waits_and_delivers_when_the_callback_turns_empty(said):
    said.why = WHY
    tell(said.sessions, "a")
    said.calls = 0
    said.sessions.sweep()
    assert (said.calls, said.locked) == (1, False)
    assert said.sessions.get("a").session.status == "held"
    said.why = ""
    said.sessions.sweep()
    assert said.sessions.get("a").session.status == "starting"


def test_the_capacity_and_the_budget_speak_before_the_pace(said):
    said.sessions.set_ceilings(SetCeilings(cap=1), DIRECTOR)
    tell(said.sessions, "run")  # the only place is taken
    said.why = WHY
    assert "sessions en cours" in tell(said.sessions, "b").why
    said.sessions.set_ceilings(SetCeilings(cap=4, budget_usd=0.01), DIRECTOR)
    said.sessions.get("run")
    spent = said.sessions.capacity().spent
    assert spent == 0.0  # no run has said its cost: the budget stays open, so the pace is what holds
    assert tell(said.sessions, "c").why == WHY


def test_a_run_going_is_not_cut_by_the_pace(said):
    first = tell(said.sessions, "a")
    said.why = WHY
    said.sessions.sweep()
    assert said.sessions.get("a").session.status in ("starting", "running")
    assert first.outcome == "started"


# ---------------------------------------------------------------------------------------------- the World's Account, in the pass


def reading(world, used, resets="2026-11-09T15:00:00Z", kind="seven_day"):
    """A session `a` runs and reports `kind` at `used`, at AT; the pass keeps its reading."""
    world.at = AT
    run = tell(world.sessions, "a").run
    world.agent.rate_limits(run, RateWindowView(kind=kind, used=used, resets_at=resets, status="allowed"))
    world.sessions.sweep()


def test_with_the_target_above_a_message_is_held_with_the_account_s_reason(world):
    reading(world, 0.62)
    world.accounts.set_pace("target", "seven_day")
    held = tell(world.sessions, "b")
    assert (held.outcome, held.why) == ("held", "rythme dépassé : 7 j à 62 % pour une cible de 43 % : en attente")
    assert world.sessions.capacity().pace_held == held.why
    assert world.sessions.get("a").session.status in ("starting", "running")  # the run going is left alone


def test_back_on_burn_the_pass_delivers(world):
    reading(world, 0.62)
    world.accounts.set_pace("target", "seven_day")
    tell(world.sessions, "b")
    world.sessions.sweep()
    assert world.sessions.get("b").session.status == "held"
    world.accounts.set_pace("burn", "seven_day")
    world.debussy.sweep()
    assert world.sessions.get("b").session.status == "starting"


def test_a_reading_that_just_aged_is_read_again_in_the_same_pass(world):
    reading(world, 0.62)
    world.accounts.set_pace("target", "seven_day")
    tell(world.sessions, "b")
    world.at = "2026-11-05T15:40:00Z"  # past 30 min: the run's reading is stale
    world.claude(quota={"status": "allowed", "rateLimitType": "seven_day", "utilization": 0.7, "resetsAt": 1794236400})
    world.debussy.sweep()
    assert world.claude_said()["probes"] == 1
    assert world.sessions.get("b").session.status == "held"  # the probe says above (70 % for 44 %): still held


def test_a_probe_that_says_below_delivers_in_the_same_pass(world):
    reading(world, 0.62)
    world.accounts.set_pace("target", "seven_day")
    tell(world.sessions, "b")
    world.at = "2026-11-05T15:40:00Z"
    world.claude(quota={"status": "allowed", "rateLimitType": "seven_day", "utilization": 0.2, "resetsAt": 1794236400})
    world.debussy.sweep()
    assert world.sessions.get("b").session.status == "starting"
