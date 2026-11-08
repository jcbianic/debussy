"""/api/debussy/sessions (debussy_sessions.py) : les sessions du module isolé `debussy` (ADR 0013) vues et commandées par le Director depuis la
console. Le service est un vrai `debussy.service.sessions.Sessions` sur un registre SQLite jetable et un FakeAgent (rien ne se lance) ; la
fabrique de la passerelle est remplacée par celle du banc, l'appelant restant `engine("console")` (il parle en Director)."""
import json
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

import pytest
from test_commands import JSON, gw, restore, signed_in, tree  # noqa: F401

from guildery_gateway import debussy_sessions as mod

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file())
sys.path.insert(0, str(ROOT / "core/tests/guildery"))

from session_fixture import CONF, NOW, POLICY, FakeCloud  # noqa: E402

from debussy.domain.session_ledger import engine  # noqa: E402
from debussy.repository.agent_fake import FakeAgent  # noqa: E402
from debussy.repository.session_store import SqliteSessionStore  # noqa: E402
from debussy.service.sessions import Sessions  # noqa: E402
from guildery.domain.policy import Policy  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.host_fake import FakeHost  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import PARIS, StateStore  # noqa: E402
from guildery.service.ledger import Ledger  # noqa: E402

ROW_KEYS = {"id", "name", "role", "kind", "backend", "status", "startedAt", "endedAt", "costUsd", "budgetUsd", "alertUsd", "model", "modelRole",
            "effort", "tools", "cwd", "title", "context", "board", "release", "dept", "thread", "items", "worker", "cloudUrl", "branch",
            "requester", "closed", "runsCount", "pending", "running", "result", "latestRun"}
RUN_KEYS = {"id", "n", "status", "startedAt", "endedAt", "costUsd", "turns", "pid", "resumedFrom", "exitCode", "lostCause", "contextTokens",
            "contextWindow", "modelId", "budgetExceeded", "budgetAlert", "requestedBy", "result"}
MESSAGE_KEYS = {"id", "at", "sender", "body", "awaited", "state", "run", "deliveredAt"}


class Rig:
    """Un home jetable, son registre, un FakeAgent partagé par toutes les instances que la passerelle construit (une par requête)."""

    def __init__(self, home: Path):
        self.home, self.now = home, NOW.astimezone(PARIS)
        self.agent, self.cloud, self.host, self.github = FakeAgent(), FakeCloud(), FakeHost(), FakeGithub("o/inklyne")
        self.db_path = home / "memory/log/sessions.sqlite"
        (home / "runtime/verify/queue").mkdir(parents=True)
        self.put("guildery.conf", CONF)
        self.usage(10.0)
        self.built = []

    def put(self, rel, doc):
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(doc if isinstance(doc, str) else json.dumps(doc))

    def usage(self, five: float):
        self.put("runtime/usage.json", {"fetched_at": NOW.timestamp(),
                                        "five_hour": {"utilization": five, "resets_at": (NOW + timedelta(hours=2)).isoformat()},
                                        "seven_day": {"utilization": 20.0, "resets_at": (NOW + timedelta(hours=100)).isoformat()}})

    def sessions(self, readonly: bool = False) -> Sessions:
        settings = Settings.load(self.home, {}, now=NOW.timestamp())
        state = StateStore(self.home, clock=lambda: self.now)
        svc = Sessions(SqliteSessionStore(self.db_path, readonly=readonly), state, settings, self.agent, cloud=self.cloud,
                       spend=Ledger(state, settings, home=self.home, clock=lambda: self.now), home=self.home,
                       policy=Policy.from_docs({"version": 1, "threads": {}, "roles": [], "topic_owners": [], "issue_gestures": {}}, POLICY),
                       clock=lambda: self.now, sleep=lambda s: None, host=self.host, github=self.github, git=lambda cwd: None,
                       shell=lambda argv, env=None: (0, ""), environ={}, caller=engine("console"), readonly=readonly)
        self.built.append((readonly, svc))
        return svc

    def tick(self, minutes: int = 1):
        self.now += timedelta(minutes=minutes)


