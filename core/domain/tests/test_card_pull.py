"""`Cards` armed from a pull request (card 442, ADR 0029 amended): the card pushes on the head of a pull request that already exists.
GitHub is played by the world (`world.on_pulls`). Through the interface, on an in-memory ledger."""

import subprocess

import pytest

from debussy.card import Change, NewCard, Pulled
from debussy.card import model as d
from debussy.git import Pull
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

PRODUIT = """
[board]
name = "Produit"

[[types]]
id = "idea"
label = "Idée"

[[types]]
id = "reprise"
label = "Reprise"
states = ["build"]

[[states]]
id = "framing"

[[states]]
id = "build"
"""

URL = "https://github.com/acme/produit/pull/42"


def pr(**kw):
    return Pull(
        **{"state": "open", "title": "Reprendre le tableau", "head": "equipe/tableau", "base": "main", "body": "Le contexte.", **kw}
    )


@pytest.fixture
def pulled(world):
    world.define("p", PRODUIT)
    world.on_pulls[URL] = pr()
    return world


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


@pytest.mark.proves("442:C1")
def test_a_card_armed_from_a_pull_request_takes_its_title_then_its_body_and_the_brief_added(pulled):
    card = pulled.cards.create(Pulled(board="p", pull="42", brief="Reprends-la."))
    assert card.title == "Reprendre le tableau"
    assert card.brief == "Le contexte.\n\nReprends-la."
    assert card.pull == "acme/produit#42"
    assert card.pull_url == URL


@pytest.mark.proves("442:C1")
@pytest.mark.parametrize("typed", ["42", "#42", "acme/produit#42", URL, URL + "/files", "ACME/Produit#42"])
def test_a_number_a_reference_and_an_address_arm_the_same_pull_request(pulled, typed):
    card = pulled.cards.create(Pulled(board="p", pull=typed))
    assert (card.pull, card.pull_url) == ("acme/produit#42", URL)


@pytest.mark.parametrize(
    "typed",
    ["", "quarante-deux", "#0", "https://github.com/acme/produit/pull/0", "https://example.com/acme/produit/pull/42", "acme/produit"],
)
def test_an_address_that_names_no_pull_request_is_invalid(pulled, typed):
    e = refusal(lambda: pulled.cards.create(Pulled(board="p", pull=typed)))
    assert (e.kind.name, e.code) == ("INVALID", "PULL")


def test_a_pull_request_github_does_not_know_is_not_found(pulled):
    e = refusal(lambda: pulled.cards.create(Pulled(board="p", pull="43")))
    assert (e.kind.name, e.code) == ("NOT_FOUND", "PULL")


def first(w, card):
    [message] = w.sessions.get(f"card-{card}").messages
    return message.body


@pytest.mark.proves("442:C2")
def test_its_branch_is_the_head_of_the_pull_request_against_its_base_and_no_card_n_is_read(pulled):
    card = pulled.cards.create(Pulled(board="p", pull="42"))
    [source] = pulled.cards.diff(str(card.id)).sources
    assert (source.head, source.base, source.source) == ("equipe/tableau", "main", "declared")
    assert f"card-{card.id}" not in source.head


