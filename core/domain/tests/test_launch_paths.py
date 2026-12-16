"""Every path that launches a run gives it what the day says (card 199, 199-2): a birth gets the persona and the instructions of the
day and the brief at the head of its first message; a resume is only a resume. The assertions bear on births alone, never on a resumed
run's command line (Claude Code ignores what a resume is given: ADR 0042, D9 bis). The cast changes on purpose between a birth and
the launch observed, so that a launch made with the kept Kit would show Alma where the day says Bruno. Through `Assignments` and
`Sessions`, on the world's ledger and a FakeAgent."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.session import SetCeilings, Tell
from debussy.session import model as session_model

BRIEF = "Tu mènes le ticket 7."
HELP = "\n\nSi tu hésites sur la commande à lancer : `debussy help`."  # what the core ends every brief on
LEAD = Birth(role="lead", owner="ticket:7", cwd="/w", brief=BRIEF)


def cast(world, word):
    (world.folder.parent / "cast.toml").write_text(f'lead = "{word}"\n')


@pytest.fixture(autouse=True)
def lead(world):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    (root / "agents" / "lead.toml").write_text('instructions = "Tu mènes."\n')
    (root / "personas").mkdir(exist_ok=True)
    (root / "personas" / "a.toml").write_text('name = "Alma"\npersonality = "Calme."\n')
    (root / "personas" / "b.toml").write_text('name = "Bruno"\npersonality = "Vif."\n')
    cast(world, "a")


def given(launch):
    """What a launch gives the run as the agent's text: the Kit's persona and instructions, joined."""
    return launch.kit.prompt()


def tell(world, text="Commence.", birth=LEAD, name="lead-7"):
    return world.assignments.tell(AssignmentTell(name=name, text=text, birth=birth))


def end(world, told, **usage):
    if usage:
        world.agent.usage(told.run, **usage)
    world.agent.finish(told.run)
    world.sessions.sweep()


def test_a_new_delegation_is_born_with_the_persona_and_the_instructions_of_the_day_and_its_brief_first(world):
    told = tell(world)
    launch, resumes = world.agent.launches[-1]
    assert resumes is None and told.outcome == "started"
    assert given(launch).startswith("Tu t'appelles Alma.") and "Tu mènes." in given(launch)
    assert launch.prompt.startswith(BRIEF + HELP + session_model.SEPARATOR) and launch.prompt.endswith("Commence.")


def test_the_handler_woken_by_a_message_resumes_its_session_without_the_brief(world):
    first = tell(world)
    end(world, first)
    woken = world.assignments.tell(AssignmentTell(name="assignment:1", text="Et ensuite ?"))
    launch, resumes = world.agent.launches[-1]
    assert woken.session == first.session and resumes == first.session
    assert BRIEF not in launch.prompt and launch.prompt.endswith("Et ensuite ?")


def test_a_delegation_resumed_by_its_session_name_is_a_resume_without_the_brief(world):
    first = tell(world)
    end(world, first)
    world.sessions.tell(Tell(name=first.name, text="Encore."))
    launch, resumes = world.agent.launches[-1]
    assert resumes == first.session and BRIEF not in launch.prompt


def test_the_pass_after_a_wait_launches_with_the_terms_of_the_day_not_the_kept_kit(world):
    world.sessions.set_ceilings(SetCeilings(cap=1))
    busy = tell(world, name="lead-8", birth=Birth(role="lead", owner="ticket:8", cwd="/w", brief="Autre."))
    held = tell(world)  # no place: its message waits for the pass
    assert held.outcome == "held" and len(world.agent.launches) == 1
    cast(world, "b")
    end(world, busy)  # the place is free again, the pass launches the held birth
    launch, resumes = world.agent.launches[-1]
    assert resumes is None and launch.prompt.startswith(BRIEF)
    assert given(launch).startswith("Tu t'appelles Bruno.") and "Alma" not in given(launch)


def test_a_failed_launch_retried_by_the_pass_is_a_birth_again_with_the_day_s_text_and_the_brief(world):
    world.agent.refuse = "claude introuvable"
    tell(world)
    assert world.agent.launches == []
    cast(world, "b")
    world.agent.refuse = ""
    world.sessions.sweep()
    launch, resumes = world.agent.launches[-1]
    assert resumes is None, "the harness never saw this session: --resume would fail"
    assert given(launch).startswith("Tu t'appelles Bruno.")
    assert launch.prompt.startswith(BRIEF)


def test_a_relief_starts_a_new_session_born_of_the_day_with_its_brief_first(world):
    first = tell(world)
    end(world, first, used=150_000, window=200_000)  # past the threshold of an instance that says none
    cast(world, "b")
    second = tell(world, "Continue.")
    launch, resumes = world.agent.launches[-1]
    assert second.outcome == "started" and second.session != first.session and resumes is None
    assert given(launch).startswith("Tu t'appelles Bruno.")
    assert launch.prompt.startswith(BRIEF)
