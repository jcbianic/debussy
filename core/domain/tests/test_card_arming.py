"""`Cards` armed from an issue of one of their board's groups (ADR 0029): the issues a group offers, each with the card armed from it,
and the card an issue arms. GitHub is played by the world (`world.on_github`). Through the interface, on an in-memory ledger shared
with `Sessions` and `Boards`."""

import pytest
from pydantic import ValidationError

from debussy import card as card_brick
from debussy.board import HANDLER_ROLE, GroupIssues, post_of
from debussy.card import Arm, Change, NewCard, Pulled, RoutineRun, wire
from debussy.card.store import CardStore
from debussy.git import Issue, IssueProject
from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import TITLE_MAX
from debussy.schema import MIGRATIONS, open_ledger

PRODUIT = """
[board]
name = "Produit"

[[types]]
id = "idea"
handler = "card-handler"
label = "Idée"

[[types]]
id = "fix"
label = "Correction"

[[states]]
id = "framing"

[[states]]
id = "build"
"""

TABLEAU = Issue(12, "Le tableau", "https://github.com/acme/produit/issues/12", "Une page qui liste les cartes.", "open", ("octocat",))
AUTRE = Issue(7, "Une autre", "https://github.com/acme/produit/issues/7")


@pytest.fixture
def armed(world):
    world.define("p", PRODUIT)
    world.boards.issue_groups.set("p", GroupIssues(id="backlog", label="À cadrer"))  # open issues assigned to @me
    world.boards.issue_groups.set("p", GroupIssues(id="v5", assignee="", milestone="v5"))
    world.on_github["acme/produit"] = [TABLEAU, AUTRE]
    return world


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


def test_a_group_offers_its_issues_each_with_the_card_armed_from_it(armed):
    found = armed.cards.arming.issues("p")
    assert (found.board, found.repository, found.group.id, found.group.criteria) == (
        "p",
        "acme/produit",
        "backlog",
        "ouvertes · assignées à vous (@me)",
    )
    assert [(x.issue.ref, x.issue.title, x.card) for x in found.issues] == [
        ("acme/produit#12", "Le tableau", None),
        ("acme/produit#7", "Une autre", None),
    ]
    armed.cards.create(Arm(board="p", issue=12))
    assert [(x.issue.number, x.card) for x in armed.cards.arming.issues("p").issues] == [(12, 1), (7, None)]
    assert armed.cards.arming.issues("p", "v5").group.milestone == "v5" and armed.github_asked[-1][3] == "v5"
    assert armed.lock_free()


def test_the_issues_are_asked_anew_only_when_asked_and_when_arming(armed):
    armed.cards.arming.issues("p")
    assert armed.fresh_asked == []
    armed.cards.arming.issues("p", fresh=True)
    assert armed.fresh_asked == ["acme/produit"]
    armed.cards.create(Arm(board="p", issue=12))
    assert armed.fresh_asked == ["acme/produit"] * 2


def test_an_issue_without_the_labels_of_a_group_is_refused_and_a_group_with_no_assignee_reads_every_labelled_one(armed):
    armed.on_github["acme/produit"] = [Issue(12, "Marquée", labels=("framed",)), Issue(7, "Sans label")]
    armed.boards.issue_groups.set("p", GroupIssues(id="framed", assignee="", labels=["framed"]))
    assert [x.issue.number for x in armed.cards.arming.issues("p", "framed").issues] == [12]
    assert armed.github_asked[-1][2] == ""
    assert refusal(lambda: armed.cards.create(Arm(board="p", group="framed", issue=7))).code == "NOT_IN_GROUP"
    assert armed.cards.create(Arm(board="p", group="framed", issue=12)).issue == "acme/produit#12"


def test_wire_keeps_what_gh_says_a_minute_and_arming_reads_it_anew(armed, tmp_path):
    count = tmp_path / "count"
    gh = tmp_path / "gh"
    gh.write_text(f'#!/bin/sh\necho x >> {count}\necho \'[{{"number": 1, "title": "Un"}}]\'\n')
    gh.chmod(0o755)
    settings = Settings(home=None, runtime=tmp_path / "r", env={"DEBUSSY_GH": str(gh)})
    cards = wire(
        armed.ledger,
        settings,
        armed.sessions,
        armed.assignments,
        armed.boards,
        cycle_for=armed.boards.cycles,
        post_of=post_of,
        confined=lambda thread: False,
    )
    calls = lambda: len(count.read_text().split())  # noqa: E731
    cards.arming.issues("p")
    cards.arming.issues("p")
    assert calls() == 1
    cards.create(Arm(board="p", issue=1))
    assert calls() == 2


