"""The Director writes an agent's instructions from its page (`Assignments.edit`, `identity.with_instructions`): only the
key `instructions` moves, the rest of the file stays byte for byte, a stale fingerprint writes nothing, and the next assignment is born
of a new version while one under way keeps the old."""

import hashlib
import tomllib

import pytest

from debussy.agent import AgentEdit, AssignmentTell, Birth
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

SESSION = Caller("session", "s1")
HEAD = '# Lead, the one who leads\nmodel = "opus"  # keep\n'
TAIL = '\n[[requires]]\n# where\nsources = ["a/b"]\n'
BEFORE = "# says who\n"
TEXTS = [
    "Tu mènes.",
    "Ligne un.\nLigne deux.\n",
    "\nCommence par une ligne vide.",
    "Du ''' et du \"\"\" dedans.\n",
    "Un \\ antislash et \\n littéral.",
    "Accents : é à ç œ — 日本.",
    "Finit par une apostrophe'",
    "Tab\tet retour\r\nwindows.",
]


@pytest.fixture
def with_instructions(world):
    """`identity.with_instructions`, through the verb that applies it: a file written, the key set by the Director, the file read back."""
    path = world.folder.parent / "agents" / "t.toml"
    path.parent.mkdir(exist_ok=True)

    def apply(old, text):
        path.write_text(old)
        world.assignments.edit("t", AgentEdit(instructions=text, fingerprint=world.assignments.instructions("t").fingerprint), DIRECTOR)
        return path.read_text()

    return apply


def read(text):
    return tomllib.loads(text)["instructions"]


