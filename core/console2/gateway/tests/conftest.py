"""Un état de Guildery factice (GUILDERY_STATE_HOME) pour toute la session de tests : hermétique, jamais le vivant.
L'état est fixé ici, avant tout import de la passerelle."""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

HOME = Path(tempfile.mkdtemp(prefix="gateway-state-"))
os.environ["GUILDERY_STATE_HOME"] = str(HOME)
os.environ.pop("GUILDERY_HOME", None)
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
# Le registre des sessions (memory/log/sessions.sqlite) hors du HOME factice : les tests comparent l'arbre de ce HOME avant et après, et la passerelle
# écrit le registre quand elle règle un run.
os.environ["SESSIONS_DB"] = str(Path(tempfile.mkdtemp(prefix="gateway-ledger-")) / "sessions.sqlite")
# Les sous-processus des tests importent la passerelle, qui importe le paquet guildery (src/) : comme bin/gateway, src/ est sur le PYTHONPATH.
_ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[3])
os.environ["PYTHONPATH"] = os.pathsep.join(filter(None, [str(_ROOT / "core/src"), *map(str, sorted(_ROOT.glob("extensions/*/src"))), os.environ.get("PYTHONPATH", "")]))
# Jamais un vrai agent : un omp et un claude factices (sortie 1) en tête de PATH, pour les sous-processus ; sans eux, un tour des boucles
# (les résumés de release : une session) lançait le vrai agent (proposition 2026-11-01-d9).
AGENTS = Path(tempfile.mkdtemp(prefix="gateway-agents-"))
for _agent in ("omp", "claude"):
    (AGENTS / _agent).write_text("#!/bin/sh\nexit 1\n")
    (AGENTS / _agent).chmod(0o755)
# Jamais le vrai gh non plus : un `gh` factice (FakeGh, ci-dessous), en tête de PATH, répond `[]` sauf si un test lui donne des lignes (ProposalFlow le lance par GhCli).
FAKE_GH = AGENTS / "gh.json"
(AGENTS / "gh").write_text(f"""#!{sys.executable}
import json, os, sys
state = json.load(open({str(FAKE_GH)!r})) if os.path.exists({str(FAKE_GH)!r}) else {{}}
with open({str(FAKE_GH) + ".calls"!r}, "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
fail, rows, a = state.get("fail"), state.get("rows", {{}}), sys.argv[1:]
if fail == "garbage":
    print("pas du json")
    sys.exit(0)
if fail:
    sys.stderr.write(fail + "\\n")
    sys.exit(1)
if a[0] == "api":   # les issues ouvertes du dépôt, en REST
    out = [{{"number": r["number"], "title": r["title"], "created_at": r.get("createdAt"), "html_url": r.get("url")}} for r in rows.get("issue", [])]
elif a[:2] == ["pr", "list"]:
    out = rows.get(a[a.index("--state") + 1], [])
else:
    out = []
print(json.dumps(out))
""")
(AGENTS / "gh").chmod(0o755)
os.environ["PATH"] = f"{AGENTS}{os.pathsep}{os.environ.get('PATH', '')}"

NOW = datetime.now(timezone.utc)
# Le jour de la v1 est celui de Paris (bin/console PARIS) : en UTC, ce test échouait chaque nuit entre minuit et 1 h à Paris (l'id d'une idée porte déjà le lendemain).
DAY = NOW.astimezone(ZoneInfo("Europe/Paris")).date().isoformat()