LIVRE = """
[board]
name = "Livré"

[[types]]
id = "work"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"

[[repositories]]
id = "app"
repository = "acme/app"
default = true
"""


@pytest.mark.proves("469:C1")
def test_wire_reads_the_pull_requests_and_the_merges_with_the_gh_debussy_gh_names(armed, tmp_path):
    asked = tmp_path / "asked"
    gh = tmp_path / "gh"
    gh.write_text(f'#!/bin/sh\necho "$@" >> {asked}\necho "[]"\n')
    gh.chmod(0o755)
    armed.boards.issue_groups.set("p", GroupIssues(id="remises", kind="pulls", labels=["remise:backend"]))
    armed.define("livre", LIVRE)
    armed.remote("acme/app")
    armed.clone("livre")
    settings = Settings(home=None, runtime=tmp_path / "r", env={"DEBUSSY_GH": str(gh)})
    cards = wire(
        armed.ledger,
        settings,
        armed.sessions,
        armed.assignments,
        armed.boards,
        cycle_for=armed.boards.cycles,
        post_of=post_of,
        confined=lambda thread: False,
    )
    cards.arming.pulls("p", "remises")
    cards.reads.releases("livre")
    calls = asked.read_text().splitlines()
    assert any("pr list" in c and "--label" in c for c in calls)
    assert any("pr list" in c and "--state merged" in c for c in calls)


def test_an_issue_is_offered_as_github_told_it_with_the_statuses_of_its_projects(armed):
    armed.on_github["acme/produit"] = [
        Issue(12, "Le tableau", "u", "Une page.", "open", ("octocat",), "v5", ("ui",), "t", (IssueProject("Roadmap", "In progress"),)),
        Issue(7, "Une autre", projects=(IssueProject("Roadmap", "Todo"), IssueProject("Autre", "Todo"), IssueProject("Hors"))),
    ]
    found = armed.cards.arming.issues("p")
    first, second = (x.issue for x in found.issues)
    assert found.statuses == ["In progress", "Todo"]
    assert [(p.project, p.status) for p in first.projects] == [("Roadmap", "In progress")]
    assert (first.ref, first.body, first.assignees, first.milestone, first.labels, first.updated_at) == (
        "acme/produit#12",
        "Une page.",
        ["octocat"],
        "v5",
        ["ui"],
        "t",
    )
    assert (second.ref, second.url, second.state) == ("acme/produit#7", "", "open")


def test_wire_reads_github_with_the_gh_debussy_gh_names(armed, tmp_path):
    gh = tmp_path / "gh"
    gh.write_text('#!/bin/sh\necho \'[{"number": 1, "title": "Un"}]\'\n')
    gh.chmod(0o755)
    settings = Settings(home=None, runtime=tmp_path / "r", env={"DEBUSSY_GH": str(gh)})
    cards = wire(
        armed.ledger,
        settings,
        armed.sessions,
        armed.assignments,
        armed.boards,
        cycle_for=armed.boards.cycles,
        post_of=post_of,
        confined=lambda thread: False,
    )
    assert [x.issue.ref for x in cards.arming.issues("p").issues] == ["acme/produit#1"]


def test_an_issue_arms_a_card_on_its_board_with_its_title_and_text_and_the_card_keeps_it(armed):
    c = armed.cards.create(Arm(board="p", group="backlog", issue=12))
    assert (c.id, c.board, c.state, c.type, c.title, c.brief) == (1, "p", "framing", "idea", "Le tableau", "Une page qui liste les cartes.")
    assert (c.issue, c.issue_url, c.requester) == ("acme/produit#12", "https://github.com/acme/produit/issues/12", "director")
    d = armed.cards.get("1")
    assert d.card.issue == "acme/produit#12" and [(e.kind, e.text) for e in d.journal] == [("created", "Le tableau"), ("state", "framing")]
    assert armed.cards.list(board="p").cards[0].issue == "acme/produit#12"
    assert armed.cards.reads.on_board("p").columns[0].states[0].cards[0].card.issue_url.endswith("/issues/12")
    fix = armed.cards.create(Arm(board="p", issue=7, type="fix"), Caller("session", "id-0001"))
    assert (fix.type, fix.brief, fix.requester) == ("fix", "", "id-0001")


