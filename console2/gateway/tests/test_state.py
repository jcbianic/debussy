import hashlib
import re
from collections import Counter
from pathlib import Path

from conftest import DAY, HOME, message, put, stamp

from guildery_gateway.models import FUTURE_FEATURES, SETTINGS_FEATURES

CONTRACT = Path(__file__).resolve().parents[2] / "contract/contract"


def tree() -> dict[str, str]:
    return {str(p.relative_to(HOME)): hashlib.sha1(p.read_bytes()).hexdigest() for p in sorted(HOME.rglob("*")) if p.is_file()}


def test_steps_and_cards_follow_the_v1_stages(client):
    s = client.get("/api/state").json()
    assert s["v"] == 1 and s["contexts"] == [{"id": "self", "label": "Self", "where": {"mode": "local", "default": "local"}, "cards": "classic"}]
    assert [x["id"] for x in s["steps"]] == ["framing", "awaiting-verdict", "go-sent", "building", "validation", "landing", "delivered", "closed"]
    assert next(x for x in s["steps"] if x["id"] == "landing") == {"id": "landing", "label": "En atterrissage"}
    assert next(x for x in s["steps"] if x["id"] == "go-sent")["label"] == "Go transmis"
    assert next(x for x in s["steps"] if x["id"] == "awaiting-verdict")["waitCause"] == "verdict"
    by = {c["task"]: c for c in s["cards"]}
    assert Counter(c["step"] for c in s["cards"]) == {"awaiting-verdict": 1, "framing": 1, "go-sent": 5, "building": 1, "delivered": 1, "closed": 1}
    assert by[f"{DAY}-a1"]["step"] == "awaiting-verdict" and by[f"{DAY}-a1"]["framing"]["status"] == "awaiting-verdict"
    assert by[f"{DAY}-b1"]["step"] == "framing" and "framing" not in by[f"{DAY}-b1"]
    c = by[f"{DAY}-c1"]
    assert c["step"] == "building" and c["where"] == "local" and c["session"] == "s-c1" and c["framing"]["status"] == "validated"
    d = by[f"{DAY}-d1"]
    assert d["step"] == "delivered" and 0 < d["deliveryMs"] < 3 * 3600_000
    assert by[f"{DAY}-e1"]["step"] == "closed" and by[f"{DAY}-e1"]["framing"]["status"] == "rejected"
    f = by[f"{DAY}-f1"]
    assert f["step"] == "go-sent" and f["blocked"]["kind"] == "delivery" and "where" not in f and f["session"] == "s-f1"
    a = by[f"{DAY}-a1"]
    assert a["theme"] == "Board" and a["framing"]["fields"]["expectedEffect"] == "l'effet"
    assert a["framing"]["fields"]["evidence"] == "preuve 1\npreuve 2"
    assert re.fullmatch(r"[0-9a-f]{16}", a["rev"])


def test_nothing_absent_is_made_up(client):
    s = client.get("/api/state").json()
    assert s["capabilities"] == ["verdict", "close", "problem", "later", "comment", "retry", "answer", "answers", "message"]   # commands.SERVED
    assert s["sessionsRunning"] == 1 and s["sessionsWhere"] == {"local": 1, "cloud": 0}   # la session du governor n'est pas comptée
    assert "sessions" not in s["unavailable"]
    for k in ("conversations", "contexts", "agents-switch", "card-pistes", "settings-write"):
        assert k in s["unavailable"]
    # Une fonctionnalité des Réglages ne vaut que nommée dans `features` (providesFeature) : settings-read l'est, et n'est plus indisponible.
    assert "settings-read" in s["features"] and "settings-read" not in s["unavailable"]
    assert "themes" not in s["unavailable"] and "host" not in s["unavailable"] and "card-diff" not in s["unavailable"]
    assert "settings" not in s
    for c in s["cards"]:
        assert not {"testQueue", "pr", "publishPr", "awaitingMerge", "unpublished"} & c.keys()
    assert s["agents"]["state"] == "active"   # pas de PAUSE dans l'état factice


PNG = b"\x89PNG\r\n\x1a\n" + b"logo"


def test_brand_is_the_v1_instance_name_and_its_logo(client):
    # Le nom : INSTANCE_NAME de guildery.conf (l'état factice n'a pas d'instance.conf), jamais celui des données de démo.
    s = client.get("/api/state").json()
    assert s["brand"] == {"name": "Guildery", "icon": "/debussy.svg"}   # sans logo : l'icône de Debussy
    assert client.get("/api/brand/icon").status_code == 404
    logo = put("operating/imagery/logo.png", "")
    try:
        logo.write_bytes(PNG)
        assert client.get("/api/state").json()["brand"] == {"name": "Guildery", "icon": "/api/brand/icon"}
        r = client.get("/api/brand/icon")
        assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content == PNG
        logo.write_bytes(b"<svg/>")   # illisible comme PNG : l'icône de Debussy, pas une panne
        assert client.get("/api/state").json()["brand"]["icon"] == "/debussy.svg"
        assert client.get("/api/brand/icon").status_code == 404
    finally:
        logo.unlink()
        logo.parent.rmdir()
    assert client.get("/api/brand/icon").status_code == 404


def test_rev_follows_content_not_time(client):
    first = client.get("/api/state").json()
    again = client.get("/api/state").json()
    assert again["rev"] == first["rev"]
    before = tree()
    message("a-later", {"from": "director", "proposal": f"{DAY}-a1", "answer": "later", "at": stamp(1)}, "Pas maintenant.")
    changed = client.get("/api/state").json()
    assert changed["rev"] == first["rev"] + 1
    assert next(c for c in changed["cards"] if c["task"] == f"{DAY}-a1")["rev"] != next(c for c in first["cards"] if c["task"] == f"{DAY}-a1")["rev"]
    (HOME / "bridge/inbox/processed/a-later.md").unlink()
    assert tree() == before


def test_reads_never_write(client):
    before = tree()
    client.get("/api/state")
    client.get("/api/host")
    assert tree() == before


def test_host_follows_the_contract(client):
    h = client.get("/api/host").json()
    assert set(h) >= {"at", "name", "os", "cores", "cpu", "mem", "sessions"}
    assert len(h["cpu"]["load"]) == 3 and 0 <= h["cpu"]["percent"] <= 100
    assert h["sessions"]["running"] == 2   # le pool compte aussi la session du governor
    assert h["sessions"]["shared"] + h["sessions"]["reserved"] == h["sessions"]["max"]
    assert "sensors" not in h


def test_features_match_the_vendored_contract():
    f = CONTRACT / "features.ts"
    if not f.exists():
        return
    names = re.findall(r'"([a-z-]+)"', re.search(r"FUTURE_FEATURES = \[(.*?)\] as const", f.read_text(), re.S)[1])
    settings = re.findall(r'"([a-z-]+)"', re.search(r"SETTINGS_FEATURES = \[(.*?)\] as const", (CONTRACT / "settings.ts").read_text(), re.S)[1])
    assert tuple(settings) == SETTINGS_FEATURES
    assert names + settings == list(FUTURE_FEATURES)
