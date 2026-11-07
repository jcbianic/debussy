"""Proposition 2026-11-03-d10 : la diff d'une carte avant l'atterrissage (`git diff main...improve-<id>`, `source: "branch"`) et les
retours du Director sur cette diff (`comment`), remis à la session de la carte par `bin/guildery tell`, gardés, puis servis (`card-comments`).
Le dépôt de l'état factice a une branche `main` et des branches improve-<id> ; `bin/guildery` est un faux qui note son appel."""
import json
import shutil
import subprocess

import pytest
from conftest import DAY, HOME, arm, session, signed_cookie, write_credentials

from guildery_gateway import auth, diffs, landing
from guildery_gateway.state import SOURCE

A1, C1, D1, F1, J1 = (f"{DAY}-{x}1" for x in "acdfj")
TOLD = HOME / "told.jsonl"
FAKE = HOME / "bin/guildery"
JSON = {"content-type": "application/json"}
EVENTS = HOME / f"memory/log/events/{DAY}.jsonl"


def git(*args):
    return subprocess.run(["git", "-C", str(HOME), "-c", "user.name=t", "-c", "user.email=t@t", *args], capture_output=True, text=True, check=True).stdout.strip()


def commit(files: dict[str, str], msg: str):
    for rel, text in files.items():
        (HOME / rel).parent.mkdir(parents=True, exist_ok=True)
        (HOME / rel).write_text(text)
        git("add", rel)
    git("commit", "-q", "-m", msg)


@pytest.fixture(scope="module", autouse=True)
def repo():
    events = EVENTS.read_text() if EVENTS.exists() else None
    git("init", "-q", "-b", "main")
    commit({"code/a.txt": "un\ndeux\ntrois\n"}, "base")
    git("branch", f"improve-{F1}")                      # F : une branche sans commit en avance
    git("checkout", "-q", "-b", f"improve-{J1}")        # J : la branche a deux commits
    commit({"code/a.txt": "un\nDEUX\ntrois\n", "code/new.txt": "neuf\n"}, "premier")
    commit({"code/a.txt": "un\nDEUX\ntrois\nquatre\n"}, "second")
    git("checkout", "-q", "main")
    commit({"code/other.txt": "après la branche\n"}, "main avance")   # hors de la carte : `main...` part de l'ancêtre commun
    FAKE.parent.mkdir(parents=True, exist_ok=True)
    FAKE.write_text(f"""#!/bin/sh
[ -f "{HOME}/tell.fail" ] && {{ echo "no unique session: $2" >&2; exit 1; }}
printf '%s\\n' "$@" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read().split("\\n")[:-1]))' >> "{TOLD}"
echo "queued $2"
""")
    FAKE.chmod(0o755)
    diffs._CACHE.clear()
    landing.forget()
    yield
    for p in (HOME / ".git", HOME / "code", HOME / "bin", HOME / diffs.COMMENTS_DIR):
        shutil.rmtree(p, ignore_errors=True)
    TOLD.unlink(missing_ok=True)
    if events is None:
        EVENTS.unlink(missing_ok=True)
    else:
        EVENTS.write_text(events)
    diffs._CACHE.clear()
    landing.forget()


@pytest.fixture(autouse=True)
def building_cards():
    """C, F et J : des cartes orchestrées dont le Go est donné (en construction : le diff de leur branche se lit, les retours s'envoient) ; A est une archive."""
    for pid in (C1, F1, J1):
        arm(pid, "go")


@pytest.fixture(autouse=True)
def clean():
    yield
    shutil.rmtree(HOME / diffs.COMMENTS_DIR, ignore_errors=True)
    for p in (TOLD, HOME / "tell.fail", HOME / "operating/NO_IMPROVE", HOME / f"runtime/sessions/s-{J1}-b.json"):
        p.unlink(missing_ok=True)


@pytest.fixture()
def client(monkeypatch):
    from fastapi.testclient import TestClient
    from guildery_gateway import release_cmd_switch
    from guildery_gateway.app import app
    monkeypatch.setattr(release_cmd_switch, "_wake", lambda: None)
    monkeypatch.setattr(auth, "_bind", "0.0.0.0")
    cookie = signed_cookie(write_credentials())
    SOURCE.ttl = 0
    yield TestClient(app, base_url="http://127.0.0.1:8910", client=("127.0.0.1", 50000), headers={"x-guildery-session": cookie})
    from conftest import AUTH_FILE
    AUTH_FILE.unlink(missing_ok=True)


