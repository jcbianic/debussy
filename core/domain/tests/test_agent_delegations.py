"""An agent's delegations by partner (`AgentTrace.delegations`), and `AgentTrace.assignments` narrowed to one partner: counted by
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
        w.assignments.tell(Delegation(to=to, name=f"{giver.ref}-{to}-{i}", text="Fais."), giver)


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
    page, summary = a.agent("ravel").counts, a.trace.delegations("ravel")
    assert (summary.given, summary.received) == (page.given, page.received) == (3, 4)
    assert sum(p.given for p in summary.partners) == summary.given
    assert sum(p.received for p in summary.partners) == summary.received
    assert [p.agent for p in summary.partners].count("satie") == 1
    assert {p.agent: (p.given, p.received) for p in summary.partners} == {"satie": (2, 1), "poulenc": (1, 0), "faure": (0, 3)}


def test_partners_come_by_total_then_name_each_with_the_name_a_person_reads(ravel):
    partners = ravel.assignments.trace.delegations("ravel").partners
    assert [(p.given + p.received) for p in partners] == [3, 3, 1]
    assert [p.agent_name for p in partners[:2]] == sorted(p.agent_name for p in partners[:2])
    assert partners[2].agent == "poulenc"
    names = ravel.assignments.agent_names([p.agent for p in partners])
    assert [p.agent_name for p in partners] == [names[p.agent] for p in partners]


@pytest.mark.proves("393:C6")
def test_a_partner_carries_the_title_and_description_its_file_writes_and_none_when_it_writes_none(ravel):
    (ravel.folder.parent / "agents" / "satie.toml").write_text('title = "Product Owner"\ndescription = "Tient le backlog."\n')
    by = {p.agent: p for p in ravel.assignments.trace.delegations("ravel").partners}
    assert (by["satie"].title, by["satie"].description) == ("Product Owner", "Tient le backlog.")
    assert (by["poulenc"].title, by["poulenc"].description) == ("", "")


@pytest.mark.proves("510:C4")
def test_a_partner_with_a_face_says_so_and_another_does_not(ravel):
    root = ravel.folder.parent
    (root / "personas").mkdir()
    (root / "personas" / "farrenc.toml").write_text('name = "Farrenc"\nface = "avatars/farrenc.png"\n')
    (root / "avatars").mkdir()
    (root / "avatars" / "farrenc.png").write_bytes(b"png")
    (root / "cast.toml").write_text('satie = "farrenc"\n')
    by = {p.agent: p.has_face for p in ravel.assignments.trace.delegations("ravel").partners}
    assert by == {"satie": True, "poulenc": False, "faure": False}


def test_a_tie_is_broken_by_name():
    from debussy.agent import model

    rows = model.partners({"b": 1, "a": 1, "c": 2}, {}, {"a": "Alpha", "b": "Beta", "c": "Gamma"})
    assert [r[0] for r in rows] == ["c", "a", "b"]


def test_an_agent_with_no_delegation_has_no_partner(line):
    playing(line, "ravel", "ravel-7")
    s = line.assignments.trace.delegations("ravel")
    assert (s.given, s.received, s.partners) == (0, 0, [])


def test_an_unknown_agent_is_not_found_and_a_malformed_one_invalid(line):
    assert kind_of(lambda: line.assignments.trace.delegations("ghost"))[0] == Kind.NOT_FOUND
    assert kind_of(lambda: line.assignments.trace.delegations("Not Valid"))[:2] == (Kind.INVALID, "AGENT")


def test_the_summary_reads_no_session(ravel):
    class Spy:
        def __init__(self, real):
            self.real, self.calls = real, []

        def __getattr__(self, name):
            self.calls.append(name)
            return getattr(self.real, name)

    spy = Spy(ravel.assignments._sessions)
    ravel.assignments._sessions = ravel.assignments._harnesses._sessions = ravel.assignments._reading._sessions = spy
    ravel.assignments.trace._sessions = ravel.assignments.chains._sessions = spy
    ravel.assignments.trace.delegations("ravel")
    assert spy.calls == []


def test_a_filtered_page_has_the_total_the_summary_gives_for_each_way(ravel):
    a = ravel.assignments
    for p in a.trace.delegations("ravel").partners:
        given = a.trace.assignments("ravel", "given", partner=p.agent)
        received = a.trace.assignments("ravel", "received", partner=p.agent)
        assert (given.total, received.total) == (p.given, p.received)
        assert {x.role for x in given.assignments} <= {p.agent}
        assert {x.owner_name for x in received.assignments} <= {f"{p.agent}-7"}


def test_a_filtered_second_page_holds_the_rest(ravel):
    a = ravel.assignments
    first = a.trace.assignments("ravel", "received", limit=2, offset=0, partner="faure")
    rest = a.trace.assignments("ravel", "received", limit=2, offset=2, partner="faure")
    assert (first.total, rest.total, len(first.assignments), len(rest.assignments)) == (3, 3, 2, 1)
    assert not {x.key for x in first.assignments} & {x.key for x in rest.assignments}


def test_a_partner_with_no_delegation_gives_an_empty_page_not_a_refusal(ravel):
    page = ravel.assignments.trace.assignments("ravel", "given", partner="faure")
    assert (page.total, page.assignments) == (0, [])
    assert ravel.assignments.trace.assignments("ravel", "given", partner="zzzzzz").total == 0


def test_a_partner_is_refused_among_the_agents_own_and_when_malformed(ravel):
    a = ravel.assignments
    assert kind_of(lambda: a.trace.assignments("ravel", "own", partner="satie"))[:2] == (Kind.INVALID, "PARTNER")
    assert kind_of(lambda: a.trace.assignments("ravel", "given", partner="Not Valid"))[:2] == (Kind.INVALID, "AGENT")
