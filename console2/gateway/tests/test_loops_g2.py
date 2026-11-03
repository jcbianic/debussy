"""G2 : les tâches GitHub, archives, quota, portes et résumés tenues par la passerelle (loops.py). Faux `gh` (celui de test_release_cmd_ship), faux `Ledger.usage`,
horloge et svc simulés. Rien n'est écrit hors de l'état factice. (GitHub et les archives : ReleaseFlow.refresh ; les portes : release_gates ; les résumés : release_summaries, par une session.)"""
import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest
from test_release_cmd_ship import VERSION, archive_dir, merged_rel, wait_idle, world  # noqa: F401  (fixtures)
from test_releases import gh_release
from test_commands import wakes  # noqa: F401

from conftest import HOME, write_usage
from guildery.repository.agent_fake import FakeAgent
from guildery.repository.state_store import StateStore
from guildery.service.ledger import Ledger
from guildery.service.sessions import Sessions
from guildery_gateway import conf, loops
from guildery_gateway import sessions as sessions_gw
from guildery_gateway.quota import ledger
from guildery_gateway.release_gates import Gates
from guildery_gateway import releases as rel
from guildery_gateway.loops import Loops, Task

class Clock:
    def __init__(self, t=2_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture()
def usage(monkeypatch):
    """Ledger.usage factice (la tâche `pace` : jamais le réseau, jamais le vrai compte) : la liste de ses appels."""
    calls = []
    monkeypatch.setattr(Ledger, "usage", lambda self, source=None, **kw: calls.append(kw))
    return calls


def gateway_loops(clock, **kw):
    """Une passerelle qui tient déjà la main (svc inactif depuis longtemps), avec les vraies tâches, exécutées en ligne."""
    lp = Loops(clock=clock, active=lambda: False, sync=True, **kw)
    lp.step()
    clock.t += 11
    return lp


@pytest.fixture(autouse=True)
def clean_archives():
    """Les archives et verrous qu'un test laisse ne sont pas ceux du suivant."""
    def wipe():
        for p in (HOME / "bridge/archives").glob("*"):
            p.unlink()
        for n in ("console-gh.json", "archive.lock"):
            (HOME / "runtime" / n).unlink(missing_ok=True)
    wipe()
    yield
    wipe()


@pytest.fixture()
def auto(monkeypatch):
    monkeypatch.setenv("GATEWAY_LOOPS", "auto")


def test_gh_archives_a_merged_release_once_and_rewrites_the_cache(world, auto, usage):
    (world.fake / "merged").write_text("1")                    # GitHub dit : fusionnée dans main
    clock = Clock()
    lp = gateway_loops(clock)
    started = lp.step()
    assert {"remote", "gh"} <= started and lp.health()["errors"] == {}
    assert (archive_dir() / f"{VERSION}.release.json").exists()
    assert (archive_dir() / f"{VERSION}.request").read_text() == "\n"
    assert (HOME / "runtime/console-gh.json").exists()
    first = (archive_dir() / f"{VERSION}.release.json").read_bytes()
    (archive_dir() / f"{VERSION}.request").unlink()             # le post-mortem a consommé la demande
    for _ in range(3):                                          # d'autres passages, dont un sur une lecture périmée
        clock.t += 121
        world.stale_merged = True
        lp.step()
    assert not (archive_dir() / f"{VERSION}.request").exists()  # jamais redéposée
    assert (archive_dir() / f"{VERSION}.release.json").read_bytes() == first


def test_gh_and_a_concurrent_ship_merge_leave_one_archive(world, auto, usage, wakes):
    """Le verrou de lecture est partagé : un refresh de la boucle pendant un merge est muet (verrou pris), puis une seule archive."""
    clock = Clock()
    lp = gateway_loops(clock)
    world.stale_merged = True
    busy = rel.flow()._sync._busy
    busy.acquire()                           # un ship-merge est en train de lire GitHub
    try:
        lp.step()
        assert not (archive_dir() / f"{VERSION}.release.json").exists() and world.fetches == 0
    finally:
        busy.release()
    assert rel.refresh() == ""               # le ship-merge range...
    clock.t += 121
    lp.step()                                # ... la boucle repasse sur une lecture périmée
    assert wakes == [1] and (archive_dir() / f"{VERSION}.release.json").exists()


def test_list_of_releases_follows_the_cache(world, auto, usage, client):
    clock = Clock()
    lp = gateway_loops(clock)
    from guildery_gateway import releases as rel
    rel.forget()
    lp.step()
    r = client.get("/api/releases")
    assert r.status_code == 200


def test_pace_refreshes_the_quota_every_300_s_only(world, auto, usage):
    clock = Clock()
    lp = gateway_loops(clock)
    lp.step()
    assert usage == [{"fetch": True}]                # premier passage : dû ; Ledger.usage, ce que fait bin/usage (le cache relu au réseau s'il est périmé)
    for dt in (60, 120, 100):                        # 280 s au total
        clock.t += dt
        lp.step()
    assert len(usage) == 1
    clock.t += 21                                    # > 300 s depuis le dernier
    lp.step()
    assert len(usage) == 2


def test_gates_pass_runs_every_600_s(world, auto, usage, monkeypatch):
    """La tâche `gates` : Gates.refresh au premier tour, puis toutes les 600 s (ce que la passe fait : test_release_gates)."""
    passes = []
    monkeypatch.setattr(Gates, "refresh", lambda self: passes.append(1) or False)
    monkeypatch.setattr(loops, "_services", {})
    clock = Clock()
    lp = gateway_loops(clock)
    lp.step()
    assert len(passes) == 1                          # dû au premier tour
    clock.t += 10
    lp.step()
    assert len(passes) == 1                          # pas avant 600 s
    clock.t += 601
    lp.step()
    assert len(passes) == 2


def test_a_gates_pass_that_moved_something_forgets_the_served_list(world, monkeypatch):
    forgot, moved = [], []
    monkeypatch.setattr(Gates, "refresh", lambda self: moved[-1])
    monkeypatch.setattr(rel, "forget", lambda: forgot.append(1))
    monkeypatch.setattr(loops, "_services", {})
    moved.append(False)
    loops._gates()
    assert forgot == []                              # rien n'a bougé
    moved.append(True)
    loops._gates()
    assert forgot == [1]


class Answering(FakeAgent):
    """Un agent dont chaque run finit aussitôt, sur un texte de résumé."""
    def start(self, launch):
        ref = super().start(launch)
        self.finish(launch.id, result="Vous pouvez désormais écrire plus vite.", cost=0.01)
        return ref


def test_summaries_follow_the_session_rules(world, auto, usage, monkeypatch):
    """Un résumé est une session `summary-<version>` (sans outils, modèle éclaireur) : ni en pause, ni en mode frugal, ni au-dessus du rythme de la semaine."""
    agent = Answering()
    monkeypatch.setattr(sessions_gw, "service", lambda: Sessions(StateStore(HOME), conf.settings(), agent, ledger(), home=HOME))
    (HOME / "runtime").mkdir(exist_ok=True)
    (HOME / "runtime/console-gh.json").write_text(json.dumps({"gh": [gh_release("1.7.0")]}))   # ce que la dernière lecture a écrit : les résumés le relisent
    monkeypatch.setattr(rel, "refresh", lambda wait=True: "")     # on n'étudie ici que la règle des résumés
    summaries = HOME / "operating/release-summaries.json"
    clock = Clock()

    def fresh_loops():
        monkeypatch.setattr(loops, "_services", {})   # la conf (budget) se relit
        lp = gateway_loops(clock)
        clock.t += 1
        return lp

    # sous PAUSE : aucun appel, rien d'écrit
    write_usage()
    pause = HOME / "operating/PAUSE"
    pause.parent.mkdir(exist_ok=True)
    pause.write_text("")
    try:
        fresh_loops().step()
        assert agent.launches == [] and not summaries.exists()
    finally:
        pause.unlink()
    # mode frugal : aucun appel
    budget = HOME / "operating/budget.json"
    budget.write_text(json.dumps({"week": {"mode": "frugal", "until": "2099-01-01T00:00:00Z"}}))
    try:
        clock.t += 1000
        fresh_loops().step()
        assert agent.launches == [] and not summaries.exists()
    finally:
        budget.unlink()
    # au-dessus du rythme de la semaine : aucun appel
    write_usage(seven=90.0)
    clock.t += 1000
    fresh_loops().step()
    assert agent.launches == [] and not summaries.exists()
    # le rythme le permet : un résumé, par une session sans outils
    write_usage(seven=40.0)
    clock.t += 1000
    lp = fresh_loops()
    lp.step()
    assert lp.health()["errors"] == {}, lp.health()["errors"]
    (launch, _), = agent.launches
    assert launch.tools == "" and "1.7.0" in launch.prompt_file.read_text()
    entry = json.loads(summaries.read_text())["releases"]["1.7.0"]
    assert entry["text"] == "Vous pouvez désormais écrire plus vite." and entry["error"] == "" and entry["fingerprint"]
    assert [r.role for r in Sessions(StateStore(HOME), conf.settings(), agent, ledger(), home=HOME).list(settle=False) if r.id == launch.id] == ["summary-1.7.0"]
    summaries.unlink()
    for p in (HOME / "runtime/sessions").glob(f"{launch.id}*"):   # la session du résumé n'est pas celle d'un autre test
        p.unlink()


def test_github_down_is_in_health_and_keeps_the_cache(world, auto, usage, monkeypatch):
    from guildery.service._gh_sync import GhSync
    good = json.dumps({"gh": [gh_release("1.7.0")]})
    (HOME / "runtime").mkdir(exist_ok=True)
    (HOME / "runtime/console-gh.json").write_text(good)

    def down(self, open_prs):
        raise RuntimeError("gh: HTTP 502")
    monkeypatch.setattr(GhSync, "_releases", down)
    clock = Clock()
    lp = gateway_loops(clock)
    lp.step()
    wait_idle()
    assert (HOME / "runtime/console-gh.json").read_text() == good and "502" in rel.refresh()
    assert lp.health()["errors"] == {}      # ReleaseFlow.refresh garde son erreur (celle du cache) : la boucle n'a pas échoué


def test_a_task_that_raises_lands_in_health_errors(auto, monkeypatch):
    def boom():
        raise RuntimeError("gh en panne")
    clock = Clock()
    lp = Loops(clock=clock, active=lambda: False, sync=True,
               tasks={"remote": Task(lambda: None), "gh": Task(boom, threaded=True)}, on_takeover=[])
    lp.step(); clock.t += 11; lp.step()
    assert lp.health()["errors"] == {"gh": "RuntimeError: gh en panne"} and "gh" in lp.health()["last"]


def test_off_starts_nothing_even_with_everything_due(world, usage, monkeypatch):
    monkeypatch.delenv("GATEWAY_LOOPS", raising=False)
    clock = Clock()
    lp = Loops(clock=clock, active=lambda: False, sync=True)
    assert lp.start() is False
    for _ in range(3):
        clock.t += 200
        assert lp.step() == set()
    assert not (HOME / "runtime/console-gh.json").exists() and usage == []


def test_slow_task_runs_in_its_own_thread_and_does_not_double_start(auto):
    import threading
    release, started = threading.Event(), []
    def slow():
        started.append(1)
        release.wait(5)
    clock = Clock()
    lp = Loops(clock=clock, active=lambda: False, tasks={"remote": Task(lambda: None), "gh": Task(slow, threaded=True)}, on_takeover=[])
    lp.step(); clock.t += 11
    assert "gh" in lp.step()
    clock.t += 130                                   # gh dû à nouveau mais le précédent tourne encore
    assert "gh" not in lp.step() and len(started) == 1
    release.set()
    for _ in range(100):                             # le tour fini, la tâche peut repartir (elle ne tourne plus)
        clock.t += 130
        if "gh" in lp.step():
            break
        time.sleep(0.02)
    else:
        raise AssertionError("gh ne repart pas après sa fin")
    assert len(started) == 2


# --- deux vrais processus, une seule exécution -------------------------------------------------------------------------------------

def test_two_processes_never_duplicate(world, auto, usage, tmp_path):
    """Deux passerelles (deux vrais processus, mêmes fichiers) en `auto` + un faux `svc` partagé : tant que la « v1 » est active aucune n'écrit ;
    la v1 arrêtée, les deux voient « inactive », et chacune lance sa boucle : le verrou de fichier de l'archive et le verrou de lecture de chaque processus
    font qu'il n'y a qu'un enregistrement, une seule demande de post-mortem, un seul `wake`."""
    svc = tmp_path / "svc"
    state = tmp_path / "svc.code"
    svc.write_text(f"#!/bin/sh\nexit $(cat {state})\n")
    svc.chmod(svc.stat().st_mode | stat.S_IXUSR)
    state.write_text("0")                              # la v1 tourne
    out = tmp_path / "out"
    code = f'''
import json, sys, time
from guildery.service._gh_sync import GhSync
from guildery_gateway import loops, release_cmd_switch as sw
sw._wake = lambda: print("WAKE", flush=True)
rel = json.loads({json.dumps(json.dumps(merged_rel()))})
GhSync._releases = lambda self, open_prs: ([rel], {{"taken": ["{VERSION}"]}})
GhSync._open_prs = lambda self: []
GhSync._deps_open = lambda self, prs: []
GhSync._new_release_proposals = lambda self, v: None
GhSync._roadmap = lambda self, prs: None
loops.TURN_S = 0.1
lp = loops.Loops(tasks={{"gh": loops.Task(loops._gh), "remote": loops.Task(lambda: None)}}, owner_ttl_s=0.2)
lp.start()
time.sleep(6)
lp.stop()
h = lp.health()
print("OWNER", h["owner"], "ERR", h["errors"], flush=True)
'''
    env = {**os.environ, "GUILDERY_STATE_HOME": str(HOME), "PYTHONDONTWRITEBYTECODE": "1", "GATEWAY_LOOPS": "auto", "GATEWAY_LOOPS_SVC": str(svc),
           "PATH": os.environ["PATH"]}
    gateway = Path(__file__).resolve().parents[1]
    # `loops.Loops(...)` du sous-processus lit `svc_active` par défaut, donc GATEWAY_LOOPS_SVC
    procs = [subprocess.Popen([sys.executable, "-c", code], cwd=gateway, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    time.sleep(2.5)
    assert not (archive_dir() / f"{VERSION}.release.json").exists()   # la v1 tourne : personne n'a écrit
    state.write_text("3")                                              # la v1 s'arrête
    outs = [p.communicate(timeout=30) for p in procs]
    assert all(p.returncode == 0 for p in procs), outs
    assert all("OWNER gateway ERR {}" in o[0] for o in outs), outs
    assert sum(o[0].count("WAKE") for o in outs) == 1
    assert json.loads((archive_dir() / f"{VERSION}.release.json").read_text())["version"] == VERSION
    assert (archive_dir() / f"{VERSION}.request").read_text() == "\n"
    (archive_dir() / f"{VERSION}.release.json").unlink()
    (archive_dir() / f"{VERSION}.request").unlink(missing_ok=True)
