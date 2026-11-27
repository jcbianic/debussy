"""A session keeps, for each run, the fingerprint of the text it was given, and says which text is in force: the one its harness session
was born with (199-5). Through `Sessions.get`, on a FakeAgent. The kept text is never read to launch."""

from debussy.kernel.caller import DIRECTOR
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS
from debussy.session import SCHEMA_V21, Kit, LaunchTerms, Start, Tell
from debussy.session import model as m

ALMA = Kit(agent="lead", persona="Tu t'appelles Alma.", instructions="Tu mènes.")
BRUNO = Kit(agent="lead", persona="Tu t'appelles Bruno.", instructions="Tu mènes.")


def says(world, kit):
    world.sessions._terms = lambda owner, role: LaunchTerms(at=0.7, kit=kit)


def first(world, kit=ALMA, brief="Tu mènes le 7.", **start):
    says(world, kit)
    return world.sessions.tell(
        Tell(owner="ticket:7", role="lead", name="s", text="go", start=Start(cwd="/w", instructions=brief, kit=kit, **start)), DIRECTOR
    )


def again(world, kit=None):
    if kit is not None:
        says(world, kit)
    return world.sessions.tell(Tell(name="s", text="encore"), DIRECTOR)


def end(world, told):
    world.agent.finish(told.run)
    world.sessions.sweep()


def force(world):
    return world.sessions.get("s")


def test_the_digest_of_nothing_is_nothing_and_of_a_text_sixteen_hex_digits():
    assert m.digest("") == "" and len(m.digest("x")) == 16 and m.digest("x") == m.digest("x") != m.digest("y")


def test_a_birth_is_applied_and_a_resume_with_the_same_text_too(world):
    one = first(world)
    end(world, one)
    again(world)
    d = force(world)
    assert [r.applied for r in d.runs] == [True, True] and d.runs[0].instructions == d.runs[1].instructions == m.digest(ALMA.prompt())
    f = d.instructions
    assert (f.kept, f.agent, f.run, f.persona, f.text) == (True, "lead", 1, "Tu t'appelles Alma.", "Tu mènes.")
    assert f.brief == "Tu mènes le 7."


def test_a_resume_with_another_text_is_given_not_applied_and_the_birth_stays_in_force(world):
    one = first(world)
    end(world, one)
    again(world, BRUNO)
    d = force(world)
    assert [r.applied for r in d.runs] == [True, False]
    assert (d.instructions.run, d.instructions.persona) == (1, "Tu t'appelles Alma.")


def test_a_renewal_starts_again_from_a_birth_with_the_text_of_the_day(world):
    one = first(world)
    world.agent.usage(one.run, used=170_000, window=200_000)
    end(world, one)
    renewed = again(world, BRUNO)
    assert renewed.session != one.session
    d = world.sessions.get(renewed.session)
    assert d.runs[0].applied is True and d.instructions.persona == "Tu t'appelles Bruno."


def test_a_vibe_session_with_no_native_id_is_born_again_at_its_second_run(world):
    one = first(world, harness="vibe")
    end(world, one)  # Vibe gave no id: the second run opens a new session of the harness
    again(world, BRUNO)
    d = force(world)
    assert [r.applied for r in d.runs] == [True, True] and d.instructions.run == 2 and d.instructions.persona == "Tu t'appelles Bruno."


def test_a_session_with_no_kit_gives_nothing_and_a_run_with_args_is_not_kept(world):
    world.sessions.tell(Tell(name="s", text="go", start=Start(cwd="/w")), DIRECTOR)
    d = force(world)
    assert d.runs[0].instructions == "" and d.runs[0].applied is True
    assert (d.instructions.kept, d.instructions.agent, d.instructions.text) == (True, "", "")
    world.sessions.tell(Tell(name="t", text="go", start=Start(cwd="/w", args=["--x"])), DIRECTOR)
    t = world.sessions.get("t")
    assert t.runs[0].instructions is None and t.runs[0].applied is None and t.instructions.kept is False


def test_a_run_before_the_text_was_kept_is_not_kept(world):
    end(world, first(world))
    world.ledger.db.execute("UPDATE runs SET instructions = NULL, resumed = NULL")
    d = force(world)
    assert d.runs[0].applied is None and d.instructions.kept is False and d.instructions.persona == ""


def test_the_kept_text_is_never_read_to_launch(world):
    end(world, first(world))
    world.ledger.db.execute("UPDATE instructions SET text = 'Altéré.', persona = 'Altérée.'")
    again(world)
    assert world.agent.launches[-1][0].kit == ALMA
    assert force(world).instructions.text == "Altéré."  # what is shown is what was kept


def test_a_ledger_at_v20_migrates_and_its_old_runs_stay_null(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(SCHEMA_V21)], migrate=True)
    old.db.execute(
        "INSERT INTO sessions (id, name, started_at, owner_kind, requester_kind, status) VALUES ('s1', 's', '2026-01-01T00:00:00Z', 'director', 'director', 'done')"
    )
    old.db.execute(
        "INSERT INTO runs (id, session_id, n, status, started_at, by_kind) VALUES ('r1', 's1', 1, 'done', '2026-01-01T00:00:00Z', 'director')"
    )
    old.db.commit()
    new = Ledger(path, MIGRATIONS, migrate=True)
    assert tuple(new.db.execute("SELECT instructions, resumed FROM runs").fetchone()) == (None, None)
    assert new.db.execute("SELECT count(*) FROM instructions").fetchone()[0] == 0
