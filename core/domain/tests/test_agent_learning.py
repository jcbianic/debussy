"""An agent learns from its assignments when the Director asks it (ADR 0042, D8, amended): `learning_brief` says what a
learning is told, the assignments the Director chose and the agent's file now; what is opened of it is a brick above's. Through `Assignments`' interface, on the World's ledger; the owners are made up (`ticket:7`)."""

import json
from typing import Literal

import pytest
from pydantic import ValidationError

from debussy.agent import AssignmentTell, Birth, Learning, model
from debussy.kernel.errors import DomainError, Kind


def declare(world, id, text):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / f"{id}.toml").write_text(text)


def play(world, n, owner=None, title=""):
    """An assignment of `lead`, `lead-<n>`, born of its file now and told once."""
    told = world.assignments.tell(
        AssignmentTell(name=f"lead-{n}", text="go", birth=Birth(role="lead", owner=owner or f"ticket:{n}", title=title))
    )
    return told


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code, e.value.why


def brief_of(world, req, id="lead"):
    """What a learning of `id` is told, as a brick above gives it to what it opens."""
    return world.assignments.learning_brief(id, req)


SHOWN = 100  # the assignments a brief lists at most

FILE = 'instructions = "Tu mènes."\nmodel = "sonnet"\n[persona]\nname = "Ravel"\n'


# ---- what a learning is told


def test_a_brief_names_the_agent_its_file_and_the_assignments_chosen(world):
    declare(world, "lead", FILE)
    play(world, 7, title="Mène le ticket 7")
    brief = brief_of(world, Learning(among="all"))
    assert "« Ravel » (lead)" in brief and "toutes ses affectations" in brief
    assert '```toml\ninstructions = "Tu mènes."' in brief
    assert "- assignment:1 lead-7 « Mène le ticket 7 » pour ticket:7, née le" in brief and "version 1, 1 session(s), $0.00" in brief
    assert "### Version 1\n\n- toutes les permissions de Claude Code\n\nTu mènes." in brief


def test_the_director_chooses_its_version_now_the_last_ones_or_all(world):
    declare(world, "lead", FILE)
    play(world, 1)
    play(world, 2)
    declare(world, "lead", FILE.replace("Tu mènes.", "Tu mènes, et tu testes."))  # a new version
    play(world, 3)
    choices: list[tuple[Literal["version", "last", "all"], int, list[str], list[str]]] = [
        ("version", 5, ["lead-3"], ["lead-1", "lead-2"]),
        ("last", 2, ["lead-3", "lead-2"], ["lead-1"]),
        ("all", 5, ["lead-3", "lead-2", "lead-1"], []),
    ]
    for among, last, read, unread in choices:
        brief = brief_of(world, Learning(among=among, last=last))
        assert all(f" {x} " in brief for x in read) and not any(f" {x} " in brief for x in unread), among
    assert "### Version 2" in brief and "### Version 1" in brief and "Tu mènes, et tu testes." in brief


def test_an_agent_the_instance_writes_no_file_for_is_told_as_the_core_declares_it(world):
    play(world, 7)
    brief = brief_of(world, Learning(among="all"))
    assert "L'instance ne lui écrit pas de fichier" in brief


def test_nothing_to_read_is_refused_and_an_agent_nobody_knows_is_not_found(world):
    assert refusal(lambda: world.assignments.learning_brief("ghost", Learning()))[:2] == (Kind.NOT_FOUND, "UNKNOWN")
    declare(world, "lead", FILE)
    assert refusal(lambda: world.assignments.learning_brief("lead", Learning(among="all")))[:2] == (Kind.REFUSED, "NOTHING")
    play(world, 7)
    declare(world, "lead", FILE.replace("Tu mènes.", "Tu mènes vite."))  # no assignment born of it yet
    kind, code, why = refusal(lambda: world.assignments.learning_brief("lead", Learning(among="version")))
    assert (kind, code) == (Kind.REFUSED, "NOTHING") and "relisez les dernières, ou toutes" in why


def test_a_choice_of_the_last_ones_counts_from_one():
    with pytest.raises(ValidationError):
        Learning(among="last", last=0)
    with pytest.raises(ValidationError):
        Learning.model_validate({"among": "some"})


def test_one_born_before_its_agent_was_kept_says_where_to_read_it(world):
    play(world, 7)
    world.ledger.db.execute("UPDATE assignments SET agent = '' WHERE name = 'lead-7'")  # born before agent.SCHEMA_V4
    brief = brief_of(world, Learning(among="all"))
    assert "Le core le déclare aussi" not in brief
    assert "Née avant que l'affectation garde son agent : ses sessions disent ce qu'il était." in brief


def test_one_born_of_an_agent_that_kept_a_reports_to_is_still_read_as_the_same_version(world):
    declare(world, "lead", FILE)
    play(world, 7)
    play(world, 8)
    kept = json.loads(world.ledger.db.execute("SELECT agent FROM assignments WHERE name = 'lead-8'").fetchone()[0])
    old = json.dumps({**kept, "reports_to": "ravel"}, ensure_ascii=False)  # what an agent kept before ADR 0069
    world.ledger.db.execute("UPDATE assignments SET agent = ? WHERE name = 'lead-8'", (old,))
    versions = world.assignments.agent("lead").versions
    assert [(v.number, v.assignments) for v in versions] == [(1, 2)]  # the same version as the one without the key
    assert model.changed(old, json.dumps(kept, ensure_ascii=False)) == []
    brief = brief_of(world, Learning(among="all"))
    assert " lead-8 " in brief and "### Version 1\n\n- toutes les permissions de Claude Code\n\nTu mènes." in brief


def test_a_brief_lists_the_newest_assignments_and_says_how_many_more_there_are(world):
    for n in range(SHOWN + 2):
        world.assignments.birth(f"lead-{n}", Birth(role="lead", owner=f"ticket:{n}"))
    brief = brief_of(world, Learning(among="all"))
    assert " lead-101 " in brief and " lead-0 " not in brief
    assert "- et 2 autres, plus anciennes : `debussy agent show --name lead` les liste" in brief


def test_the_table_of_proposals_is_gone_once_the_ledger_is_migrated(world):
    tables = {r[0] for r in world.ledger.db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "assignments" in tables and "agent_proposals" not in tables
