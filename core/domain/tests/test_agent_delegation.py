"""An open delegation, bounded by the chain (ADR 0071, D2; ADR 0028, « Ce qui suit », 2), through `Assignments`: a session of an
assignment asks any agent declared, not already in its chain of owners, for a piece of work, an assignment born of that agent and
owned by its own. The owners are made up (`ticket:7`): Agent names no brick above it."""

import pytest

from debussy.agent import AssignmentTell, Birth, Delegation
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell

AGENTS = ("ravel", "satie", "poulenc", "faure")  # files with no line between them


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code, e.value.why


@pytest.fixture
def line(world):
    folder = world.folder.parent / "agents"
    folder.mkdir()
    for id in AGENTS:
        (folder / f"{id}.toml").write_text("")
    return world


def playing(w, agent, owner="ticket:7"):
    """A session of an assignment of `agent`, as the caller it is when it runs the CLI."""
    told = w.assignments.tell(AssignmentTell(name=f"{agent}-7", text="go", birth=Birth(role=agent, owner=owner, cwd="/w")))
    return Caller("session", told.session)


def test_a_session_delegates_to_an_agent_under_its_own_born_owned_by_its_assignment_told_the_brief_then_the_text(line):
    ravel = playing(line, "ravel")
    told = line.assignments.delegate(Delegation(to="satie", brief="Relis la PR 12.", text="Dis-moi ce qui manque."), ravel)
    assert told.outcome == "started"
    d = line.assignments.get(told.name).assignment
    owner = line.assignments.get("ravel-7").assignment
    assert (d.role, d.owner, d.owner_name, d.requester, d.cwd) == ("satie", owner.key, "ravel-7", ravel.ref, "/w")
    s = line.sessions.get(told.session)
    assert (s.session.owner, s.session.role) == (d.key, "satie")
    assert s.messages[0].body == "Relis la PR 12.\n\n---\n\nDis-moi ce qui manque."


def test_it_delegates_down_a_chain_and_by_a_name_it_speaks_to_the_same_delegation_again(line):
    ravel = playing(line, "ravel")
    first = line.assignments.delegate(Delegation(to="poulenc", name="relecture", title="Relecture", text="Relis."), ravel)
    again = line.assignments.delegate(Delegation(to="poulenc", name="relecture", text="Et la suite ?"), ravel)
    assert (first.name, again.name, again.session) == ("relecture", "relecture", first.session)
    assert line.assignments.list(role="poulenc").total == 1
    assert line.assignments.get("relecture").assignment.title == "Relecture"


def test_an_agent_declared_nowhere_is_refused_saying_which_are_known(line):
    ravel = playing(line, "ravel")
    kind, code, why = kind_of(lambda: line.assignments.delegate(Delegation(to="nobody", text="x"), ravel))
    assert (kind, code) == (Kind.REFUSED, "UNKNOWN_AGENT")
    assert "nobody" in why and all(known in why for known in ("faure", "archivist", "poulenc", "ravel", "satie"))
    assert line.assignments.list(owner=line.assignments.get("ravel-7").assignment.key).total == 0


def test_an_agent_a_template_alone_gives_is_delegated_to(line):
    told = line.assignments.delegate(Delegation(to="archivist", text="x"), playing(line, "ravel"))  # no file for it: the package's template
    assert told.outcome == "started" and line.assignments.get(told.name).assignment.role == "archivist"


def test_an_agent_already_in_the_chain_is_refused_showing_the_chain_itself_included(line):
    ravel = playing(line, "ravel")
    kind, code, why = kind_of(lambda: line.assignments.delegate(Delegation(to="ravel", text="x"), ravel))
    assert (kind, code) == (Kind.REFUSED, "IN_CHAIN") and "(ravel)" in why
    satie = Caller("session", line.assignments.delegate(Delegation(to="satie", name="s", text="x"), ravel).session)
    kind, code, why = kind_of(lambda: line.assignments.delegate(Delegation(to="ravel", text="x"), satie))
    assert (kind, code) == (Kind.REFUSED, "IN_CHAIN") and "ravel → satie" in why
    poulenc = Caller("session", line.assignments.delegate(Delegation(to="poulenc", name="p", text="x"), satie).session)
    for agent in ("ravel", "satie", "poulenc"):
        kind, code, why = kind_of(lambda a=agent: line.assignments.delegate(Delegation(to=a, text="x"), poulenc))
        assert (kind, code) == (Kind.REFUSED, "IN_CHAIN") and "ravel → satie → poulenc" in why
    assert line.assignments.delegate(Delegation(to="faure", text="x"), poulenc).outcome == "started"  # a chain of four, no loop