def detail(client, pid):
    return client.get(f"/api/card/{pid}").json()


def post(client, body):
    return client.post("/api/command", content=json.dumps(body), headers=JSON)


def told() -> list[list[str]]:
    return [json.loads(line) for line in TOLD.read_text().splitlines()] if TOLD.exists() else []


def the_line(d, text):
    """(fichier, hunk, ligne dans le hunk) de la ligne `text` du diff servi : ce que DiffPane envoie."""
    for f in d["files"]:
        for h, hunk in enumerate(f["hunks"]):
            for i, ln in enumerate(hunk["lines"]):
                if ln["text"] == text and ln["t"] != "ctx":
                    return f["path"], h, i
    raise AssertionError(text)


# ── la diff avant l'atterrissage ──
def test_a_card_before_landing_shows_its_branch_against_main(client):
    d = detail(client, J1)["diff"]
    head = git("rev-parse", f"improve-{J1}")
    assert d["source"] == "branch" and d["ref"] == f"improve-{J1} @ {head[:7]}"
    by = {f["path"]: f for f in d["files"]}
    assert set(by) == {"code/a.txt", "code/new.txt"}   # le commit de main venu après n'y est pas
    assert by["code/new.txt"]["status"] == "added"
    assert (by["code/a.txt"]["added"], by["code/a.txt"]["removed"]) == (2, 1)
    assert "truncated" not in d


def test_no_branch_or_no_commit_ahead_is_no_diff(client):
    assert detail(client, C1).get("diff") is None    # en construction, pas de branche
    assert detail(client, F1).get("diff") is None    # une branche au niveau de main
    assert detail(client, A1).get("diff") is None    # une archive qui attend son verdict : jamais une branche, même si elle existait


def test_the_branch_diff_is_bounded(client, monkeypatch):
    diffs._CACHE.clear()
    monkeypatch.setattr(diffs, "MAX_LINES", 2)
    d = detail(client, J1)["diff"]
    assert d["truncated"] is True and all(sum(len(h["lines"]) for h in f["hunks"]) <= 2 for f in d["files"])
    diffs._CACHE.clear()


def test_a_branch_moved_since_is_read_again(client):
    first = detail(client, J1)["diff"]["ref"]
    git("checkout", "-q", f"improve-{J1}")
    commit({"code/c.txt": "c\n"}, "troisième")
    git("checkout", "-q", "main")
    try:
        d = detail(client, J1)["diff"]
        assert d["ref"] != first and "code/c.txt" in {f["path"] for f in d["files"]}
    finally:
        git("branch", "-f", f"improve-{J1}", f"improve-{J1}~1")


def test_metrics_stay_those_of_a_landed_diff(client):
    assert not any(m["id"] in ("files", "added", "removed") for m in detail(client, J1).get("metrics") or [])


# ── les retours ──
def test_the_command_and_the_feature_are_served(client):
    s = client.get("/api/state").json()
    assert "comment" in s["capabilities"] and "card-comments" not in s["unavailable"]


def test_a_batch_goes_to_the_cards_session_as_blocking_then_is_served_as_sent(client):
    d = detail(client, J1)["diff"]
    f, h, i = the_line(d, "DEUX")
    f2, h2, i2 = the_line(d, "neuf")
    r = post(client, {"kind": "comment", "task": J1, "comments": [{"file": f, "hunk": h, "line": i, "text": "  pourquoi en capitales ?  "},
                                                                  {"file": f2, "hunk": h2, "line": i2, "text": "nom à revoir"}]})
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == J1
    (call,) = told()
    assert call[:3] == ["tell", "s-j1", "--"]   # la dernière session de la carte (conftest : s-j1)
    msg = "\n".join(call[3:])
    assert "bloquants" in msg and f"improve-{J1}" in msg
    assert "code/a.txt:2 (@@" in msg and "+DEUX" in msg and "→ pourquoi en capitales ?" in msg   # la ligne 2 du nouveau côté, citée
    assert "code/new.txt:1" in msg and "→ nom à revoir" in msg
    cs = detail(client, J1)["comments"]
    assert [(c["file"], c["hunk"], c["line"], c["text"], c["status"]) for c in cs] == [(f, h, i, "pourquoi en capitales ?", "sent"), (f2, h2, i2, "nom à revoir", "sent")]
    assert "consumedIteration" not in cs[0] and len({c["id"] for c in cs}) == 2
    ev = [json.loads(x) for x in EVENTS.read_text().splitlines() if '"improve.comments"' in x]
    assert ev[-1]["slug"] == f"improve-{J1}" and ev[-1]["n"] == 2 and ev[-1]["outcome"] == "queued"


