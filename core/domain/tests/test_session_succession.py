"""A session that gives way to a new one when its context reached what a brick above says (`LaunchTerms`, ADR 0042 D5): read at the launch
of a run, never during one, by the tell that would launch it and by the pass that delivers what waited. Through `Sessions`, on a
FakeAgent and an in-memory ledger."""

from debussy.session import LaunchTerms, Start, Tell

OWNER, ROLE = "ticket:12", "lead"
START = Start(cwd="/w", model="opus", effort="high", title="Le ticket 12", instructions="Tu mènes le ticket 12.")


def tell(w, text, renew=None, files=()):
    w.terms_of = lambda owner, role: renew  # what the owner says at this launch
    return w.sessions.tell(Tell(name="lead-12", text=text, owner=OWNER, role=ROLE, start=START, files=list(files)))


def filled(w, t, used, result="fini"):
    """The run `t` ends with its context holding `used` tokens of 200 000."""
    w.agent.usage(t.run, used=used, window=200_000)
    w.agent.finish(t.run, result=result)
    w.sessions.sweep()


def test_a_run_lost_at_143k_on_a_one_million_window_model_does_not_give_way(world):
    first = tell(world, "un")
    world.agent.init(first.run, model="claude-sonnet-5-5")
    world.agent.usage(first.run, used=143_000)  # no window said, lost before its `result`
    world.agent.vanish(first.run)
    world.sessions.sweep()
    second = tell(world, "deux", LaunchTerms(at=0.7, instructions="Tu mènes le ticket 12."))  # 14 %, not 72 % of 200 000
    assert (second.outcome, second.session) == ("resumed", first.session)


def test_a_tell_past_the_threshold_starts_a_new_session_of_the_same_owner_and_role(world):
    first = tell(world, "un")
    filled(world, first, 150_000, result="J'ai fini l'étape 2.")  # 75 %
    second = tell(world, "deux", LaunchTerms(at=0.7, instructions="Tu mènes le ticket 12."))

    assert (second.outcome, second.name) == ("started", "lead-12") and second.session != first.session
    old, new = world.sessions.get(first.session).session, world.sessions.get(second.session).session
    assert old.archived and "75 %" in old.archived_reason and "70 %" in old.archived_reason
    assert (new.owner, new.role, new.cwd, new.model, new.effort, new.title) == (OWNER, ROLE, "/w", "opus", "high", "Le ticket 12")
    assert new.context is None  # it starts empty
    assert world.sessions.held(OWNER, ROLE).id == second.session
    prompt = world.agent.launches[-1][0].prompt
    assert prompt.startswith("Tu mènes le ticket 12.") and prompt.endswith("deux")
    assert "J'ai fini l'étape 2." in prompt and first.session in prompt  # where its predecessor stopped, and where to read it all


def test_below_the_threshold_or_without_a_renewal_the_session_is_resumed(world):
    first = tell(world, "un")
    filled(world, first, 100_000)  # 50 %
    assert tell(world, "deux", LaunchTerms(at=0.7)).session == first.session
    last = world.sessions.get(first.session).runs[-1].id
    world.agent.usage(last, used=190_000, window=200_000)
    world.agent.finish(last)
    world.sessions.sweep()
    assert tell(world, "trois").session == first.session  # no renewal given: resumed, however full


def test_a_session_never_run_or_running_is_not_renewed_during_its_run(world):
    first = tell(world, "un")
    world.agent.usage(first.run, used=190_000, window=200_000)  # still going: what it holds is read at its end
    queued = tell(world, "deux", LaunchTerms(at=0.7))
    assert (queued.outcome, queued.session) == ("queued", first.session)


