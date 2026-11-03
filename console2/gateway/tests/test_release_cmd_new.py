"""A6 : `release-new` (« Nouvelle release ») par l'acte de la v1 (/api/release/new), sur l'état factice. Un faux `gh` en tête du PATH (il journalise
ses arguments et ne sait que les appels `api` du lancement) : aucun test ne touche GitHub. Un message exactement dans bridge/inbox, la direction
enregistrée, chaque refus de la v1 sans écriture, 403 et 401 sans écriture, doublon de 30 s."""
import json
import time
import os
import stat
from pathlib import Path

import pytest
from conftest import HOME
from test_commands import JSON, gw, meta, post, restore, signed_in, tree, wakes, written  # noqa: F401

from guildery.service.release_flow import KINDS as FLOW_KINDS
from guildery_gateway import release_commands as rc
from guildery_gateway import releases as rel
from guildery_gateway import v1

FAKE_GH = '''#!/usr/bin/env python3
import json, os, sys
d = os.environ["FAKE_GH_DIR"]
a = sys.argv[1:]
open(os.path.join(d, "calls.log"), "a").write(json.dumps(a) + "\\n")
def conf(name, default):
    p = os.path.join(d, name)
    return json.load(open(p)) if os.path.exists(p) else default
url = next((x for x in a[1:] if x.startswith("repos/")), "")
post = "-X" in a
if a[:1] != ["api"]:
    sys.stderr.write("faux gh : appel inattendu " + repr(a)); sys.exit(97)
if "fail" in conf("mode.json", {}) and conf("mode.json", {})["fail"] in " ".join(a):
    sys.stderr.write("HTTP 403: rate limit"); sys.exit(1)
if "matching-refs" in url:
    print(json.dumps(conf("refs.json", [])))
elif "milestones?" in url:
    print(json.dumps(conf("milestones.json", [])))
elif post and url.endswith("/milestones"):
    print("{}")
elif "git/ref/heads/main" in url:
    print(json.dumps({"object": {"sha": "0123456789abcdef0123456789abcdef01234567"}}))
elif post and url.endswith("/git/refs"):
    print("{}")
else:
    sys.stderr.write("faux gh : appel inattendu " + repr(a)); sys.exit(97)
'''
V = "mineure-x1"


