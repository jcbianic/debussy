"""`debussy account …` through typer, on a played Claude Code (`world.claude`): each verb parses, calls `Accounts`, prints; refusals
become exit codes."""

import json

from debussy.session import RateWindowView, Start, Tell

MARIE = {"loggedIn": True, "authMethod": "claude.ai", "email": "marie@example.org", "subscriptionType": "pro"}


def test_show_says_who_is_logged_in_and_its_json(cli):
    r = cli("account", "show")
    assert r.exit_code == 0 and r.output.splitlines() == [
        "logged in jean.dupont@example.org",
        "organization Atelier Dupont",
        "plan max",
        "method claude.ai (firstParty)",
    ]
    j = json.loads(cli("account", "show", "--json").output)
    assert j["logged_in"] is True and j["plan"] == "max" and j["login"] is None


def test_show_logged_out_and_a_login_under_way(world, cli):
    world.claude(account={"loggedIn": False, "authMethod": "none", "loginExpiresAt": "2026-12-01"})
    world.accounts.login()
    r = cli("account", "show")
    assert r.output.splitlines() == [
        "logged out",
        "method none",
        "login under way https://claude.example/oauth/authorize?state=x",
    ]


def test_show_is_1_when_claude_does_not_answer(world, cli):
    world.claude(broken=True)
    r = cli("account", "show")
    assert r.exit_code == 1 and "CLAUDE" in r.output


def test_login_prints_the_address_then_takes_the_code(world, cli):
    world.claude(account={"loggedIn": False}, next={**MARIE, "loginExpiresAt": "2027-01-01T00:00:00Z"})
    r = cli("account", "login", input="bon\n", tty=True)
    assert r.exit_code == 0, r.output
    assert "https://claude.example/oauth/authorize?state=x" in r.output
    assert r.output.rstrip().endswith(
        "logged in marie@example.org\norganization -\nplan pro\nmethod claude.ai (-)\nexpires 2027-01-01T00:00:00Z"
    )


def test_login_with_a_refused_code_is_2(cli):
    r = cli("account", "login", input="mauvais\n", tty=True)
    assert r.exit_code == 2 and "CODE" in r.output


def test_login_without_a_terminal_is_2_and_starts_nothing(world, cli):
    r = cli("account", "login", tty=False)
    assert r.exit_code == 2 and "NO_TERMINAL" in r.output and world.accounts.show().login is None


def test_login_from_a_session_is_3(world, cli):
    sid = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).session
    r = cli("account", "login", env={"DEBUSSY_SESSION_ID": sid}, tty=True)
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output


def test_logout_and_its_refusal_while_a_session_runs(world, cli):
    world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=".")))
    r = cli("account", "logout")
    assert r.exit_code == 3 and "RUNNING" in r.output
    world.sessions.stop("alpha")
    r = cli("account", "logout")
    assert r.exit_code == 0 and r.output.splitlines() == ["logged out", "method none"]


WEEK = {"status": "allowed_warning", "rateLimitType": "seven_day", "utilization": 0.76, "resetsAt": 1794236400}


def test_quota_has_the_probe_read_it_when_never_read(world, cli):
    world.claude(quota=WEEK)
    r = cli("account", "quota")
    assert (
        r.exit_code == 0 and r.output.splitlines()[0] == "seven_day 76% warn (allowed_warning) target 83% below resets 2026-11-09T15:00:00Z"
    )
    assert r.output.splitlines()[1:3] == ["level warn", "read 2026-11-08T10:00:02Z by the probe"]
    assert json.loads(cli("account", "quota", "--json").output)["reading"]["source"] == "probe"


def test_quota_from_a_run_never_read_and_a_failed_probe(world, cli):
    world.claude(probe_fails=True)
    r = cli("account", "quota")
    assert r.output.splitlines()[0].startswith("quota - (never read") and "probe failed" in r.output
    run = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    world.agent.rate_limits(run, RateWindowView(kind="five_hour", used=0.5, resets_at="2026-11-08T09:00:00Z", status="allowed"))
    world.sessions.sweep()
    r = cli("account", "quota", "--fresh")
    # its reset was already past when the run read it: no "reset since" (ADR 0094's guard), the reading stands
    assert "five_hour 50% ok (allowed) target 100% below resets 2026-11-08T09:00:00Z" in r.output and "by the session alpha" in r.output


