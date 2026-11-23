"""The recruits of a board (card 75, card 42): its team, the agents that hold its posts, each once, with every post it holds, the Board
Steward first, then the agents its `[board] recruits` lists that hold no post, with their department. Read from its active definition
and from the agents' files, through `Boards.recruits`."""

import difflib
from pathlib import Path

import pytest

from debussy.board import NewBoard, NewRecruit, grammar
from debussy.kernel.errors import DomainError, Kind

TWO = '[board]\nname = "Deux"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'

STAFFED = (
    TWO.replace('name = "Deux"\n', 'name = "Deux"\nsteward = "ravel"\n')
    .replace('id = "todo"\n', 'id = "todo"\nsteward = "satie"\n')
    .replace('id = "done"\n', 'id = "done"\nsteward = "satie"\n')
    + '[[types]]\nid = "carte"\nhandler = "lucie"\n'
    + '[watch]\nsteward = "faure"\nstalled = "30m"\n'
)


def agents(world, **declared):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id, text in declared.items():
        (folder / f"{id}.toml").write_text(text)


def test_an_agent_holding_several_posts_is_one_recruit_with_all_its_posts_and_the_steward_is_the_head(world):
    agents(world, ravel='[persona]\nname = "Ravel"\n', satie='[persona]\nname = "Satie"\n')
    world.define("b", STAFFED)
    recruits = world.boards.recruits("b")
    assert [r.agent for r in recruits] == ["ravel", "satie", "lucie", "faure"]  # the posts' order; the head first
    assert [r.agent_name for r in recruits][:2] == ["Ravel", "Satie"]
    assert recruits[0].posts == ["Board Steward"] and len(recruits[1].posts) == 2  # Satie: the stage steward of two states
    assert [len(r.posts) for r in recruits] == [1, 2, 1, 1]  # the task steward is a recruit too


def test_a_recruit_carries_the_role_and_description_its_file_writes_and_none_otherwise(world):
    agents(
        world,
        ravel='[persona]\nname = "Ravel"\ntitle = "Product Owner"\ndescription = "Tient le cap."\n',
        satie='[persona]\nname = "Satie"\n',
    )
    world.define("b", STAFFED)
    by = {r.agent: r for r in world.boards.recruits("b")}
    assert (by["ravel"].title, by["ravel"].description) == ("Product Owner", "Tient le cap.")
    assert (by["satie"].title, by["satie"].description) == ("", "")
    assert (by["lucie"].title, by["lucie"].description) == ("", "")  # no file


def test_a_board_naming_no_agent_has_the_core_steward_as_its_only_recruit(world):
    world.define("b", TWO)
    assert [(r.agent, r.posts) for r in world.boards.recruits("b")] == [("board-steward", ["Board Steward"])]


def test_a_board_without_steward_nor_agent_has_no_recruit(world):
    world.define("b", TWO.replace('name = "Deux"\n', 'name = "Deux"\nsteward = false\n'))
    assert world.boards.recruits("b") == []


def test_the_steward_that_wrote_a_board_s_file_is_its_head_at_work_while_its_session_runs(world):
    id = world.boards.create(NewBoard(name="Deux", brief="x")).board
    world.written(id, TWO)
    assert [(r.agent, r.posts, r.working) for r in world.boards.recruits(id)] == [("board-steward", ["Board Steward"], True)]


def test_a_recruit_is_at_work_only_while_a_session_of_its_relief_runs(world):
    world.define("b", TWO)
    assert [r.working for r in world.boards.recruits("b")] == [False]
    told = world.boards.tell("b", "Bonjour.")
    assert [r.working for r in world.boards.recruits("b")] == [True]
    world.agent.finish(world.sessions.get(told.session).runs[-1].id)
    world.sessions.sweep()
    assert [r.working for r in world.boards.recruits("b")] == [False]  # the relief lives on, at rest


