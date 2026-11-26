"""An agent's delegations by partner (`Assignments.delegations`), and `agent_assignments` narrowed to one partner: counted by
the ledger alone, in one read, on the whole history. Owners are made up (`ticket:7`): Agent names no brick above it."""

import pytest

from debussy.agent import AssignmentTell, Birth, Delegation
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

AGENTS = ("ravel", "satie", "poulenc", "faure")


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def line(world):
    folder = world.folder.parent / "agents"
    folder.mkdir()
    for id in AGENTS:
        (folder / f"{id}.toml").write_text("")
    return world


def playing(w, agent, name, owner="ticket:7"):
    told = w.assignments.tell(AssignmentTell(name=name, text="go", birth=Birth(role=agent, owner=owner, cwd="/w")))
    return Caller("session", told.session)


def give(w, giver, to, n):
    for i in range(n):
        w.assignments.delegate(Delegation(to=to, name=f"{giver.ref}-{to}-{i}", text="Fais."), giver)


@pytest.fixture
def ravel(line):
    """ravel gives 2 to satie, 1 to poulenc; receives 1 from satie, 3 from faure (and plays one assignment that is no delegation)."""
    r = playing(line, "ravel", "ravel-7")
    give(line, r, "satie", 2)
    give(line, r, "poulenc", 1)
    give(line, playing(line, "satie", "satie-7", owner="ticket:8"), "ravel", 1)
    give(line, playing(line, "faure", "faure-7", owner="ticket:9"), "ravel", 3)
    return line


def test_the_partners_add_up_to_the_counts_of_the_page_and_a_partner_both_ways_is_one_line(ravel):
    a = ravel.assignments
    page, summary = a.agent("ravel").counts, a.delegations("ravel")
    assert (summary.given, summary.received) == (page.given, page.received) == (3, 4)
    assert sum(p.given for p in summary.partners) == summary.given
    assert sum(p.received for p in summary.partners) == summary.received
    assert [p.agent for p in summary.partners].count("satie") == 1
    assert {p.agent: (p.given, p.received) for p in summary.partners} == {"satie": (2, 1), "poulenc": (1, 0), "faure": (0, 3)}


def test_partners_come_by_total_then_name_each_with_the_name_a_person_reads(ravel):
    partners = ravel.assignments.delegations("ravel").partners
    assert [(p.given + p.received) for p in partners] == [3, 3, 1]
    assert [p.agent_name for p in partners[:2]] == sorted(p.agent_name for p in partners[:2])
    assert partners[2].agent == "poulenc"
    names = ravel.assignments.agent_names([p.agent for p in partners])
    assert [p.agent_name for p in partners] == [names[p.agent] for p in partners]


def test_a_tie_is_broken_by_name():
    from debussy.agent import model

    rows = model.partners({"b": 1, "a": 1, "c": 2}, {}, {"a": "Alpha", "b": "Beta", "c": "Gamma"})
    assert [r[0] for r in rows] == ["c", "a", "b"]


def test_an_agent_with_no_delegation_has_no_partner(line):
    playing(line, "ravel", "ravel-7")
    s = line.assignments.delegations("ravel")
    assert (s.given, s.received, s.partners) == (0, 0, [])


def test_an_unknown_agent_is_not_found_and_a_malformed_one_invalid(line):
    assert kind_of(lambda: line.assignments.delegations("ghost"))[0] == Kind.NOT_FOUND
    assert kind_of(lambda: line.assignments.delegations("Not Valid"))[:2] == (Kind.INVALID, "AGENT")


def test_the_summary_reads_no_session(ravel):
    class Spy:
        def __init__(self, real):
            self.real, self.calls = real, []

        def __getattr__(self, name):
            self.calls.append(name)
            return getattr(self.real, name)

    spy = Spy(ravel.assignments._sessions)
    ravel.assignments._sessions = spy
    ravel.assignments.delegations("ravel")
    assert spy.calls == []
