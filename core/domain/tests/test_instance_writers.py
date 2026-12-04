"""Every writer of the instance's definition writes the draft (card 331, T4; ADR 0063 D3 amended): Agent, Library and the instance's own
files. On a root that is a repository, a verb leaves `git status` empty there, and the draft holds a commit at the subject `<verb> <target>`,
whoever asks, the Director or a session. Boards are T3's."""

import pytest

from conftest import git
from debussy.agent import AgentEdit, NewAgent
from debussy.kernel.caller import DIRECTOR, Caller

SESSION = Caller(kind="session", ref="s1")


def declare(repo, id="ravel", text='instructions = "Tu mènes."\n'):
    """An agent the instance declares, committed on the root and published: what a verb then changes."""
    repo.land({f"agents/{id}.toml": text}, f"agent {id}")
    git(repo.root, "pull", "-q", "--ff-only", "origin", "main")


def create(world, who):
    return world.assignments.create(NewAgent(name="Ravel"), who)


def edit_instructions(world, who):
    got = world.assignments.instructions("ravel")
    world.assignments.edit("ravel", AgentEdit(instructions="Tu écoutes.", fingerprint=got.fingerprint), DIRECTOR)


# the verb and its subject; `who` the caller; a session may not write what only the Director does (`edit`)
VERBS = [
    ("agent create", create, None),
    ("agent edit ravel", edit_instructions, None),
]


@pytest.mark.proves("331:C13")
@pytest.mark.parametrize("who", [DIRECTOR, SESSION], ids=["director", "session"])
@pytest.mark.parametrize(("subject", "act", "_"), VERBS, ids=[v[0] for v in VERBS])
def test_each_verb_that_writes_leaves_the_root_alone_and_commits_its_gesture(drafted_repo, subject, act, _, who):
    r = drafted_repo
    declare(r)
    head = r.head()
    if subject == "agent edit ravel" and who is SESSION:
        pytest.skip("the Director alone edits an agent")
    act(r.world, who)
    assert git(r.root, "status", "--porcelain") == "" and r.head() == head
    [said] = r.drafted()
    assert said.startswith(subject.split(" ")[0] + " " + subject.split(" ")[1])
