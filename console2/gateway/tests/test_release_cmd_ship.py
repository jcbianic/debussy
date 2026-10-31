"""A5 : `ship-merge` (fusion d'une release dans main). Aucun test n'appelle le vrai `gh` : un faux `gh` est posé en tête du PATH (il journalise ses
arguments, ne sait faire que `pr merge` et `issue list`, et échoue bruyamment sur tout autre appel), et la lecture de GitHub de la v1
(`fetch_releases`...) est remplacée par un « monde » factice. Rien n'est écrit hors de l'état factice (conftest).

1. D'ABORD la concurrence (risque O5) : `refresh_gh` et `archive()` tournent dans deux processus (la v1 et la passerelle) sans verrou commun.
2. Puis chaque refus de la v1 (aucun merge appelé), le cas nominal (arguments exacts de `gh`, message de trace), l'accès et la session."""
import json
import os
import stat
import threading
import time
from pathlib import Path

import pytest
from test_commands import JSON, gw, post, restore, signed_in, tree, wakes  # noqa: F401
from test_releases import gh_release

from conftest import HOME
from guildery_gateway import release_cmd_ship as ship
from guildery_gateway import release_commands as rc
from guildery_gateway import releases as rel
from guildery_gateway import v1

FAKE_GH = '''#!/usr/bin/env python3
import json, os, sys
d = os.environ["FAKE_GH_DIR"]
open(os.path.join(d, "calls.log"), "a").write(json.dumps(sys.argv[1:]) + "\\n")
a = sys.argv[1:]
if a[:2] == ["pr", "merge"]:
    rc = int(open(os.path.join(d, "merge.rc")).read()) if os.path.exists(os.path.join(d, "merge.rc")) else 0
    if rc:
        sys.stderr.write("GraphQL: Head branch was modified. Review and try the merge again. (mergePullRequest)")
        sys.exit(rc)
    open(os.path.join(d, "merged"), "w").write("1")
    print("merged")
elif a[:2] == ["issue", "list"]:
    print("[]")
else:
    sys.stderr.write("faux gh : appel inattendu " + repr(a))
    sys.exit(97)
'''
VERSION, HEAD = "1.6.0", "a" * 40
MERGED_MAIN = {"number": 42, "url": "u/42", "title": "release 1.6.0", "merged": "2026-10-31T10:00:00Z", "mergedAt": "2026-10-31T10:00:00Z"}
TO_MAIN = {"number": 42, "url": "u/42", "title": "release 1.6.0", "draft": False, "mergeable": "MERGEABLE", "merge_state": "CLEAN", "updated": "2026-10-31T09:00:00Z",
           "closes": [], "mentions": [], "labels": []}


