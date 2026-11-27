"""A session is given a kit to run on (ADR 0090, D3): the one its starter gave, kept with it and handed to every run of it, the owner's own
word of it (`LaunchTerms.kit`) first when it says one; a session that takes over another's keeps it. Through `Sessions`, on a FakeAgent."""

from debussy.kernel.caller import DIRECTOR
from debussy.session import Kit, LaunchTerms, Start, Tell

KIT = Kit(agent="lead", instructions="Tu mènes.", tools=("Read",), denied=("WebFetch", "Bash(rm *)"), model="opus")


def tell(w, name="s", text="go", **start):
    return w.sessions.tell(Tell(name=name, text=text, start=Start(cwd="/w", **start)), DIRECTOR)


def owned(w, **start):
    """A first tell to the session `ticket:7` holds as `lead`: the owner's word is read for it, as for any launch of its sessions."""
    return w.sessions.tell(Tell(owner="ticket:7", role="lead", name="s", text="go", start=Start(cwd="/w", **start)), DIRECTOR)


def again(w, name="s", text="encore"):
    return w.sessions.tell(Tell(name=name, text=text), DIRECTOR)  # start options are for a creation alone


def test_the_kit_a_session_starts_with_is_given_to_each_of_its_runs(world):
    first = tell(world, kit=KIT)
    assert world.agent.launches[-1][0].kit == KIT and world.agent.launches[-1][0].args == ()
    world.agent.finish(first.run)
    world.sessions.sweep()
    again(world)
    assert world.agent.launches[-1][0].kit == KIT and world.agent.launches[-1][1] is not None  # a resume, the same kit


def test_a_session_started_with_no_kit_is_launched_with_none(world):
    tell(world)
    launch = world.agent.launches[-1][0]
    assert launch.kit is None and launch.args == ()


def test_the_words_of_a_session_of_before_the_kit_are_given_as_they_were_kept(world):
    tell(world, args=["--append-system-prompt", "Ancien."])
    launch = world.agent.launches[-1][0]
    assert launch.kit is None and launch.args == ("--append-system-prompt", "Ancien.")


def test_the_word_of_the_owner_is_given_before_the_kit_the_session_kept(world):
    now = Kit(agent="lead", denied=("WebFetch", "Bash(x *)"))
    world.sessions._terms = lambda owner, role: LaunchTerms(at=0.7, kit=now)
    first = owned(world, kit=KIT)
    assert world.agent.launches[-1][0].kit == now
    world.agent.finish(first.run)
    world.sessions.sweep()
    world.sessions._terms = lambda owner, role: LaunchTerms(at=0.7)  # the owner says no kit: the session's own
    again(world)
    assert world.agent.launches[-1][0].kit == KIT


def test_the_session_that_takes_over_keeps_the_kit(world):
    world.sessions._terms = lambda owner, role: LaunchTerms(at=0.7)
    first = owned(world, kit=KIT)
    world.agent.usage(first.run, used=170_000, window=200_000)
    world.agent.finish(first.run)
    world.sessions.sweep()
    renewed = again(world)
    assert renewed.session != first.session and world.agent.launches[-1][0].kit == KIT


def test_a_kit_is_kept_whole_in_the_ledger_and_read_back_the_same(world):
    told = tell(world, kit=Kit(agent="lead", tools=(), skills=(), folders={"tdd": "/s/tdd"}, isolated=True, context_file="/c.md"))
    stored = Kit.model_validate_json(world.ledger.db.execute("SELECT kit FROM sessions WHERE id = ?", (told.session,)).fetchone()[0])
    assert stored.tools == () and stored.skills == () and stored.folders == {"tdd": "/s/tdd"} and stored.isolated


def test_the_kit_joins_its_persona_and_its_instructions_for_the_harness():
    from debussy.session import Kit

    assert Kit(persona="P", instructions="I").prompt() == "P\n\nI"
    assert Kit(persona="P").prompt() == "P" and Kit(instructions="I").prompt() == "I" and Kit().prompt() == ""
    old = Kit.model_validate_json(
        '{"agent": "lead", "instructions": "Tu t\'appelles Alma.\\n\\nTu mènes."}'
    )  # a Kit kept before the persona was apart
    assert old.persona == "" and old.prompt() == "Tu t'appelles Alma.\n\nTu mènes."
