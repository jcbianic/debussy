"""After the Director writes an agent's instructions, the Instance Steward commits the file: `edit` asks it through the
port `commit`, and `instructions` tells where it stands, read again from the repository and from the steward's thread `commit:<id>`: never
stored, so a restart or a commit made by hand says the truth."""

import subprocess
import time

import pytest

from debussy.agent import AgentEdit, Birth
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, refused

FIXED = "ne viennent pas de cette écriture"  # a phrase of the fixed line told when the file held other changes


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def repo(world):
    """The instance's folder as a repository, with agent `t` committed."""
    folder = world.folder.parent
    (folder / "agents").mkdir(exist_ok=True)
    (folder / "agents/t.toml").write_text("# t\ninstructions = '''\nancien\n'''\n")
    git(folder, "init", "-q")
    git(folder, "add", ".")
    git(folder, "commit", "-q", "-m", "t")
    return folder


class Steward:
    """The Instance Steward as the port reaches it: a conversation on the thread `commit:<id>`, what it was told kept."""

    def __init__(self, world):
        self.world, self.told, self.refusal = world, [], None
        world.committing = self.commit

    def commit(self, id, path, message, caller):
        if self.refusal:
            raise self.refusal
        self.told.append((id, path, message))
        born = Birth(role="steward", owner="instance:demo", title="Commit", cwd=str(self.world.folder.parent), thread=f"commit:{id}")
        return self.world.assignments.converse("", f"{path}\n{message}", caller, at=born, director_only=False)


def put(world, text="nouveau", message="", **kw):
    a = world.assignments
    return a.edit(
        "t", AgentEdit(instructions=text, fingerprint=a.instructions("t").fingerprint, message=message), DIRECTOR, **kw
    ).instructions


def ends(world, run):
    world.at = "2099-01-01T00:00:00Z"  # the world's clock reads 2026-11-08: a run ends after the file was written, as in life
    world.agent.finish(run, result="Fini.")
    world.sessions.sweep()


def test_a_write_asks_the_steward_once_with_the_path_and_a_default_message(world, repo):
    steward = Steward(world)
    put(world)
    assert steward.told == [("t", "agents/t.toml", "agent(t) : instructions")]


def test_the_message_the_director_gives_is_the_one_asked(world, repo):
    steward = Steward(world)
    put(world, message="t : plus de rigueur")
    assert steward.told[0][2] == "t : plus de rigueur"


def test_a_file_already_modified_before_the_write_has_the_fixed_line_added(world, repo):
    (repo / "agents/t.toml").write_text("# t\nmodel = 'opus'\ninstructions = '''\nancien\n'''\n")  # an earlier edit nobody committed
    steward = Steward(world)
    put(world)
    message = steward.told[0][2]
    assert message.startswith("agent(t) : instructions") and FIXED in message


def test_a_clean_file_has_no_fixed_line(world, repo):
    steward = Steward(world)
    put(world)
    assert FIXED not in steward.told[0][2]


def test_the_state_follows_the_steward_from_written_to_committing_to_committed(world, repo):
    Steward(world)
    assert world.assignments.instructions("t").commit.state == "committed"  # clean, committed as it stands
    done = put(world)
    assert done.commit.state == "committing"  # the steward's run goes on
    assert world.assignments.instructions("t").commit.state == "committing"
    git(repo, "add", "agents/t.toml")
    git(repo, "commit", "-q", "-m", "m")
    ends(world, next(iter(world.agent._runs)))
    got = world.assignments.instructions("t").commit
    assert (got.state, got.hash) == ("committed", git(repo, "log", "-1", "--format=%h", "--", "agents/t.toml"))


def test_a_steward_that_ends_without_committing_is_a_failure(world, repo):
    Steward(world)
    put(world)
    ends(world, next(iter(world.agent._runs)))
    got = world.assignments.instructions("t").commit
    assert got.state == "failed" and got.why


def test_a_refusal_of_the_steward_leaves_the_file_written_and_says_why(world, repo):
    steward = Steward(world)
    steward.refusal = refused("PAUSED", "Debussy est en pause : la conversation reprendra avec lui")
    done = put(world)
    assert "nouveau" in (repo / "agents/t.toml").read_text()
    assert (done.commit.state, done.commit.why) == ("failed", "Debussy est en pause : la conversation reprendra avec lui")
    assert world.assignments.instructions("t").commit.state == "failed"


def test_without_a_port_the_file_is_only_written(world, repo):
    world.assignments._commit = None
    assert put(world).commit.state == "written"


def test_the_same_put_again_writes_nothing_and_asks_one_more_message_of_the_same_thread(world, repo):
    steward = Steward(world)
    steward.refusal = refused("PAUSED", "en pause")
    put(world)
    path = repo / "agents/t.toml"
    before = path.stat().st_mtime_ns
    time.sleep(0.02)
    steward.refusal = None
    again = put(world, text="nouveau")  # the text the file holds, the fingerprint it has now
    assert path.stat().st_mtime_ns == before
    assert again.commit.state == "committing"
    assert len(steward.told) == 1
    put(world, text="nouveau")
    assert len(steward.told) == 2


def test_a_retry_on_a_file_already_committed_asks_nobody(world, repo):
    steward = Steward(world)
    done = put(world, text="ancien\n")  # the text it already holds
    assert steward.told == [] and done.commit.state == "committed"


def test_a_write_the_director_does_not_make_asks_nobody(world, repo):
    steward = Steward(world)
    with pytest.raises(DomainError):
        world.assignments.edit(
            "t", AgentEdit(instructions="x", fingerprint=world.assignments.instructions("t").fingerprint), Caller("session", "s1")
        )
    assert steward.told == []
