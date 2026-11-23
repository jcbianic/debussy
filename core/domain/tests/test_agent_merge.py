"""`Assignments.merge`: the assignments of an agent move under another, sessions, threads and decided proposals with them, in one
transaction, and the source's file goes. Through `Assignments`, on the world's ledger and a FakeAgent; owners are made up."""

import pytest

from debussy.agent import AssignmentTell, Birth, Learning
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind

SRC, DST = "jb8egn", "e3vfdd"


def files(world, *ids):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ids:
        (folder / f"{id}.toml").write_text(f'allowed_tools = ["Read"]\n[persona]\nname = "Agent {id}"\n')
    world.registry.adopt(list(ids), "agent")
    return folder


def born(world, name, role=SRC, owner="ticket:9", thread=""):
    return world.assignments.tell(
        AssignmentTell(name=name, text="Commence.", birth=Birth(role=role, owner=owner, cwd="/w", thread=thread, relief=True))
    )


def rest(world, told):
    world.agent.finish(told.run, result="Fini.")
    world.sessions.sweep()


def merge(world, apply=True):
    return world.assignments.merge(SRC, DST, DIRECTOR, apply=apply)


def column(world, sql, *args):
    return [tuple(r) for r in world.ledger.db.execute(sql, args)]


def test_every_assignment_moves_under_dst_keeping_its_id_and_terms_answer(world):
    folder = files(world, SRC, DST)
    for n in (1, 2):
        rest(world, born(world, f"w-{n}", owner=f"ticket:{n}"))
    done = merge(world)

    assert done.applied and done.assignments == [1, 2] and done.sessions == 2
    assert (done.source, done.source_name, done.into, done.into_name) == (SRC, f"Agent {SRC}", DST, f"Agent {DST}")
    assert world.assignments.get("assignment:1").assignment.role == DST
    terms = world.assignments.terms("assignment:1", DST)
    assert terms is not None and terms.expects == ("Read",) and terms.kit is not None
    assert world.assignments.terms("assignment:1", SRC) is None
    assert not (folder / f"{SRC}.toml").exists() and (folder / f"{DST}.toml").exists() and done.file_deleted


def test_no_rewritten_column_cites_src_any_more_but_the_provenance_does(world):
    files(world, SRC, DST)
    rest(world, born(world, "w-1"))
    kept = column(world, "SELECT agent FROM assignments")
    merge(world)
    assert column(world, "SELECT agent FROM assignments") == kept != [("",)]  # the provenance stays
    assert column(world, "SELECT 1 FROM assignments WHERE role = ?", SRC) == []
    assert column(world, "SELECT 1 FROM sessions WHERE role = ?", SRC) == []
    assert world.registry.known(SRC, "agent")


def test_costs_versions_and_delegations_of_src_appear_under_dst(world):
    files(world, SRC, DST)
    rest(world, born(world, "w-1"))
    before = world.assignments.costs(SRC, since="").sessions.count
    merge(world)
    with pytest.raises(DomainError) as e:  # nothing declares, plays or posts src any more
        world.assignments.costs(SRC, since="")
    assert e.value.code == "UNKNOWN"
    assert world.assignments.costs(DST, since="").sessions.count == before >= 1
    assert world.assignments.agent(DST).assignments


def test_a_talk_is_archived_and_an_open_assignment_with_no_thread_moves_as_it_is(world):
    files(world, SRC, DST)
    rest(world, born(world, "talk-1", owner="director", thread="talk"))
    rest(world, born(world, "free-9", owner="ticket:9"))
    done = merge(world)
    assert [a.name for a in done.retired] == ["talk-1"]
    assert [a.name for a in done.open] == ["free-9"]
    assert world.assignments.get("talk-1").assignment.archived
    assert not world.assignments.get("free-9").assignment.archived
    assert world.assignments.get("free-9").assignment.role == DST


def test_a_discussion_about_src_becomes_one_about_dst(world):
    files(world, SRC, DST, "p3d9ra")
    rest(world, born(world, "agent-1", role="p3d9ra", owner="director", thread=f"about:{SRC}"))
    done = merge(world)
    assert [a.name for a in done.retired] == ["agent-1"]
    assert column(world, "SELECT thread FROM assignments WHERE name = 'agent-1'") == [(f"about:{DST}",)]