def test_comments_are_considered_once_a_later_run_of_the_card_ends(client):
    f, h, i = the_line(detail(client, J1)["diff"], "quatre")
    assert post(client, {"kind": "comment", "task": J1, "comments": [{"file": f, "hunk": h, "line": i, "text": "à retirer"}]}).status_code == 200
    session(f"s-{J1}-b", f"improve-{J1}", "running", -60)
    assert detail(client, J1)["comments"][0]["status"] == "sent"      # la reprise tourne encore (démarrée dans 60 min : bien après l'heure réelle du retour, même si la suite a duré)
    session(f"s-{J1}-b", f"improve-{J1}", "done", -60, -61)
    (c,) = detail(client, J1)["comments"]
    assert c["status"] == "considered" and c["consumedIteration"] == 2


@pytest.mark.parametrize("task, why", [(D1, "carte livrée"), (A1, "pas de construction"), (C1, "pas de diff de branche"), (F1, "pas de diff de branche")])
def test_refused_where_there_is_no_branch_diff_to_send_back(client, task, why):
    r = post(client, {"kind": "comment", "task": task, "comments": [{"file": "code/a.txt", "hunk": 0, "line": 0, "text": "t"}]})
    assert r.status_code == 409 and why in r.json()["error"]["message"]
    assert told() == [] and not (HOME / diffs.COMMENTS_DIR).exists()


def test_a_comment_off_the_current_diff_is_refused_whole(client):
    f, h, i = the_line(detail(client, J1)["diff"], "DEUX")
    r = post(client, {"kind": "comment", "task": J1, "comments": [{"file": f, "hunk": h, "line": i, "text": "ok"}, {"file": f, "hunk": 9, "line": 0, "text": "ailleurs"}]})
    assert r.status_code == 409 and r.json()["error"]["field"] == "comments[1]"
    assert told() == [] and not (HOME / diffs.COMMENTS_DIR).exists()


def test_paused_improvement_or_a_failing_tell_sends_and_keeps_nothing(client):
    body = {"kind": "comment", "task": J1, "comments": [{"file": "code/new.txt", "hunk": 0, "line": 0, "text": "t"}]}
    (HOME / "operating").mkdir(exist_ok=True)
    (HOME / "operating/NO_IMPROVE").write_text("pause\n")
    assert post(client, body).status_code == 409
    (HOME / "operating/NO_IMPROVE").unlink()
    (HOME / "tell.fail").write_text("")
    r = post(client, body)
    assert r.status_code == 503 and "no unique session" in r.json()["error"]["message"]
    assert not (HOME / diffs.COMMENTS_DIR).exists()


@pytest.mark.parametrize("body, field", [
    ({"kind": "comment", "task": J1, "comments": []}, "comments"),
    ({"kind": "comment", "task": J1, "comments": [{"file": "a", "hunk": 0, "line": 0, "text": "t"}] * 51}, "comments"),
    ({"kind": "comment", "task": J1, "comments": [{"file": "a", "hunk": -1, "line": 0, "text": "t"}]}, "comments[0].hunk"),
    ({"kind": "comment", "task": J1, "comments": [{"file": "a", "hunk": 0, "line": True, "text": "t"}]}, "comments[0].line"),
    ({"kind": "comment", "task": J1, "comments": [{"file": "a\nb", "hunk": 0, "line": 0, "text": "t"}]}, "comments[0].file"),
    ({"kind": "comment", "task": J1, "comments": [{"file": "a", "hunk": 0, "line": 0, "text": "  "}]}, "comments[0].text"),
    ({"kind": "comment", "task": J1, "comments": [{"file": "a", "hunk": 0, "line": 0, "text": "t", "x": 1}]}, "comments[0].x"),
    ({"kind": "comment", "task": J1, "comments": [], "note": "x"}, "note"),
    ({"kind": "comment", "task": "../x", "comments": [{"file": "a", "hunk": 0, "line": 0, "text": "t"}]}, "task"),
    ({"kind": "comment", "task": f"{DAY}-zz9", "comments": [{"file": "a", "hunk": 0, "line": 0, "text": "t"}]}, "task"),
])
def test_a_malformed_batch_is_invalid(client, body, field):
    r = post(client, body)
    assert r.status_code == 400 and r.json()["error"]["field"] == field
    assert told() == []