def test_an_issue_armed_in_a_director_s_name_is_born_his_and_a_session_may_not_name_one(armed):
    c = armed.cards.create(Arm(board="p", issue=12, director="boris"), director("alma"))
    assert armed.cards.get(str(c.id)).card.director == "boris"
    with pytest.raises(DomainError) as refused:
        armed.cards.create(Arm(board="p", issue=7, director="boris"), Caller("session", "id-0001"))
    assert refused.value.code == "DIRECTOR" and armed.cards.arming.issues("p").issues[1].card is None


def test_a_card_not_armed_keeps_no_issue(armed):
    c = armed.cards.create(NewCard(title="À la main", board="p"))
    assert (c.issue, c.issue_url) == ("", "")


APP_API = (
    PRODUIT
    + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n'
    + '[[repositories]]\nid = "api"\nrepository = "acme/api"\n'
)
ROUTE = Issue(3, "Une route", "https://github.com/acme/api/issues/3", "Elle sert l'app.", "open", ("octocat",))


def test_a_group_of_a_connected_repository_arms_a_card_of_that_repository(world):
    world.define("p", APP_API)
    world.boards.issue_groups.set("p", GroupIssues(id="back", assignee="", repository="api"))
    world.on_github["acme/api"] = [ROUTE]
    found = world.cards.arming.issues("p", "back")
    assert (found.repository, [i.issue.ref for i in found.issues]) == ("acme/api", ["acme/api#3"])
    assert world.github_asked[-1][0] == "acme/api"
    c = world.cards.create(Arm(board="p", group="back", issue=3))
    assert (c.issue, c.issue_url, c.title) == ("acme/api#3", "https://github.com/acme/api/issues/3", "Une route")
    assert world.cards.arming.issues("p", "back").issues[0].card == c.id


def test_a_group_without_a_repository_reads_the_default_one(world):
    world.define("p", APP_API)
    world.boards.issue_groups.set("p", GroupIssues(id="front", assignee=""))
    world.on_github["acme/app"] = [AUTRE]
    assert world.cards.arming.issues("p", "front").repository == "acme/app"
    assert world.cards.create(Arm(board="p", group="front", issue=7)).issue == "acme/app#7"


def test_a_group_whose_repository_left_the_file_arms_nothing(world):
    world.define("p", APP_API)
    world.boards.issue_groups.set("p", GroupIssues(id="back", assignee="", repository="api"))
    world.define("p", PRODUIT)  # no repository declared any more: the Product
    world.github_asked.clear()
    assert (refusal(lambda: world.cards.arming.issues("p", "back")).kind, world.github_asked) == (Kind.REFUSED, [])
    assert refusal(lambda: world.cards.create(Arm(board="p", group="back", issue=3))).kind is Kind.REFUSED
    assert world.cards.list(board="p").total == 0


def test_a_long_title_is_cut_to_one_line_and_an_empty_one_is_the_issues_reference(armed):
    armed.on_github["acme/produit"] = [Issue(3, "Un titre\nsur deux lignes " + "x" * 200), Issue(4, "")]
    long = armed.cards.create(Arm(board="p", issue=3)).title
    assert long.startswith("Un titre sur deux lignes x") and long.endswith("x…") and len(long) == TITLE_MAX
    assert armed.cards.create(Arm(board="p", issue=4)).title == "acme/produit#4"


def test_an_issue_arms_one_card_not_archived_at_most(armed):
    armed.cards.create(Arm(board="p", issue=12))
    e = refusal(lambda: armed.cards.create(Arm(board="p", group="v5", issue=12)))
    assert (e.kind, e.code, e.why) == (Kind.REFUSED, "ARMED", "l'issue acme/produit#12 a déjà sa carte : 1")
    armed.cards.set("1", Change.archived(reason="en double"), DIRECTOR)
    assert armed.cards.arming.issues("p").issues[0].card is None
    assert armed.cards.create(Arm(board="p", issue=12)).id == 2


def test_an_issue_the_group_does_not_offer_now_is_refused(armed):
    e = refusal(lambda: armed.cards.create(Arm(board="p", issue=99)))
    assert (e.kind, e.code) == (Kind.REFUSED, "NOT_IN_GROUP")
    assert (
        e.why
        == "l'issue #99 de acme/produit n'est pas dans le groupe « À cadrer » (ouvertes · assignées à vous (@me)) : fermée, réassignée ?"
    )
    assert armed.cards.list().total == 0