def test_the_missions_of_a_recruit_are_the_cards_the_port_says_it_serves_and_its_reliefs_are_apart(world):
    world.define("b", STAFFED)
    world.missions = lambda id: {"lucie": ([3, 7], False), "ravel": ([4], True)}
    by = lambda: {r.agent: r for r in world.boards.recruits("b")}  # noqa: E731
    assert [(by()[a].missions, by()[a].reliefs, by()[a].working) for a in ("lucie", "ravel", "satie")] == [
        (2, 0, False),
        (1, 0, True),
        (0, 0, False),
    ]
    world.boards.tell("b", "Bonjour.")
    assert (by()["ravel"].missions, by()["ravel"].reliefs) == (1, 1)  # the card; and its relief as the Board Steward, not a mission


def test_a_card_at_work_makes_its_agent_at_work_without_any_relief(world):
    world.define("b", STAFFED)
    world.missions = lambda id: {"lucie": ([3], True)}
    by = {r.agent: r for r in world.boards.recruits("b")}
    assert (by["lucie"].working, by["satie"].working) == (True, False)


def test_a_recruit_says_whether_it_has_a_face(world):
    agents(world, ravel='[persona]\nname = "Ravel"\nface = "imagery/ravel.png"\n')
    world.define("b", STAFFED)
    by = {r.agent: r for r in world.boards.recruits("b")}
    assert (by["ravel"].has_face, by["satie"].has_face) == (True, False)


def test_a_board_that_does_not_read_has_no_recruits_and_an_unknown_one_is_not_found(world):
    world.define("b", TWO)
    world.outdate("b", "[board]\nname = 1\n")
    assert world.boards.recruits("b") == []
    with pytest.raises(DomainError) as e:
        world.boards.recruits("nope")
    assert e.value.kind is Kind.NOT_FOUND


# ---------------------------------------------------------------------------------------------------------------- the team


def with_recruits(text, ids):
    return text.replace('name = "Deux"\n', f'name = "Deux"\nrecruits = {ids!r}\n'.replace("'", '"'))


def test_the_team_is_the_holders_then_the_listed_recruits_in_the_list_s_order_each_once_with_its_department(world):
    agents(
        world,
        ravel='[persona]\nname = "Ravel"\n',
        satie='[persona]\nname = "Satie"\n',
        chopin='department = "Design"\n[persona]\nname = "Chopin"\n',
        cage='department = "Tech"\n[persona]\nname = "Cage"\n',
    )
    world.define("b", with_recruits(STAFFED, ["cage", "satie", "chopin"]))  # satie holds posts: listed, still once
    recruits = world.boards.recruits("b")
    assert [r.agent for r in recruits] == ["ravel", "satie", "lucie", "faure", "cage", "chopin"]  # the list's order, not sorted
    by = {r.agent: r for r in recruits}
    assert (by["cage"].posts, by["cage"].department, by["chopin"].department) == ([], "Tech", "Design")
    assert by["satie"].posts and by["ravel"].department == ""  # a holder says its posts; it has no department here


def test_a_listed_recruit_with_no_file_still_reads_by_its_id_and_a_board_with_an_empty_list_has_only_its_holders(world):
    world.define("b", with_recruits(TWO, ["ghost"]).replace("ghost", "ghost"))
    assert [(r.agent, r.agent_name, r.posts) for r in world.boards.recruits("b")] == [
        ("board-steward", "board-steward", ["Board Steward"]),
        ("ghost", "ghost", []),
    ]
    world.define("b", with_recruits(TWO, []))
    assert [r.agent for r in world.boards.recruits("b")] == ["board-steward"]


def test_a_recruit_listed_but_not_holding_counts_no_relief(world):
    roster(world, "cage")
    world.define("b", with_recruits(TWO, ["cage"]))
    world.boards.tell("b", "Bonjour.")
    by = {r.agent: r for r in world.boards.recruits("b")}
    assert (by["cage"].working, by["cage"].missions, by["cage"].reliefs) == (False, 0, 0) and by["board-steward"].working


