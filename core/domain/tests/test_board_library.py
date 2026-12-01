"""The kind `board` of the library (ADR 0093, D5): a source offers `boards/<word>.toml`; `Boards.offered` lists them, `preview` builds the
screen of trust (written nowhere) and `pull` checks the whole tree again, then writes it from the bottom up: the skills, the avatars, the
agents, then the board's file as shown, at an id emitted now, with its line `[[board]]`. Through the interface, on a local repository that
plays the source."""

import subprocess
import tomllib
from pathlib import Path

import pytest

from debussy import git
from debussy.agent import Avatars, Library
from debussy.agent.templates import Templates
from debussy.board import BoardFiles, Boards
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.library import Upstream, parse_source

FLOW = """# Un cycle éprouvé
[board]
name = "Flux"
steward = "ravel"

[[states]]
id = "todo"

[[states]]
id = "done"
from = ["todo"]
end = "success"

[[types]]
id = "carte"
handler = "archivist"

[[test]]
id = "unit"
run = "make test"
heavy = true

[[routines]]
id = "daily"
every = "1d"
title = "Faire le point"
"""

SERVING = (
    FLOW.replace('name = "Flux"', 'name = "Serveurs"')
    + """
[[types.artifacts]]
id = "app"
label = "L'application"
form = "server"
recipe = "apercu"

[[types]]
id = "doc"
label = "Document"
handler = "archivist"

[[types.artifacts]]
id = "vitrine"
label = "La vitrine"
form = "server"
recipe = "apercu"

[[types.artifacts]]
id = "site"
label = "Le site"
form = "server"
run = "make serve"
repository = "produit"

[[repositories]]
id = "produit"
repository = "acme/produit"
default = true

[[recipes]]
id = "apercu"
label = "Aperçu de la console"
run = "pnpm dev --port {port}"
cwd = "web"
ready = "3m"
"""
)
NEEDY = FLOW.replace('name = "Flux"', 'name = "Besoin"').replace('handler = "archivist"', 'handler = "reviewer"')
GHOST = FLOW.replace('name = "Flux"', 'name = "Fantôme"').replace('handler = "archivist"', 'handler = "ghost"')
BROKEN = '[board]\nname = "Cassé"\n'  # no state: the grammar refuses it
CRITIC = 'instructions = "Tu critiques."\n[persona]\nname = "Reviewer"\n'
TEAM = FLOW.replace('name = "Flux"', 'name = "Équipe"\nrecruits = ["developer"]').replace(
    'handler = "archivist"', 'handler = "card-handler"\n\n[[types.artifacts]]\nid = "plan"\nskill = "planning"'
)
PLACED = TEAM.replace('id = "todo"', 'id = "todo"\nrecruits = ["developer"]').replace('name = "Équipe"', 'name = "Placée"')
FOREIGN = FLOW.replace('name = "Flux"', 'name = "Ailleurs"\nrecruits = ["nv44jn"]')
SLOTTED = (
    FLOW.replace('name = "Flux"', 'name = "Produit"')
    + """
[[repositories]]
id = "docs"
repository = "acme/docs"

[[repositories]]
id = "produit"
repository = ""
role = "le dépôt du produit"
default = true
"""
)
DEVELOPER = """instructions = "Tu développes. Lance `debussy card show --id 3`."
allowed_tools = ["Bash", "Read"]
disallowed_tools = ["WebFetch"]
owns = ["repo:docs/"]
skills = ["manage-card", "tdd"]

[persona]
name = "Developer"
face = "avatars/vivaldi.png"
"""


def commit_all(root: Path) -> None:
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "boards"], check=True)


@pytest.fixture
def remote(tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "boards").mkdir(parents=True)
    for word, text in (
        ("flux", FLOW),
        ("besoin", NEEDY),
        ("fantome", GHOST),
        ("casse", BROKEN),
        ("equipe", TEAM),
        ("placee", PLACED),
        ("ailleurs", FOREIGN),
        ("produit", SLOTTED),
        ("serveurs", SERVING),
    ):
        (root / "boards" / f"{word}.toml").write_text(text)
    (root / "agents").mkdir()
    (root / "agents" / "reviewer.toml").write_text(CRITIC)
    (root / "agents" / "developer.toml").write_text(DEVELOPER)
    (root / "skills" / "manage-card").mkdir(parents=True)
    (root / "skills" / "manage-card" / "SKILL.md").write_text("---\nname: manage-card\ndescription: Tenir sa carte.\n---\n")
    (root / "avatars").mkdir()
    (root / "avatars" / "vivaldi.png").write_bytes(b"png")
    commit_all(root)
    return root


