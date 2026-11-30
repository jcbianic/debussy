"""The migration of an instance to the distribution (ADR 0096, T4): `Assignments.personas.migrate` moves the former `[persona]` block of each
agent to `personas/<word>.toml`, a line of `cast.toml` and the first level of the agent's file, loses nothing and, run again, changes nothing."""

import hashlib

import pytest

from debussy.agent import AgentEdit, AssignmentTell, Birth, NewAgent
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

SESSION = Caller("session", "s1")

RAVEL = 'instructions = "Écris."\n\n[persona]\nname = "Ravel"\n'
FACED = 'model = "opus"\n\n[persona]\nname = "Clara"\nface = "avatars/clara.png"\n'
LONG = (
    'instructions = "Relis."\n'
    "\n"
    "[persona]\n"
    "# who plays this role\n"
    'name = "Satie"\n'
    'personality = """\n'
    "Lente.\n"
    "# not a comment: text\n"
    '"""\n'
    "\n"
    "[[owns]]\n"
    'path = "docs/"\n'
)
ONLY_TITLE = '[persona]\ntitle = "Chef"\ndescription = "Mène."\n'
TITLED = 'instructions = "Aide."\n\n[persona]\nname = "Fauré"\ntitle = "Chef de choeur"\n'
PLAIN = 'instructions = "Sans bloc."\n'
INLINE = 'instructions = "Inline."\npersona = { name = "Poulenc" }\n'


def root(world):
    return world.folder.parent


def make(world, text):
    """An agent with an id the system emitted and the file `text`, nobody cast."""
    id = world.assignments.create(NewAgent(name="tmp"), DIRECTOR).id
    world.assignments.edit(id, AgentEdit(persona=""), DIRECTOR)
    world.assignments.personas.drop("tmp", DIRECTOR)
    (root(world) / "agents" / f"{id}.toml").write_text(text)
    return id


def ten(world):
    (root(world) / "avatars").mkdir(exist_ok=True)
    (root(world) / "avatars" / "clara.png").write_bytes(b"png")
    texts = {
        "ravel1": RAVEL,
        "ravel2": RAVEL.replace("Écris.", "Écris encore."),
        "faced": FACED,
        "long": LONG,
        "title": ONLY_TITLE,
        "titled": TITLED,
        "plain": PLAIN,
        "inline": INLINE,
        "d1": 'instructions = "D1."\n[persona]\nname = "Debussy"\n',
        "d2": 'instructions = "D2."\n[persona]\nname = "Dukas"\npersonality = "Vif."\n',
    }
    return {k: make(world, t) for k, t in texts.items()}


def prints(world):
    found = {}
    for sub in ("agents", "personas", "avatars"):
        for f in sorted((root(world) / sub).glob("*")) if (root(world) / sub).is_dir() else []:
            found[f"{sub}/{f.name}"] = hashlib.sha256(f.read_bytes()).hexdigest()
    for one in ("library.toml", "cast.toml"):
        found[one] = hashlib.sha256((root(world) / one).read_bytes()).hexdigest() if (root(world) / one).exists() else ""
    return found


def seen(world, id):
    world.assignments.tell(AssignmentTell(name=f"n-{id}", text="Go.", birth=Birth(role=id, owner="ticket:1", cwd="/w")))
    terms = world.assignments.terms(f"assignment:{world.assignments.get(f'n-{id}').assignment.id}", id)
    listed = next(a for a in world.assignments.agents().agents if a.id == id)
    return (
        world.assignments.agent_names([id]),
        world.assignments.persona(f"assignment:{world.assignments.get(f'n-{id}').assignment.id}"),
        listed.face,
        listed.title,
        listed.description,
        terms.kit.prompt(),
    )


def migrate(world):
    return world.assignments.personas.migrate(DIRECTOR)


def test_migration_loses_nothing(world):
    ids = ten(world)
    before = {k: seen(world, id) for k, id in ids.items()}
    done = migrate(world)
    assert {m.agent for m in done} == {ids[k] for k in ids if k not in ("plain",)}
    after = {k: seen(world, id) for k, id in ids.items()}
    assert after == before


def test_migration_writes_personas_cast_and_agents_and_nothing_else(world):
    ids = ten(world)
    before = prints(world)
    avatars = {k: v for k, v in before.items() if k.startswith("avatars/")}
    done = {m.agent: m for m in migrate(world)}
    after = prints(world)
    assert {k: v for k, v in after.items() if k.startswith("avatars/")} == avatars and after["library.toml"] == before["library.toml"]
    personas = {k.split("/")[1] for k in after if k.startswith("personas/")}
    assert personas == {"ravel.toml", "ravel-2.toml", "clara.toml", "satie.toml", "faure.toml", "debussy.toml", "dukas.toml"}
    assert (root(world) / "personas" / "ravel.toml").read_text() == 'name = "Ravel"\n'
    assert (root(world) / "personas" / "clara.toml").read_text() == 'name = "Clara"\nface = "avatars/clara.png"\n'
    cast = (root(world) / "cast.toml").read_text()
    twins = {done[ids["ravel1"]].word, done[ids["ravel2"]].word}  # which of the two is the first is the order of their drawn ids
    assert twins == {"ravel", "ravel-2"} and all(f'{ids[k]} = "{done[ids[k]].word}"' in cast for k in ("ravel1", "ravel2"))
    assert ids["plain"] not in cast and ids["inline"] not in cast and ids["title"] not in cast
    agents = {k: (root(world) / "agents" / f"{id}.toml").read_text() for k, id in ids.items()}
    assert agents["ravel1"] == 'instructions = "Écris."\n'
    assert agents["faced"] == 'model = "opus"\n'
    assert agents["long"] == 'instructions = "Relis."\n\n[[owns]]\npath = "docs/"\n'
    assert agents["title"] == 'title = "Chef"\ndescription = "Mène."\n'
    assert agents["titled"] == 'instructions = "Aide."\ntitle = "Chef de choeur"\n'
    assert agents["plain"] == PLAIN and agents["inline"] == INLINE
    assert done[ids["ravel1"]].did == done[ids["ravel2"]].did == "persona"
    assert done[ids["title"]].did == "agent" and done[ids["title"]].word == ""