def test_the_definition_tells_a_missing_list_from_an_empty_one_and_refuses_a_twice_listed_or_unknown_agent():
    assert grammar.parse(TWO).recruits is None  # no key: nothing bounds the team
    assert grammar.parse(with_recruits(TWO, [])).recruits == ()  # an empty list: the holders alone
    assert grammar.parse(with_recruits(TWO, ["a", "b"])).recruits == ("a", "b")
    for text, why in [
        (with_recruits(TWO, ["a", "a"]), "board.recruits"),
        (TWO.replace('name = "Deux"\n', 'name = "Deux"\nrecruits = "a"\n'), "board.recruits"),
        (TWO.replace('name = "Deux"\n', 'name = "Deux"\nrecruits = [1]\n'), "board.recruits"),
    ]:
        with pytest.raises(DomainError) as e:
            grammar.parse(text)
        assert e.value.kind is Kind.INVALID and why in e.value.why
    with pytest.raises(DomainError) as e:
        grammar.parse(with_recruits(TWO, ["a", "ghost"]), ["a", "board-steward"])
    assert e.value.kind is Kind.INVALID and "board.recruits" in e.value.why and "ghost" in e.value.why


def test_a_board_listing_an_agent_the_instance_does_not_declare_does_not_check(world):
    with pytest.raises(DomainError) as e:
        world.boards.check(with_recruits(TWO, ["ghost"]))
    assert e.value.kind is Kind.INVALID and "ghost" in e.value.why
    roster(world, "ghost")
    assert world.boards.check(with_recruits(TWO, ["ghost"])).name == "Deux"


# ---------------------------------------------------------------------------------------------------------------- recruiting


def roster(world, *ids):
    agents(world, **{id: f'[persona]\nname = "{id.title()}"\n' for id in ids})


def file_of(world, id="b"):
    return (world.folder / f"{id}.toml").read_text()


def test_the_recruitable_are_the_declared_agents_that_are_not_of_the_team(world):
    roster(world, "debussy", "satie", "faure")
    world.define("b", TWO + '[watch]\nsteward = "gardien"\nstalled = "30m"\n')
    got = {r.agent: r for r in world.boards.recruitable("b")}
    assert set(got) == {"debussy", "satie", "faure"} and got["debussy"].agent_name == "Debussy"
    world.define("b", with_recruits(TWO, ["satie"]))
    assert {r.agent for r in world.boards.recruitable("b")} == {"debussy", "faure", "gardien"}  # a listed recruit is of the team already


def test_a_held_agent_is_not_recruitable_and_an_unreadable_board_has_none(world):
    roster(world, "ravel", "satie")
    world.define("b", STAFFED)
    assert [r.agent for r in world.boards.recruitable("b")] == []  # ravel and satie hold posts; the file's others are no files
    world.outdate("b", "[board]\nname = 1\n")
    assert world.boards.recruitable("b") == []
    with pytest.raises(DomainError) as e:
        world.boards.recruitable("nope")
    assert e.value.kind is Kind.NOT_FOUND


def test_recruiting_into_the_one_post_of_a_board_makes_a_list_and_keeps_the_rest_of_the_file(world):
    roster(world, "chopin")
    text = TWO + '# la veille\n[watch]\nsteward = "faure"  # eux\nstalled = "30m"\n'
    world.define("b", text)
    world.boards.recruit("b", NewRecruit(agent="chopin", post="Task Steward"))
    assert file_of(world) == text.replace('steward = "faure"  # eux', 'steward = ["faure", "chopin"]  # eux')
    assert [r.agent for r in world.boards.recruits("b")][-2:] == ["faure", "chopin"]
    assert "chopin" not in [r.agent for r in world.boards.recruitable("b")]


