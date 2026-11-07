"""GET /api/consumption : une ConsumptionRow par session terminée de la v1 (toutes, pas seulement improve-<id>), sur l'état factice.
Les instants sont relatifs à maintenant et le jour attendu est recalculé en UTC : le test passe à toute heure, y compris entre
minuit et 1 h à Paris où le jour UTC et le jour de Paris diffèrent."""
import json
import re
from datetime import timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from conftest import DAY, HOME, NOW, put

from guildery_gateway.consumption import activity
from guildery_gateway.models import ConsumptionRow

CONTRACT = Path(__file__).resolve().parents[2] / "contract/contract/consumption.ts"
PARIS = ZoneInfo("Europe/Paris")


def paris(hours_ago: float) -> str:
    """Un instant comme les fiches le portent : l'heure de Paris avec son décalage (« 2026-10-31T00:14:58+01:00 »)."""
    return (NOW - timedelta(hours=hours_ago)).astimezone(PARIS).isoformat(timespec="seconds")


def utc_z(hours_ago: float) -> str:
    return (NOW - timedelta(hours=hours_ago)).astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def fiche(sid: str, role: str, status: str, started_h: float, ended_h: float | None = None, **extra) -> str:
    put(f"runtime/sessions/{sid}.json", json.dumps({"id": sid, "role": role, "status": status, "started_at": paris(started_h),
                                                    **({"ended_at": paris(ended_h)} if ended_h is not None else {}), **extra}))
    return sid


@pytest.fixture()
def fiches():
    """Écrit des fiches de session pour un test et les retire après."""
    made: list[str] = []

    def add(*a, **k) -> None:
        made.append(fiche(*a, **k))
    yield add
    for sid in made:
        (HOME / f"runtime/sessions/{sid}.json").unlink()


def rows(client, days=None) -> list[dict]:
    r = client.get("/api/consumption", params={} if days is None else {"days": days})
    assert r.status_code == 200, r.text
    return r.json()["rows"]


@pytest.mark.parametrize("days", ["0", "91", "-1", "1.5", "abc", "", "7d"])
def test_days_out_of_bounds_is_400(client, days):
    r = client.get("/api/consumption", params={"days": days})
    assert r.status_code == 400
    assert r.json() == {"ok": False, "error": {"code": "invalid", "message": "days : entier entre 1 et 90", "field": "days"}}


def test_days_defaults_to_7_and_accepts_1_to_90(client):
    assert client.get("/api/consumption").json()["days"] == 7
    for d in (1, 90):
        assert client.get("/api/consumption", params={"days": d}).json()["days"] == d


def test_consumption_is_served_not_unavailable(client):
    assert "consumption" not in client.get("/api/state").json()["unavailable"]


# Des couples (role, thread) réels de runtime/sessions, un par forme : la ventilation de la v1 (usage_split.purpose) puis la règle du contrat.
REAL = [
    # auto-guidage → orchestration
    ("governor", None, "orchestration"), ("committee", None, "orchestration"), ("compact-daily", None, "orchestration"),
    ("postmortem-1.3.10", None, "orchestration"),
    # conversation → discussion
    ("governor", "dept-governor", "discussion"), ("governor", "ask-0043e612e3-20261003-010048", "discussion"),
    ("dept-air", "gov-air", "discussion"), ("brief-5ab41637d9", None, "discussion"),
    # release : cadrage (shaper, grill, fil scope-/grill-)
    ("shaper-1069", None, "cadrage"), ("shaper-mobile-1952-1954-1955", None, "cadrage"), ("grill-1.3.11", None, "cadrage"),
    ("grill-judge-1.3.13", None, "cadrage"), ("dept-product", "scope-1.3.11-20261003-000517", "cadrage"),
    ("dept-qa", "grill-1.3.11", "cadrage"), ("governor", "scope-1.3.10-20261002-150701", "cadrage"),
    # release : review
    ("review-1948", None, "review"), ("release-review-1.3.11", None, "review"), ("release-review-auto-2026-10-26", None, "review"),
    # release : le reste → production
    ("build-1948", None, "production"), ("build-1952-pr2", None, "production"), ("demo-1979", None, "production"),
    ("straighten-1.3.11", None, "production"), ("rebase-1.3.11", None, "production"), ("stack-preview-overlay", None, "production"),
    ("governor", "pr-2009-20261003-024020", "production"), ("governor", "release-1.3.11-20261002-111641", "production"),
    # auto-amélioration
    ("improve-2026-10-03-d1", None, "production"), ("dept-ops", "proposal-2026-10-03-d1", "cadrage"),
    ("governor", "proposal-2026-10-19-d3", "inconnu"),   # ni improve-*, ni dept-ops : la carte ne le nomme pas, jamais deviné
    # autre → inconnu
    ("release-manager-1.4.6", None, "inconnu"), ("sync-1.4.6", None, "inconnu"), ("--help", None, "inconnu"),
]