@pytest.fixture
def lab(world, tmp_path, remote):
    """The world's boards over an upstream that plays `acme/boards` with the local repository; `ravel` is an agent of the instance."""
    instance = world.folder.parent
    (instance / "agents").mkdir(exist_ok=True)
    (instance / "agents" / "ravel.toml").write_text('[persona]\nname = "Ravel"\n')
    world.remotes = {}  # another source than `acme/boards`, by its address: a repository of its own
    up = Upstream(
        instance / "library.toml", tmp_path / "rt", fetch=lambda url, here: git.clone(f"file://{world.remotes.get(url, remote)}", here)
    )
    world.registry.lenient = False  # a word nothing emitted is no agent
    world.registry.adopt(["ravel"], "agent")
    world.up = up
    world.assignments.skills = Library(instance / "agents", tmp_path / "rt", upstream=up)
    world.assignments.avatars = Avatars(instance, tmp_path / "rt", upstream=up)
    world.assignments.templates = Templates(
        instance / "agents", world.registry, runtime=tmp_path / "rt", upstream=up,
        library=world.assignments.skills,
        faces=lambda: {a.name for a in world.assignments.avatars.list() if a.state == "offered"},
    )  # fmt: skip
    world.assignments.templates.know({"card": [], "card show": ["--id"]})  # what `debussy start` writes: the commands the CLI has
    world.boards = Boards(
        world.ledger, world.assignments, BoardFiles(world.folder), cwd=str(instance), instance="Test", product="acme/produit",
        ids=world.registry, upstream=up,
    )  # fmt: skip
    world.lib = up.declare("board", check=lambda name: name, only="Director")  # the handle a test plugs and refreshes with
    world.lib.plug(parse_source("acme/boards"), DIRECTOR)
    return world


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def test_a_source_offers_its_boards_by_word_to_pull(lab):
    offered = lab.boards.offered()
    assert sorted(o.word for o in offered) == ["ailleurs", "besoin", "casse", "equipe", "fantome", "flux", "placee", "produit", "serveurs"]
    assert [(o.source, o.state, o.board, o.update) for o in offered if o.word == "flux"] == [("acme/boards", "to_pull", "", "")]


def test_the_preview_shows_the_grammar_the_posts_the_steps_and_the_routines_and_writes_nothing(lab):
    p = lab.boards.preview("flux", "acme/boards")
    assert (p.word, p.source, p.name) == ("flux", "acme/boards", "Flux")
    assert len(p.version) == 7
    assert p.states == ["todo", "done"] and p.types == ["carte"]
    assert {(a.agent, a.answer) for a in p.posts} == {("ravel", "instance"), ("archivist", "générique")}
    assert [(s.id, s.argv, s.heavy) for s in p.tests] == [("unit", ["make", "test"], True)]
    assert [(r.id, r.every) for r in p.routines] == [("daily", 1440)]
    assert p.text == FLOW
    assert not lab.folder.is_dir() or not any(lab.folder.glob("*.toml"))
    assert not (lab.folder.parent / "library.toml").read_text().count("[[board]]")


def test_the_screen_of_trust_lists_the_command_of_a_server_of_the_former_form(lab):
    p = lab.boards.preview("serveurs", "acme/boards")
    assert [(s.type, s.artifact, s.label, s.argv, s.cwd, s.repository) for s in p.servers] == [
        ("doc", "site", "Le site", ["make", "serve"], "", "produit"),
    ]  # the servers that cite a recipe are in `recipes`, so that no command shows twice


def test_a_board_without_server_shows_no_server_on_its_screen(lab):
    assert lab.boards.preview("flux", "acme/boards").servers == []


def test_a_post_that_a_source_offers_is_to_pull_and_one_nobody_knows_is_unknown(lab):
    needy = lab.boards.preview("besoin", "acme/boards")
    assert [(a.agent, a.answer, a.source) for a in needy.posts if a.agent == "reviewer"] == [("reviewer", "à tirer", "acme/boards")]
    ghost = lab.boards.preview("fantome", "acme/boards")
    assert [(a.agent, a.answer) for a in ghost.posts if a.agent == "ghost"] == [("ghost", "inconnu")]