def test_a_birth_outside_the_team_of_the_root_owner_is_refused_naming_the_agents_allowed_and_no_command(line):
    line.team = lambda owner: ["ravel", "satie", "poulenc"] if owner == "ticket:7" else None
    ravel = playing(line, "ravel")
    kind, code, why = kind_of(lambda: line.assignments.delegate(Delegation(to="faure", text="x"), ravel))
    assert (kind, code) == (Kind.REFUSED, "OUT_OF_TEAM")
    assert (
        "faure" in why and "ticket:7" in why and "satie, poulenc" in why and "Directeur" in why
    )  # the allowed ones: the team less the chain
    assert "debussy" not in why and "--kind" not in why  # no command: the instance's template carries it
    assert line.assignments.list(owner=line.assignments.get("ravel-7").assignment.key).total == 0
    assert line.assignments.delegate(Delegation(to="satie", text="x"), ravel).outcome == "started"


def test_a_delegation_already_born_goes_on_when_its_agent_leaves_the_team_but_an_archived_name_is_a_new_birth_bounded_again(line):
    ravel = playing(line, "ravel")
    first = line.assignments.delegate(Delegation(to="faure", name="relecture", text="Relis."), ravel)
    line.team = lambda owner: ["ravel", "satie"]  # faure was sent away
    again = line.assignments.delegate(Delegation(to="faure", name="relecture", text="Et la suite ?"), ravel)
    assert again.session == first.session
    line.sessions.archive(first.session)
    kind, code, _ = kind_of(lambda: line.assignments.delegate(Delegation(to="faure", name="relecture", text="x"), ravel))
    assert (kind, code) == (Kind.REFUSED, "OUT_OF_TEAM")


def test_no_team_is_no_bound_and_an_empty_team_bounds_to_the_holders(line):
    ravel = playing(line, "ravel")
    line.team = lambda owner: None
    assert line.assignments.delegate(Delegation(to="satie", name="a", text="x"), ravel).outcome == "started"
    line.team = lambda owner: []
    assert kind_of(lambda: line.assignments.delegate(Delegation(to="faure", name="b", text="x"), ravel))[:2] == (
        Kind.REFUSED,
        "OUT_OF_TEAM",
    )


def test_the_root_owner_is_what_the_port_is_asked_and_one_the_port_does_not_bound_is_free(line):
    asked: list[str] = []
    line.team = lambda owner: asked.append(owner)  # a port that bounds nothing, whoever the root is
    ravel = playing(line, "ravel", owner="director")
    assert line.assignments.delegate(Delegation(to="satie", name="a", text="x"), ravel).outcome == "started"
    deep = Caller("session", line.assignments.get("a").assignment.current.id)
    line.assignments.delegate(Delegation(to="poulenc", name="b", text="x"), deep)
    assert asked == ["director", "director"]  # the root, not the assignment of the chain


def test_an_agent_of_the_team_already_in_the_chain_is_refused_in_chain_before_the_team(line):
    line.team = lambda owner: ["ravel", "satie"]
    kind, code, _ = kind_of(lambda: line.assignments.delegate(Delegation(to="ravel", text="x"), playing(line, "ravel")))
    assert (kind, code) == (Kind.REFUSED, "IN_CHAIN")


def test_recruiting_then_delegating_needs_no_restart(line):
    team = ["ravel"]
    line.team = lambda owner: team
    ravel = playing(line, "ravel")
    assert kind_of(lambda: line.assignments.delegate(Delegation(to="satie", text="x"), ravel))[:2] == (Kind.REFUSED, "OUT_OF_TEAM")
    team.append("satie")
    assert line.assignments.delegate(Delegation(to="satie", text="x"), ravel).outcome == "started"


