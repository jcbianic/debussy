"""`debussy plan …` through typer, on the in-memory bricks: an idea typed in, sorted, dropped or merged, and each refusal's exit code."""

import json

from conftest import write_agent
from debussy.session import Start, Tell


def idea(cli, title="Un tri des idées", *more):
    r = cli("plan", "idea", "--title", title, "--brief", "Pour ne pas les perdre", *more)
    assert r.exit_code == 0, r.output
    return r


def test_an_idea_is_typed_in_raw_and_shown_in_the_list_to_triage(world, cli):
    r = idea(cli)
    assert r.output.strip() == "idea 1 « Un tri des idées »"
    shown = cli("plan", "show")
    assert shown.exit_code == 0
    assert shown.output.splitlines() == ["to triage (1)", "  1  raw  Un tri des idées"]
    assert json.loads(cli("plan", "idea", "--title", "Autre", "--json").output)["key"] == "intake:2"
    assert world.cards.list().cards == []  # no card is born


def test_an_idea_without_a_title_is_invalid(world, cli):
    assert cli("plan", "idea", "--title", " ").exit_code == 2


def test_triage_puts_an_idea_ready_or_unclear_and_ready_needs_a_board_a_type_and_a_brief(world, cli):
    idea(cli)
    assert cli("plan", "triage", "--id", "1", "--to", "ready", "--board", "self").exit_code == 2  # no type
    ok = cli("plan", "triage", "--id", "1", "--to", "ready", "--board", "self", "--type", "feature")
    assert ok.exit_code == 0 and ok.output.strip() == "1 is ready"
    assert cli("plan", "show").output.splitlines() == ["to triage (0)"]
    assert cli("plan", "triage", "--id", "1", "--to", "unclear").exit_code == 0
    assert cli("plan", "triage", "--id", "1", "--to", "dropped").exit_code == 2  # a word of triage, not a decision


def test_drop_needs_a_reason_and_merge_is_refused_into_itself_or_a_dropped_idea(world, cli):
    idea(cli), idea(cli, "B"), idea(cli, "C")
    assert cli("plan", "drop", "--id", "1", "--reason", " ").exit_code == 2
    assert cli("plan", "drop", "--id", "2", "--reason", "en double").output.strip() == "2 dropped"
    assert cli("plan", "merge", "--id", "1", "--into", "1").exit_code == 2
    assert cli("plan", "merge", "--id", "1", "--into", "2").exit_code == 3
    assert cli("plan", "merge", "--id", "1", "--into", "3").output.strip() == "1 merged into 3"
    assert cli("plan", "drop", "--id", "9", "--reason", "x").exit_code == 1


def test_a_session_signs_what_it_types_in(world, cli):
    idea(cli)
    assert json.loads(cli("plan", "show", "--json").output)["triage"][0]["created_by"] == "director"


def test_issues_are_listed_taken_and_an_intake_is_placed_in_a_horizon(world, cli):
    from debussy.board import GroupIssues
    from debussy.git import Issue

    world.define("p", '[board]\nname = "Produit"\n\n[[types]]\nid = "idea"\n\n[[states]]\nid = "framing"\n')
    world.boards.group("p", GroupIssues(id="backlog"))
    world.on_github["acme/produit"] = [Issue(12, "Le tableau", "https://x/12")]
    assert cli("plan", "issues").output.splitlines() == ["issues (1)", "  acme/produit#12  p/backlog  Le tableau"]
    assert world.fresh_asked == []
    cli("plan", "issues", "--fresh")
    assert world.fresh_asked == ["acme/produit"]
    taken = cli("plan", "take", "--board", "p", "--group", "backlog", "--number", "12")
    assert taken.exit_code == 0 and taken.output.strip() == "issue 1 « Le tableau »"
    assert cli("plan", "issues").output.splitlines() == ["issues (0)"]
    assert cli("plan", "place", "--id", "1", "--horizon", "next").output.strip() == "1 placed in next"
    assert cli("plan", "place", "--id", "1", "--horizon", "never").exit_code == 2
    world.github_down = "gh auth login"
    assert "gh auth login" in cli("plan", "issues").output


def test_arm_makes_a_card_of_a_ready_intake_once_and_a_raw_one_is_refused(world, cli):
    world.define("p", '[board]\nname = "Produit"\n\n[[types]]\nid = "idea"\n\n[[states]]\nid = "framing"\n')
    idea(cli), idea(cli, "B")
    assert cli("plan", "arm", "--id", "1").exit_code == 3  # still raw
    assert cli("plan", "triage", "--id", "1", "--to", "ready", "--board", "p", "--type", "idea").exit_code == 0
    done = cli("plan", "arm", "--id", "1")
    assert done.exit_code == 0 and done.output.strip() == "1 armed: card 1 « Un tri des idées » on p"
    assert [c.title for c in world.cards.list().cards] == ["Un tri des idées"]
    assert cli("plan", "arm", "--id", "1").exit_code == 3  # armed already
    assert cli("plan", "arm", "--id", "9").exit_code == 1
    assert json.loads(cli("plan", "show", "--json").output)["columns"][0]["tiles"][0]["intake"]["card"] == 1


