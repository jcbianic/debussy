"""Snapshot.stats : le résumé du board (stats.py) sur l'état factice. Ce que Guildery ne mesure pas reste absent."""
import json
import subprocess

import pytest
from conftest import DAY, HOME, put, stamp

from guildery_gateway import delivery, stats

THEMES = HOME / "core/etc/improvement-themes.json"
EVENTS = HOME / f"memory/log/events/{DAY}.jsonl"


@pytest.fixture(autouse=True)
def restore():
    themes, events = THEMES.read_text(), EVENTS.read_text()
    yield
    THEMES.write_text(themes)
    EVENTS.write_text(events)
    delivery.forget()
    subprocess.run(["rm", "-rf", str(HOME / ".git")])


def snapshot(client) -> dict:
    return client.get("/api/state").json()


def themes_with(**extra):
    d = json.loads(THEMES.read_text())
    d.update(extra)
    THEMES.write_text(json.dumps(d))


def test_stats_follow_the_contract_with_the_default_target(client):
    s = snapshot(client)["stats"]
    assert set(s) == {"windowDays", "delivered", "targetDeliveryMs", "rejected", "reverted", "waitingMs"}   # unpublished : pas de dépôt git, absent
    assert s["windowDays"] == 30 and s["targetDeliveryMs"] == 120 * 60_000   # sans delivery_target_min : le défaut de l'instance
    assert s["delivered"]["count"] == 1 and set(s["delivered"]) == {"count", "meanMs", "medianMs"}
    assert s["delivered"]["meanMs"] == s["delivered"]["medianMs"] and 0 < s["delivered"]["medianMs"] < 3 * 3600_000
    assert s["rejected"] == 1 and s["reverted"] == 0


def test_target_comes_from_the_instance_configuration(client):
    themes_with(delivery_target_min=45)
    assert snapshot(client)["stats"]["targetDeliveryMs"] == 45 * 60_000


@pytest.mark.parametrize("bad", [0, -5, 1.5, "30", None, True, [20], 10**9])
def test_invalid_target_falls_back_to_the_default(client, bad):
    themes_with(delivery_target_min=bad)
    assert snapshot(client)["stats"]["targetDeliveryMs"] == stats.DEFAULT_TARGET_MIN * 60_000


def test_missing_or_unreadable_file_falls_back_to_the_default(client):
    THEMES.write_text("pas du json")
    assert stats.target_min() == stats.DEFAULT_TARGET_MIN


def test_wait_for_the_verdict_counts_decided_framings_only(client):
    s = snapshot(client)["stats"]
    assert s["waitingMs"].keys() <= {"verdict"}
    assert all(v >= 0 for v in s["waitingMs"].values())
    # une attente en cours (la carte A) n'y est pas : elle ferait changer la rev à chaque lecture
    first, again = snapshot(client), snapshot(client)
    assert first["rev"] == again["rev"] and first["stats"] == again["stats"]


def test_a_landing_reverted_by_bin_land_is_counted(client):
    with EVENTS.open("a") as f:
        f.write(json.dumps({"kind": "land.refused", "slug": f"improve-{DAY}-d1", "ts": stamp(10), "reason": "inactive",
                            "detail": "guildery-console inactive after restart; reverted by abc1234, restarted again"}) + "\n")
        f.write(json.dumps({"kind": "land.refused", "slug": f"improve-{DAY}-d1", "ts": stamp(9), "reason": "conflict", "detail": "rebase"}) + "\n")
        f.write(json.dumps({"kind": "land.refused", "slug": f"improve-{DAY}-d1", "ts": "2020-01-01T00:00:00Z", "reason": "inactive", "detail": "reverted by x"}) + "\n")
    delivery.forget()
    assert snapshot(client)["stats"]["reverted"] == 1   # ni le refus de rebase, ni l'annulation hors fenêtre


def test_a_delivery_outside_the_window_is_not_counted(client):
    put("memory/log/events/2020-01-01.jsonl", "")
    s = stats.stats_view([{"id": "x", "stage": "delivered", "done_at": "2020-01-01T00:00:00Z", "reply": {}, "framed_at": None}], {}, {})
    assert s.delivered.count == 0 and s.dump()["delivered"] == {"count": 0, "meanMs": None, "medianMs": None}   # null, jamais 0 inventé
    (HOME / "memory/log/events/2020-01-01.jsonl").unlink()


def test_unpublished_counts_landed_commits_missing_from_origin_main(client):
    def git(*a):
        subprocess.run(["git", "-C", str(HOME), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)
    git("init", "-q", "-b", "main")
    git("commit", "-q", "--allow-empty", "-m", "published")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    git("commit", "-q", "--allow-empty", "-m", "landed, not pushed")
    sha = subprocess.run(["git", "-C", str(HOME), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    with EVENTS.open("a") as f:
        f.write(json.dumps({"kind": "land.ok", "slug": f"improve-{DAY}-d1", "ts": stamp(54), "commits": [sha]}) + "\n")
    delivery.forget()
    assert snapshot(client)["stats"]["unpublished"] == 1
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    assert snapshot(client)["stats"]["unpublished"] == 0
    git("update-ref", "-d", "refs/remotes/origin/main")
    assert "unpublished" not in snapshot(client)["stats"]   # origin/main inconnu : non mesurable, absent