def code(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.mark.parametrize("text", TEXTS)
@pytest.mark.parametrize(
    "start",
    [
        "instructions = '''\nancien\ntexte\n'''  # inline\n",
        'instructions = """\nancien\n"""\n',
        'instructions = "ancien"  # inline\n',
        "instructions = 'ancien'\n",
        "",
    ],
)
@pytest.mark.parametrize("table", ["", TAIL])
def test_only_the_lines_of_the_key_change_and_the_text_reads_back_the_same(with_instructions, start, text, table):
    old = BEFORE + HEAD + start + table
    new = with_instructions(old, text)
    assert read(new) == text
    assert {k: v for k, v in tomllib.loads(new).items() if k != "instructions"} == {
        k: v for k, v in tomllib.loads(old).items() if k != "instructions"
    }
    old_lines, new_lines = old.splitlines(), new.splitlines()
    n = 0
    while n < min(len(old_lines), len(new_lines)) and old_lines[n] == new_lines[n]:
        n += 1
    m = 0
    while m < min(len(old_lines), len(new_lines)) - n and old_lines[-1 - m] == new_lines[-1 - m]:
        m += 1
    changed = old_lines[n : len(old_lines) - m]
    assert all(x.startswith(("instructions", "ancien", "texte", "'''", '"""')) or "inline" in x for x in changed) or not changed


def test_a_triple_apostrophe_file_keeps_its_delimiter_when_the_text_allows_it(with_instructions):
    new = with_instructions(HEAD + "instructions = '''\nancien\n'''\n", "Un.\nDeux.\n")
    assert "'''\nUn.\nDeux.\n'''" in new
    assert '"""' in with_instructions(HEAD + "instructions = '''\nancien\n'''\n", "Du ''' dedans\n")


def test_an_absent_key_is_added_after_the_header_lines_before_the_first_table(with_instructions):
    new = with_instructions(HEAD + TAIL, "Tu mènes.")
    assert new.startswith(HEAD) and new.endswith(TAIL) and read(new) == "Tu mènes."


def test_an_empty_text_removes_the_key_and_leaves_the_rest_byte_for_byte(with_instructions):
    old = HEAD + "instructions = '''\nancien\n'''\n" + TAIL
    assert with_instructions(old, "  \n") == HEAD + TAIL


def test_a_file_the_edit_cannot_follow_is_refused_for_the_hand(with_instructions):
    for old in ["instructions.x = 1\n", "= broken"]:
        kind, why = code(lambda old=old: with_instructions(old, "z"))
        assert (kind.name, why) == ("INVALID", "BAD_AGENT")


FILE = HEAD + "instructions = '''\nTu mènes.\n'''  # keep\n" + TAIL


@pytest.fixture
def lead(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "lead.toml").write_text(FILE)
    return folder / "lead.toml"


def test_the_fingerprint_is_the_sha256_of_the_whole_file(world, lead):
    got = world.assignments.instructions("lead")
    assert got.text == "Tu mènes.\n" and got.fingerprint == hashlib.sha256(FILE.encode()).hexdigest()


def test_writing_with_the_fingerprint_changes_the_key_alone_and_gives_the_new_one(world, lead):
    before = world.assignments.instructions("lead")
    after = world.assignments.edit("lead", AgentEdit(instructions="Tu tranches.\n", fingerprint=before.fingerprint), DIRECTOR).instructions
    assert lead.read_text() == HEAD + "instructions = '''\nTu tranches.\n'''  # keep\n" + TAIL
    assert after == world.assignments.instructions("lead") and after.fingerprint != before.fingerprint


def test_a_header_edited_meanwhile_is_a_conflict_and_nothing_is_written(world, lead):
    stale = world.assignments.instructions("lead").fingerprint
    lead.write_text(FILE.replace('"opus"', '"sonnet"'))
    mine = lead.read_bytes()
    kind, why = code(lambda: world.assignments.edit("lead", AgentEdit(instructions="Autre.", fingerprint=stale), DIRECTOR).instructions)
    assert (kind.name, why) == ("REFUSED", "CHANGED") and lead.read_bytes() == mine


def test_a_session_is_refused_and_an_agent_with_no_file_is_not_found(world, lead):
    fp = world.assignments.instructions("lead").fingerprint
    assert code(lambda: world.assignments.edit("lead", AgentEdit(instructions="x", fingerprint=fp), SESSION).instructions)[1] == "DIRECTOR"
    assert lead.read_text() == FILE
    assert code(lambda: world.assignments.edit("ghost", AgentEdit(instructions="x", fingerprint=fp), DIRECTOR).instructions)[1] == "NO_FILE"
    assert code(lambda: world.assignments.instructions("ghost"))[1] == "NO_FILE"


def test_the_next_assignment_is_a_new_version_and_the_one_under_way_keeps_its_own(world, lead):
    world.assignments.tell(AssignmentTell(name="lead-1", text="x", birth=Birth(role="lead", owner="ticket:1")))
    fp = world.assignments.instructions("lead").fingerprint
    world.assignments.edit("lead", AgentEdit(instructions="Autre façon.", fingerprint=fp), DIRECTOR)
    world.assignments.tell(AssignmentTell(name="lead-2", text="x", birth=Birth(role="lead", owner="ticket:2")))
    assert [(v.number, v.assignments) for v in world.assignments.agent("lead").versions] == [(2, 1), (1, 1)]


class Recorded:
    """A draft that says of every file it is asked of where it stands: `said`."""

    def __init__(self, root, said):
        self.root, self.said = root, said

    def record(self, paths, said, caller):
        return None

    def removed(self):
        return set()

    def published(self, path):
        return self.said if path == "agents/lead.toml" else None


@pytest.mark.parametrize(
    ("said", "commit"), [("abc1234", {"state": "published", "hash": "abc1234"}), ("", {"state": "written", "hash": ""}), (None, None)]
)
def test_the_instructions_say_the_file_published_with_its_short_id_or_waiting_in_the_draft_or_nothing(tmp_path, said, commit):
    from conftest import World

    folder = tmp_path / "shelf"
    (tmp_path / "agents").mkdir()
    (tmp_path / "agents" / "lead.toml").write_text(FILE)
    world = World(folder=folder, draft=Recorded(tmp_path, said))
    found = world.assignments.instructions("lead").commit
    assert (found and found.model_dump()) == commit


def test_a_file_written_in_place_says_no_state(world, lead):
    assert world.assignments.instructions("lead").commit is None