class World:
    """Ce que GitHub dit, pour la v1 : la release 1.6.0 avec sa PR vers main, ou déjà fusionnée (le faux `gh pr merge` pose un marqueur)."""

    def __init__(self, fake: Path):
        self.fake, self.fetches, self.head, self.stale_merged = fake, 0, HEAD, False

    def fetch_releases(self, open_prs):
        self.fetches += 1
        merged = self.stale_merged or (self.fake / "merged").exists()
        r = gh_release(VERSION, head=self.head, to_main=None if merged else dict(TO_MAIN), merged_main=dict(MERGED_MAIN) if merged else None)
        m = v1.load()
        # comme la vraie : une release rangée n'est plus lue (sauf lecture périmée, faite avant que l'autre processus ne range)
        if (m.RS.ARCHIVES / f"{VERSION}.release.json").exists() and not self.stale_merged:
            return [], []
        return [r], [VERSION]

    def calls(self) -> list[list[str]]:
        p = self.fake / "calls.log"
        return [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []

    def merges(self) -> list[list[str]]:
        return [c for c in self.calls() if c[:2] == ["pr", "merge"]]


@pytest.fixture()
def world(tmp_path, monkeypatch, wakes):
    fake = tmp_path / "fakebin"
    fake.mkdir()
    gh = fake / "gh"
    gh.write_text(FAKE_GH)
    gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{fake}:{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_GH_DIR", str(fake))
    import shutil
    assert shutil.which("gh") == str(gh)   # le vrai gh est masqué
    m = v1.load()
    w = World(fake)
    monkeypatch.setattr(m, "fetch_releases", w.fetch_releases)
    for name, val in (("open_release_prs", lambda: []), ("deps_open", lambda prs: []), ("new_release_proposals", lambda versions: None),
                      ("fetch_roadmap", lambda prs: None), ("igit", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("pas de git ici")))):
        monkeypatch.setattr(m, name, val)
    monkeypatch.setitem(m.CACHE, "security_t", time.time())
    monkeypatch.setitem(m.CACHE, "gh", None)
    monkeypatch.setitem(m.CACHE, "gh_error", "")
    monkeypatch.setattr(ship, "_recent", {})
    # la garde d'archive est posée sur le module de la v1 au premier merge : on la retire après le test
    orig = v1_archive(m)
    yield w
    m.archive = orig
    for p in (HOME / "runtime/console-gh.json", HOME / "runtime/archive.lock"):
        p.unlink(missing_ok=True)
    rel.forget()
    wait_idle(m)


def wait_idle(m, timeout=5.0):
    """Le refresh que le merge lance en arrière-plan (thread de la v1) est fini."""
    end = time.time() + timeout
    while time.time() < end:
        if not m.GH_LOCK.locked():
            return
        time.sleep(0.02)
    raise AssertionError("refresh_gh tourne encore")


def archive_dir() -> Path:
    return HOME / "bridge/archives"


def ready(monkeypatch, ok=True):
    """La Livraison est verte (les contrôles eux-mêmes sont ceux de la v1, non testés ici) ou non."""
    m = v1.load()
    real = m.release_view

    def view(r, *a, **k):
        v = real(r, *a, **k)
        return v | {"ship": {"ready": ok, "checks": [{"id": "ci", "label": "CI finale", "level": "ok" if ok else "bad"}]}}
    monkeypatch.setattr(m, "release_view", view)


# ───────────────────────── 1. concurrence : deux processus, un cache GitHub, une archive ─────────────────────────

def merged_rel() -> dict:
    return gh_release(VERSION, to_main=None, merged_main=dict(MERGED_MAIN))


def v1_archive(m):
    """L'archive() de la v1 telle quelle, comme l'autre processus (la v1) l'exécute."""
    a = getattr(m.archive, "__wrapped__", m.archive)
    return getattr(a, "unlocked", a)   # le corps sans verrou ni garde : l'écriture brute


def test_the_hazard_is_real_the_v1_archive_alone_redeposits_a_consumed_post_mortem_request(world, monkeypatch):
    """Sans la garde : la v1 range la release, son post-mortem consomme `.request`, puis l'autre processus (lecture périmée) range à nouveau :
    `.request` revient, donc un second post-mortem. C'est ce que la passerelle doit empêcher."""
    m = v1.load()
    calls = []
    monkeypatch.setattr(m, "wake", lambda: calls.append(1))
    v1_archive(m)(merged_rel())
    request = archive_dir() / f"{VERSION}.request"
    assert request.exists()
    request.unlink()   # bin/postmortem l'a consommée
    v1_archive(m)(merged_rel())
    assert request.exists() and len(calls) == 2   # le danger


def test_the_guarded_archive_is_idempotent_against_the_other_process(world, monkeypatch):
    m = v1.load()
    calls = []
    monkeypatch.setattr(m, "wake", lambda: calls.append(1))
    ship._guard_archive(m)
    v1_archive(m)(merged_rel())            # l'autre processus (la v1) range la release...
    (archive_dir() / f"{VERSION}.request").unlink()   # ... son post-mortem consomme la demande...
    record = (archive_dir() / f"{VERSION}.release.json").read_bytes()
    world.stale_merged = True
    m.refresh_gh()                         # ... et la passerelle, sur une lecture périmée, voit encore la release fusionnée
    assert m.CACHE["gh_error"] == "" and world.fetches == 1
    assert not (archive_dir() / f"{VERSION}.request").exists()   # pas de second post-mortem
    assert (archive_dir() / f"{VERSION}.release.json").read_bytes() == record   # archived_at intact
    assert calls == [1]                    # un seul wake (celui de l'autre processus)


def test_concurrent_archives_in_the_gateway_write_once(world, monkeypatch):
    m = v1.load()
    calls, writes = [], []
    monkeypatch.setattr(m, "wake", lambda: calls.append(1))
    original = v1_archive(m)

    def slow(rel_):
        writes.append(1)
        time.sleep(0.05)   # élargit la fenêtre
        original(rel_)
    guarded = ship.guard(m, slow)
    threads = [threading.Thread(target=lambda: guarded(merged_rel())) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(writes) == 1 and calls == [1]
    assert json.loads((archive_dir() / f"{VERSION}.release.json").read_text())["version"] == VERSION
    assert (archive_dir() / f"{VERSION}.request").read_text() == "\n"


def test_two_real_processes_racing_leave_one_valid_record(world):
    """Quatre vrais processus (la v1 chargée dans chacun, même état) rangent la même release en même temps : un seul enregistrement valide,
    jamais de fichier à moitié écrit, un seul `wake`. Ce sont des processus de la passerelle ; la v1 elle-même ne prend pas ce verrou (voir l'en-tête du module)."""
    import subprocess
    import sys
    gateway = Path(__file__).resolve().parents[1]
    code = ("import sys, json; from guildery_gateway import v1, release_cmd_ship as s\n"
            "m = v1.load(); m.wake = lambda: print('WAKE'); s._guard_archive(m)\n"
            "m.archive(json.loads(sys.argv[1]))\n")
    env = {**os.environ, "GUILDERY_STATE_HOME": str(HOME), "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("GUILDERY_HOME", None)
    procs = [subprocess.Popen([sys.executable, "-c", code, json.dumps(merged_rel())], env=env, cwd=gateway, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(4)]
    outs = [p.communicate(timeout=120) for p in procs]
    assert [p.returncode for p in procs] == [0, 0, 0, 0], outs
    assert sum(o[0].count("WAKE") for o in outs) == 1   # un seul processus a rangé, les autres ont vu l'enregistrement
    assert json.loads((archive_dir() / f"{VERSION}.release.json").read_text())["version"] == VERSION
    assert not list(archive_dir().glob("*.tmp"))


def test_a_v1_process_and_a_gateway_process_racing_write_one_archive_and_wake_once(world):
    """Fenêtre fermée : deux vrais processus v1 (archive() nue, bin/console) et deux processus passerelle (archive() gardée) rangent la même release
    en même temps, l'écriture élargie (0,4 s) sous le verrou : un seul enregistrement, un seul `wake`, un seul dépôt de `.request`."""
    import subprocess
    import sys
    gateway = Path(__file__).resolve().parents[1]
    code = ("import sys, json, time; from guildery_gateway import v1, release_cmd_ship as s\n"
            "m = v1.load(); m.wake = lambda: print('WAKE')\n"
            "real = m.release_sessions; m.release_sessions = lambda *a, **k: (time.sleep(0.4), real(*a, **k))[1]\n"
            "if sys.argv[2] == 'gateway': s._guard_archive(m)\n"
            "time.sleep(max(0, float(sys.argv[3]) - time.time()))\n"
            "m.archive(json.loads(sys.argv[1]))\n")
    env = {**os.environ, "GUILDERY_STATE_HOME": str(HOME), "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("GUILDERY_HOME", None)
    start = str(time.time() + 3)
    procs = [subprocess.Popen([sys.executable, "-c", code, json.dumps(merged_rel()), who, start], env=env, cwd=gateway,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for who in ("v1", "gateway", "v1", "gateway")]
    outs = [p.communicate(timeout=120) for p in procs]
    assert [p.returncode for p in procs] == [0, 0, 0, 0], outs
    assert sum(o[0].count("WAKE") for o in outs) == 1
    assert json.loads((archive_dir() / f"{VERSION}.release.json").read_text())["version"] == VERSION
    assert (archive_dir() / f"{VERSION}.request").read_text() == "\n"
    assert not list(archive_dir().glob("*.tmp"))


# ───────────────────────── 2. la commande ─────────────────────────

BODY = {"kind": "ship-merge", "id": VERSION, "head": HEAD}


def test_a_green_release_is_merged_with_the_exact_gh_arguments_and_leaves_a_trace(world, monkeypatch):
    ready(monkeypatch)
    before = set(tree())
    r = post(gw(), BODY)
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == VERSION
    m = v1.load()
    (merge,) = world.merges()
    assert merge[:3] == ["pr", "merge", "42"] and merge[-3:] == ["--squash", "--match-head-commit", HEAD] and "-R" in merge
    new = [HOME / p for p in set(tree()) - before if p.startswith("bridge/inbox")]
    assert len(new) == 1
    text = new[0].read_text()
    assert "via: console" in text and f"release: {VERSION}" in text and "mergée dans main depuis la console (#42, squash" in text
    wait_idle(m)
    assert (archive_dir() / f"{VERSION}.release.json").exists()   # la relecture d'après-merge range la release (une fois)
    assert (archive_dir() / f"{VERSION}.request").exists()
    assert all(c[0] in ("pr", "issue") for c in world.calls())     # jamais un autre appel de gh


def test_a_second_identical_command_is_a_conflict_and_merges_nothing_more(world, monkeypatch):
    ready(monkeypatch)
    assert post(gw(), BODY).status_code == 200
    r = post(gw(), BODY)
    assert r.status_code == 409 and "vient d'être demandée" in r.json()["error"]["message"]
    assert len(world.merges()) == 1


def test_a_branch_that_moved_is_refused_and_gh_merge_is_never_called(world, monkeypatch):
    ready(monkeypatch)
    world.head = "b" * 40
    r = post(gw(), BODY)
    assert r.status_code == 409 and "la branche a bougé" in r.json()["error"]["message"] and "bbbbbbbb" in r.json()["error"]["message"]
    assert world.merges() == []
    assert not any(p.startswith("bridge/inbox") and p.endswith(".md") and "mergée" in (HOME / p).read_text() for p in tree())


def test_a_release_that_is_not_all_green_is_refused(world, monkeypatch):
    ready(monkeypatch, ok=False)
    r = post(gw(), BODY)
    assert r.status_code == 409 and r.json()["error"]["message"].startswith("pas tout vert : CI finale")
    assert world.merges() == []


def test_the_real_ship_checks_of_the_v1_refuse_a_bare_release(world):
    """Sans surcharge de release_view : une release sans grill, revue ni CI n'est pas prête, et rien n'est fusionné."""
    r = post(gw(), BODY)
    assert r.status_code == 409 and r.json()["error"]["message"].startswith("pas tout vert")
    assert world.merges() == []


def test_an_unknown_release_is_a_400_on_id(world, monkeypatch):
    ready(monkeypatch)
    r = post(gw(), {**BODY, "id": "9.9.9"})
    assert r.status_code == 400 and r.json()["error"]["field"] == "id" and "release inconnue" in r.json()["error"]["message"]
    assert world.merges() == []


def test_github_silent_is_a_503_and_nothing_is_merged(world, monkeypatch):
    m = v1.load()

    def boom(prs):
        raise RuntimeError("rate limit")
    monkeypatch.setattr(m, "fetch_releases", boom)
    r = post(gw(), BODY)
    assert r.status_code == 503 and "GitHub ne répond pas" in r.json()["error"]["message"]
    assert world.merges() == []


def test_a_refusal_from_github_is_a_409_with_its_message(world, monkeypatch):
    ready(monkeypatch)
    (world.fake / "merge.rc").write_text("1")
    r = post(gw(), BODY)
    assert r.status_code == 409 and "GitHub refuse le merge" in r.json()["error"]["message"] and "Head branch was modified" in r.json()["error"]["message"]
    assert len(world.merges()) == 1
    assert not (archive_dir() / f"{VERSION}.release.json").exists()
    assert not any("mergée" in (HOME / p).read_text() for p in tree() if p.startswith("bridge/inbox") and p.endswith(".md"))


def test_a_gh_timeout_is_a_503(world, monkeypatch):
    import subprocess
    ready(monkeypatch)
    m = v1.load()
    real = m.subprocess.run

    def run(cmd, *a, **k):
        if cmd[:3] == ["gh", "pr", "merge"]:
            raise subprocess.TimeoutExpired(cmd, 120)
        return real(cmd, *a, **k)
    monkeypatch.setattr(m.subprocess, "run", run)
    r = post(gw(), BODY)
    assert r.status_code == 503 and "avant de réessayer" in r.json()["error"]["message"]


def test_invalid_commands_are_refused_without_reaching_github(world):
    for bad in ({**BODY, "head": "xyz"}, {**BODY, "head": ""}, {**BODY, "id": "../x"}, {**BODY, "id": 5}, {**BODY, "extra": 1}, {"kind": "ship-merge", "id": VERSION}):
        r = post(gw(), bad)
        assert r.status_code == 400 and r.json()["error"]["code"] == "invalid", bad
    assert world.calls() == [] and world.fetches == 0


def test_a_merge_already_in_flight_refuses_the_next_one(world, monkeypatch):
    ready(monkeypatch)
    started, release = threading.Event(), threading.Event()
    m = v1.load()
    real = m.act

    def slow(path, d):
        started.set()
        release.wait(5)
        return real(path, d)
    monkeypatch.setattr(m, "act", slow)
    out = {}
    t = threading.Thread(target=lambda: out.update(r=post(gw(), BODY)))
    t.start()
    assert started.wait(5)
    r = post(gw(), {**BODY, "id": "1.7.0"})
    assert r.status_code == 409 and "déjà en cours" in r.json()["error"]["message"]
    release.set()
    t.join()
    assert out["r"].status_code == 200 and len(world.merges()) == 1


def test_access_and_session_are_checked_before_anything(world, monkeypatch):
    ready(monkeypatch)
    before = tree()
    assert post(gw(session=False), BODY).status_code == 401
    assert post(gw("203.0.113.9"), BODY).status_code == 403
    assert world.calls() == [] and world.fetches == 0 and tree() == before


def test_the_command_is_announced_by_the_releases_view():
    assert "ship-merge" in rc.HANDLERS and rc.HANDLERS["ship-merge"] is ship.ship_merge
