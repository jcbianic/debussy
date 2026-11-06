"""F3 : les interrupteurs (pause, orchestre, Discord, Répétitions, auto-amélioration, wake, budget ; relecture du quota : bin/usage ; de GitHub : l'acte /api/refresh
de la v1) sur l'état factice, par le contrat : la traduction (champs refusés en 400 avec leur nom, gestes déjà faits et arrêts en 409, doublons de 30 s, 503), le câblage des services
(`Switches`, `Budget`, le tick par le port `Host`) et la lecture GET /api/switches. Ce que les gestes font (la pause qui lève l'arrêt dur, le worker des Répétitions, le courrier du
drive, les règles du budget) est testé à l'interface des services : tests/guildery/test_switches.py, test_budget.py, test_budget_order.py. Jamais le vivant : aucun tick, aucun bin/usage."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from conftest import HOME, put
from test_commands import gw, post, restore, signed_in, tree  # noqa: F401

from guildery.repository.host_fake import FakeHost

from guildery_gateway import release_cmd_switch as sw
from guildery_gateway import releases as rel
from guildery_gateway import switches

OP = HOME / "operating"
PAUSE, NO_BUILD, NO_VERIFY, DISCORD_OFF, NO_IMPROVE, BUDGET, RELEASE_OFF = (OP / n for n in ("PAUSE", "NO_BUILD", "NO_VERIFY", "DISCORD_OFF", "NO_IMPROVE", "budget.json", "RELEASE_OFF"))
HARDSTOP = HOME / "runtime/quota.hardstop"
FLAGS = {"pause": "operating/PAUSE", "build": "operating/NO_BUILD", "verify": "operating/NO_VERIFY"}


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    sw._recent.clear()
    calls = {"quota": 0, "gh": 0}
    monkeypatch.setattr(sw, "HOST", FakeHost())
    monkeypatch.setattr(sw, "_usage_refresh", lambda: calls.__setitem__("quota", calls["quota"] + 1))
    monkeypatch.setattr(sw, "_gh_refresh", lambda: calls.__setitem__("gh", calls["gh"] + 1))
    yield calls
    sw._recent.clear()
    for p in (PAUSE, NO_BUILD, NO_VERIFY, DISCORD_OFF, OP / "REMOTE_HOLD", HARDSTOP, BUDGET, NO_IMPROVE, HOME / "runtime/console-gh.json", *(HOME / "runtime/mailboxes/governor").glob("*-drive.md")):
        p.unlink(missing_ok=True)
    for p in RELEASE_OFF.glob("*") if RELEASE_OFF.exists() else []:
        p.unlink()
    rel.forget()


def cmd(kind, **kw):
    return post(gw(), {"kind": kind, **kw})


def state():
    return {s["name"]: s["enabled"] for s in switches.view().dump()["switches"]}


def test_the_commands_are_served_and_announced():
    from guildery_gateway import release_commands as rc
    for k in switches.SWITCH_KINDS:
        assert k in rc.HANDLERS and k in rel.listing().dump()["commands"]
    assert switches.view().dump()["commands"] == list(switches.SWITCH_KINDS)


def test_a_fresh_state_has_everything_running():
    v = switches.view().dump()
    assert state() == {"pause": True, "build": True, "discord": True, "verify": True}
    assert v["hardstop"] == {"on": False} and v["lines"] == [{"line": "improve", "label": "Auto-amélioration", "enabled": True}] and "budget" not in v


@pytest.mark.parametrize("name", ["pause", "build", "discord", "verify"])
def test_a_switch_is_cut_and_restored_like_the_v1_page_does(name):
    flag = OP / {"pause": "PAUSE", "build": "NO_BUILD", "discord": "DISCORD_OFF", "verify": "NO_VERIFY"}[name]
    r = cmd("switch-set", name=name, enabled=False)
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == name, r.json()
    assert flag.exists() and "by Director via console" in flag.read_text() and state()[name] is False
    got = [s for s in switches.view().dump()["switches"] if s["name"] == name][0]
    assert got["since"] and "Director" in got["text"]
    assert cmd("switch-set", name=name, enabled=False).status_code == 409   # déjà coupé
    r = cmd("switch-set", name=name, enabled=True)
    assert r.status_code == 200 and not flag.exists() and state()[name] is True
    assert cmd("switch-set", name=name, enabled=True).status_code == 409    # déjà en marche


def test_the_vpn_is_cut_and_reopened_by_switch_set_without_joining_the_switches_page():
    hold = OP / "REMOTE_HOLD"
    r = cmd("switch-set", name="vpn", enabled=False)
    assert r.status_code == 200 and r.json()["task"] == "vpn", r.json()
    assert hold.exists() and "via console" in hold.read_text()
    assert cmd("switch-set", name="vpn", enabled=False).status_code == 409   # déjà coupé
    assert [s["name"] for s in switches.view().dump()["switches"]] == ["pause", "build", "discord", "verify"]
    assert cmd("switch-set", name="vpn", enabled=True).status_code == 200 and not hold.exists()
    assert cmd("switch-set", name="vpn", enabled=True).status_code == 409    # déjà ouvert


@pytest.mark.parametrize("raw,field", [
    ({"name": "improve", "enabled": False}, "name"), ({"name": "pause"}, "enabled"), ({"name": "pause", "enabled": "no"}, "enabled"),
    ({"name": "pause", "enabled": False, "reason": "x"}, "reason"), ({"enabled": False}, "name"),
])
def test_invalid_switch_commands_are_refused_without_writing(raw, field):
    before = tree()
    r = cmd("switch-set", **raw)
    assert r.status_code == 400 and r.json()["error"]["field"] == field and tree() == before


def test_wake_wakes_the_tick_through_the_host_and_a_double_click_is_a_duplicate():
    before = set(tree())
    r = cmd("wake")
    assert r.status_code == 200 and r.json()["task"] == "wake" and sw.HOST.calls == [("start", "guildery-tick.service")]
    [new] = set(tree()) - before
    assert new.endswith("-drive.md")   # le courrier du drive (son contenu : tests/guildery/test_switches.py)
    assert cmd("wake").status_code == 409 and len(sw.HOST.calls) == 1   # doublon de 30 s


def test_wake_is_refused_while_halted_and_writes_nothing():
    assert cmd("switch-set", name="pause", enabled=False).status_code == 200
    before = tree()
    r = cmd("wake")
    assert r.status_code == 409 and "à l'arrêt" in r.json()["error"]["message"] and tree() == before and sw.HOST.calls == []


def test_the_rereads_are_done_once_per_window(fresh):
    assert cmd("quota-reread").status_code == 200 and fresh["quota"] == 1
    assert cmd("quota-reread").status_code == 409 and fresh["quota"] == 1
    assert cmd("gh-refresh").status_code == 200 and fresh["gh"] == 1
    assert cmd("gh-refresh").status_code == 409 and fresh["gh"] == 1
    assert cmd("gh-refresh", x=1).status_code == 400


def test_a_failing_quota_read_is_unavailable(monkeypatch):
    def boom():
        raise OSError("réseau coupé")
    monkeypatch.setattr(sw, "_usage_refresh", boom)
    r = cmd("quota-reread")
    assert r.status_code == 503 and r.json()["error"]["code"] == "unavailable"


def test_a_failing_bin_usage_is_a_refusal_with_its_message(monkeypatch):
    def failed():
        raise ValueError("bin/usage : pas de jeton")
    monkeypatch.setattr(sw, "_usage_refresh", failed)
    r = cmd("quota-reread")
    assert r.status_code == 409 and "pas de jeton" in r.json()["error"]["message"]


def soon(hours=3):
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_the_budget_is_the_v1_file_and_the_governor_gets_the_instruction():
    before = set(tree())
    r = cmd("budget-set", week={"mode": "burn", "until": soon(48)}, fiveHour={"mode": "frugal", "until": soon(2), "capPct": 40}, maxWorkers=6, note="  go  ")
    assert r.status_code == 200 and r.json()["task"] == "budget", r.json()
    doc = json.loads(BUDGET.read_text())
    assert doc["week"]["mode"] == "burn" and doc["five_hour"] == {"mode": "frugal", "until": doc["five_hour"]["until"], "cap_pct": 40}
    assert doc["max_workers"] == 6 and doc["note"] == "go" and doc["by"] == "director via console"
    inbox = [p for p in set(tree()) - before if "inbox" in p]
    assert len(inbox) == 1 and "Consigne budget" in (HOME / inbox[0]).read_text() and sw.HOST.calls == [("start", "guildery-tick.service")]
    assert "budget: week=burn five_hour=frugal" in (HOME / inbox[0]).read_text()
    v = switches.view().dump()["budget"]
    assert v["week"]["mode"] == "burn" and v["week"]["active"] is True and v["fiveHour"]["capPct"] == 40 and v["maxWorkers"] == 6 and v["note"] == "go"


def test_the_same_budget_twice_in_a_row_is_a_duplicate():
    body = {"week": {"mode": "frugal", "until": soon(10)}}
    assert cmd("budget-set", **body).status_code == 200
    assert cmd("budget-set", **body).status_code == 409


def test_all_normal_clears_the_budget_file():
    assert cmd("budget-set", week={"mode": "burn", "until": soon(20)}).status_code == 200 and BUDGET.exists()
    r = cmd("budget-set")
    assert r.status_code == 200 and not BUDGET.exists() and "budget" not in switches.view().dump()


@pytest.mark.parametrize("raw,field", [
    ({"week": {"mode": "yolo"}}, "week"), ({"week": {"mode": "burn"}}, "week"), ({"week": "burn"}, "week"),
    ({"week": {"mode": "burn", "until": soon(), "capPct": 50}}, "week"), ({"fiveHour": {"mode": "frugal", "until": soon(), "capPct": 100}}, "five_hour"),
    ({"fiveHour": {"mode": "normal", "until": soon()}}, "five_hour"), ({"maxWorkers": 0}, "maxWorkers"), ({"maxWorkers": 25}, "maxWorkers"),
    ({"note": "x" * 1001}, "note"), ({"nope": 1}, "nope"), ({"week": {"mode": "burn", "until": soon(), "x": 1}}, "week"),
])
def test_invalid_budgets_are_refused_without_writing(raw, field):
    before = tree()
    r = cmd("budget-set", **raw)
    assert r.status_code == 400 and r.json()["error"]["field"] == field and tree() == before


@pytest.mark.parametrize("until", ["2020-01-01T00:00:00Z", "pas une date"])
def test_the_v1_deadline_refusals_pass_as_they_are_and_write_nothing(until):
    before = tree()
    r = cmd("budget-set", week={"mode": "burn", "until": until})
    assert r.status_code == 400 and "échéance invalide" in r.json()["error"]["message"] and tree() == before


def test_the_deadline_is_8_days_at_most():
    r = cmd("budget-set", week={"mode": "burn", "until": soon(24 * 9)})
    assert r.status_code == 400 and "échéance invalide" in r.json()["error"]["message"]


def test_access_and_session_are_checked_before_anything():
    before = tree()
    assert post(gw(session=False), {"kind": "switch-set", "name": "pause", "enabled": False}).status_code == 401
    assert post(gw("203.0.113.9"), {"kind": "wake"}).status_code == 403
    assert tree() == before


def test_the_read_route_serves_the_view():
    r = gw().get("/api/switches")
    assert r.status_code == 200 and [s["name"] for s in r.json()["switches"]] == ["pause", "build", "discord", "verify"]


def line(name="improve"):
    return [x for x in switches.view().dump()["lines"] if x["line"] == name][0]


def test_the_improve_line_is_stopped_and_resumed_like_the_v1_page_does():
    NO_IMPROVE.parent.mkdir(parents=True, exist_ok=True)
    r = cmd("line-set", line="improve", enabled=False)
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == "improve", r.json()
    assert NO_IMPROVE.read_text().startswith("auto-amélioration en pause par le Director via la console ")
    got = line()
    assert got["enabled"] is False and got["since"] and got["text"].startswith("auto-amélioration en pause par le Director")
    before = tree()
    r = cmd("line-set", line="improve", enabled=False)   # déjà arrêtée : rien n'est réécrit, ni le motif ni l'heure
    assert r.status_code == 409 and "déjà à l'arrêt" in r.json()["error"]["message"] and tree() == before
    assert cmd("line-set", line="improve", enabled=True).status_code == 200
    assert not NO_IMPROVE.exists() and line()["enabled"] is True and "since" not in line()
    r = cmd("line-set", line="improve", enabled=True)
    assert r.status_code == 409 and "déjà en marche" in r.json()["error"]["message"]


def test_a_line_stopped_elsewhere_shows_its_motive_and_resumes_from_here():
    put("operating/NO_IMPROVE", "réécriture en cours\n")
    assert line()["enabled"] is False and line()["text"] == "réécriture en cours"
    assert cmd("line-set", line="improve", enabled=True).status_code == 200 and not (HOME / "operating/NO_IMPROVE").exists()


@pytest.mark.parametrize("raw,field", [
    ({"line": "release", "enabled": False}, "line"), ({"line": "release:", "enabled": False}, "line"), ({"line": "release:9.9.9", "enabled": False}, "line"), ({"line": 3, "enabled": False}, "line"), ({"line": "pause", "enabled": False}, "line"), ({"enabled": False}, "line"),
    ({"line": "improve"}, "enabled"), ({"line": "improve", "enabled": "off"}, "enabled"), ({"line": "improve", "enabled": False, "name": "x"}, "name"),
])
def test_invalid_line_commands_are_refused_without_writing(raw, field):
    before = tree()
    r = cmd("line-set", **raw)
    assert r.status_code == 400 and r.json()["error"]["field"] == field and tree() == before


# ── la ligne d'une release (2026-10-31-d17) : operating/RELEASE_OFF/<version>, par l'acte /api/release/line de la v1 ──
def open_releases(*versions, **lots):
    """Le cache GitHub de la v1 avec ces versions ouvertes ; `lots` : version -> kind (auto, deps)."""
    rows = [{"branch": f"release/{v}", "version": v} for v in versions] + [{"branch": f"release/{v}", "version": v, "kind": k} for v, k in lots.items()]
    put("runtime/console-gh.json", json.dumps({"gh": rows, "newrel": None, "roadmap": None, "deps": [], "gh_at": 1}))
    rel.forget()


def test_a_release_line_is_paused_and_resumed_by_the_v1_act():
    open_releases("1.5.2")
    flag = RELEASE_OFF / "1.5.2"
    assert line("release:1.5.2") == {"line": "release:1.5.2", "label": "Release 1.5.2", "enabled": True}
    r = cmd("line-set", line="release:1.5.2", enabled=False)
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == "release:1.5.2", r.json()
    assert flag.read_text().startswith("release 1.5.2 en pause par le Director via la console ") and not NO_IMPROVE.exists()
    got = line("release:1.5.2")
    assert got["enabled"] is False and got["since"] and got["text"].startswith("release 1.5.2 en pause par le Director") and line()["enabled"] is True
    before = tree()
    r = cmd("line-set", line="release:1.5.2", enabled=False)   # déjà en pause : rien n'est réécrit
    assert r.status_code == 409 and r.json()["error"]["message"] == "la release 1.5.2 est déjà en pause" and tree() == before
    assert cmd("line-set", line="release:1.5.2", enabled=True).status_code == 200
    assert not flag.exists() and line("release:1.5.2")["enabled"] is True
    r = cmd("line-set", line="release:1.5.2", enabled=True)
    assert r.status_code == 409 and r.json()["error"]["message"] == "la release 1.5.2 tourne déjà"


def test_an_unknown_or_merged_release_is_refused_without_writing():
    open_releases("1.5.2")
    before = tree()
    for v in ("1.4.0", "../1.5.2", "1.5"):
        r = cmd("line-set", line=f"release:{v}", enabled=False)
        assert r.status_code == 400 and r.json()["error"]["field"] == "line" and "release:<version ouverte>" in r.json()["error"]["message"]
    assert tree() == before and not (RELEASE_OFF / "1.4.0").exists()


def test_the_lines_list_every_open_version_and_name_the_lots():
    open_releases("1.5.2", **{"auto-2026-10-31": "auto", "deps-2026-10": "deps"})
    put("operating/RELEASE_OFF/auto-2026-10-31", "lot en pause\n")   # posé ailleurs : son motif se lit, la console le relance
    got = {x["line"]: x for x in switches.view().dump()["lines"]}
    assert list(got) == ["improve", "release:1.5.2", "release:auto-2026-10-31", "release:deps-2026-10"]
    assert got["release:1.5.2"]["label"] == "Release 1.5.2" and got["release:deps-2026-10"]["label"] == "Lot deps-2026-10"
    assert got["release:auto-2026-10-31"]["enabled"] is False and got["release:auto-2026-10-31"]["text"] == "lot en pause"
    assert cmd("line-set", line="release:auto-2026-10-31", enabled=True).status_code == 200
    assert not (HOME / "operating/RELEASE_OFF/auto-2026-10-31").exists()