def test_a_board_the_grammar_refuses_is_refused_with_its_definition_code(lab):
    assert refusal(lambda: lab.boards.preview("casse", "acme/boards")) == (Kind.INVALID, "DEFINITION")
    assert refusal(lambda: lab.boards.pull("casse", DIRECTOR, "acme/boards")) == (Kind.INVALID, "DEFINITION")


def test_an_unplugged_source_and_an_unoffered_word_are_not_found(lab):
    assert refusal(lambda: lab.boards.preview("flux", "acme/other")) == (Kind.NOT_FOUND, "NO_SOURCE")
    assert refusal(lambda: lab.boards.preview("nope", "acme/boards")) == (Kind.NOT_FOUND, "NO_BOARD")


def test_a_pull_writes_the_file_byte_for_byte_at_an_emitted_id_with_the_whole_commit_in_its_line(lab):
    shown = lab.boards.preview("flux", "acme/boards")
    made = lab.boards.pull("flux", DIRECTOR, "acme/boards", shown.version)
    assert (made.word, made.state, made.source) == ("flux", "pulled", "acme/boards")
    assert (lab.folder / f"{made.board}.toml").read_bytes() == (lab.lib.copy("acme/boards") / "boards" / "flux.toml").read_bytes()
    assert lab.registry.known(made.board, "board")
    (line,) = tomllib.loads((lab.folder.parent / "library.toml").read_text())["board"]
    assert (line["name"], line["source"], line["path"]) == (made.board, "acme/boards", "boards/flux.toml")
    assert len(line["version"]) == 40 and line["version"].startswith(shown.version)
    assert [(o.word, o.state, o.board) for o in lab.boards.offered() if o.word == "flux"] == [("flux", "pulled", made.board)]


def test_a_pull_is_refused_to_a_session_twice_and_when_the_source_moved(lab, remote):
    assert refusal(lambda: lab.boards.pull("flux", Caller("session", "s1"), "acme/boards")) == (Kind.REFUSED, "DIRECTOR")
    shown = lab.boards.preview("flux", "acme/boards")
    (remote / "boards" / "flux.toml").write_text(FLOW + "\n# autre\n")
    commit_all(remote)
    lab.lib.refresh("acme/boards", DIRECTOR)
    assert refusal(lambda: lab.boards.pull("flux", DIRECTOR, "acme/boards", shown.version)) == (Kind.REFUSED, "MOVED")
    assert not any(lab.folder.glob("*.toml"))
    lab.boards.pull("flux", DIRECTOR, "acme/boards", lab.boards.preview("flux", "acme/boards").version)
    assert refusal(lambda: lab.boards.pull("flux", DIRECTOR, "acme/boards")) == (Kind.REFUSED, "EXISTS")


def test_update_is_filled_only_when_the_boards_file_changed_in_its_source(lab, remote):
    lab.boards.pull("flux", DIRECTOR, "acme/boards")
    (remote / "boards" / "other.toml").write_text(FLOW)
    commit_all(remote)
    lab.lib.refresh("acme/boards", DIRECTOR)
    assert [o.update for o in lab.boards.offered() if o.word == "flux"] == [""]  # another file moved, not this one
    (remote / "boards" / "flux.toml").write_text(FLOW + "\n# changé\n")
    commit_all(remote)
    lab.lib.refresh("acme/boards", DIRECTOR)
    assert [o.update for o in lab.boards.offered() if o.word == "flux"] != [""]


def written(lab) -> dict[str, bytes]:
    """What a pull would write, by path: library.toml, agents/, avatars/ and boards/."""
    root = lab.folder.parent
    found = {
        p.relative_to(root).as_posix(): p.read_bytes()
        for d in ("agents", "avatars", "boards")
        if (root / d).is_dir()
        for p in (root / d).rglob("*")
        if p.is_file()
    }
    return {**found, "library.toml": (root / "library.toml").read_bytes()}


def test_the_library_tree_pulls_a_state_recruit(lab):
    p = lab.boards.preview("placee", "acme/boards")
    developer = next(n for n in p.dependencies if n.word == "developer")
    assert developer.answer == "à tirer"
    assert developer.needed_by == ["states[0].recruits", "board.recruits"]