def stamp(minutes_ago: int) -> str:
    return (NOW - timedelta(minutes=minutes_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def put(rel: str, text: str) -> Path:
    p = HOME / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


def message(name: str, meta: dict, body: str, box="bridge/inbox/processed"):
    head = "".join(f"{k}: {v}\n" for k, v in meta.items())
    put(f"{box}/{name}.md", f"---\n{head}---\n{body}\n")


def proposal(pid: str, title: str, **extra):
    put(f"memory/log/proposals/{pid}.json", json.dumps({
        "source": "retro", "week_ending": DAY,
        "proposals": [{"id": pid, "title": title, "problem": f"problème de {pid}", "evidence": ["preuve 1", "preuve 2"],
                       "change": "le changement", "expected_effect": "l'effet", "size": "S", "risk": "faible",
                       "files": ["bin/x"], "theme": "t1", **extra}]}))


def card_line(n: int, kind: str, sender: str = "orchestrator", **f) -> str:
    """Une ligne du journal d'une carte (memory/log/cards/<id>.jsonl), n minutes après 10 h le 4 novembre."""
    return json.dumps({"at": f"2026-11-04T10:{n:02d}:00+01:00", "from": sender, "kind": kind, **f}, ensure_ascii=False)


def arm(pid: str, upto: str = "frame", go_at: str | None = None, **frame):
    """Arme `pid` comme une carte orchestrée : son journal, `armed` seule (`upto="armed"` : l'idée n'est pas cadrée), puis `frame` qui pointe sur
    memory/log/proposals/<pid>.json (que `proposal()` écrit), puis `upto="go"` : le Go du Director (à l'instant ISO `go_at`, sinon le 4 novembre),
    `"built"` : et le build de sa session, `"close"` : sa fermeture. Le journal est retiré à la fin du test (no_leftover_journals)."""
    rows = [card_line(0, "armed", "engine", mode="orchestrated", idea=f"Idée de {pid}", context="")]
    if upto != "armed":
        rows.append(card_line(1, "frame", file=f"memory/log/proposals/{pid}.json", **{"title": f"Cadrage de {pid}", "questions": [], **frame}))
    if upto in ("go", "built", "close"):
        go = json.loads(card_line(2, "answer", "director", verdict="go"))
        rows.append(json.dumps({**go, "at": go_at or go["at"]}))
    if upto == "built":
        rows.append(card_line(3, "build", worktree=f".worktrees/improve-{pid}", branch=f"improve-{pid}"))
    if upto == "close":
        rows.append(card_line(3, "answer", "director", verdict="close"))
    put(f"memory/log/cards/{pid}.jsonl", "\n".join(rows) + "\n")


def session(sid: str, role: str, status: str, started: int, ended: int | None = None):
    put(f"runtime/sessions/{sid}.json", json.dumps({"id": sid, "role": role, "status": status, "started_at": stamp(started),
                                                    **({"ended_at": stamp(ended)} if ended is not None else {})}))


def build_state():
    put("core/etc/improvement-themes.json", json.dumps({"themes": [{"id": "t1", "label": "Board", "scope": ""}], "assign": {}}))
    (HOME / "runtime/sessions").mkdir(parents=True)
    (HOME / "bridge/inbox/processed").mkdir(parents=True)
    (HOME / "bridge/outbox").mkdir(parents=True)
    # A : cadrée, sans réponse -> awaiting-verdict
    proposal(f"{DAY}-a1", "Carte A")
    # B : une idée déposée, pas cadrée -> framing
    message("b-idea", {"from": "director", "idea": f"{DAY}-b1", "at": stamp(50)}, "Idée B, une ligne.")
    # C : Go donné, session qui tourne -> building
    proposal(f"{DAY}-c1", "Carte C")
    message("c-go", {"from": "director", "proposal": f"{DAY}-c1", "answer": "go", "at": stamp(40)}, "Go.")
    session("s-c1", f"improve-{DAY}-c1", "running", 30)
    # D : Go, session finie, land.ok -> delivered
    proposal(f"{DAY}-d1", "Carte D")
    message("d-go", {"from": "director", "proposal": f"{DAY}-d1", "answer": "go", "at": stamp(100)}, "Go.")
    session("s-d1", f"improve-{DAY}-d1", "done", 90, 60)
    put(f"memory/log/events/{DAY}.jsonl", json.dumps({"kind": "land.ok", "slug": f"improve-{DAY}-d1", "ts": stamp(55)}) + "\n")
    # E : fermée par le Director -> closed
    proposal(f"{DAY}-e1", "Carte E")
    message("e-close", {"from": "director", "proposal": f"{DAY}-e1", "answer": "close", "at": stamp(20)}, "Fermer.\n\nNote : pas utile")
    # F : Go, session échouée -> building, bloquée
    proposal(f"{DAY}-f1", "Carte F")
    message("f-go", {"from": "director", "proposal": f"{DAY}-f1", "answer": "go", "at": stamp(80)}, "Go.")
    session("s-f1", f"improve-{DAY}-f1", "failed", 70, 65)


    # G : Go traité, aucune session -> go-sent
    proposal(f"{DAY}-g1", "Carte G")
    message("g-go", {"from": "director", "proposal": f"{DAY}-g1", "answer": "go", "at": stamp(35)}, "Go.")
    # H : Go traité par le governor, pas encore de session -> go-sent « transmis »
    proposal(f"{DAY}-h1", "Carte H")
    message("h-go", {"from": "director", "proposal": f"{DAY}-h1", "answer": "go", "at": stamp(34)}, "Go.")
    # I : Go pas encore lu par le governor (boîte d'entrée) -> go-sent « en attente »
    proposal(f"{DAY}-i1", "Carte I")
    message("i-go", {"from": "director", "proposal": f"{DAY}-i1", "answer": "go", "at": stamp(2)}, "Go.", box="bridge/inbox/to-governor")
    # J : session finie, pas atterrie -> go-sent « le maestro vérifie »
    proposal(f"{DAY}-j1", "Carte J")
    message("j-go", {"from": "director", "proposal": f"{DAY}-j1", "answer": "go", "at": stamp(33)}, "Go.")
    session("s-j1", f"improve-{DAY}-j1", "done", 32, 25)
    # une session qui n'est pas une amélioration : hors de /api/sessions et du compteur
    session("s-gov", "governor", "running", 5)
    put("runtime/sessions/s-c1.json", json.dumps({"id": "s-c1", "role": f"improve-{DAY}-c1", "status": "running", "started_at": stamp(30),
                                                  "model_id": "claude-sonnet-5-5", "cost_usd": 0.42, "turns": 7, "transcript": "/secret/path.jsonl", "cwd": "/secret"}))


build_state()


ACCOUNT = {"loggedIn": True, "subscriptionType": "max", "orgName": "jean.dupont@example.org's Organization", "email": "jean.dupont@example.org"}


def write_usage(five: float | None = 12.5, seven: float | None = 40.0, fetched_minutes_ago: int = 3, five_in_min: int = 120, seven_in_min: int = 3000, **extra):
    """runtime/usage.json comme bin/usage le laisse (fenêtres à venir par défaut)."""
    win = lambda u, m: {"utilization": u, "resets_at": (NOW + timedelta(minutes=m)).isoformat(), "limit_dollars": None, "locked_reason": None}   # noqa: E731
    doc = {"fetched_at": int((NOW - timedelta(minutes=fetched_minutes_ago)).timestamp()),
           "five_hour": win(five, five_in_min) if five is not None else None, "seven_day": win(seven, seven_in_min) if seven is not None else None, **extra}
    put("runtime/usage.json", json.dumps(doc))


AUTH_FILE = HOME / "runtime/console.auth"


def write_credentials(user: str = "director", pw: str = "correct horse battery", secret: str | None = None) -> dict:
    """runtime/console.auth comme `passwd` l'écrit : {user, salt, hash (PBKDF2 de guildery.api.access), secret} ; ce qui a été écrit."""
    import secrets

    from guildery.api import access as rules_api
    salt = secrets.token_hex(16)
    doc = {"user": user, "salt": salt, "hash": rules_api._pw_hash(pw, salt), "secret": secret or secrets.token_hex(32)}
    AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)
    AUTH_FILE.write_text(json.dumps(doc))
    return doc


def signed_cookie(doc: dict, ttl_s: int = 6 * 3600) -> str:
    """`<user>.<expiry>.<hmac sha256 du secret>` : le cookie de session, calculé à la main, valable `ttl_s` secondes."""
    import hashlib
    import hmac
    exp = str(int(datetime.now(timezone.utc).timestamp()) + ttl_s)
    return f"{doc['user']}.{exp}." + hmac.new(bytes.fromhex(doc["secret"]), f"{doc['user']}.{exp}".encode(), hashlib.sha256).hexdigest()


def improve_off_msg() -> str:
    """Le refus tant que operating/NO_IMPROVE tient : le motif est la première ligne du drapeau."""
    flag = HOME / "operating/NO_IMPROVE"
    motif = next(iter(flag.read_text().strip().splitlines()), "").strip() if flag.exists() else ""
    return "auto-amélioration en pause (operating/NO_IMPROVE)" + (f" : {motif}" if motif else "")


@pytest.fixture(autouse=True)
def account(monkeypatch):
    """Jamais le vrai `claude auth status` ni le vrai cache de la v1 : le compte est celui de ACCOUNT (copie modifiable ; `{"error": ...}` : le CLI ne répond pas)
    et runtime/usage.json absent sauf test qui l'écrit. `calls` : les lancements du CLI factice."""
    import time

    from guildery.repository.command import Answer
    from guildery.service.account import Accounts
    from guildery_gateway import quota
    state = {"value": dict(ACCOUNT), "calls": []}

    def run(argv):
        state["calls"].append(argv)
        return Answer(1) if "error" in state["value"] else Answer(0, json.dumps(state["value"]))
    fake = Accounts(run, time.monotonic)
    monkeypatch.setattr(quota, "accounts", lambda: fake)
    (HOME / "runtime/usage.json").unlink(missing_ok=True)
    yield state
    (HOME / "runtime/usage.json").unlink(missing_ok=True)


@pytest.fixture(autouse=True)
def no_leftover_remote_audit():
    """L'audit de l'accès distant (runtime/remote.json) qu'un test écrit n'est pas celui du suivant : retiré s'il n'existait pas avant le test."""
    existed = (HOME / "runtime/remote.json").exists()
    yield
    if not existed:
        (HOME / "runtime/remote.json").unlink(missing_ok=True)


@pytest.fixture(autouse=True)
def no_real_tick(monkeypatch):
    """Jamais le vrai tick : le Host de la passerelle (release_cmd_switch.host(), d'où part `wake_tick`) est un faux, ses appels dans `.calls`."""
    from guildery.repository.host_fake import FakeHost
    from guildery_gateway import release_cmd_switch
    monkeypatch.setattr(release_cmd_switch, "HOST", FakeHost())


@pytest.fixture(autouse=True)
def no_core_incident(monkeypatch):
    """Jamais d'incident.core dans l'état partagé : une requête de plus de 5 s sous la charge d'un bin/test, mise en attente par le
    journal, était écrite à la requête suivante, celle d'un autre test, dont l'état devait rester intact. test_journal les teste à part."""
    from guildery_gateway import journal
    monkeypatch.setattr(journal, "INCIDENT_S", float("inf"))
    monkeypatch.setattr(journal, "INCIDENTS", journal.Incidents())


@pytest.fixture(autouse=True)
def no_leftover_journals():
    """Le journal d'une carte qu'un test arme (`arm`) n'est pas celui du suivant : les journaux nés pendant le test sont retirés."""
    d = HOME / "memory/log/cards"
    before = set(d.glob("*.jsonl")) if d.is_dir() else set()
    yield
    for f in (set(d.glob("*.jsonl")) if d.is_dir() else set()) - before:
        f.unlink(missing_ok=True)


@pytest.fixture()
def orchestrated():
    """Le prompt de l'orchestrateur installé (sans lui, une idée est refusée) ; armer une carte ou écrire son journal ajoute une ligne à l'événement du jour
    partagé : remise en place."""
    prompt = HOME / "core/prompts/orchestrator.md"
    prompt.parent.mkdir(parents=True, exist_ok=True)
    prompt.write_text("# orchestrator\n")
    events = HOME / f"memory/log/events/{DAY}.jsonl"
    before = events.read_bytes() if events.exists() else None
    yield
    events.write_bytes(before) if before is not None else events.unlink(missing_ok=True)


@pytest.fixture(scope="session")
def state_home() -> Path:
    return HOME


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from guildery_gateway.app import app
    from guildery_gateway.state import SOURCE
    SOURCE.ttl = 0   # chaque requête relit l'état
    return TestClient(app)


class FakeGh:
    """Le `gh` factice du PATH : `rows` {issue, open, merged, closed} (lignes telles que gh les rend), `fail` (le message dont gh sort en erreur,
    ou "garbage" : une sortie illisible), `calls` (les arguments de chaque appel, depuis le dernier reset)."""
    def __init__(self):
        self._rows, self._fail = {}, ""

    def _save(self):
        FAKE_GH.write_text(json.dumps({"rows": self._rows, "fail": self._fail}))

    @property
    def rows(self):
        owner = self

        class Rows(dict):
            def __setitem__(self, k, v):
                super().__setitem__(k, v)
                owner._rows = dict(self)
                owner._save()

            def update(self, *a, **k):
                super().update(*a, **k)
                owner._rows = dict(self)
                owner._save()
        return Rows(self._rows)

    @property
    def fail(self):
        return self._fail

    @fail.setter
    def fail(self, v):
        self._fail = v
        self._save()

    @property
    def calls(self) -> list[tuple]:
        try:
            return [tuple(json.loads(x)) for x in Path(str(FAKE_GH) + ".calls").read_text().splitlines()]
        except OSError:
            return []

    def reset(self):
        self._rows, self._fail = {}, ""
        FAKE_GH.unlink(missing_ok=True)
        Path(str(FAKE_GH) + ".calls").unlink(missing_ok=True)


@pytest.fixture()
def fake_gh():
    g = FakeGh()
    g.reset()
    yield g
    g.reset()
