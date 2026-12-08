"""The documents a team keeps (card 420), through `Assignments.team_documents`: the agents of an owner's team that keep a path, by name,
each with its paths. The owners are made up (`ticket:7`): Agent names no brick above it."""

import pytest

from conftest import write_agent
from debussy.agent import AssignmentTell, Birth, Delegation
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind


def declare(w, id, text="", persona=None):
    write_agent(w.folder.parent / "agents", id, text, persona)


def playing(w, agent, owner="ticket:7"):
    told = w.assignments.tell(AssignmentTell(name=f"{agent}-7", text="go", birth=Birth(role=agent, owner=owner, cwd="/w")))
    return Caller("session", told.session)


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code, e.value.why


@pytest.fixture
def team(world):
    declare(world, "ravel", 'owns = ["repo:docs/ravel.md"]\n', persona='name = "Zeta"\n')
    declare(world, "satie", 'owns = ["repo:docs/b.md", { path = "instance:roadmap", mode = "strict" }, "repo:docs/a.md"]\n', persona='name = "Alpha"\n')
    declare(world, "faure", 'owns = ["repo:marketing/x.md"]\n')
    declare(world, "poulenc")
    world.members = lambda owner: ("ticket:7", ["ravel", "satie", "poulenc"]) if owner == "ticket:7" else None
    return world


def test_a_session_is_shown_what_its_team_keeps_and_nothing_else(team):  # 420:C2
    ravel = playing(team, "ravel")
    deep = Caller("session", team.assignments.tell(Delegation(to="poulenc", text="x"), ravel).session)  # one level down the chain
    seen = team.assignments.team_documents("", deep)
    assert seen.owner == "ticket:7"
    assert [k.agent for k in seen.keepers] == ["satie", "ravel"]  # faure keeps, but is not of the team; poulenc keeps nothing


def test_keepers_are_sorted_by_name_each_with_its_paths_in_the_files_order(team):  # 420:C3
    seen = team.assignments.team_documents("ticket:7")
    assert [(k.agent_name, [p.path for p in k.kept]) for k in seen.keepers] == [
        ("Alpha", ["repo:docs/b.md", "instance:roadmap", "repo:docs/a.md"]),
        ("Zeta", ["repo:docs/ravel.md"]),
    ]


def test_a_strict_path_keeps_its_mode(team):  # 420:C8
    [alpha, _] = team.assignments.team_documents("ticket:7").keepers
    assert [p.mode for p in alpha.kept] == ["shared", "strict", "shared"]


def test_a_team_that_keeps_nothing_is_an_empty_answer(team):  # 420:C4
    team.members = lambda owner: ("ticket:9", ["poulenc"])
    seen = team.assignments.team_documents("ticket:9")
    assert (seen.owner, seen.keepers) == ("ticket:9", [])


def test_without_a_team_it_is_invalid_and_an_unknown_owner_is_not_found(team):  # 420:C5
    kind, code, why = kind_of(lambda: team.assignments.team_documents())
    assert (kind, code) == (Kind.INVALID, "OWNER") and "--owner" in why and "board" not in why
    kind, code, why = kind_of(lambda: team.assignments.team_documents("ticket:99"))
    assert (kind, code) == (Kind.NOT_FOUND, "OWNER") and "ticket:99" in why
    team.members = lambda owner: None  # a session whose root has no team
    kind, code, why = kind_of(lambda: team.assignments.team_documents("", playing(team, "ravel")))
    assert (kind, code) == (Kind.INVALID, "OWNER") and "--owner" in why and "board" not in why