@pytest.mark.parametrize("role,thread,expected", REAL)
def test_activity_of_real_role_thread_pairs(role, thread, expected):
    assert activity(role, thread) == expected


def test_a_finished_session_is_one_row_in_utc(client, fiches):
    fiches("k-build", "build-1948", "done", 3, 2, model="claude-sonnet-5-5", cost_usd=1.25, turns=31)
    fiches("k-ops", "dept-ops", "done", 2.5, 2.4, thread="proposal-2026-10-03-d1", model="claude-opus-5-5", cost_usd=0.4, turns=3)
    by = {r["task"]: r for r in rows(client, 1)}
    b = by["build-1948"]
    assert b == {"day": utc_z(3)[:10], "arrivedAt": utc_z(3), "context": "self", "task": "build-1948", "activity": "production",
                 "model": "claude-sonnet-5-5", "place": "local", "durationMs": 3600_000, "outcome": "ok", "costUsd": 1.25, "turns": 31}
    o = by["proposal-2026-10-03-d1"]   # le fil nomme la tâche quand il y en a un
    assert o["activity"] == "cadrage" and o["durationMs"] == 360_000 and o["model"] == "claude-opus-5-5"


def test_stopped_lost_failed_outcomes_and_missing_fields_stay_absent(client, fiches):
    fiches("k-stop", "review-2612", "stopped", 4, 3.5, model="claude-sonnet-5-5")
    fiches("k-lost", "build-2000", "lost", 5, 4)
    fiches("k-fail", "governor", "failed", 6, 5.9, cost_usd=0.1, turns=2)
    by = {r["task"]: r for r in rows(client, 1)}
    s = by["review-2612"]
    assert s["outcome"] == "stopped" and s["cause"] == "stopped" and s["activity"] == "review"
    assert "costUsd" not in s and "turns" not in s   # la fiche n'en dit rien : absents, jamais 0
    lost = by["build-2000"]
    assert lost["outcome"] == "failed" and lost["cause"] == "lost" and lost["model"] == "inconnu"
    fail = by["governor"]
    assert fail["outcome"] == "failed" and "cause" not in fail and fail["costUsd"] == 0.1 and fail["activity"] == "orchestration"
    for r in by.values():
        assert "queuedMs" not in r and "quota" not in r


def test_running_sessions_and_sessions_before_the_window_are_excluded(client, fiches):
    fiches("k-run", "build-run", "running", 1)
    fiches("k-old", "build-old", "done", 30, 29)          # hier : hors d'une fenêtre d'un jour, dans une de deux
    fiches("k-odd", "build-odd", "weird", 2, 1)           # un statut inconnu ne fait pas de ligne
    one = {r["task"] for r in rows(client, 1)}
    assert "build-run" not in one and "build-odd" not in one and "build-old" not in one
    assert f"improve-{DAY}-d1" in one and f"improve-{DAY}-c1" not in one   # la session improve en cours de l'état factice
    assert "build-old" in {r["task"] for r in rows(client, 2)}
    got = rows(client, 2)
    assert [r["arrivedAt"] for r in got] == sorted(r["arrivedAt"] for r in got)   # les plus anciennes d'abord


def _contract() -> tuple[dict[str, bool], list[str]]:
    """Les champs de ConsumptionRow (nom → optionnel) et ACTIVITIES, lus dans le contrat vendu."""
    text = CONTRACT.read_text()
    activities = re.findall(r'"([a-z]+)"', re.search(r"ACTIVITIES = \[(.*?)\] as const", text, re.S)[1])
    body = re.search(r"export type ConsumptionRow = \{(.*?)\n\};", text, re.S)[1]
    body = re.sub(r"//.*", "", body)
    body = re.sub(r"\{[^{}]*\}", "X", body)   # quota : { fiveHour?: …; sevenDay?: … }
    fields = {m[1]: bool(m[2]) for m in re.finditer(r"(\w+)(\??):", body)}
    return fields, activities


def test_rows_follow_the_vendored_contract(client, fiches):
    fields, activities = _contract()
    assert set(ConsumptionRow.model_fields) == set(fields) - {"queuedMs", "quota"}   # les deux que Guildery ne journalise pas
    assert list(ConsumptionRow.model_fields["activity"].annotation.__args__) == activities
    fiches("k-c1", "review-1948", "stopped", 3, 2)
    fiches("k-c2", "build-1948", "done", 2, 1, model="claude-sonnet-5-5", cost_usd=2, turns=4)
    got = rows(client, 7)
    assert got
    required = {k for k, opt in fields.items() if not opt}
    for r in got:
        assert required <= set(r) <= set(fields)
        assert r["activity"] in activities and r["outcome"] in ("ok", "failed", "stopped") and r["place"] in ("local", "cloud", "inconnu")
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["day"]) and r["arrivedAt"].startswith(r["day"]) and r["arrivedAt"].endswith("Z")
        assert isinstance(r["durationMs"], int) and r["durationMs"] >= 0
