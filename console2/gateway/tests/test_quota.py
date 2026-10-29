"""T3 : Snapshot.quota (QuotaView) : le cache de la v1 (runtime/usage.json) et le compte local, jamais d'actualisation ni de secret.
`claude auth status` est remplacé (conftest `account`) : aucun test ne lance le vrai."""
import json

from conftest import ACCOUNT, HOME, write_usage

from guildery_gateway import quota as quota_mod


def snap(client):
    return client.get("/api/state").json()


def test_windows_probe_and_account_from_the_cache(client):
    write_usage(five=12.5, seven=40.0, fetched_minutes_ago=3)
    q = snap(client)["quota"]
    assert q["fiveHour"]["percent"] == 12.5 and q["sevenDay"]["percent"] == 40.0
    assert q["fiveHour"]["resetsAt"].endswith("Z") and q["sevenDay"]["resetsAt"].endswith("Z")
    assert q["probedAt"].endswith("Z") and "error" not in q and "limit" not in q and "mismatch" not in q
    assert q["account"] == {"known": True, "loggedIn": True, "email": "j***@example.org", "organization": "j***@example.org's Organization", "subscription": "max"}


def test_without_usage_cache_the_windows_are_absent_with_a_reason(client):
    q = snap(client)["quota"]
    assert q["account"]["known"] and "fiveHour" not in q and "sevenDay" not in q and "probedAt" not in q
    assert "aucune mesure" in q["error"]


def test_a_window_reset_since_the_probe_is_not_shown(client):
    write_usage(five=96.0, seven=40.0, five_in_min=-30)   # la fenêtre de 5 h s'est réinitialisée depuis la sonde
    q = snap(client)["quota"]
    assert "fiveHour" not in q and q["sevenDay"]["percent"] == 40.0 and "périmée" in q["error"]


def test_a_window_without_reset_date_has_not_started(client):
    write_usage(seven=10.0)
    p = HOME / "runtime/usage.json"
    d = json.loads(p.read_text())
    d["five_hour"] = {"utilization": 0.0, "resets_at": None}
    p.write_text(json.dumps(d))
    q = snap(client)["quota"]
    assert "fiveHour" not in q and q["sevenDay"]["percent"] == 10.0 and "error" not in q


def test_a_locked_window_gives_the_limit(client):
    write_usage(seven=100.0)
    p = HOME / "runtime/usage.json"
    d = json.loads(p.read_text())
    d["seven_day"]["locked_reason"] = "limite hebdomadaire atteinte"
    p.write_text(json.dumps(d))
    q = snap(client)["quota"]
    assert q["limit"]["message"] == "limite hebdomadaire atteinte" and q["limit"]["resetsAt"] == q["sevenDay"]["resetsAt"]


def test_no_measure_and_no_account_means_no_quota_at_all(client, account):
    account["value"] = {"error": "claude auth status --json indisponible"}
    assert "quota" not in snap(client)


def test_unknown_account_with_a_measure(client, account):
    account["value"] = {"error": "claude auth status --json indisponible"}
    write_usage()
    q = snap(client)["quota"]
    assert q["account"] == {"known": False, "reason": "claude auth status --json indisponible"} and q["fiveHour"]["percent"] == 12.5


def test_logged_out_account(client, account):
    account["value"] = {"loggedIn": False, "subscriptionType": None, "orgName": None, "email": None}
    write_usage()
    assert snap(client)["quota"]["account"] == {"known": True, "loggedIn": False}


def test_the_email_is_masked_everywhere_by_default(client):
    write_usage()
    text = json.dumps(snap(client))
    assert "jean.dupont" not in text and "j***@example.org" in text
    assert quota_mod.mask_email("jc.bianic@gmail.com") == "j***@gmail.com"
    assert quota_mod.mask_email("Organisation de a.b@c.d.fr et x@y.io") == "Organisation de a***@c.d.fr et x***@y.io"


def test_the_switch_shows_the_email(client, monkeypatch):
    write_usage()
    monkeypatch.setattr(quota_mod, "SHOW_EMAIL", True)
    assert snap(client)["quota"]["account"]["email"] == "jean.dupont@example.org"


def test_nothing_secret_goes_in_the_snapshot(client, account):
    write_usage()
    account["value"] = {**ACCOUNT, "orgId": "08cdadef-0000-0000-0000-000000000000", "accessToken": "sk-ant-oat01-SECRET", "authMethod": "claude.ai",
                        "configDirectory": "/home/x/.claude", "loginUrl": "https://claude.ai/oauth/authorize?code=SECRET"}
    text = json.dumps(snap(client)) + json.dumps(client.get("/api/sessions").json())
    for banned in ("SECRET", "sk-ant", "orgId", "08cdadef", "oauth", "https://", ".claude", "token", "Token"):
        assert banned not in text, banned


def test_reading_the_quota_never_writes_or_refreshes(client):
    write_usage()
    p = HOME / "runtime/usage.json"
    before = (p.read_bytes(), p.stat().st_mtime_ns)
    snap(client)
    assert (p.read_bytes(), p.stat().st_mtime_ns) == before


def test_the_account_is_cached(client, account, monkeypatch):
    calls = []
    monkeypatch.setattr(quota_mod, "fetch_account", lambda: calls.append(1) or ACCOUNT)
    quota_mod.forget()
    write_usage()
    snap(client)
    snap(client)
    assert calls == [1]


def test_quota_follows_the_contract_shape(client):
    write_usage()
    q = snap(client)["quota"]
    assert set(q) <= {"account", "fiveHour", "sevenDay", "probedAt", "error", "mismatch", "limit"}
    assert set(q["account"]) <= {"known", "loggedIn", "email", "organization", "subscription", "reason"}
    assert set(q["fiveHour"]) <= {"percent", "resetsAt"}


def test_rev_moves_when_the_quota_moves(client):
    write_usage(five=10.0)
    a = snap(client)
    write_usage(five=11.0)
    b = snap(client)
    assert b["rev"] == a["rev"] + 1


def test_fetch_account_keeps_four_fields_and_runs_the_cli_through_the_v1(monkeypatch):
    from guildery_gateway import v1
    seen = []
    out = json.dumps({"loggedIn": True, "authMethod": "claude.ai", "orgId": "x", "orgName": "O", "email": "a@b.fr", "subscriptionType": "pro", "token": "t"})
    monkeypatch.setattr(v1.load(), "conn_run", lambda args, timeout: (seen.append(args), (0, out, ""))[1])
    assert quota_mod.fetch_account_cli() == {"loggedIn": True, "subscriptionType": "pro", "orgName": "O", "email": "a@b.fr"}
    assert seen == [["claude", "auth", "status", "--json"]]   # status : ni login, ni logout


def test_fetch_account_errors_carry_no_cli_output(monkeypatch):
    from guildery_gateway import v1
    for rc, out, err in ((1, "token=SECRET", "boom SECRET"), (0, "pas du json SECRET", ""), (0, '{"x": 1}', "")):
        monkeypatch.setattr(v1.load(), "conn_run", lambda args, timeout, r=(rc, out, err): r)
        got = quota_mod.fetch_account_cli()
        assert list(got) == ["error"] and "SECRET" not in got["error"]