def test_arming_is_refused_on_a_board_without_that_group_unknown_or_when_github_refuses(armed):
    armed.add_board("bare", "todo")
    assert refusal(lambda: armed.cards.create(Arm(board="bare", issue=12))).code == "GROUP"
    assert refusal(lambda: armed.cards.create(Arm(board="p", group="nope", issue=12))).code == "GROUP"
    assert refusal(lambda: armed.cards.arming.issues("p", "nope")).kind == Kind.INVALID
    assert (refusal(lambda: armed.cards.create(Arm(board="zz", issue=12))).kind, refusal(lambda: armed.cards.arming.issues("zz")).code) == (
        Kind.NOT_FOUND,
        "UNKNOWN",
    )
    assert refusal(lambda: armed.cards.create(Arm(board="Pas un id", issue=12))).code == "ID"
    assert refusal(lambda: armed.cards.create(Arm(board="p", issue=12, type="nope"))).code == "TYPE"
    armed.github_down = "gh auth login"
    assert refusal(lambda: armed.cards.create(Arm(board="p", issue=12))).code == "GITHUB"
    assert armed.cards.list().total == 0


def test_an_arming_request_names_a_board_and_an_issue_number():
    with pytest.raises(ValidationError):
        Arm(board="", issue=12)
    with pytest.raises(ValidationError):
        Arm(board="p", issue=0)


def test_the_handler_of_an_armed_card_is_told_the_issue_it_comes_from(armed):
    armed.cards.create(Arm(board="p", issue=12))
    o = armed.cards.get("1").handler
    assert o is not None and o.role == HANDLER_ROLE
    first = armed.sessions.get(o.name).messages[0].body
    assert "## Ta carte : 1 « Le tableau »\nUne page qui liste les cartes.\n\nElle est armée depuis l'issue acme/produit#12" in first
    assert "Elle est armée depuis l'issue acme/produit#12 : https://github.com/acme/produit/issues/12." in first
    armed.cards.create(NewCard(title="À la main", board="p"))
    assert "armée depuis" not in armed.sessions.get("card-2").messages[0].body


def test_the_migration_that_brings_the_issue_keeps_every_card_armed_from_none(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V5)], migrate=True)
    old.db.execute("INSERT INTO cards (title, created_at, updated_at, requester_kind) VALUES ('Ancienne', 't', 't', 'director')")
    del old
    [c] = CardStore(open_ledger(path, migrate=True)).listed()
    assert (c.title, c.issue) == ("Ancienne", "")


ROUTINE = (
    PRODUIT
    + """
[[types]]
id = "pick"
handler = "arming-agent"

[[types]]
id = "auto"

[[states]]
id = "done"
end = "success"

[[routines]]
id = "relance"
label = "Relance"
every = "1h"
type = "pick"
title = "Armer une issue"
arms = { group = "framed", type = "auto" }

[[routines]]
id = "hygiene"
every = "1h"
type = "pick"
title = "Hygiène"
"""
)
MARQUEE = Issue(12, "Marquée", labels=("framed",))
SECONDE = Issue(8, "Seconde", labels=("framed",))


@pytest.fixture
def picking(world):
    world.define("r", ROUTINE)
    world.boards.issue_groups.set("r", GroupIssues(id="framed", assignee="", labels=["framed"]))
    world.boards.issue_groups.set("r", GroupIssues(id="backlog", assignee=""))
    world.on_github["acme/produit"] = [MARQUEE, SECONDE, AUTRE]
    world.at = "2026-11-10T10:00:00Z"
    return world


def routine_session(w, routine="relance"):
    """The card a routine opened, and the session that handles it."""
    card = w.cards.create(RoutineRun("r", routine)).id
    return card, Caller("session", w.cards.get(str(card)).handler.id)


def pick(w, caller, issue=12, why="La plus ancienne.", board="r", **kwargs):
    return w.cards.create(Arm(board=board, issue=issue, why=why, **kwargs), caller)


def test_a_routine_s_card_arms_an_issue_with_its_number_and_why_alone(picking):
    chooser, session = routine_session(picking)
    armed = pick(picking, session)
    assert (armed.issue, armed.type, armed.routine, armed.picked_by) == ("acme/produit#12", "auto", "relance", chooser)
    seen = picking.cards.get(str(armed.id))
    assert (seen.picked.card, seen.picked.routine, seen.picked.routine_label, seen.picked.why) == (
        chooser,
        "relance",
        "Relance",
        "La plus ancienne.",
    )
    assert seen.journal[0].actor == session.ref
    assert picking.cards.get(str(chooser)).picked is None