def test_the_tree_shows_the_agent_to_pull_with_its_grants_then_its_skills_and_its_avatar(lab):
    p = lab.boards.preview("equipe", "acme/boards")
    nodes = [(n.kind, n.word, n.answer) for n in p.dependencies]
    assert nodes == [
        ("agent", "ravel", "instance"),
        ("agent", "card-handler", "générique"),
        ("agent", "developer", "à tirer"),
        ("skill", "planning", "inconnu"),
        ("skill", "manage-card", "à tirer"),
        ("skill", "tdd", "inconnu"),
        ("avatar", "vivaldi.png", "à tirer"),
    ]
    developer = next(n for n in p.dependencies if n.word == "developer")
    assert (developer.source, developer.version, developer.needed_by) == ("acme/boards", p.version, ["board.recruits"])
    assert developer.grants is not None and developer.grants.allowed_tools == ["Bash", "Read"]
    assert developer.grants.disallowed_tools == ["WebFetch"] and developer.grants.owns == ["repo:docs"]
    assert [(c.command, c.wrong) for c in developer.grants.commands] == [("debussy card show", "")]
    card = next(n for n in p.dependencies if n.word == "manage-card")
    assert (card.source, card.version, card.needed_by) == ("acme/boards", p.version, ["agent:developer"])
    face = next(n for n in p.dependencies if n.kind == "avatar")
    assert (face.source, face.needed_by) == ("acme/boards", ["agent:developer"])
    tdd = next(n for n in p.dependencies if n.word == "tdd")
    assert tdd.problem and tdd.grants is None
    assert [(a.agent, a.answer) for a in p.posts if a.agent == "card-handler"] == [("card-handler", "générique")]


def test_the_board_and_the_agent_screen_agree_on_a_skill_that_waits_for_a_source(lab, remote):
    (remote / "agents" / "developer.toml").write_text(DEVELOPER + '\n[[requires]]\nsources = ["c/z"]\n')
    commit_all(remote)
    lab.lib.refresh("acme/boards", DIRECTOR)
    [tdd_on_agent] = [n for n in lab.assignments.templates.preview("developer", "acme/boards").skills_needed if n.name == "tdd"]
    assert (tdd_on_agent.state, tdd_on_agent.sources) == ("to_plug", ["c/z"])
    (tdd,) = [n for n in lab.boards.preview("equipe", "acme/boards").dependencies if n.word == "tdd"]
    assert tdd.answer == "inconnu" and "c/z" in tdd.problem


def test_answers_tell_the_face_of_an_agent_to_pull_here_to_pull_or_unknown(lab, remote):
    [face] = lab.assignments.answers(["developer"]).faces
    assert (face.name, face.state, face.source) == ("vivaldi.png", "to_pull", "acme/boards")
    lab.assignments.avatars.pull(["vivaldi.png"], DIRECTOR)
    assert [f.state for f in lab.assignments.answers(["developer"]).faces] == ["here"]
    (remote / "agents" / "developer.toml").write_text(DEVELOPER.replace("vivaldi.png", "ghost.png"))
    commit_all(remote)
    lab.lib.refresh("acme/boards", DIRECTOR)
    [face] = lab.assignments.answers(["developer"]).faces
    assert (face.name, face.state, face.source) == ("ghost.png", "unknown", "")


def test_an_agent_the_instance_has_is_not_developed(lab):
    lab.assignments.templates.pull("developer", DIRECTOR, source="acme/boards")
    p = lab.boards.preview("equipe", "acme/boards")
    assert [(n.kind, n.word, n.answer) for n in p.dependencies if n.word in ("developer", "manage-card", "tdd", "vivaldi.png")] == [
        ("agent", "developer", "instance")
    ]
    assert next(n for n in p.dependencies if n.word == "developer").grants is None


def test_the_skill_of_an_artifact_is_a_skill_node_needed_by_that_artifact(lab):
    p = lab.boards.preview("equipe", "acme/boards")
    (planning,) = [n for n in p.dependencies if n.word == "planning"]
    assert (planning.kind, planning.needed_by) == ("skill", ["artifact:plan"])