def test_the_default_board_steward_post_is_written_out_when_a_second_agent_joins_it(world):
    roster(world, "debussy")
    world.define("b", TWO)
    world.boards.recruit("b", NewRecruit(agent="debussy", post="Board Steward"))
    assert file_of(world) == TWO.replace('name = "Deux"\n', 'name = "Deux"\nsteward = ["board-steward", "debussy"]\n')


def test_a_post_of_weights_gives_the_agent_one_and_a_long_form_keeps_its_threshold_and_its_brief(world):
    roster(world, "chopin", "cage")
    text = TWO.replace('name = "Deux"\n', 'name = "Deux"\nsteward = { agents = { ravel = 2 }, threshold = 60, brief = "Veille." }\n') + (
        '[watch]\nsteward = { faure = 3 }\nstalled = "30m"\n'
    )
    world.define("b", text)
    world.boards.recruit("b", NewRecruit(agent="chopin", post="Task Steward"))
    world.boards.recruit("b", NewRecruit(agent="cage", post="Board Steward"))
    assert "steward = { faure = 3, chopin = 1 }\n" in file_of(world)
    assert 'steward = { agents = { ravel = 2, cage = 1 }, threshold = 60, brief = "Veille." }\n' in file_of(world)


def test_a_post_written_on_several_lines_is_replaced_whole(world):
    roster(world, "chopin")
    text = TWO + '[watch]\nsteward = [\n  "faure",\n  "ravel",\n]\nstalled = "30m"\n'
    world.define("b", text)
    world.boards.recruit("b", NewRecruit(agent="chopin", post="Task Steward"))
    assert file_of(world) == text.replace('steward = [\n  "faure",\n  "ravel",\n]', 'steward = ["faure", "ravel", "chopin"]')


def test_a_post_is_named_to_be_held_and_an_unknown_one_is_refused(world):
    roster(world, "vivaldi")
    world.define("b", STAFFED)
    with pytest.raises(DomainError) as e:
        world.boards.recruit("b", NewRecruit(agent="vivaldi", post="nope"))
    assert e.value.kind is Kind.INVALID
    before = file_of(world)
    world.boards.recruit("b", NewRecruit(agent="vivaldi", post="Task Steward"))
    assert file_of(world).count('["faure", "vivaldi"]') == 1 and file_of(world).replace('["faure", "vivaldi"]', '"faure"') == before


def test_a_recruitment_without_post_lists_the_agent_in_the_team_and_only_that_line_changes(world):
    roster(world, "chopin", "cage")
    text = with_recruits(STAFFED, ["cage"])
    world.define("b", text)
    held = [(label, [a for a, _ in p.agents]) for label, p in grammar.parse(text).posts()]
    world.boards.recruit("b", NewRecruit(agent="chopin"))
    assert file_of(world) == text.replace('recruits = ["cage"]', 'recruits = ["cage", "chopin"]')
    after = grammar.parse(file_of(world))
    assert [(label, [a for a, _ in p.agents]) for label, p in after.posts()] == held  # no post draws from it
    assert [r.agent for r in world.boards.recruits("b")][-2:] == ["cage", "chopin"]
    assert "chopin" not in [r.agent for r in world.boards.recruitable("b")]


def test_a_second_recruitment_of_the_same_agent_is_refused_and_so_is_a_holder(world):
    roster(world, "chopin", "ravel")
    world.define("b", with_recruits(STAFFED, ["chopin"]))
    before = file_of(world)
    for agent in ("chopin", "ravel"):
        with pytest.raises(DomainError) as e:
            world.boards.recruit("b", NewRecruit(agent=agent))
        assert e.value.kind is Kind.REFUSED and e.value.code == "RECRUITED"
    assert file_of(world) == before


def test_the_first_recruitment_of_a_board_without_the_key_writes_it_and_the_board_says_its_team_is_bounded(world):
    roster(world, "chopin")
    world.define("b", TWO)
    assert not world.boards.get("b").board.bounded
    view = world.boards.recruit("b", NewRecruit(agent="chopin"))
    assert file_of(world) == TWO.replace('name = "Deux"\n', 'name = "Deux"\nrecruits = ["chopin"]\n')
    assert view.bounded and view.file == "boards/b.toml"  # the brick says where it wrote: the console never builds the path