def test_what_waited_on_a_full_session_is_delivered_by_the_pass_to_its_successor(world):
    first = tell(world, "un")
    tell(world, "deux")  # queued while it runs
    world.agent.usage(first.run, used=180_000, window=200_000)
    world.agent.finish(first.run, result="Étape 1 faite.")
    asked = []

    def renew(owner, role):
        asked.append((owner, role))
        return LaunchTerms(at=0.8, instructions="Tu mènes le ticket 12.") if role == ROLE else None

    world.terms_of = renew
    swept = world.sessions.sweep()
    assert swept.delivered == 1 and asked == [(OWNER, ROLE)]
    new = world.sessions.held(OWNER, ROLE)
    assert new.id != first.session and world.sessions.get(first.session).session.archived
    prompt = world.agent.launches[-1][0].prompt
    assert prompt.startswith("Tu mènes le ticket 12.") and "Étape 1 faite." in prompt and prompt.endswith("deux")
    old = world.sessions.get(first.session)
    assert [m.state for m in old.messages] == ["delivered", "delivered"]  # what waited is its successor's now
    assert [m.sender for m in world.sessions.get(new.id).messages][-1] == "director"  # its sender kept


def test_the_pass_without_a_renewal_resumes_the_full_session(world):
    first = tell(world, "un")
    tell(world, "deux")
    world.agent.usage(first.run, used=180_000, window=200_000)
    world.agent.finish(first.run)
    world.terms_of = lambda owner, role: None
    world.sessions.sweep()
    assert world.sessions.held(OWNER, ROLE).id == first.session and world.agent.launches[-1][0].prompt == "deux"


def test_a_file_that_waited_is_read_where_its_successor_keeps_it(world):
    from debussy.session import Attachment

    first = tell(world, "un")
    tell(world, "regarde", files=[Attachment(name="a.png", data=b"\x89PNG")])
    world.agent.usage(first.run, used=180_000, window=200_000)
    world.agent.finish(first.run)
    world.terms_of = lambda owner, role: LaunchTerms(at=0.5)
    world.sessions.sweep()
    launch = world.agent.launches[-1][0]
    [view] = world.sessions.get(launch.session).messages[-1].files
    path = world.sessions.attachment(launch.session, view.name)
    assert path.read_bytes() == b"\x89PNG" and str(path) in launch.text(lambda k: str(world.folder.parent / "runtime" / k.split(":", 1)[1]))


def test_the_trail_says_which_session_took_over(world):
    first = tell(world, "un")
    filled(world, first, 150_000)
    second = tell(world, "deux", LaunchTerms(at=0.7))
    old = [(t.verb, t.detail) for t in world.sessions.trail(first.session)]
    new = [(t.verb, t.detail) for t in world.sessions.trail(second.session)]
    assert old[0][0] == "archive" and "75 %" in old[0][1]
    assert ("create", f"prend la suite de {first.session}") in new


# ---- held for a relief, then handed over (ADR 0042, D5: a steward's post relieves it, a brick above's act)


def test_past_its_threshold_a_held_renewal_keeps_the_message_and_starts_nothing(world):
    first = tell(world, "un")
    filled(world, first, 150_000)
    held = tell(world, "deux", LaunchTerms(at=0.7, hold=True))
    assert (held.outcome, held.session) == ("held", first.session) and "relève" in held.why
    assert len(world.agent.launches) == 1 and not world.sessions.get(first.session).session.archived
    world.terms_of = lambda owner, role: LaunchTerms(at=0.7, hold=True)
    world.sessions.sweep()
    assert len(world.agent.launches) == 1  # the pass holds it too: it waits for its relief


def test_a_session_hands_what_waits_for_it_to_another_and_is_archived(world):
    first = tell(world, "un")
    filled(world, first, 150_000)
    tell(world, "deux", LaunchTerms(at=0.7, hold=True))
    other = Tell(name="lead-12.b", text="Ta passation.", start=Start(owner="ticket:13", role=ROLE, instructions="Tu mènes."))
    told = world.sessions.hand_over(first.session, other, "relevée")
    assert told.outcome == "started" and told.session != first.session
    old = world.sessions.get(first.session)
    assert old.session.archived and old.session.archived_reason == "relevée" and [m.state for m in old.messages][-1] == "delivered"
    assert world.agent.launches[-1][0].prompt == "Tu mènes.\n\n---\n\nTa passation.\n\n---\n\ndeux"
    assert world.sessions.get(told.session).session.owner == "ticket:13"


