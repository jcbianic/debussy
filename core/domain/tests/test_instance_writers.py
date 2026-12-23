"""Every writer of the instance's definition writes the draft (card 331, T4; ADR 0063 D3 amended): Agent, Library and the instance's own
files. On a root that is a repository, a verb leaves `git status` empty there, and the draft holds one commit at the subject `<verb> <target>`,
whoever asks. A verb only the Director may do refuses a session and writes nothing. Boards are T3's."""

import pytest

from conftest import BOARD, git
from debussy.agent import AgentEdit, NewAgent
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

SESSION = Caller(kind="session", ref="s1")
SKILL = "---\nname: s1\ndescription: un skill\n---\n\nCorps.\n"


def land(repo, files):
    """What the instance already holds: landed on the remote, then taken up by the root, which is clean."""
    repo.land(files, "what the instance holds")
    git(repo.root, "pull", "-q", "--ff-only", "origin", "main")


def declared(repo):
    land(
        repo, {"agents/ravel.toml": 'instructions = "Tu mènes."\n', "skills/s1/SKILL.md": SKILL, "personas/ravel.toml": 'name = "Ravel"\n'}
    )


def edit_instructions(world, who):
    got = world.assignments.instructions("ravel")
    world.assignments.edit("ravel", AgentEdit(instructions="Tu écoutes.", fingerprint=got.fingerprint), who)


# (the verb as its commit says it, what runs it, whether a session may)
VERBS = [
    ("agent create", lambda w, who: w.assignments.create(NewAgent(name="Ravel"), who), True),
    ("agent edit ravel", edit_instructions, False),
    ("persona write Sat", lambda w, who: w.library.personas.write("", "Sat", "", "", who), False),
    ("persona drop ravel", lambda w, who: w.library.personas.drop("ravel", who), False),
    ("skill write s2", lambda w, who: w.library.skills.write("s2", "un autre", who), False),
    ("skill edit s1", lambda w, who: w.library.skills.edit("s1", SKILL + "Encore.\n", who), False),
    ("skill drop s1", lambda w, who: w.library.skills.drop(["s1"], who), False),
]


@pytest.mark.proves("331:C13")
@pytest.mark.parametrize("who", [DIRECTOR, SESSION], ids=["director", "session"])
@pytest.mark.parametrize(("subject", "act", "session_may"), VERBS, ids=[v[0] for v in VERBS])
def test_each_verb_that_writes_leaves_the_root_alone_and_commits_its_gesture(drafted_repo, subject, act, session_may, who):
    r = drafted_repo
    declared(r)
    head = r.head()
    if who is SESSION and not session_may:
        with pytest.raises(DomainError) as e:
            act(r.world, who)
        assert e.value.code.startswith("DIRECTOR")
        assert r.drafted() == []
    else:
        act(r.world, who)
        [said] = r.drafted()
        assert said.split(" ")[:2] == subject.split(" ")[:2]
    assert git(r.root, "status", "--porcelain") == "" and r.head() == head


@pytest.mark.proves("331:C13")
def test_the_instances_own_files_are_the_drafts_too(drafted_repo):
    r = drafted_repo
    keeper = r.world.keeper(r.settings)
    keeper.set_name("Autre")
    assert git(r.root, "status", "--porcelain") == "" and r.drafted() == ["instance name"]
    assert 'name = "Autre"' in (r.draft / "debussy.toml").read_text()


@pytest.mark.proves("331:C11")
def test_what_a_session_writes_waits_in_the_draft_the_root_is_unchanged_and_publish_then_carries_it_to_the_root(drafted_repo):
    """C11, as the review restated it: a skill's verbs refuse a session (`session_may=False` above), so the writer is a session that writes a
    board, as in `test_instance_publisher.py`. Its write waits (the pill's `Publier (1)` is `keeper.draft()`), the root is not touched and
    nothing is published; once the Director publishes, the root holds it and nothing waits."""
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), SESSION)
    keeper = r.world.keeper(r.settings)
    head = r.head()
    assert keeper.draft().subjects == ["board edit x"]
    assert git(r.root, "status", "--porcelain") == "" and r.head() == head
    assert not (r.remote.parent / "gh-state" / "prs.json").exists()
    keeper.publish(DIRECTOR, lambda version: pytest.fail(f"the pin moved to {version}"))
    assert keeper.draft().subjects == [] and r.head() == r.origin() != head
    assert 'name = "Deux"' in (r.root / "boards" / "x.toml").read_text()


@pytest.mark.proves("331:C13")
def test_an_agents_file_says_it_waits_in_the_draft_until_it_is_published(drafted_repo):
    """The state of the instructions is read from the draft: `published` with the short id, `written` once a gesture recorded there waits."""
    r = drafted_repo
    declared(r)
    got = r.world.assignments.instructions("ravel")
    assert got.commit is not None and got.commit.state == "published" and got.commit.hash
    edit_instructions(r.world, DIRECTOR)
    after = r.world.assignments.instructions("ravel")
    assert after.text == "Tu écoutes." and after.commit is not None and after.commit.state == "written" and after.commit.hash == ""