def test_quota_history_prints_each_window_s_points(world, cli):
    assert cli("account", "quota-history").output == "24h: no reading kept yet\n"
    run = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    world.agent.rate_limits(run, RateWindowView(kind="five_hour", used=0.5, resets_at="2026-11-08T12:00:00Z", status="allowed"))
    world.debussy.sweep()  # Session reads the run in this pass, the account's, which comes first, keeps its reading in the next
    world.debussy.sweep()
    r = cli("account", "quota-history", "--period", "7d")
    lines = r.output.splitlines()
    assert r.exit_code == 0 and lines[0].startswith("7d: a point per 30 min at most, since 2026-11-08T10:")
    assert lines[1] == "five_hour" and lines[2].startswith("  2026-11-08T10:") and lines[2].endswith(" 50%")
    assert json.loads(cli("account", "quota-history", "--json").output)["series"][0]["kind"] == "five_hour"
    assert cli("account", "quota-history", "--period", "1y").exit_code == 2


def test_expect_an_account_then_warned_when_another_is_logged_in(world, cli):
    r = cli("account", "expect", "--email", "jean.dupont@example.org")
    assert r.exit_code == 0 and r.output.splitlines()[-1] == "expected jean.dupont@example.org"
    world.claude(account=MARIE)
    r = cli("account", "show")
    assert r.output.splitlines()[-1].startswith("expected jean.dupont@example.org, but Claude Code was seen logged in to marie@example.org")
    assert "but Claude Code was seen logged in to marie@example.org" in cli("account", "quota").output
    r = cli("account", "expect", "--none")
    assert r.exit_code == 0 and "expected" not in r.output


def test_expect_needs_one_option_and_an_email(cli):
    for args in ([], ["--email", "a@b.c", "--none"]):
        r = cli("account", "expect", *args)
        assert r.exit_code == 2 and "EXPECT" in r.output
    r = cli("account", "expect", "--email", "jean")
    assert r.exit_code == 2 and "EMAIL" in r.output


def test_expect_from_a_session_is_3(world, cli):
    sid = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).session
    r = cli("account", "expect", "--none", env={"DEBUSSY_SESSION_ID": sid})
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output


def test_pace_shows_the_setting_then_sets_it(cli):
    r = cli("account", "pace")
    assert r.exit_code == 0 and r.output.splitlines() == ["pacing burn seven_day"]
    r = cli("account", "pace", "--mode", "target", "--kind", "five_hour")
    assert r.exit_code == 0 and r.output.splitlines() == ["pacing target five_hour"]
    r = cli("account", "pace", "--mode", "burn")  # the window stays
    assert r.exit_code == 0 and r.output.splitlines() == ["pacing burn five_hour"]
    assert "pacing burn five_hour" in cli("account", "quota").output.splitlines()


def test_pace_with_an_unknown_value_is_2(cli):
    r = cli("account", "pace", "--mode", "sprint")
    assert r.exit_code == 2 and "PACING" in r.output


def test_pace_from_a_session_is_3(world, cli):
    sid = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).session
    r = cli("account", "pace", "--mode", "target", env={"DEBUSSY_SESSION_ID": sid})
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output


NOTION = 'url = "https://mcp.notion.com/mcp"\n'
REDIRECT = "http://localhost:3118/callback?code=abc"


def test_login_mcp_prints_the_address_then_takes_the_redirect_url(world, cli):
    (world.folder.parent / "mcp.toml").write_text(f"[notion]\n{NOTION}")
    r = cli("account", "login", "--mcp", "notion", input=f"{REDIRECT}\n", tty=True)
    assert r.exit_code == 0, r.output
    assert "https://mcp.example/authorize?state=x" in r.output and "notion: logged in" in r.output
    assert world.accounts.show().login is None


def test_login_mcp_of_a_connector_of_the_account_waits_for_enter(world, cli):
    r = cli("account", "login", "--mcp", "claude.ai Gmail", input="\n", tty=True)
    assert r.exit_code == 0, r.output
    assert "https://claude.ai/api/organizations/" in r.output


def test_login_mcp_of_a_command_server_is_2_and_of_an_unknown_one_1(world, cli):
    (world.folder.parent / "mcp.toml").write_text('[notes]\ncommand = "notes-server"\n')
    assert cli("account", "login", "--mcp", "notes", tty=True).exit_code == 2
    assert cli("account", "login", "--mcp", "nope", tty=True).exit_code == 1


def test_login_mcp_without_a_terminal_is_2_and_from_a_session_is_3(world, cli):
    (world.folder.parent / "mcp.toml").write_text(f"[notion]\n{NOTION}")
    assert cli("account", "login", "--mcp", "notion", tty=False).exit_code == 2
    sid = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).session
    assert cli("account", "login", "--mcp", "notion", env={"DEBUSSY_SESSION_ID": sid}, tty=True).exit_code == 3


def test_login_mcp_does_not_go_with_key_or_harness(world, cli):
    r = cli("account", "login", "--mcp", "notion", "--key", tty=True)
    assert r.exit_code == 2 and "MCP" in r.output and world.claude_said().get("mcp_calls") is None
