"""The line of the agents (ADR 0042, D7), pure: who reports to whom, read from what each agent writes, a broken link read and flagged."""

from debussy.agent.model import departments, line, tree, under


def test_each_agent_has_its_chief_and_those_who_report_to_it_by_id():
    places = line({"ravel": "", "satie": "ravel", "faure": "ravel", "poulenc": "satie"})
    assert (places["ravel"].reports_to, places["ravel"].reports) == ("", ("faure", "satie"))
    assert (places["satie"].reports_to, places["satie"].reports) == ("ravel", ("poulenc",))
    assert (places["poulenc"].reports_to, places["poulenc"].reports, places["poulenc"].broken) == ("satie", (), "")


def test_a_chief_nobody_knows_is_read_and_flagged_and_the_agent_heads_its_own_line():
    places = line({"satie": "ravel", "faure": ""})
    assert (places["satie"].reports_to, places["satie"].broken) == ("", "unknown")
    assert places["satie"].written == "ravel"  # what its file says, kept to be shown


def test_a_cycle_is_read_and_flagged_on_each_agent_in_it_and_its_reports_stay_under_them():
    places = line({"ravel": "satie", "satie": "faure", "faure": "ravel", "poulenc": "satie", "lili": ""})
    assert {id: p.broken for id, p in places.items()} == {"ravel": "cycle", "satie": "cycle", "faure": "cycle", "poulenc": "", "lili": ""}
    assert [places[x].reports_to for x in ("ravel", "satie", "faure")] == ["", "", ""]  # each heads its line, the loop is cut
    assert (places["poulenc"].reports_to, places["satie"].reports) == ("satie", ("poulenc",))


def test_an_agent_under_a_cycle_is_not_in_it():
    assert line({"a": "b", "b": "a", "c": "a", "d": "c"})["d"].broken == ""


def test_the_tree_of_the_line_puts_each_agent_under_its_chief_heads_and_siblings_by_id_with_its_depth():
    places = line({"ravel": "", "satie": "ravel", "faure": "ravel", "poulenc": "satie", "lili": ""})
    assert tree(places) == [("lili", 0), ("ravel", 0), ("faure", 1), ("satie", 1), ("poulenc", 2)]


def test_each_department_is_its_own_tree_a_chief_in_another_one_leaving_its_agent_at_its_head():
    places = line({"ravel": "", "satie": "ravel", "faure": "ravel", "poulenc": "faure", "lili": "satie"})
    of = {"ravel": "Tech", "satie": "Tech", "faure": "Produit", "poulenc": "Tech", "lili": ""}
    assert departments(places, of) == [
        ("Produit", [("faure", 0)]),
        ("Tech", [("poulenc", 0), ("ravel", 0), ("satie", 1)]),
        ("", [("lili", 0)]),  # no department: last
    ]


def test_under_an_agent_are_those_who_report_to_it_directly_or_further_down_depth_first_by_id():
    places = line({"ravel": "", "satie": "ravel", "faure": "ravel", "poulenc": "satie", "lili": ""})
    assert under(places, "ravel") == ["faure", "satie", "poulenc"]
    assert (under(places, "satie"), under(places, "lili"), under(places, "nobody")) == (["poulenc"], [], [])


def test_under_a_broken_link_nobody_is_followed():
    places = line({"ravel": "satie", "satie": "ravel", "poulenc": "satie", "lili": "nobody"})
    assert (under(places, "satie"), under(places, "ravel"), under(places, "nobody")) == (["poulenc"], [], [])