def test_a_word_two_agents_of_the_instance_come_from_is_unknown_and_says_both(lab):
    agents = lab.folder.parent / "agents"
    for id in ("k7m2qx", "p3n8wd"):
        (agents / f"{id}.toml").write_text('template = "card-handler"\n[persona]\nname = "Main"\n')
    lab.registry.adopt(["k7m2qx", "p3n8wd"], "agent")
    (node,) = [n for n in lab.boards.preview("equipe", "acme/boards").dependencies if n.word == "card-handler"]
    assert node.answer == "inconnu" and "k7m2qx" in node.problem and "p3n8wd" in node.problem


def test_the_id_of_another_instance_is_unknown_since_no_plugged_source_offers_it(lab):
    (node,) = [n for n in lab.boards.preview("ailleurs", "acme/boards").dependencies if n.word == "nv44jn"]
    assert (node.answer, node.needed_by) == ("inconnu", ["board.recruits"])
    assert "aucune source branchée" in node.problem


def test_the_tree_writes_nothing(lab):
    before = written(lab)
    lab.boards.preview("equipe", "acme/boards")
    lab.boards.preview("ailleurs", "acme/boards")
    assert written(lab) == before


# ---------------------------------------------------------------------------------------------------------------- pulling the tree


def versions(p) -> dict[str, str]:
    """What the console sends: the version the screen showed for each source of the tree."""
    return {p.source: p.version, **{n.source: n.version for n in p.dependencies if n.answer == "à tirer"}}


def recorded(lab, monkeypatch) -> list[str]:
    """The verbs of Agent and the write of the board's file, in the order a pull calls them."""
    calls: list[str] = []

    def spy(name, verb):
        def called(*a, **k):
            calls.append(name)
            return verb(*a, **k)

        return called

    for name, owner in (("skills", lab.assignments.skills), ("avatars", lab.assignments.avatars), ("agent", lab.assignments.templates)):
        monkeypatch.setattr(owner, "pull", spy(name, owner.pull))
    monkeypatch.setattr(BoardFiles, "write", spy("board", BoardFiles.write))
    return calls


def test_a_pull_writes_the_tree_from_the_bottom_up_through_the_verbs_of_agent(lab, monkeypatch):
    shown = lab.boards.preview("equipe", "acme/boards")
    calls = recorded(lab, monkeypatch)
    made = lab.boards.pull("equipe", DIRECTOR, "acme/boards", shown.version, versions(shown))
    assert calls == ["skills", "avatars", "agent", "board"]
    root = lab.folder.parent
    lines = tomllib.loads((root / "library.toml").read_text())
    assert [s["name"] for s in lines["skill"]] == ["manage-card"]  # tdd: unknown, reported, not pulled
    assert (root / "avatars" / "vivaldi.png").read_bytes() == b"png"
    (agent,) = lines["agent"]
    assert (agent["source"], agent["path"]) == ("acme/boards", "agents/developer.toml")
    assert (root / "agents" / f"{agent['name']}.toml").read_text() == DEVELOPER
    assert [b["name"] for b in lines["board"]] == [made.board]
    assert (lab.folder / f"{made.board}.toml").read_text() == TEAM


def test_a_board_whose_post_a_source_offers_is_pulled_with_its_agent(lab):
    made = lab.boards.pull("besoin", DIRECTOR, "acme/boards")
    assert made.state == "pulled"
    assert [a["path"] for a in tomllib.loads((lab.folder.parent / "library.toml").read_text())["agent"]] == ["agents/reviewer.toml"]


def test_an_unknown_agent_is_refused_by_its_word_and_nothing_is_written(lab):
    before = written(lab)
    with pytest.raises(DomainError) as e:
        lab.boards.pull("ailleurs", DIRECTOR, "acme/boards")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "MISSING_AGENT") and "nv44jn" in e.value.why
    assert "tirez-les d'abord" not in e.value.why
    assert refusal(lambda: lab.boards.pull("fantome", DIRECTOR, "acme/boards")) == (Kind.REFUSED, "MISSING_AGENT")
    assert written(lab) == before