def test_an_inline_persona_is_reported_and_left_untouched(world):
    ids = ten(world)
    done = {m.agent: m for m in migrate(world)}
    assert ids["plain"] not in done
    assert done[ids["inline"]].did.startswith("manual: ") and done[ids["inline"]].word == ""
    assert (root(world) / "agents" / f"{ids['inline']}.toml").read_text() == INLINE
    assert not (root(world) / "personas" / "poulenc.toml").exists()


def test_a_second_run_changes_nothing(world):
    ids = ten(world)
    migrate(world)
    (root(world) / "agents" / f"{ids['inline']}.toml").write_text(PLAIN)  # the one reported for the hand, done by hand
    before = prints(world)
    assert migrate(world) == []
    assert prints(world) == before


def test_with_nothing_left_to_migrate_the_report_is_empty_and_nothing_is_written(world):
    make(world, PLAIN)
    lock = root(world) / "runtime" / "cast.lock"
    before, stamp = prints(world), lock.stat().st_mtime_ns
    assert migrate(world) == []
    assert prints(world) == before and lock.stat().st_mtime_ns == stamp


def test_an_interrupted_run_resumes_without_a_double(world):
    a, b = make(world, RAVEL), make(world, RAVEL)
    (root(world) / "personas").mkdir(exist_ok=True)
    (root(world) / "personas" / "ravel.toml").write_text('name = "Ravel"\n')
    world.assignments.personas.cast(a, "ravel", DIRECTOR)  # the line is there, the block is still in the file
    done = {m.agent: m for m in migrate(world)}
    assert not (root(world) / "personas" / "ravel-3.toml").exists()
    assert (root(world) / "agents" / f"{a}.toml").read_text() == 'instructions = "Écris."\n'
    assert done[a].did == "agent" and done[b].word == "ravel-2"
    # a persona file written before its line is taken again, not doubled
    c = make(world, 'instructions = "C."\n\n[persona]\nname = "Lili"\n')
    (root(world) / "personas" / "lili.toml").write_text('name = "Lili"\n')
    assert {m.agent: m for m in migrate(world)}[c].word == "lili"
    assert not (root(world) / "personas" / "lili-2.toml").exists()


def test_a_pulled_agent_with_a_persona_block_is_migrated_too(world):
    id = make(world, RAVEL)
    (root(world) / "library.toml").write_text(
        f'[[agent]]\nname = "{id}"\nsource = "https://example.org/lib"\nversion = "abc"\npath = "agents/old.toml"\n'
    )
    before = (root(world) / "library.toml").read_text()
    assert [m.word for m in migrate(world)] == ["ravel"]
    assert (root(world) / "library.toml").read_text() == before
    assert (root(world) / "agents" / f"{id}.toml").read_text() == 'instructions = "Écris."\n'


def test_a_block_without_a_name_but_with_a_personality_is_left_for_the_hand(world):
    id = make(world, 'instructions = "x."\n\n[persona]\npersonality = "Vive."\n')
    (m,) = migrate(world)
    assert m.agent == id and m.did.startswith("manual: ")
    assert "[persona]" in (root(world) / "agents" / f"{id}.toml").read_text()


def test_a_session_cannot_migrate(world):
    make(world, RAVEL)
    with pytest.raises(DomainError) as e:
        world.assignments.personas.migrate(SESSION)
    assert e.value.code == "DIRECTOR"


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ('model = "o"\n\n[persona]\nname = "A"\n', 'model = "o"\n'),
        ('[persona]\nname = "A"\ntitle = "T"\ndescription = "D"\n', 'title = "T"\ndescription = "D"\n'),
        ('a = 1\n\n[persona]\nname = "A"\n\n[[owns]]\npath = "x/"\n', 'a = 1\n\n[[owns]]\npath = "x/"\n'),
        ('[[owns]]\npath = "x/"\n\n[persona]\ntitle = "T"\n', 'title = "T"\n\n[[owns]]\npath = "x/"\n'),
        ('a = 1\n[persona]\n# c\nname = "A"\npersonality = """\nx\n"""\n', "a = 1\n"),
        ('a = 1\n\n[persona]\nname = "A"\ntitle = "T"\n\n[[owns]]\npath = "x/"\n', 'a = 1\ntitle = "T"\n\n[[owns]]\npath = "x/"\n'),
    ],
)
def test_the_block_goes_and_title_and_description_rise_to_the_first_level(world, before, after):
    id = make(world, before)
    migrate(world)
    assert (root(world) / "agents" / f"{id}.toml").read_text() == after


@pytest.mark.parametrize(
    "text",
    [
        'a = 1\npersona = { name = "A" }\n',
        'a = 1\n[persona]\nname = "A"\ndescription = """\nlong\n"""\n',
        'title = "T"\n[persona]\nname = "A"\ntitle = "U"\n',
        'a = 1\n[persona]\nname = "A"\npersonality = """\n[not a table]\n"""\n',
        "a = [\n[persona]\n",
    ],
)
def test_what_cannot_be_moved_without_touching_anything_else_is_left_for_the_hand_and_no_persona_is_written(world, text):
    id = make(world, text)
    before = prints(world)
    done = [m for m in migrate(world) if m.agent == id]
    assert prints(world) == before
    assert all(m.did.startswith("manual: ") for m in done)