@pytest.fixture()
def rig(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        r = Rig(Path(tmp))
        monkeypatch.setattr(mod, "sessions", r.sessions)
        monkeypatch.setattr(mod, "_swept_at", None)
        yield r


def create(body, c=None, headers=None):
    return (c or gw()).post("/api/debussy/sessions", content=json.dumps(body), headers=headers or JSON)


def message(name, text, c=None):
    return (c or gw()).post(f"/api/debussy/sessions/{name}/message", content=json.dumps({"text": text}), headers=JSON)


def stop(name, body=None, c=None):
    return (c or gw()).post(f"/api/debussy/sessions/{name}/stop", content=json.dumps(body or {}), headers=JSON)


def listing(query="", c=None):
    r = (c or gw()).get("/api/debussy/sessions" + query)
    assert r.status_code == 200, r.text
    return r.json()


def swept(monkeypatch):
    """Le passage du moteur, dû maintenant (le délai de 5 s remis à zéro), puis la liste de toutes les sessions."""
    monkeypatch.setattr(mod, "_swept_at", None)
    return listing("?all=1")


def detail(name, query="", c=None):
    return (c or gw()).get(f"/api/debussy/sessions/{name}{query}")


# ── créer ──
def test_create_starts_a_new_session_as_the_director(rig):
    r = create({"role": "grill", "prompt": "Relis le cadrage.", "name": "grill@x1", "effort": "low", "items": ["pr-12"], "budget": 2})
    assert r.status_code == 200, r.text
    told = r.json()
    assert set(told) == {"outcome", "session", "run", "n", "cause", "reason"}
    assert told["outcome"] == "started" and told["n"] == 1 and told["run"]
    launch, resumes = rig.agent.launches[-1]
    assert resumes is None and launch.session == told["session"]
    d = detail("grill@x1").json()
    assert d["session"]["effort"] == "low" and d["session"]["items"] == ["pr-12"] and d["session"]["budgetUsd"] == 2
    assert d["session"]["requester"] == {"kind": "engine", "session": "", "role": "", "entry": "console"}
    assert [m["sender"] for m in d["messages"]] == ["director"]


def test_create_without_a_name_generates_one_that_outlives_its_run(rig):
    told = create({"role": "grill", "prompt": "go"}).json()
    row = detail(told["session"]).json()["session"]
    assert row["name"].startswith("grill@") and len(row["name"]) > len("grill@")
    rig.agent.finish(told["run"], result="fini", cost=0.1)
    listing("?all=1")   # le passage du moteur règle le run
    assert message(row["name"], "et ensuite ?").json()["outcome"] == "resumed"   # pas une session d'un coup, fermée à la fin de son run


def test_create_held_by_a_soft_gate_is_200_held(rig):
    rig.usage(95.0)
    told = create({"role": "review-1", "prompt": "go", "name": "review-1"}).json()
    assert told["outcome"] == "held" and told["cause"] == "five-hour" and told["reason"]
    assert detail("review-1").json()["session"]["status"] == "held"


def test_create_refused_by_a_hard_gate_is_403_with_cause_and_reason(rig):
    rig.put("operating/PAUSE", "stop\n")
    r = create({"role": "grill", "prompt": "go", "name": "grill@p"})
    assert r.status_code == 403, r.text
    body = r.json()
    assert body["ok"] is False and body["cause"] == "PAUSE" and body["reason"] and body["error"]["message"] == body["reason"]
    assert detail("grill@p").status_code == 404


def test_create_with_an_existing_name_is_409(rig):
    assert create({"role": "grill", "prompt": "go", "name": "grill@d"}).status_code == 200
    r = create({"role": "grill", "prompt": "encore", "name": "grill@d"})
    assert r.status_code == 409 and r.json()["ok"] is False
    assert len(rig.agent.launches) == 1


@pytest.mark.parametrize("body", [
    {"prompt": "go"},                                           # pas de rôle
    {"role": "grill"},                                          # pas de prompt
    {"role": "grill", "prompt": "   "},                         # prompt vide
    {"role": "grill", "prompt": "go", "effort": "extreme"},     # effort inconnu
    {"role": "grill", "prompt": "go", "budget": -1},
    {"role": "grill", "prompt": "go", "name": "Pas/Un/Nom"},
    {"role": "grill", "prompt": "go", "colour": "red"},         # champ inconnu
    {"role": "-x", "prompt": "go"},
    ["role", "grill"],
])
def test_create_invalid_is_400_and_starts_nothing(rig, body):
    r = create(body)
    assert r.status_code == 400, (body, r.text)
    assert r.json()["ok"] is False and r.json()["error"]["code"] == "invalid"
    assert rig.agent.launches == []


def test_create_whose_launch_fails_is_502(rig):
    rig.agent.refuse = "no claude here"
    r = create({"role": "grill", "prompt": "go", "name": "grill@f"})
    assert r.status_code == 502 and "no claude here" in r.json()["reason"]


# ── lister ──
def test_list_shows_the_active_ones_by_default_and_every_one_with_all(rig):
    a = create({"role": "grill", "prompt": "go", "name": "grill@a"}).json()
    rig.tick()
    create({"role": "grill", "prompt": "go", "name": "grill@b"})
    rig.tick()
    rig.agent.finish(a["run"], result="fini")
    stop("grill@a", {"reason": "done"})
    names = [s["name"] for s in listing()["sessions"]]
    assert names == ["grill@b"]
    every = listing("?all=1")
    assert [s["name"] for s in every["sessions"]] == ["grill@b", "grill@a"]   # les plus récentes d'abord
    assert set(every["capacity"]) == {"workers", "cap", "waiting", "saturation"}
    assert [s["name"] for s in listing("?all=1&limit=1")["sessions"]] == ["grill@b"]
    assert [s["name"] for s in listing("?status=stopped")["sessions"]] == ["grill@a"]
    assert listing("?role=nobody&all=1")["sessions"] == []


def test_every_property_of_a_row_is_there_in_camel_case(rig):
    told = create({"role": "grill", "prompt": "go", "name": "grill@r", "tools": "read,write", "release": "release/v1.3", "dept": "qa",
                   "board": "inklyne", "thread": "t-1", "cwd": "/tmp", "model": "scout"}).json()
    assert told.get("outcome") == "started", told
    row = listing()["sessions"][0]
    assert set(row) == ROW_KEYS
    assert set(row["latestRun"]) == RUN_KEYS and row["latestRun"]["id"] == told["run"]
    assert set(row["requester"]) == {"kind", "session", "role", "entry"} and set(row["latestRun"]["requestedBy"]) == {"kind", "session", "role", "entry"}
    assert row["id"] == told["session"] and row["tools"] == "read,write" and row["release"] == "v1.3" and row["dept"] == "qa"
    assert row["closed"] is None and row["runsCount"] == 1 and row["pending"] == 0 and row["running"] is True and row["result"] == ""
    assert row["modelRole"] == "scout" and row["status"] in ("starting", "running") and row["endedAt"] is None
    assert isinstance(row["items"], list) and isinstance(row["worker"], bool)


def test_a_closed_session_shows_its_closure(rig):
    create({"role": "grill", "prompt": "go", "name": "grill@c"})
    r = stop("grill@c", {"reason": "plus utile"})
    assert r.status_code == 200, r.text
    row = r.json()["session"]
    assert set(row) == ROW_KEYS
    assert row["status"] == "stopped" and row["closed"]["reason"] == "plus utile" and row["closed"]["at"]
    assert row["closed"]["by"] == {"kind": "engine", "session": "", "role": "", "entry": "console"} and "note" in row["closed"]


def test_an_invalid_list_filter_is_400(rig):
    r = gw().get("/api/debussy/sessions?limit=-2")
    assert r.status_code == 400


# ── le passage du moteur ──
def test_the_list_sweeps_at_most_once_every_five_seconds(rig, monkeypatch):
    from debussy.service import session_tick
    calls, clock = [], [1000.0]
    monkeypatch.setattr(session_tick.Tick, "sweep", lambda self: calls.append(1) or [])
    monkeypatch.setattr(mod, "_clock", lambda: clock[0])
    listing()
    listing()
    assert len(calls) == 1
    clock[0] += 4.9
    listing()
    assert len(calls) == 1
    clock[0] += 0.2
    listing()
    assert len(calls) == 2


def test_a_dead_process_shows_lost_after_the_sweep(rig):
    told = create({"role": "grill", "prompt": "go", "name": "grill@l"}).json()
    rig.agent.vanish(told["run"])
    row = listing("?all=1")["sessions"][0]
    assert row["status"] == "lost" and row["latestRun"]["status"] == "lost"


def test_a_sweep_that_fails_never_fails_the_list(rig, monkeypatch):
    from debussy.service import session_tick

    def boom(self):
        raise RuntimeError("ledger busy")
    monkeypatch.setattr(session_tick.Tick, "sweep", boom)
    create({"role": "grill", "prompt": "go", "name": "grill@e"})
    assert [s["name"] for s in listing()["sessions"]] == ["grill@e"]


# ── voir ──
def test_detail_has_the_runs_the_messages_and_the_steps(rig):
    told = create({"role": "grill", "prompt": "première", "name": "grill@v"}).json()
    rig.agent.say(told["run"], "je lis", at="2026-11-03T13:00:01+01:00")
    rig.agent.say(told["run"], "Read core/x.py", kind="tool")
    assert message("grill@v", "deuxième").json()["outcome"] == "queued"
    r = detail("grill@v", "?steps=1")
    assert r.status_code == 200, r.text
    d = r.json()
    assert set(d) == {"session", "runs", "messages", "steps"} and set(d["session"]) == ROW_KEYS
    assert [x["n"] for x in d["runs"]] == [1] and set(d["runs"][0]) == RUN_KEYS
    assert [(m["body"], m["state"]) for m in d["messages"]][-1] == ("deuxième", "pending")
    assert d["messages"][0]["state"] == "delivered" and d["messages"][0]["run"] == told["run"] and d["messages"][0]["body"].endswith("première")
    assert all(set(m) == MESSAGE_KEYS for m in d["messages"])
    assert d["session"]["pending"] == 1
    assert d["steps"] == [{"kind": "tool", "at": None, "text": "Read core/x.py", "ref": ""}]
    assert len(detail("grill@v").json()["steps"]) == 2   # 60 par défaut
    for key in (told["session"], told["session"][:8], told["run"]):   # uuid, préfixe, id de run
        assert detail(key).json()["session"]["name"] == "grill@v"


def test_detail_steps_out_of_range_is_400_and_unknown_is_404(rig):
    create({"role": "grill", "prompt": "go", "name": "grill@s"})
    assert detail("grill@s", "?steps=401").status_code == 400
    r = detail("nobody")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not-found"


# ── parler ──
def test_a_message_is_queued_while_a_run_goes_and_resumes_when_idle(rig, monkeypatch):
    told = create({"role": "grill", "prompt": "go", "name": "grill@m"}).json()
    q = message("grill@m", "pendant").json()
    assert q["outcome"] == "queued" and q["run"] == told["run"]
    rig.agent.finish(told["run"], result="ok")
    rig.tick()
    swept(monkeypatch)   # le passage règle le run et lit ce qui attendait
    d = detail("grill@m").json()
    assert [r["n"] for r in d["runs"]] == [1, 2] and all(m["state"] == "delivered" for m in d["messages"])
    rig.agent.finish(d["runs"][-1]["id"], result="ok 2")
    swept(monkeypatch)
    r = message("grill@m", "après")
    assert r.status_code == 200 and r.json()["outcome"] == "resumed" and r.json()["n"] == 3
    assert len(rig.agent.launches) == 3   # un nouveau run de la même session (sans transcript, une session Claude neuve qui porte le dernier résultat)


def test_message_errors(rig):
    assert message("nobody", "x").status_code == 404
    create({"role": "grill", "prompt": "go", "name": "grill@z"})
    assert message("grill@z", "  ").status_code == 400
    r = gw().post("/api/debussy/sessions/grill@z/message", content=json.dumps({"text": "x", "fresh": True}), headers=JSON)
    assert r.status_code == 400
    stop("grill@z", {"reason": "fini"})
    r = message("grill@z", "encore")
    assert r.status_code == 403 and r.json()["cause"] == "CLOSED"


# ── arrêter ──
def test_stop_kills_the_run_and_leaves_it_resumable_without_a_reason(rig):
    told = create({"role": "grill", "prompt": "go", "name": "grill@k"}).json()
    r = stop("grill@k")
    assert r.status_code == 200, r.text
    row = r.json()["session"]
    assert row["status"] == "stopped" and row["closed"] is None and row["running"] is False
    assert [ref.run for ref in rig.agent.stopped] == [told["run"]]
    assert stop("nobody").status_code == 404
    assert gw().post("/api/debussy/sessions/grill@k/stop", content=json.dumps({"why": "x"}), headers=JSON).status_code == 400


# ── les gardes ──
def test_writes_require_the_session_and_the_same_guards_as_api_command(rig):
    nobody = gw(session=False)
    assert create({"role": "grill", "prompt": "go", "name": "grill@g"}, c=nobody).status_code == 401
    assert create({"role": "grill", "prompt": "go"}, headers={**JSON, "origin": "http://evil.example"}).status_code == 403
    assert create({"role": "grill", "prompt": "go"}, headers={"content-type": "text/plain"}).status_code == 415
    assert create({"role": "grill", "prompt": "go"}, c=gw(host="evil.example")).status_code == 403
    assert message("grill@g", "x", c=nobody).status_code == 401 and stop("grill@g", c=nobody).status_code == 401
    assert rig.agent.launches == []


def test_reads_use_a_readonly_instance_and_writes_a_writer(rig):
    create({"role": "grill", "prompt": "go", "name": "grill@w"})
    rig.built.clear()
    detail("grill@w")
    assert [ro for ro, _ in rig.built] == [True]


def test_the_real_factory_reads_an_empty_ledger(monkeypatch):
    """La vraie fabrique (Sessions.for_tree sur l'arbre du code, l'état lu, SESSIONS_DB) : une lecture sur un registre absent est vide."""
    monkeypatch.setattr(mod, "_swept_at", float("inf"))   # pas de passage : il écrirait le registre partagé
    monkeypatch.setenv("SESSIONS_DB", str(Path(tempfile.mkdtemp(prefix="gateway-ledger-")) / "none.sqlite"))
    body = listing()
    assert body["sessions"] == [] and set(body["capacity"]) == {"workers", "cap", "waiting", "saturation"}
    assert detail("nobody").status_code == 404