@pytest.mark.parametrize(
    ("routine", "asked"),
    [("hygiene", {}), ("relance", {"group": "backlog"}), ("relance", {"type": "idea"})],
    ids=["no-arms", "other-group", "other-type"],
)
def test_a_routine_s_card_arms_only_what_its_routine_says(picking, routine, asked):
    _, session = routine_session(picking, routine)
    e = refusal(lambda: pick(picking, session, **asked))
    assert (e.kind, e.code) == (Kind.REFUSED, "ROUTINE_ARMS")


def test_a_routine_s_card_arms_on_its_own_board_alone_and_takes_up_no_pull_request(picking):
    picking.define("p", PRODUIT)
    _, session = routine_session(picking)
    assert refusal(lambda: pick(picking, session, board="p")).code == "ROUTINE_ARMS"
    assert refusal(lambda: picking.cards.create(Pulled(board="r", pull="42"), session)).code == "ROUTINE_ARMS"


def test_a_routine_that_left_the_file_arms_nothing_more(picking):
    _, session = routine_session(picking)
    picking.define("r", ROUTINE.replace('id = "relance"', 'id = "autre"'))
    assert refusal(lambda: pick(picking, session)).code == "ROUTINE_ARMS"


@pytest.mark.parametrize("why", ["", "  ", "Une.\nDeux.", "x" * 4001], ids=["none", "blank", "two-lines", "too-long"])
def test_a_routine_s_card_says_why_in_one_line(picking, why):
    _, session = routine_session(picking)
    e = refusal(lambda: pick(picking, session, why=why))
    assert (e.kind, e.code) == (Kind.INVALID, "WHY")


def test_an_arming_refused_does_not_use_up_the_card_s_one_arming_and_a_second_one_is_refused(picking):
    _, session = routine_session(picking)
    assert refusal(lambda: pick(picking, session, issue=7)).code == "NOT_IN_GROUP"
    armed = pick(picking, session)
    e = refusal(lambda: pick(picking, session, issue=8))
    assert (e.kind, e.code) == (Kind.REFUSED, "ARMED_ONCE") and str(armed.id) in e.why
    picking.cards.set(str(armed.id), Change.archived())
    assert refusal(lambda: pick(picking, session, issue=8)).code == "ARMED_ONCE"


def test_an_issue_that_had_a_card_even_archived_is_refused_to_a_routine_and_not_to_the_director(picking):
    first = picking.cards.create(Arm(board="r", group="framed", issue=12))
    _, session = routine_session(picking)
    e = refusal(lambda: pick(picking, session))
    assert e.code == "ALREADY_CARDED" and str(first.id) in e.why
    picking.cards.set(str(first.id), Change.archived())
    assert refusal(lambda: pick(picking, session)).code == "ALREADY_CARDED"
    assert picking.cards.create(Arm(board="r", group="framed", issue=12)).issue == "acme/produit#12"


def test_an_ordinary_card_s_session_and_a_card_a_routine_armed_arm_freely(picking):
    _, session = routine_session(picking)
    armed = pick(picking, session)
    picking.define("r", ROUTINE.replace('id = "auto"', 'id = "auto"\nhandler = "card-handler"'))
    picking.cards.tell(str(armed.id), "Au travail.")
    child = Caller("session", picking.cards.get(str(armed.id)).handler.id)
    free = picking.cards.create(Arm(board="r", group="backlog", issue=8, type="idea"), child)
    assert (free.picked_by, free.routine) == (0, "")


def test_the_issues_of_a_group_say_the_past_card_of_each_and_how_many_a_routine_may_still_take(picking):
    old = picking.cards.create(Arm(board="r", group="framed", issue=12)).id
    picking.cards.set(str(old), Change.archived())
    found = picking.cards.arming.issues("r", "framed")
    assert [(x.issue.number, x.card, x.past) for x in found.issues] == [(12, None, old), (8, None, None)]
    assert found.left == 1


def test_a_sub_card_of_a_routine_s_card_arms_under_the_same_rule_and_the_same_one_arming(picking):
    picking.define("r", ROUTINE.replace('id = "auto"', 'id = "auto"\nhandler = "card-handler"'))
    chooser, session = routine_session(picking)
    piece = picking.cards.create(NewCard(title="Un morceau", board="r", type="auto", parent=chooser), session).id
    picking.cards.tell(str(piece), "Au travail.")
    sub = Caller("session", picking.cards.get(str(piece)).handler.id)
    assert refusal(lambda: pick(picking, sub, group="backlog")).code == "ROUTINE_ARMS"
    assert pick(picking, sub).picked_by == chooser
    assert refusal(lambda: pick(picking, session, issue=8)).code == "ARMED_ONCE"
