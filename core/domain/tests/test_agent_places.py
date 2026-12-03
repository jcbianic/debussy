"""What each agent holds in each place (ticket): the instance first, then each other place, and in each the posts it holds there or, for a
recruit of the team (ADR 0079), none and `recruit` set. The posts stay what they were: a recruit is never one of them."""

import pytest

from conftest import write_agent
from debussy import agent as agent_brick
from debussy.agent import AgentPost, AgentRecruit


def post(agent, post, scope, scope_name, function="f", requests=""):
    return AgentPost(agent=agent, scope=scope, scope_name=scope_name, post=post, function=function, requests=requests)


def recruit(agent, scope, scope_name):
    return AgentRecruit(agent=agent, scope=scope, scope_name=scope_name)


def brick(world, posts, recruits=()):
    return agent_brick.Assignments(
        world.ledger,
        world.sessions,
        ids=world.registry,
        agents=world.folder.parent / "agents",
        labels={"f": "Fonction"},
        posts=lambda: posts,
        recruits=lambda: recruits,
    )


def holdings(listing):
    return [(p.scope, p.scope_name, [(h.agent, [x.post for x in h.posts], h.recruit) for h in p.agents]) for p in listing.places]


def test_each_place_says_what_each_agent_holds_there_the_instance_first_and_a_recruit_apart(world):
    posts = [
        post("ravel", "Instance Steward", "instance:i", "Medicis", requests="b1"),
        post("ravel", "Poste B", "b:1", "Un"),
        post("satie", "Task", "b:1", "Un"),
    ]
    listing = brick(world, posts, [recruit("cage", "b:1", "Un"), recruit("ravel", "b:2", "Deux")]).agents()
    assert holdings(listing) == [
        ("instance:i", "Medicis", [("ravel", ["Instance Steward"], False)]),
        ("b:1", "Un", [("ravel", ["Poste B"], False), ("satie", ["Task"], False), ("cage", [], True)]),
        ("b:2", "Deux", [("ravel", [], True)]),
    ]


def test_a_post_in_a_place_says_its_function_by_its_name_and_where_its_requests_go(world):
    listing = brick(world, [post("ravel", "Instance Steward", "instance:i", "Medicis", requests="b1")]).agents()
    [held] = listing.places[0].agents[0].posts
    assert (held.post, held.function_name, held.requests) == ("Instance Steward", "Fonction", "b1")


def test_a_recruit_is_no_post_the_posts_stay_as_they_were_and_the_page_of_an_agent_holds_none_for_it(world):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    write_agent(world.folder.parent / "agents", "cage", persona='name = "Cage"\n')
    a = brick(world, [post("ravel", "Poste B", "b:1", "Un")], [recruit("cage", "b:2", "Deux")])
    assert "posts" not in a.agents().model_dump()  # no box of posts: the places say it
    assert a.agent("cage").posts == []


def test_a_place_where_there_are_only_recruits_is_still_a_place(world):
    listing = brick(world, [], [recruit("cage", "b:2", "Deux")]).agents()
    assert holdings(listing) == [("b:2", "Deux", [("cage", [], True)])]


@pytest.mark.parametrize("none", [[], ()])
def test_no_post_and_no_recruit_means_no_place(world, none):
    assert brick(world, none, none).agents().places == []