def test_a_feature_is_added_and_an_intake_attached_to_it_and_each_refusal_has_its_exit_code(world, cli):
    idea(cli)
    made = cli("plan", "feature", "add", "--title", "Un tri", "--destination", "Les idées ne se perdent plus")
    assert made.exit_code == 0 and made.output.strip() == "feature 1 « Un tri »"
    assert json.loads(cli("plan", "feature", "add", "--title", "B", "--json").output)["key"] == "feature:2"
    assert cli("plan", "feature", "add", "--title", " ").exit_code == 2
    ok = cli("plan", "attach", "--id", "1", "--feature", "1")
    assert ok.exit_code == 0 and ok.output.strip() == "1 attached to feature 1"
    assert cli("plan", "attach", "--id", "1", "--feature", "9").exit_code == 1  # unknown feature


def test_an_intake_is_blocked_by_others_and_a_cycle_or_an_armed_intake_is_refused(world, cli):
    idea(cli), idea(cli, "B"), idea(cli, "C")
    ok = cli("plan", "block", "--id", "1", "--by", "2", "--by", "3")
    assert ok.exit_code == 0 and ok.output.strip() == "1 blocked by 2, 3"
    assert cli("plan", "block", "--id", "2", "--by", "1").exit_code == 3  # a cycle: refused
    assert cli("plan", "block", "--id", "1", "--by", "1").exit_code == 2
    assert cli("plan", "block", "--id", "1", "--by", "9").exit_code == 1
    cleared = cli("plan", "block", "--id", "1")  # no --by: blocked by nothing
    assert cleared.exit_code == 0 and cleared.output.strip() == "1 blocked by nothing"


def test_a_release_is_added_a_feature_filed_in_it_and_only_the_director_delivers_it(world, cli, spawn):
    cli("plan", "feature", "add", "--title", "Un tri")
    made = cli("plan", "release", "add", "--name", "1.0", "--date", "2027-03-01")
    assert made.exit_code == 0 and made.output.strip() == "release 1 « 1.0 »"
    assert json.loads(cli("plan", "release", "add", "--name", "2.0", "--json").output)["key"] == "release:2"
    assert cli("plan", "release", "add", "--name", "x", "--date", "bientôt").exit_code == 2
    ok = cli("plan", "release", "attach", "--feature", "1", "--release", "1")
    assert ok.exit_code == 0 and ok.output.strip() == "feature 1 filed in release 1"
    assert cli("plan", "release", "attach", "--feature", "1", "--release", "9").exit_code == 1
    sid = spawn().session
    assert cli("plan", "release", "deliver", "--id", "1", env={"DEBUSSY_SESSION_ID": sid}).exit_code == 3
    done = cli("plan", "release", "deliver", "--id", "1")
    assert done.exit_code == 0 and done.output.strip() == "release 1 delivered"
    assert cli("plan", "release", "deliver", "--id", "1").exit_code == 3
    assert cli("plan", "release", "attach", "--feature", "1", "--release", "2").exit_code == 3  # frozen


def team(world, *ids):
    folder = world.folder.parent / "agents"
    for id in ("satie", "ravel"):
        write_agent(folder, id, persona=f'name = "{id.title()}"\n')
    file = world.folder.parent / "plans" / "plan.toml"
    file.parent.mkdir(exist_ok=True)
    file.write_text("recruits = [" + ", ".join(f'"{i}"' for i in ids) + "]\n")
    world.plans.sync()


def test_346_c4_talk_answers_for_a_recruit_and_an_agent_outside_the_team_exits_3(world, cli):
    team(world, "satie")
    said = cli("plan", "talk", "--agent", "satie", "Où", "en", "est", "le", "plan", "?")
    assert said.exit_code == 0 and said.output.startswith("started talk-plan-satie")
    assert json.loads(cli("plan", "talk", "--agent", "satie", "Encore", "--json").output)["name"] == "talk-plan-satie"
    out = cli("plan", "talk", "--agent", "ravel", "x")
    assert out.exit_code == 3 and "NOT_RECRUIT" in out.output
    assert cli("plan", "talk", "x").exit_code == 2  # no --agent


def test_346_c5_a_session_cannot_arm_but_sorts(world, cli):
    world.define("p", '[board]\nname = "Produit"\n\n[[types]]\nid = "idea"\n\n[[states]]\nid = "framing"\n')
    idea(cli)
    me = world.sessions.tell(Tell(name="satie-talk", text="x", start=Start())).session
    sorted_ = cli("plan", "triage", "--id", "1", "--to", "ready", "--board", "p", "--type", "idea", env={"DEBUSSY_SESSION_ID": me})
    assert sorted_.exit_code == 0
    armed = cli("plan", "arm", "--id", "1", env={"DEBUSSY_SESSION_ID": me})
    assert armed.exit_code == 3 and "DIRECTOR" in armed.output
    assert world.cards.list().cards == []
    assert cli("plan", "arm", "--id", "1").exit_code == 0  # the Director's


def test_address_names_the_director_an_intake_is_born_for_and_an_unknown_login_is_invalid(world, cli):
    from debussy.kernel.director import Login

    world.logins = [Login("boris", "Boris", "active", False)]
    idea(cli)
    assert cli("plan", "address", "--id", "1", "--director", "boris").output.strip() == "1 addressed to boris"
    assert json.loads(cli("plan", "show", "--json").output)["triage"][0]["addressee"] == "boris"
    assert cli("plan", "address", "--id", "1", "--director", "nobody").exit_code == 2
    assert cli("plan", "address", "--id", "1").output.strip() == "1 addressed to nobody"
    assert cli("plan", "address", "--id", "9", "--director", "boris").exit_code == 1
