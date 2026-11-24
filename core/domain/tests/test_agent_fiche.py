"""The fiche of an agent (`agent/fiche.py`): what the instance's steward is told, when the Director opens a discussion about it. Pure: it
reads an `AgentDetail` and the agent's file, and says them in a bounded page that points back to `debussy agent show` for the rest."""

from debussy.agent import AssignmentTell, Birth, agent_fiche

SHOWN = 10  # the assignments a fiche lists at most (agent/fiche.py)
FILE = 'instructions = "Tu mènes."\nmodel = "opus"\neffort = "high"\nallowed_tools = ["Read", "Bash"]\n[persona]\nname = "Léa"\n'


def played(world, n=1):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "lead.toml").write_text(FILE)
    for i in range(1, n + 1):
        world.assignments.tell(
            AssignmentTell(name=f"lead-{i}", text="x", birth=Birth(role="lead", owner=f"ticket:{i}", title=f"Ticket {i}"))
        )
    return world.assignments.agent("lead")


def fiche(world, n=1):
    """The fiche of `lead` as the steward is told it: its page and its latest assignments."""
    detail = played(world, n)
    return agent_fiche(detail, world.assignments.agent_assignments("lead", limit=SHOWN).assignments)


def test_the_fiche_shows_the_file_whole_the_settings_the_versions_and_the_last_assignments(world):
    page = fiche(world, 2)
    assert "« Léa » (lead)" in page
    assert f"```toml\n{FILE.rstrip()}\n```" in page and "agents/lead.toml" in page
    assert "opus" in page and "high" in page and "Read, Bash" in page
    assert "1 version" in page
    assert page.index("lead-2") < page.index("lead-1")  # newest first
    assert "debussy agent show --id lead" in page


def test_the_fiche_says_the_department_alone_else_no_attachment(world):
    assert "rattachement : aucun" in fiche(world) and "rend compte" not in fiche(world)
    (world.folder.parent / "agents" / "lead.toml").write_text('department = "Tech"\n' + FILE)
    page = agent_fiche(world.assignments.agent("lead"), world.assignments.agent_assignments("lead").assignments)
    assert "- service Tech" in page and "rattachement" not in page


def test_the_fiche_is_bounded_and_says_how_many_more_there_are(world):
    page = fiche(world, SHOWN + 3)
    assert f"lead-{SHOWN + 3}" in page and "lead-1 " not in page
    assert "et 3 autres" in page


def test_an_agent_with_no_file_is_said_generic_and_one_with_nothing_open_says_so(world):
    world.assignments.tell(AssignmentTell(name="lead-1", text="x", birth=Birth(role="lead", owner="ticket:1")))
    page = agent_fiche(world.assignments.agent("lead"), world.assignments.agent_assignments("lead").assignments)
    assert "pas de fichier" in page and "```toml" not in page
    assert "aucune proposition ouverte" in page and "aucun apprentissage en cours" in page


def test_the_detail_carries_the_file_and_the_threads_about_the_agent_not_its_conversations(world):
    detail = played(world)
    assert detail.file == FILE and detail.discussions == [] and detail.discussion is None