def test_a_relief_hands_over_more_than_five_waiting_files(world):
    from debussy.session import Attachment

    first = tell(world, "un")
    filled(world, first, 150_000)
    png = Attachment(name="a.png", data=b"\x89PNG")
    tell(world, "deux", LaunchTerms(at=0.7, hold=True), files=[png] * 3)
    tell(world, "trois", LaunchTerms(at=0.7, hold=True), files=[png] * 3)
    other = Tell(name="lead-12.b", text="Ta passation.", start=Start(owner=OWNER, role=ROLE, instructions="Tu mènes."))
    told = world.sessions.hand_over(first.session, other, "relevée")
    assert told.outcome == "started"
    view = world.sessions.get(told.session).messages[-1]
    assert len(view.files) == 6


def test_a_relief_whose_waiting_file_is_gone_is_refused_by_a_domain_error_and_changes_nothing(world):
    import pytest

    from debussy.kernel.errors import DomainError
    from debussy.session import Attachment

    first = tell(world, "un")
    filled(world, first, 150_000)
    tell(world, "deux", LaunchTerms(at=0.7, hold=True), files=[Attachment(name="a.png", data=b"\x89PNG")])
    [view] = world.sessions.get(first.session).messages[-1].files
    world.sessions.attachment(first.session, view.name).unlink()
    other = Tell(name="lead-12.b", text="Ta passation.", start=Start(owner=OWNER, role=ROLE, instructions="Tu mènes."))
    with pytest.raises(DomainError):
        world.sessions.hand_over(first.session, other, "relevée")
    assert not world.sessions.get(first.session).session.archived


def test_a_launch_carries_its_files_as_keys(world):
    from debussy.session import Attachment

    t = tell(world, "regarde", files=[Attachment(name="a.png", data=b"\x89PNG")])
    [(text, keys)] = world.agent.launches[-1][0].told
    [view] = world.sessions.get(t.session).messages[-1].files
    assert text.endswith("regarde") and keys == (f"runtime:media/sessions/{t.session}/{view.name}",)


def test_a_relief_carries_the_files_that_waited_as_files_not_as_paths(world):
    from debussy.session import Attachment

    first = tell(world, "un")
    tell(world, "regarde", files=[Attachment(name="a.png", data=b"\x89PNG")])
    world.agent.usage(first.run, used=180_000, window=200_000)
    world.agent.finish(first.run)
    world.terms_of = lambda owner, role: LaunchTerms(at=0.5)
    world.sessions.sweep()
    launch = world.agent.launches[-1][0]
    new = world.sessions.get(launch.session).messages[-1]
    assert [world.sessions.attachment(launch.session, f.name).read_bytes() for f in new.files] == [b"\x89PNG"]
    assert "/" not in new.text.replace("---", "")


def test_a_relief_by_the_pass_skips_a_waiting_file_that_is_gone_and_says_so(world):
    from debussy.session import Attachment

    first = tell(world, "un")
    tell(world, "regarde", files=[Attachment(name="a.png", data=b"\x89PNG")])
    [view] = world.sessions.get(first.session).messages[-1].files
    world.sessions.attachment(first.session, view.name).unlink()
    world.agent.usage(first.run, used=180_000, window=200_000)
    world.agent.finish(first.run)
    world.terms_of = lambda owner, role: LaunchTerms(at=0.5)
    world.sessions.sweep()  # the pass goes through: a lost file does not stop the engine
    launch = world.agent.launches[-1][0]
    new = world.sessions.get(launch.session).messages[-1]
    assert launch.session != first.session and new.files == []
    assert "regarde" in new.text and view.name in new.text