@pytest.fixture()
def fake(tmp_path, monkeypatch, wakes):
    d = tmp_path / "fakebin"
    d.mkdir()
    gh = d / "gh"
    gh.write_text(FAKE_GH)
    gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{d}:{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_GH_DIR", str(d))
    import shutil
    assert shutil.which("gh") == str(gh)
    from guildery.service.release_flow import ReleaseFlow
    refreshed = []
    monkeypatch.setattr(ReleaseFlow, "refresh", lambda self, wait=True: refreshed.append(1) or "")
    rel.reset()
    rel.forget()
    yield type("F", (), {"dir": d, "refreshed": refreshed, "set": lambda self, name, v: (d / name).write_text(json.dumps(v)),
                         "calls": lambda self: [json.loads(x) for x in (d / "calls.log").read_text().splitlines()] if (d / "calls.log").exists() else []})()
    rel.forget()


def new(c, version=V, text="Refondre l'accueil", **kw):
    return post(c, {"kind": "release-new", "version": version, "text": text, **kw})


def prio_file() -> Path:
    return HOME / "operating/release-priorities.json"


def test_release_new_is_served_and_announced():
    assert "release-new" in rc.HANDLERS and "release-new" in FLOW_KINDS
    assert "release-new" in rel.listing().dump()["commands"]


def test_nominal_creates_milestone_and_branch_then_one_message_to_product(fake, wakes):
    r = new(gw(), issues=[7, 3, 7], note="pour commencer")
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == V, r.json()
    posts = [c for c in fake.calls() if "-X" in c]
    assert [c[3].rsplit("/", 1)[-1] for c in posts] == ["milestones", "refs"]
    assert ["-f", f"title={V}"] == posts[0][-2:]
    assert posts[1][-4:] == ["-f", f"ref=refs/heads/release/{V}", "-f", "sha=0123456789abcdef0123456789abcdef01234567"]
    [f] = written()
    m, body = meta(f)
    assert m["to"] == "product" and m["from"] == "director" and m["via"] == "console" and m["channel"] == "console"
    assert m["thread"] == f"scope-{V}" and m["release"] == V
    assert "Direction : Refondre l'accueil" in body and "#3, #7" in body and "pour commencer" in body and f"release/{V}" in body and "01234567" in body
    assert "Refondre l'accueil" in prio_file().read_text()
    assert len(wakes) == 1 and fake.refreshed == [1]
    prio_file().unlink(missing_ok=True)


def test_an_empty_direction_is_the_v1_message_asking_for_help(fake):
    assert new(gw(), text="").status_code == 200
    [f] = written()
    assert "Pas encore de direction" in meta(f)[1]
    assert not prio_file().exists() or V not in json.loads(prio_file().read_text())


@pytest.mark.parametrize("body,field", [({"version": "1.7.0"}, "version"), ({"version": "patch-"}, "version"), ({"version": "minor-x"}, "version"),
                                        ({"text": "x" * 201}, "text"), ({"text": "a\nb"}, "text"), ({"note": 5}, "note"), ({"note": "x" * 3001}, "note"),
                                        ({"issues": list(range(1, 14))}, "issues"), ({"issues": [0]}, "issues"), ({"issues": "3"}, "issues"), ({"nope": 1}, "nope")])
def test_malformed_commands_are_400_and_write_nothing(body, field, fake, wakes):
    before = tree()
    r = post(gw(), {"kind": "release-new", "version": V, "text": "t", **body})
    assert r.status_code == 400 and r.json()["error"]["field"] == field and tree() == before
    assert not fake.calls() and not wakes and not fake.refreshed


def test_an_already_delivered_release_is_refused_by_the_v1_without_a_github_call(fake, wakes):
    archive = HOME / "bridge/archives" / f"{V}.release.json"
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_text("{}")
    before = tree()
    r = new(gw())
    assert r.status_code == 409 and "déjà livrée" in r.json()["error"]["message"]
    assert tree() == before and not fake.calls() and not wakes
    archive.unlink()


def test_an_existing_branch_is_refused_and_nothing_is_created(fake, wakes):
    fake.set("refs.json", [{"ref": f"refs/heads/release/{V}"}])
    before = tree()
    r = new(gw())
    assert r.status_code == 409 and f"release/{V} existe déjà" in r.json()["error"]["message"]
    assert not [c for c in fake.calls() if "-X" in c] and tree() == before and not wakes and not fake.refreshed


def test_a_closed_milestone_is_refused(fake, wakes):
    fake.set("milestones.json", [{"title": V, "state": "closed"}])
    before = tree()
    r = new(gw())
    assert r.status_code == 409 and "fermé" in r.json()["error"]["message"]
    assert not [c for c in fake.calls() if "-X" in c] and tree() == before and not wakes


def test_an_open_planned_milestone_is_reused_not_recreated(fake):
    fake.set("milestones.json", [{"title": V, "state": "open"}])
    assert new(gw()).status_code == 200
    assert not [c for c in fake.calls() if c[-2:] == ["-f", f"title={V}"]]
    assert "celui qui était prévu" in meta(written()[0])[1]


def test_github_failing_is_503_and_writes_nothing(fake, wakes):
    fake.set("mode.json", {"fail": "git/refs"})
    before = tree()
    r = new(gw())
    assert r.status_code == 503 and r.json()["error"]["code"] == "unavailable" and "GitHub" in r.json()["error"]["message"]
    assert tree() == before and not wakes and not fake.refreshed


def test_a_duplicate_within_30_seconds_is_refused_once(fake, wakes):
    assert new(gw()).status_code == 200
    again = new(gw())
    assert again.status_code == 409 and "vient d'être demandé" in again.json()["error"]["message"]
    assert len(written()) == 1 and len([c for c in fake.calls() if "-X" in c]) == 2


def test_the_duplicate_guard_lets_go_after_30_seconds(monkeypatch, fake):
    t = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: t[0])
    assert new(gw()).status_code == 200
    t[0] += 31
    # la v1 elle-même refuserait un vrai second lancement (la branche existe) : le faux GitHub la montre absente
    assert new(gw()).status_code == 200


def test_a_refused_launch_does_not_arm_the_duplicate_guard(fake):
    fake.set("refs.json", [{"ref": f"refs/heads/release/{V}"}])
    assert new(gw()).status_code == 409
    fake.set("refs.json", [])
    assert new(gw()).status_code == 200


def test_no_access_and_no_session_write_nothing(fake, wakes):
    before = tree()
    assert new(gw("203.0.113.9")).status_code == 403
    assert new(gw(session=False)).status_code == 401
    assert tree() == before and not fake.calls() and not wakes