def test_a_source_with_no_file_is_allowed(world):
    folder = files(world, DST)
    world.registry.adopt([SRC], "agent")
    rest(world, born(world, "w-1"))
    done = merge(world)
    assert not done.file_deleted and done.assignments == [1] and (folder / f"{DST}.toml").exists()


def test_decided_proposals_and_learnings_follow_the_agent(world):
    files(world, SRC, DST, "hr")
    rest(world, born(world, "w-1"))
    world.assignments.learn(SRC, Learning(among="last", last=5))
    learning = world.assignments.owned(f"agent:{SRC}").assignments[0]
    world.ledger.db.execute(
        "INSERT INTO agent_proposals (agent, assignment, proposed_at, file, why, decision, decided_at) VALUES (?, ?, 't', 'f', 'w', 'refused', 't')",
        (SRC, learning.id),
    )
    done = merge(world)
    assert done.proposals == 1
    assert column(world, "SELECT 1 FROM agent_proposals WHERE agent = ?", SRC) == []
    assert column(world, "SELECT owner_ref FROM assignments WHERE owner_kind = 'agent'") == [(DST,)]


def test_the_merge_is_written_to_the_journal_of_dst_only_when_something_moved(world):
    files(world, SRC, DST)
    rest(world, born(world, "w-1"))
    merge(world)
    [line] = world.journal.of(f"agent:{DST}")
    assert line.kind == "merged" and line.data["from"] == SRC and line.data["assignments"] == "1" and line.data["sessions"] == "1"
    empty = "e4vfdd"
    files(world, empty)
    world.assignments.merge(empty, DST, DIRECTOR, apply=True)
    assert len(world.journal.of(f"agent:{DST}")) == 1


# ------------------------------------------------------------------------------------------------- preview, failure, rerun


def image(world):
    return world.ledger.db.serialize()


def test_a_preview_changes_nothing_and_says_what_the_merge_does(world):
    folder = files(world, SRC, DST)
    rest(world, born(world, "talk-1", owner="director", thread="talk"))
    rest(world, born(world, "free-9", owner="ticket:9"))
    before = image(world)
    preview = merge(world, apply=False)
    assert image(world) == before and (folder / f"{SRC}.toml").exists()
    assert not preview.applied and preview.assignments == [1, 2] and preview.sessions == 2
    assert not world.assignments.get("talk-1").assignment.archived
    done = merge(world)
    assert done.model_copy(update={"applied": False}) == preview and done.applied


def test_a_failure_after_the_first_update_leaves_the_ledger_as_it_was_and_a_rerun_finishes(world, monkeypatch):
    folder = files(world, SRC, DST)
    rest(world, born(world, "w-1"))
    before = image(world)
    real = world.sessions.recast

    def broken(role, to):
        raise RuntimeError("panne")

    monkeypatch.setattr(world.sessions, "recast", broken)
    with pytest.raises(RuntimeError):
        merge(world)
    assert image(world) == before and (folder / f"{SRC}.toml").exists()
    monkeypatch.setattr(world.sessions, "recast", real)
    done = merge(world)
    assert done.assignments == [1] and done.file_deleted and not (folder / f"{SRC}.toml").exists()
    assert len(world.journal.of(f"agent:{DST}")) == 1


def test_a_crash_between_the_commit_and_the_file_going_is_finished_with_no_second_line(world, monkeypatch):
    folder = files(world, SRC, DST)
    rest(world, born(world, "w-1"))
    real = type(folder).unlink

    def crash(self, *a, **k):
        raise OSError("panne")

    monkeypatch.setattr(type(folder), "unlink", crash)
    with pytest.raises(OSError, match="panne"):
        merge(world)
    monkeypatch.setattr(type(folder), "unlink", real)
    assert (folder / f"{SRC}.toml").exists() and len(world.journal.of(f"agent:{DST}")) == 1
    done = merge(world)
    assert done.file_deleted and done.assignments == [] and not (folder / f"{SRC}.toml").exists()
    assert len(world.journal.of(f"agent:{DST}")) == 1


def test_a_second_call_after_success_is_not_found_and_changes_nothing(world):
    files(world, SRC, DST)
    rest(world, born(world, "w-1"))
    merge(world)
    before = image(world)
    for apply in (True, False):
        with pytest.raises(DomainError) as e:
            merge(world, apply=apply)
        assert e.value.kind == Kind.NOT_FOUND
    assert image(world) == before
