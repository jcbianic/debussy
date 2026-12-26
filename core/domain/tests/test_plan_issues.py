"""The issues of the boards' groups as the plan offers them to triage: read on GitHub through Card (`Cards.arming.issues`), asked anew only on
demand, never again once taken into the plan (dropped included), told armed when a card of their board was armed from them, and
GitHub's failure said without losing the ideas. GitHub is played by the world."""

import pytest

from debussy.board import GroupIssues
from debussy.git import Issue
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError
from debussy.plan import Cut, NewIdea, PlanChange, TakeIssue

TABLEAU = Issue(12, "Le tableau", "https://github.com/acme/produit/issues/12", "Une page qui liste les cartes.")
AUTRE = Issue(7, "Une autre", "https://github.com/acme/produit/issues/7")
BUG = Issue(3, "Un bogue", "https://github.com/acme/produit/issues/3")


@pytest.fixture
def world_with_issues(world):
    world.board("idea", "p")
    world.boards.issue_groups.set("p", GroupIssues(id="backlog", label="À cadrer"))
    world.boards.issue_groups.set("p", GroupIssues(id="bugs", label="Bogues", assignee=""))
    world.on_github["acme/produit"] = [TABLEAU, AUTRE]
    return world


def shown(world):
    return [(i.source, i.board, i.group, i.title, i.card) for i in world.plans.issues().issues]


def test_the_issues_of_every_group_of_every_board_are_offered_each_once(world_with_issues):
    got = world_with_issues.plans.issues()
    assert got.failure == ""
    assert shown(world_with_issues) == [
        ("acme/produit#12", "p", "backlog", "Le tableau", None),
        ("acme/produit#7", "p", "backlog", "Une autre", None),
    ]  # the second group reads the same two: each issue is offered once, by the first group that has it
    name = world_with_issues.boards.get("p").board.name
    assert name and {i.board_name for i in got.issues} == {name}


def test_github_is_asked_anew_only_when_the_caller_says_so(world_with_issues):
    world_with_issues.plans.issues()
    assert world_with_issues.fresh_asked == []
    world_with_issues.plans.issues(fresh=True)
    assert world_with_issues.fresh_asked and set(world_with_issues.fresh_asked) == {"acme/produit"}


def test_an_issue_taken_into_the_plan_is_an_intake_and_is_offered_no_more_even_dropped(world_with_issues):
    plans = world_with_issues.plans
    made = plans.take(TakeIssue(board="p", group="backlog", number=12), DIRECTOR)
    assert (made.source, made.title, made.brief, made.board, made.group, made.triage) == (
        "issue:acme/produit#12",
        "Le tableau",
        "Une page qui liste les cartes.",
        "p",
        "backlog",
        "raw",
    )
    assert made.board_name == world_with_issues.boards.get("p").board.name
    assert plans.take(TakeIssue(board="p", group="backlog", number=12), DIRECTOR).key == made.key
    assert [i.title for i in plans.issues().issues] == ["Une autre"]
    plans.set(made.key, PlanChange.dropped("en double"), DIRECTOR)
    assert [i.title for i in plans.issues().issues] == ["Une autre"]
    assert [i.key for i in plans.read(Cut()).triage] == []


def test_an_issue_the_group_does_not_offer_cannot_be_taken(world_with_issues):
    with pytest.raises(DomainError) as e:
        world_with_issues.plans.take(TakeIssue(board="p", group="backlog", number=99), DIRECTOR)
    assert e.value.code == "NOT_IN_GROUP"


def test_an_issue_already_armed_on_its_board_says_so(world_with_issues):
    from debussy.card import Arm

    world_with_issues.cards.create(Arm(board="p", issue=12))
    assert [(i.title, i.card) for i in world_with_issues.plans.issues().issues] == [("Le tableau", 1), ("Une autre", None)]


def test_when_github_fails_it_says_so_and_the_ideas_are_still_served(world_with_issues):
    plans = world_with_issues.plans
    idea = plans.create(NewIdea(title="Une idée"), DIRECTOR).key
    world_with_issues.github_down = "gh auth login"
    got = plans.issues()
    assert got.issues == [] and "gh auth login" in got.failure
    assert [i.key for i in plans.read(Cut()).triage] == [idea]


def test_a_pull_group_brings_nothing_into_the_plan(world_with_issues):
    world_with_issues.boards.issue_groups.set("p", GroupIssues(id="remises", kind="pulls", labels=["remise:backend"]))
    assert shown(world_with_issues)[0][:3] == ("acme/produit#12", "p", "backlog")
    world_with_issues.github_asked.clear()
    assert {i.group for i in world_with_issues.plans.issues().issues} == {"backlog"}
    assert sorted(assignee for _, _, assignee, _ in world_with_issues.github_asked) == [
        "",
        "@me",
    ]  # backlog's and bugs', one each; the pull group asked no issue


def test_the_issues_offered_follow_the_boards_of_the_scope(world_with_issues):
    world_with_issues.board("idea", "q")
    world_with_issues.boards.issue_groups.set("q", GroupIssues(id="backlog"))
    world_with_issues.on_github["acme/produit"] = [TABLEAU]
    plans = world_with_issues.plans
    assert [i.board for i in plans.issues(boards=("q",)).issues] == ["q"]
    assert [i.board for i in plans.issues(boards=("p",)).issues] == ["p"]
    assert plans.issues(boards=("nope",)).issues == []