def git(where, *args):
    subprocess.run(["git", "-C", str(where), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)


@pytest.mark.proves("442:C3")
def test_the_diff_of_a_card_armed_from_a_pull_request_shows_its_commits_at_birth(pulled):
    repo = pulled.folder.parent
    git(repo, "init", "-q", "-b", "main")
    (repo / "keep.txt").write_text("a\n")
    git(repo, "add", "."), git(repo, "commit", "-qm", "base")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    git(repo, "checkout", "-q", "-b", "equipe/tableau", "main")
    (repo / "page.py").write_text("P\n")
    git(repo, "add", "-A"), git(repo, "commit", "-qm", "already on the pull request")
    card = pulled.cards.create(Pulled(board="p", pull="42"))
    d = pulled.cards.diff(str(card.id))
    assert [f.path for f in d.files] == ["page.py"]
    assert [(s.head, s.source) for s in d.sources] == [("equipe/tableau", "declared")]


@pytest.mark.proves("442:C4")
def test_a_resume_type_is_born_at_the_first_state_of_its_path(pulled):
    assert pulled.cards.create(Pulled(board="p", pull="42", type="reprise")).state == "build"


@pytest.mark.proves("442:C4")
def test_without_a_type_it_is_born_where_the_first_type_is(pulled):
    assert pulled.cards.create(Pulled(board="p", pull="42")).state == "framing"


@pytest.mark.proves("442:C6")
def test_a_pull_request_armed_is_refused_until_its_card_is_archived(pulled):
    card = pulled.cards.create(Pulled(board="p", pull="42"))
    e = refusal(lambda: pulled.cards.create(Pulled(board="p", pull="#42")))
    assert (e.kind.name, e.code) == ("REFUSED", "ARMED") and str(card.id) in e.why
    pulled.cards.set(str(card.id), Change.archived(reason="en double"), DIRECTOR)
    assert pulled.cards.create(Pulled(board="p", pull="42")).id != card.id


@pytest.mark.proves("442:C6")
@pytest.mark.parametrize(
    ("typed", "pull", "kind", "code"),
    [
        ("acme/autre#42", {}, "INVALID", "REPOSITORY"),
        ("42", {"cross": True}, "REFUSED", "FORK"),
        ("42", {"state": "closed"}, "REFUSED", "CLOSED"),
        ("42", {"state": "merged"}, "REFUSED", "MERGED"),
        ("42", {"head": ""}, "REFUSED", "HEAD"),
        ("42", {"draft": True}, None, None),
    ],
)
def test_a_pull_request_outside_the_board_a_fork_a_closed_and_a_merged_one_are_refused_and_a_draft_is_armed(
    pulled, typed, pull, kind, code
):
    pulled.on_pulls[URL] = pr(**pull)
    if kind is None:
        assert pulled.cards.create(Pulled(board="p", pull=typed)).pull == "acme/produit#42"
        return
    e = refusal(lambda: pulled.cards.create(Pulled(board="p", pull=typed)))
    assert (e.kind.name, e.code) == (kind, code)
    assert pulled.cards.list().cards == []


def test_its_handler_is_told_the_pull_request_as_data_and_never_card_n(pulled):
    pulled.define("h", PRODUIT.replace('label = "Idée"', 'handler = "card-handler"\nlabel = "Idée"'))
    card = pulled.cards.create(Pulled(board="h", pull="42"))
    told = first(pulled, card.id)
    assert f"acme/produit#42 : {URL}" in told
    assert f"`card-{card.id}`" not in told


@pytest.mark.proves("442:C3")
def test_its_handler_is_told_the_head_and_the_base_and_to_push_on_it_and_open_no_pull_request(pulled):
    pulled.define("h", PRODUIT.replace('label = "Idée"', 'handler = "card-handler"\nlabel = "Idée"'))
    told = first(pulled, pulled.cards.create(Pulled(board="h", pull="42")).id)
    assert "`equipe/tableau`" in told and "`main`" in told
    assert "n'ouvre aucune" in told and "`card-<n>`" in told and "pr" in told


@pytest.mark.proves("442:C3")
def test_the_work_folders_of_a_card_that_takes_up_a_pull_request_announce_no_card_n_branch():
    work = [(Repo(), "/w/produit")]
    resumed = d.CardEntry("t", "", id=7, board="b", pull="acme/produit#42")
    assert "`card-7`" not in d.workplaces_brief(resumed, work)
    assert "`card-8`" in d.workplaces_brief(d.CardEntry("t", "", id=8, board="b"), work)  # a card that does not: as before
    several = [Repo(), Repo()]
    assert "`card-7`" not in d.repositories_brief(resumed, several)
    assert "`card-8`" in d.repositories_brief(d.CardEntry("t", "", id=8, board="b"), several)


class Repo:
    id, repository, role, default, path, present = "produit", "acme/produit", "", True, "/clones/produit", True


def test_a_session_names_no_director_of_a_card_it_arms_from_a_pull_request(pulled):
    e = refusal(lambda: pulled.cards.create(Pulled(board="p", pull="42", director="octocat"), Caller("session", "card-1")))
    assert (e.kind.name, e.code) == ("REFUSED", "DIRECTOR")


HOLDER = """
[board]
name = "Relecture"

[[types]]
id = "work"

[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"
"""


@pytest.fixture
def held(pulled):
    pulled.define("r", HOLDER)
    pulled.holder = str(pulled.cards.create(NewCard(board="r", title="Une autre carte", type="work")).id)
    pulled.cards.deposits.deposit(pulled.holder, "pr", caller=DIRECTOR, url=URL)
    return pulled


@pytest.mark.proves("442:C6")
def test_a_pull_request_an_open_card_holds_by_its_pr_artifact_is_refused_held(held):
    e = refusal(lambda: held.cards.create(Pulled(board="p", pull="42")))
    assert (e.kind.name, e.code) == ("REFUSED", "HELD") and held.holder in e.why
    assert [c.title for c in held.cards.list().cards if c.board == "p"] == []


@pytest.mark.proves("442:C6")
@pytest.mark.parametrize("how", [Change.to_state("done"), Change.archived(reason="en double")])
def test_the_pull_request_is_free_again_when_the_card_that_held_it_is_archived_or_ended(held, how):
    held.cards.set(held.holder, how, DIRECTOR)
    assert held.cards.create(Pulled(board="p", pull="42")).pull == "acme/produit#42"


# The state a pull request is taken up at (card 473, ADR 0029 amended): chosen among the states of the type's path that are not ends.
CHOSEN = (
    PRODUIT.replace('label = "Idée"', 'handler = "card-handler"\nlabel = "Idée"')
    .replace('states = ["build"]', 'states = ["build", "delivered"]')
    .replace('[[states]]\nid = "build"', '[[states]]\nid = "build"\nlabel = "Implémentation"')
    + '\n[[states]]\nid = "delivered"\nend = "success"\n'
)


@pytest.fixture
def chosen(world):
    world.define("c", CHOSEN)
    world.on_pulls[URL] = pr()
    return world


@pytest.mark.proves("473:C9")
def test_a_card_armed_from_a_pull_request_is_born_at_the_state_chosen_and_its_journal_says_so(chosen):
    card = chosen.cards.create(Pulled(board="c", pull="42", type="idea", state="build"))
    assert card.state == "build"
    [line] = [x for x in chosen.journal.page(f"card:{card.id}").lines if x.kind == "state"]
    assert line.note == "choisi à l'armement"


@pytest.mark.proves("473:C9")
def test_a_state_that_is_the_one_its_type_is_born_at_is_no_choice_and_marks_nothing(chosen):
    card = chosen.cards.create(Pulled(board="c", pull="42", type="idea", state="framing"))
    [line] = [x for x in chosen.journal.page(f"card:{card.id}").lines if x.kind == "state"]
    assert (card.state, line.note) == ("framing", "")


@pytest.mark.proves("473:C10")
@pytest.mark.parametrize("state", ["delivered", "nowhere"])
def test_an_end_or_a_state_off_the_path_is_refused_and_the_message_lists_the_states_allowed(chosen, state):
    e = refusal(lambda: chosen.cards.create(Pulled(board="c", pull="42", type="reprise", state=state)))
    assert (e.kind.name, e.code) == ("INVALID", "STATE")
    assert "build" in str(e) and "framing" not in str(e)


@pytest.mark.proves("473:C11")
def test_its_handler_is_told_the_state_it_was_born_at_was_chosen_and_the_states_before_are_skipped(chosen):
    told = first(chosen, chosen.cards.create(Pulled(board="c", pull="42", type="idea", state="build")).id)
    assert "née à l'état « Implémentation », choisi à l'armement" in told and "sautés" in told


@pytest.mark.proves("473:C11")
def test_a_handler_born_where_its_type_is_born_is_told_nothing_of_a_choice(chosen):
    assert "choisi à l'armement" not in first(chosen, chosen.cards.create(Pulled(board="c", pull="42", type="idea")).id)
