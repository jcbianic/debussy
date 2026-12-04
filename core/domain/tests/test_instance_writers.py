"""Every writer of the instance's definition writes the draft (card 331, T4; ADR 0063 D3 amended): Agent, Library and the instance's own
files. On a root that is a repository, a verb leaves `git status` empty there, and the draft holds one commit at the subject `<verb> <target>`,
whoever asks. A verb only the Director may do refuses a session and writes nothing. Boards are T3's."""

import pytest

from conftest import git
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
    ("persona write Sat", lambda w, who: w.assignments.personas.write("", "Sat", "", "", who), False),
    ("persona drop ravel", lambda w, who: w.assignments.personas.drop("ravel", who), False),
    ("skill write s2", lambda w, who: w.assignments.skills.write("s2", "un autre", who), False),
    ("skill edit s1", lambda w, who: w.assignments.skills.edit("s1", SKILL + "Encore.\n", who), False),
    ("skill drop s1", lambda w, who: w.assignments.skills.drop(["s1"], who), False),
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
def test_a_skill_updated_waits_in_the_draft_and_nothing_is_published(drafted_repo):
    r = drafted_repo
    declared(r)
    r.world.assignments.skills.edit("s1", SKILL + "Encore.\n", DIRECTOR)
    keeper = r.world.keeper(r.settings)
    assert keeper.draft().subjects == ["skill edit s1"]
    assert git(r.root, "status", "--porcelain") == ""
    assert not (r.remote.parent / "gh-state" / "prs.json").exists()


@pytest.mark.proves("331:C13")
def test_an_agents_file_says_it_is_committed_once_the_draft_has_recorded_it(drafted_repo):
    """The state of the instructions' commit is read from the draft: `committed` with the short id once recorded, never `committing`."""
    r = drafted_repo
    declared(r)
    got = r.world.assignments.instructions("ravel")
    assert got.commit.state == "committed"
    edit_instructions(r.world, DIRECTOR)
    after = r.world.assignments.instructions("ravel")
    assert after.text == "Tu écoutes." and after.commit.state == "committed" and after.commit.hash != got.commit.hash