def test_only_the_session_of_an_assignment_delegates(line):
    assert kind_of(lambda: line.assignments.delegate(Delegation(to="satie", text="x"), DIRECTOR))[:2] == (Kind.REFUSED, "NOT_A_SESSION")
    alone = line.sessions.tell(Tell(name="seule", text="x", start=Start()))
    kind, code, why = kind_of(lambda: line.assignments.delegate(Delegation(to="satie", text="x"), Caller("session", alone.session)))
    assert (kind, code) == (Kind.REFUSED, "NO_ASSIGNMENT") and "seule" in why


def test_a_delegation_names_an_agent_by_a_word_and_none_is_no_agent():
    assert kind_of(lambda: Delegation(to="  ", text="x"))[:2] == (Kind.INVALID, "AGENT")
    assert Delegation(to=" Product Owner ", text="x").to == "Product Owner"


def titled(w, **titles):
    """The agents of `line` given a title each (`agents/<id>.toml`)."""
    for id, title in titles.items():
        (w.folder.parent / "agents" / f"{id}.toml").write_text(f'title = "{title}"\n')


def persona(w, **names):
    """The persona each agent is cast as: `personas/<id>.toml` (a name) and a line of `cast.toml`."""
    root = w.folder.parent
    (root / "personas").mkdir(exist_ok=True)
    for id, name in names.items():
        (root / "personas" / f"{id}.toml").write_text(f'name = "{name}"\n')
    (root / "cast.toml").write_text("".join(f'{id} = "{id}"\n' for id in names))


def delegated_to(w, word, caller):
    return w.assignments.get(w.assignments.delegate(Delegation(to=word, text="x"), caller).name).assignment.role


def test_a_title_names_its_agent_whatever_its_case(line):
    titled(line, satie="Developer")
    ravel = playing(line, "ravel")
    assert delegated_to(line, "developer", ravel) == "satie"
    assert delegated_to(line, "DEVELOPER", ravel) == "satie"


def test_a_persona_names_its_agent_when_no_title_does(line):
    persona(line, poulenc="Vivaldi")
    assert delegated_to(line, "vivaldi", playing(line, "ravel")) == "poulenc"


def test_a_title_comes_before_a_persona_and_an_id_before_both(line):
    titled(line, satie="Faure")  # a title that is also the id of another agent, and a persona of a third
    persona(line, poulenc="Satie")
    ravel = playing(line, "ravel")
    assert delegated_to(line, "faure", ravel) == "faure"
    assert delegated_to(line, "satie", ravel) == "satie"
    assert delegated_to(line, "Faure", ravel) == "satie"  # no id of that case: the title


def test_a_title_several_agents_carry_is_refused_listing_their_ids_and_never_chosen(line):
    titled(line, satie="Prover", poulenc="prover", faure="Developer")
    ravel = playing(line, "ravel")
    kind, code, why = kind_of(lambda: line.assignments.delegate(Delegation(to="Prover", text="x"), ravel))
    assert (kind, code) == (Kind.REFUSED, "AMBIGUOUS_AGENT")
    assert "poulenc, satie" in why and "faure" not in why
    assert line.assignments.list(owner=line.assignments.get("ravel-7").assignment.key).total == 0
    assert delegated_to(line, "satie", ravel) == "satie"  # its id is always taken


def test_a_persona_several_agents_play_is_refused_and_does_not_fall_to_another_level(line):
    persona(line, satie="Clara", poulenc="Clara")
    kind, code, why = kind_of(lambda: line.assignments.delegate(Delegation(to="clara", text="x"), playing(line, "ravel")))
    assert (kind, code) == (Kind.REFUSED, "AMBIGUOUS_AGENT") and "poulenc, satie" in why


def test_a_word_no_agent_answers_to_is_unknown_as_before(line):
    titled(line, satie="Developer")
    kind, code, why = kind_of(lambda: line.assignments.delegate(Delegation(to="designer", text="x"), playing(line, "ravel")))
    assert (kind, code) == (Kind.REFUSED, "UNKNOWN_AGENT") and "designer" in why