def test_dismissing_removes_the_recruit_from_the_list_and_the_last_one_leaves_an_empty_list(world):
    roster(world, "chopin", "cage")
    text = with_recruits(TWO, ["chopin", "cage"])
    world.define("b", text)
    world.boards.dismiss("b", "chopin")
    assert file_of(world) == text.replace('["chopin", "cage"]', '["cage"]')
    world.boards.dismiss("b", "cage")
    assert file_of(world) == text.replace('["chopin", "cage"]', "[]")
    assert grammar.parse(file_of(world)).recruits == ()  # not None: the team is still bounded, to its holders


def test_a_holder_cannot_be_dismissed_and_the_reason_names_its_post_and_where_to_free_it(world):
    roster(world, "ravel", "chopin")
    world.define("b", with_recruits(STAFFED, ["ravel", "chopin"]))  # a holder may be listed too
    before = file_of(world)
    with pytest.raises(DomainError) as e:
        world.boards.dismiss("b", "ravel")
    assert e.value.kind is Kind.REFUSED and e.value.code == "HOLDER"
    assert "ravel" in e.value.why and "Board Steward" in e.value.why and "page Configurer" in e.value.why
    assert file_of(world) == before


def test_dismissing_one_who_is_not_a_recruit_is_not_found(world):
    roster(world, "chopin")
    world.define("b", TWO)
    for agent in ("chopin", "ghost"):
        with pytest.raises(DomainError) as e:
            world.boards.dismiss("b", agent)
        assert e.value.kind is Kind.NOT_FOUND
    with pytest.raises(DomainError) as e:
        world.boards.dismiss("nope", "chopin")
    assert e.value.kind is Kind.NOT_FOUND


def test_a_refused_recruitment_changes_nothing(world):
    roster(world, "vivaldi", "ravel")
    world.define("b", STAFFED)
    before = file_of(world)
    for req, kind in [
        (NewRecruit(agent="ravel"), Kind.REFUSED),  # holds a post already
        (NewRecruit(agent="ghost"), Kind.NOT_FOUND),
        (NewRecruit(agent="vivaldi", post="nope"), Kind.INVALID),
    ]:
        with pytest.raises(DomainError) as e:
            world.boards.recruit("b", req)
        assert e.value.kind is kind
    assert file_of(world) == before


FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize("fixture", ["board_with_briefs_long.toml", "board_with_briefs_short.toml"])
@pytest.mark.parametrize("which", ["steward", "handler"])
def test_recruiting_into_a_post_with_a_long_brief_changes_only_its_agents_line(fixture, which):
    def post_of(d):
        post = d.steward if which == "steward" else d.cards.types[0].handler
        assert post is not None
        return post

    text = (FIXTURES / fixture).read_text()
    x = grammar.parse(text)
    n = next(i for i, (_, p) in enumerate(x.posts()) if p is post_of(x))
    after = grammar.recruit(text, x, n, "chopin")
    changed = [d for d in difflib.ndiff(text.splitlines(), after.splitlines()) if d[0] in "+-"]
    assert len(changed) == 2 and changed[0].startswith("- ") and changed[1].startswith("+ ")
    assert "agents" in changed[0]
    old = post_of(x).agents[0][0]
    assert changed[1][2:] == changed[0][2:].replace(f'agents = "{old}"', f'agents = ["{old}", "chopin"]')
    after_post = post_of(grammar.parse(after))
    assert after_post.brief == post_of(x).brief
    assert [a for a, _ in after_post.agents][-1] == "chopin"