def test_a_word_two_agents_come_from_is_refused_and_nothing_is_written(lab):
    agents = lab.folder.parent / "agents"
    for id in ("k7m2qx", "p3n8wd"):
        (agents / f"{id}.toml").write_text('template = "card-handler"\n[persona]\nname = "Main"\n')
    lab.registry.adopt(["k7m2qx", "p3n8wd"], "agent")
    before = written(lab)
    assert refusal(lambda: lab.boards.pull("equipe", DIRECTOR, "acme/boards")) == (Kind.INVALID, "BAD_AGENT")
    assert written(lab) == before


def test_an_agent_whose_source_moved_since_the_screen_is_refused_and_nothing_is_written(lab, remote, tmp_path):
    crew = tmp_path / "crew"
    subprocess.run(["git", "init", "-q", "-b", "main", str(crew)], check=True)
    (crew / "agents").mkdir()
    (crew / "agents" / "critic.toml").write_text(CRITIC)
    commit_all(crew)
    lab.remotes["https://github.com/acme/crew"] = crew
    lab.lib.plug(parse_source("acme/crew"), DIRECTOR)
    (remote / "boards" / "critique.toml").write_text(FLOW.replace('handler = "archivist"', 'handler = "critic"'))
    commit_all(remote)
    lab.lib.refresh("acme/boards", DIRECTOR)
    shown = lab.boards.preview("critique", "acme/boards")
    assert [(n.word, n.source) for n in shown.dependencies if n.answer == "à tirer"] == [("critic", "acme/crew")]
    (crew / "agents" / "critic.toml").write_text(CRITIC + "# autre\n")
    commit_all(crew)
    lab.lib.refresh("acme/crew", DIRECTOR)
    before = written(lab)
    assert refusal(lambda: lab.boards.pull("critique", DIRECTOR, "acme/boards", shown.version, versions(shown))) == (
        Kind.REFUSED,
        "MOVED",
    )
    assert written(lab) == before


def test_an_agent_that_cites_a_command_the_cli_lacks_is_refused_and_nothing_is_written(lab, remote):
    (remote / "agents" / "developer.toml").write_text(DEVELOPER.replace("debussy card show --id 3", "debussy card frobnicate"))
    commit_all(remote)
    lab.lib.refresh("acme/boards", DIRECTOR)
    before = written(lab)
    assert refusal(lambda: lab.boards.pull("equipe", DIRECTOR, "acme/boards")) == (Kind.INVALID, "BAD_COMMAND")
    assert written(lab) == before


def test_a_pull_broken_at_the_board_writes_only_the_board_the_second_time(lab, monkeypatch):
    def broken(self, *a):
        raise OSError("disque plein")

    with monkeypatch.context() as m:
        m.setattr(BoardFiles, "write", broken)
        with pytest.raises(OSError, match="disque plein"):
            lab.boards.pull("equipe", DIRECTOR, "acme/boards")
    after = written(lab)
    assert {"avatars/vivaldi.png"} <= set(after) and any(p.startswith("agents/") and p != "agents/ravel.toml" for p in after)
    calls = recorded(lab, monkeypatch)
    made = lab.boards.pull("equipe", DIRECTOR, "acme/boards")
    assert calls == ["board"]
    now = written(lab)
    assert {p: b for p, b in now.items() if p.startswith(("agents/", "avatars/"))} == {
        p: b for p, b in after.items() if p.startswith(("agents/", "avatars/"))
    }
    lines = tomllib.loads(now["library.toml"].decode())
    assert [len(lines[k]) for k in ("skill", "agent", "board")] == [1, 1, 1] and lines["board"][0]["name"] == made.board
    assert refusal(lambda: lab.boards.pull("equipe", DIRECTOR, "acme/boards")) == (Kind.REFUSED, "EXISTS")


# ------------------------------------------------------------------------------------------------------------- the repository slots


def test_the_screen_reads_the_file_as_a_template_and_shows_its_slots(lab):
    p = lab.boards.preview("produit", "acme/boards")
    assert [(s.id, s.role, s.default) for s in p.slots] == [("produit", "le dépôt du produit", True)]
    assert lab.boards.preview("flux", "acme/boards").slots == []


def test_a_pull_writes_the_repository_named_in_its_slot_and_the_board_works_there_by_default(lab):
    shown = lab.boards.preview("produit", "acme/boards")
    made = lab.boards.pull("produit", DIRECTOR, "acme/boards", shown.version, repositories={"produit": "acme/app"})
    text = (lab.folder / f"{made.board}.toml").read_text()
    assert text == SLOTTED.replace('repository = ""', 'repository = "acme/app"')
    lab.boards.sync()
    assert [(r.id, r.repository, r.default) for r in lab.boards.repositories(made.board)] == [
        ("produit", "acme/app", True),
        ("docs", "acme/docs", False),
    ]


