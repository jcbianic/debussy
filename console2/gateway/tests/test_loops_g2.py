"""G2 : les tâches GitHub, archives, quota, portes et résumés tenues par la passerelle (loops.py). Faux `gh` (celui de test_release_cmd_ship), faux `bin/usage`,
horloge et svc simulés. Rien n'est écrit hors de l'état factice. (GitHub et les archives : ReleaseFlow.refresh ; les portes et les résumés : encore la v1.)"""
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

from conftest import HOME
from guildery_gateway import loops, v1
from guildery_gateway import releases as rel
from guildery_gateway.loops import Loops, Task

USAGE = '''#!/bin/sh
echo "$@" >> "$FAKE_USAGE_LOG"
case "$1" in
  check) exit ${FAKE_USAGE_CHECK:-0} ;;
  --json) echo '{"lost_at_reset": 0.5}' ;;
  *) echo "pace ok" ;;
esac
'''


class Clock:
    def __init__(self, t=2_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture()
def usage(tmp_path, monkeypatch):
    """bin/usage factice dans l'état (la v1 le cherche sous HOME/bin)."""
    m = v1.load()
    d = HOME / "bin"
    d.mkdir(exist_ok=True)
    f = d / "usage"
    f.write_text(USAGE)
    f.chmod(f.stat().st_mode | stat.S_IXUSR)
    log = tmp_path / "usage.log"
    monkeypatch.setenv("FAKE_USAGE_LOG", str(log))
    yield log
    f.unlink()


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


def runs(log):
    return log.read_text().splitlines() if log.exists() else []


def test_gh_archives_a_merged_release_once_and_rewrites_the_cache(world, auto, usage):
    (world.fake / "merged").write_text("1")                    # GitHub dit : fusionnée dans main
    clock = Clock()
    lp = gateway_loops(clock)
    started = lp.step()
    assert {"remote", "gh"} <= started and lp.errors == {}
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


def test_pace_calls_bin_usage_every_300_s_only(world, auto, usage):
    clock = Clock()
    lp = gateway_loops(clock)
    lp.step()
    n = len([l for l in runs(usage) if l == ""])
    assert n == 1                                    # premier passage : dû
    for dt in (60, 120, 100):                        # 280 s au total
        clock.t += dt if dt != 100 else 100
        lp.step()
    assert len([l for l in runs(usage) if l == ""]) == 1
    clock.t += 21                                    # > 300 s depuis le dernier
    lp.step()
    assert len([l for l in runs(usage) if l == ""]) == 2


def test_open_gate_calls_gates_pass_and_closed_ones_do_not(world, auto, usage, monkeypatch):
    m = v1.load()
    seen = []
    monkeypatch.setattr(m, "gates_pass", lambda recs: seen.append([p.name for p, _ in recs]))
    clock = Clock()
    lp = gateway_loops(clock)
    lp.step()
    assert seen == []                                # aucune archive : rien à passer
    (archive_dir()).mkdir(parents=True, exist_ok=True)
    rec = {"version": "1.5.9", "merged_main": {"merged": "2026-10-30T10:00:00Z"}, "gates": {"merged": True}}
    (archive_dir() / "1.5.9.release.json").write_text(json.dumps(rec))
    clock.t += 601
    lp.step()
    assert seen == [["1.5.9.release.json"]]
    clock.t += 10
    lp.step()
    assert len(seen) == 1                            # pas avant GATES_EVERY
    (archive_dir() / "1.5.9.release.json").unlink()


def test_summaries_follow_the_v1_rules(world, auto, usage, monkeypatch):
    m = v1.load()
    generated = []
    monkeypatch.setattr(m, "relsum_generate", lambda v: generated.append(v))
    rel_ = gh_release("1.7.0")
    (HOME / "runtime").mkdir(exist_ok=True)
    (HOME / "runtime/console-gh.json").write_text(json.dumps({"gh": [rel_]}))   # ce que la dernière lecture a écrit : les résumés le relisent
    monkeypatch.setattr(rel, "refresh", lambda wait=True: "")     # on n'étudie ici que la règle des résumés
    monkeypatch.setattr(m, "budget_mode", lambda k: "normal")
    clock = Clock()

    def fresh_loops():
        lp = gateway_loops(clock)
        clock.t += 1
        return lp

    # sous PAUSE : aucun appel
    m.PAUSE.parent.mkdir(exist_ok=True)
    m.PAUSE.write_text("")
    try:
        lp = fresh_loops()
        lp.step()
        assert generated == []
    finally:
        m.PAUSE.unlink()
    # mode frugal : aucun appel
    monkeypatch.setattr(m, "budget_mode", lambda k: "frugal")
    clock.t += 1000
    lp = fresh_loops(); lp.step()
    assert generated == []
    # au-dessus du rythme (bin/usage check échoue) : aucun appel
    monkeypatch.setattr(m, "budget_mode", lambda k: "normal")
    monkeypatch.setenv("FAKE_USAGE_CHECK", "1")
    clock.t += 1000
    lp = fresh_loops(); lp.step()
    assert generated == []
    # le rythme le permet : un résumé
    monkeypatch.setenv("FAKE_USAGE_CHECK", "0")
    clock.t += 1000
    lp = fresh_loops(); lp.step()
    assert lp.errors == {}, lp.errors
    assert generated == ["1.7.0"]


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
    assert lp.errors == {}      # ReleaseFlow.refresh garde son erreur (celle du cache) : la boucle n'a pas échoué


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
    assert not (HOME / "runtime/console-gh.json").exists() and runs(usage) == []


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
    for _ in range(100):
        if not lp.running:
            break
        time.sleep(0.02)
    assert lp.running == set()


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
loops.OWNER_TTL_S = 0.2
loops.TURN_S = 0.1
lp = loops.Loops(tasks={{"gh": loops.Task(loops._gh), "remote": loops.Task(lambda: None)}})
lp.start()
time.sleep(6)
lp.stop()
print("OWNER", lp.owner, "ERR", lp.errors, flush=True)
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