@pytest.mark.parametrize(
    ("said", "grown"),
    [
        ('"a"', '["a", "chopin"]'),
        ('["a", "b"]', '["a", "b", "chopin"]'),
        ("{ a = 2 }", "{ a = 2, chopin = 1 }"),
    ],
)
def test_a_long_form_keeps_its_brief_whatever_the_order_of_its_keys_and_the_form_of_its_agents(said, grown):
    brief = 'brief = """\nagents = "z" # [{ }]\n  texte\n"""'
    for table in (f"{{ agents = {said}, {brief} }}", f"{{ {brief}, agents = {said} }}"):
        text = f'[board]\nname = "N"\nsteward = {table}\n[[states]]\nid = "todo"\n'
        after = grammar.recruit(text, grammar.parse(text), 0, "chopin")
        assert after == text.replace(f"agents = {said}", f"agents = {grown}")


def test_a_team_written_on_several_lines_is_replaced_whole_and_what_follows_it_is_kept():
    text = TWO.replace('name = "Deux"\n', 'name = "Deux"\nrecruits = [\n  "a", # un\n  "b",\n]\nicon = "kanban"\n')
    after = grammar.team(text, ["a", "b", "c"])
    assert after == TWO.replace('name = "Deux"\n', 'name = "Deux"\nrecruits = ["a", "b", "c"]\nicon = "kanban"\n')
    assert grammar.parse(after).recruits == ("a", "b", "c")


def test_the_team_a_delegation_is_bounded_to_is_the_holders_and_the_listed_recruits_none_without_the_key_and_none_for_no_board(world):
    world.define("b", STAFFED)
    assert world.boards.team("b") is None  # no `recruits` key: nothing is bounded
    world.define("b", with_recruits(STAFFED, ["cage", "satie"]))
    assert world.boards.team("b") == ["ravel", "satie", "lucie", "faure", "cage"]  # as `recruits` says them, the ids only
    world.define("b", with_recruits(TWO, []))
    assert world.boards.team("b") == ["board-steward"]  # an empty list bounds to the holders
    assert world.boards.team("nope") is None


# ------------------------------------------------------------------------------------------------------- the recruits as a place says them


def test_recruited_says_where_each_listed_agent_that_holds_no_post_there_is_recruited_and_the_post_wins(world):
    world.define("b", with_recruits(STAFFED, ["cage", "satie"]))  # satie holds posts on b: the post wins over « Équipe »
    world.define("c", with_recruits(TWO, ["satie"]))  # satie holds none on c: recruited there
    got = [(r.agent, r.scope, r.scope_name) for r in world.boards.recruited()]
    assert got == [("cage", "board:b", "Deux"), ("satie", "board:c", "Deux")]


def test_recruited_reads_the_ledger_alone_and_never_asks_the_agents(world):
    world.define("b", with_recruits(TWO, ["cage"]))
    world.assignments.agents = lambda: pytest.fail("Boards.recruited asked Agent: the two bricks would call each other")
    assert [r.agent for r in world.boards.recruited()] == ["cage"]


def test_recruited_leaves_out_a_board_that_does_not_read(world):
    world.define("b", with_recruits(TWO, ["cage"]))
    world.outdate("b", "[board]\nname = 1\n")
    assert world.boards.recruited() == []


def test_board_and_agent_read_each_other_without_end_the_listing_of_agents_says_the_recruits_of_the_boards(world):
    """The guard of the loop: Agent reads the places from Board (`recruited`), Board reads the agents for `recruits`: the one must never
    call the other's reading back, or `agents()` and `recruits()` would call each other without end."""
    agents(world, cage='[persona]\nname = "Cage"\n')
    world.define("b", with_recruits(TWO, ["cage"]))
    assert [r.agent for r in world.boards.recruits("b")] == ["board-steward", "cage"]  # Board reads Agent ...
    [place] = world.assignments.agents().places  # ... and Agent reads Board, in the same wiring
    assert [(h.agent, h.recruit) for h in place.agents] == [("board-steward", False), ("cage", True)]