def test_an_agents_page_counts_its_delegations_and_agent_assignments_pages_them_newest_first_each_with_its_current_session(line):
    ravel = playing(line, "ravel")
    told = line.assignments.delegate(Delegation(to="satie", name="relecture", text="Relis."), ravel)
    line.assignments.delegate(Delegation(to="satie", name="relecture-2", text="Relis encore."), ravel)
    page = line.assignments.agent("ravel")
    assert (page.counts.given, page.counts.received) == (2, 0)
    assert not hasattr(page, "given") and not hasattr(page, "received")
    given = line.assignments.agent_assignments("ravel", "given")
    assert given.total == 2
    assert [(g.name, g.role, g.owner_name, g.version) for g in given.assignments] == [
        ("relecture-2", "satie", "ravel-7", 0),
        ("relecture", "satie", "ravel-7", 0),
    ]
    assert given.assignments[1].current and given.assignments[1].current.id == told.session
    assert line.assignments.agent_assignments("ravel", "received").total == 0
    assert line.assignments.agent("satie").counts.received == 2
    playing(line, "satie", owner="ticket:8")  # an assignment that is no delegation: not received
    assert line.assignments.agent("satie").counts.received == 2
    received = line.assignments.agent_assignments("satie", "received")
    assert ([r.name for r in received.assignments], received.total, {r.version for r in received.assignments}) == (
        ["relecture-2", "relecture"],
        2,
        {1},
    )
    assert line.assignments.agent_assignments("satie", "given").total == 0


def test_agent_assignments_cuts_pages_and_numbers_versions_as_the_agent_does_whatever_the_page(line):
    folder = line.folder.parent / "agents"
    for n, mark in enumerate(("un", "deux", "un"), 1):  # the agent changes then changes back: version 1, 2, 1
        (folder / "ravel.toml").write_text(f'instructions = "{mark}"\n')
        playing_n(line, "ravel", n)
    expected = {a.name: a.version for a in line.assignments.agent_assignments("ravel", "own", limit=0).assignments}
    first = line.assignments.agent_assignments("ravel", "own", limit=2)
    rest = line.assignments.agent_assignments("ravel", "own", limit=2, offset=2)
    assert (first.total, rest.total, [a.name for a in first.assignments], [a.name for a in rest.assignments]) == (
        3,
        3,
        ["ravel-3", "ravel-2"],
        ["ravel-1"],
    )
    assert {a.name: a.version for a in (*first.assignments, *rest.assignments)} == expected == {"ravel-1": 1, "ravel-2": 2, "ravel-3": 1}


def playing_n(w, agent, n):
    w.assignments.tell(AssignmentTell(name=f"{agent}-{n}", text="go", birth=Birth(role=agent, owner="ticket:7", cwd="/w")))


def test_agent_assignments_refuses_a_bad_page_an_unknown_set_or_an_unknown_agent(line):
    assert kind_of(lambda: line.assignments.agent_assignments("ravel", "own", limit=-1))[:2] == (Kind.INVALID, "PAGE")
    assert kind_of(lambda: line.assignments.agent_assignments("ravel", "both"))[:2] == (Kind.INVALID, "AMONG")
    assert kind_of(lambda: line.assignments.agent_assignments("ghost", "own"))[0] == Kind.NOT_FOUND


def test_retiring_an_owner_archives_its_assignments_sessions_and_those_of_the_delegations_below_them(line):
    ravel = playing(line, "ravel")
    line.assignments.delegate(Delegation(to="satie", brief="Relis.", text="Dis-moi."), ravel)
    playing(line, "faure", owner="ticket:8")
    line.sessions.tell(Tell(name="by-hand", text="x", start=Start(cwd="/w", model="sonnet", owner="ticket:7")))
    assert line.assignments.retire(["ticket:7"], reason="son carton est supprimé") == 3  # ravel, satie below it, and the one by hand
    assert len(line.sessions.list(archived=True).sessions) == 3
    assert [v.name for v in line.sessions.list().sessions] == ["faure-7"]  # the other owner's is left alone
    assert line.assignments.retire(["ticket:7"]) == 0