@pytest.mark.parametrize(
    ("given", "named"),
    [({}, "produit"), ({"produit": "acme"}, "produit"), ({"produit": "acme/app", "autre": "acme/x"}, "autre")],
)
def test_a_slot_left_empty_or_wrong_or_an_unknown_key_is_refused_and_nothing_is_written(lab, given, named):
    before = written(lab)
    with pytest.raises(DomainError) as e:
        lab.boards.pull("produit", DIRECTOR, "acme/boards", repositories=given)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "SLOT") and named in e.value.why
    assert written(lab) == before


def test_a_slot_on_a_board_with_none_is_refused_and_a_board_with_none_pulls_on_the_product(lab):
    before = written(lab)
    assert refusal(lambda: lab.boards.pull("equipe", DIRECTOR, "acme/boards", repositories={"produit": "acme/app"})) == (
        Kind.INVALID,
        "SLOT",
    )
    assert written(lab) == before
    made = lab.boards.pull("equipe", DIRECTOR, "acme/boards")
    lab.boards.sync()
    assert [(r.repository, r.default) for r in lab.boards.repositories(made.board)] == [("acme/produit", True)]


def test_a_text_filled_that_no_longer_reads_is_refused_before_anything_is_written(lab):
    before = written(lab)
    with pytest.raises(DomainError) as e:  # the slot named as the other repository: twice the same
        lab.boards.pull("produit", DIRECTOR, "acme/boards", repositories={"produit": "acme/docs"})
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "DEFINITION") and "acme/docs est déclaré deux fois" in e.value.why
    assert written(lab) == before


def test_the_screen_of_trust_lists_each_recipe_with_who_cites_it(lab):
    p = lab.boards.preview("serveurs", "acme/boards")
    [r] = p.recipes
    assert (r.id, r.label, r.argv, r.cwd, r.repository, r.ready) == (
        "apercu", "Aperçu de la console", ["pnpm", "dev", "--port", "{port}"], "web", "", 180,
    )  # fmt: skip
    assert [(u.type, u.type_label, u.artifact, u.artifact_label) for u in r.cited_by] == [
        ("carte", "carte", "app", "L'application"),
        ("doc", "Document", "vitrine", "La vitrine"),
    ]


def test_a_board_shows_its_recipes_in_its_files_order_with_the_types_that_cite_them(lab):
    b = lab.define("recettes", SERVING.replace("Serveurs", "Recettes"))
    assert [(r.id, [u.artifact for u in r.cited_by]) for r in b.recipes] == [("apercu", ["app", "vitrine"])]
    assert lab.define("flux", FLOW).recipes == []


def test_a_board_without_recipe_shows_none_on_its_screen(lab):
    assert lab.boards.preview("flux", "acme/boards").recipes == []


# What a board's view says of the tables the configuration page shows in full (card 242): its `[[test]]` steps, its `[targets]` and its `[split]`.
TUNED = (
    FLOW.replace("Flux", "Réglé")
    + '\n[split]\nparent = "carte"\n\n[targets]\ncost = { carte = 8 }\nlead = { carte = "2d" }\nstay = { todo = "15m" }\n'
)


def test_a_board_shows_its_test_steps_in_the_files_order_with_the_heavy_ones_marked(lab):
    b = lab.define("regle", TUNED)
    assert [(s.id, s.argv, s.cwd, s.heavy) for s in b.tests] == [("unit", ["make", "test"], "", True)]


def test_a_board_shows_its_targets_by_measure_each_on_its_type_or_its_state_and_the_type_a_split_gives(lab):
    b = lab.define("regle", TUNED)
    assert [(t.measure, t.on, t.value) for t in b.targets] == [("cost", "carte", 8), ("lead", "carte", 2 * 86400), ("stay", "todo", 900)]
    assert b.split_parent == "carte"


def test_a_board_without_targets_nor_split_says_none(lab):
    b = lab.define("flux", FLOW)
    assert (b.targets, b.split_parent) == ([], "")
