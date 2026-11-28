"""Deleting a board over HTTP: `GET /boards/{id}/removal` says what goes with it; `DELETE /boards/{id}` removes it and answers the same."""

from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR


def test_the_removal_is_read_then_the_board_is_deleted_and_answers_what_went(client, world):
    world.add_board("alpha", "todo", "shipped")
    world.add_board("beta", "todo", "shipped")
    world.cards.create(NewCard(title="Une carte", board="alpha"), DIRECTOR)
    assert client.get("/boards/alpha/removal").json() == {"board": "alpha", "name": "alpha", "cards": 1, "kept": []}
    gone = client.delete("/boards/alpha")
    assert gone.status_code == 200 and gone.json() == {"board": "alpha", "name": "alpha", "cards": 1, "kept": []}
    assert client.get("/boards/alpha").status_code == 404 and client.get("/boards/beta").status_code == 200
    assert world.cards.held("alpha") == 0


def test_an_unknown_board_is_404_and_a_posts_board_is_409(client, world):
    assert client.delete("/boards/nope").status_code == 404 and client.get("/boards/nope/removal").status_code == 404
    world.boards.sync()
    post = world.post_of()
    assert client.delete(f"/boards/{post}").status_code == 409
    assert client.get(f"/boards/{post}").status_code == 200
