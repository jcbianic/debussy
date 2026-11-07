"""GET /api/services : le commit sur lequel tournent la console, la passerelle et le cœur, et la pointe de origin/main (versions_view.py).
Hermétique : un dépôt temporaire dont `origin` est un dépôt nu local, jamais le réseau."""
import subprocess
from pathlib import Path

import pytest

from guildery_gateway import versions_view as vv


def git(cwd, *args) -> str:
    r = subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                       capture_output=True, text=True, check=True)
    return r.stdout.strip()


def commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name)
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", name)
    return git(repo, "rev-parse", "HEAD")


class World:
    def __init__(self, root: Path):
        self.root = root
        self.origin = root / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True)
        self.home = root / "home"
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.home)], check=True)
        git(self.home, "remote", "add", "origin", str(self.origin))
        self.first = commit(self.home, "a")
        git(self.home, "push", "-q", "origin", "main")

    def other_pushes(self, name: str) -> str:
        """Quelqu'un d'autre pousse sur origin ; `home` ne l'a pas encore récupéré."""
        other = self.root / "other"
        if not other.exists():
            subprocess.run(["git", "clone", "-q", str(self.origin), str(other)], check=True)
        sha = commit(other, name)
        git(other, "push", "-q", "origin", "main")
        return sha


@pytest.fixture()
def world(tmp_path, monkeypatch):
    w = World(tmp_path)
    monkeypatch.setattr(vv, "state_home", lambda: w.home)
    monkeypatch.setattr(vv, "GATEWAY_COMMIT", w.first)
    monkeypatch.setattr(vv, "_spawn", lambda fn: fn())   # le rafraîchissement part en direct : pas de fil dans un test
    vv.reset()
    yield w
    vv.reset()


def calls(monkeypatch) -> list[tuple]:
    seen: list[tuple] = []
    real = vv._git

    def spy(home, *args, **kw):
        seen.append(args)
        return real(home, *args, **kw)
    monkeypatch.setattr(vv, "_git", spy)
    return seen


def test_everything_on_the_remote_tip_is_up_to_date(world):
    v = vv.view(console=world.first[:7]).dump()
    assert v["remote"] == {"sha": world.first[:7], "source": "live", "local": True}
    for piece in ("gateway", "core"):
        assert v[piece] == {"sha": world.first[:7], "relation": {"kind": "same"}, "missing": 0}
    assert v["console"] == {"sha": world.first[:7], "relation": {"kind": "same"}, "stale": False, "missing": 0}


def test_local_commits_not_pushed_put_the_core_ahead_and_leave_the_gateway_on_its_commit(world):
    second = commit(world.home, "b")
    v = vv.view().dump()
    assert v["core"] == {"sha": second[:7], "relation": {"kind": "ahead", "count": 1}, "missing": 0}
    assert v["gateway"] == {"sha": world.first[:7], "relation": {"kind": "same"}, "missing": 0}   # pas relancée : elle tourne encore sur l'ancien
    assert v["remote"]["sha"] == world.first[:7]


def test_a_remote_commit_not_fetched_yet_is_late_without_a_count_then_counted_after_the_fetch(world, monkeypatch):
    tip = world.other_pushes("c")
    monkeypatch.setattr(vv, "_live_tip", lambda home: tip)   # une pointe dont l'objet manque ici : le fetch ne peut plus le laisser absent
    v = vv.view().dump()
    assert v["remote"] == {"sha": tip[:7], "source": "live", "local": False}
    assert v["core"]["relation"] == {"kind": "unknown"}   # l'objet de la pointe n'est pas là : jamais deviné
    assert "missing" not in v["core"] and "missing" not in v["gateway"]
    git(world.home, "fetch", "-q", "origin")
    vv.reset()
    v = vv.view().dump()
    assert v["remote"]["local"] is True
    assert v["core"]["relation"] == {"kind": "behind", "count": 1} and v["gateway"]["relation"] == {"kind": "behind", "count": 1}
    assert v["core"]["missing"] == v["gateway"]["missing"] == 1


def test_a_push_elsewhere_is_counted_after_the_background_fetch(world):
    tip = world.other_pushes("c")
    v = vv.view().dump()
    assert v["remote"] == {"sha": tip[:7], "source": "live", "local": True}
    assert v["core"]["missing"] == 1


def test_the_fetch_writes_neither_fetch_head_nor_origin_main(world):
    tip = world.other_pushes("c")
    vv.view()
    assert not (world.home / ".git" / "FETCH_HEAD").exists()
    assert git(world.home, "rev-parse", "refs/remotes/origin/main") == world.first   # laissée à bin/sync
    assert git(world.home, "rev-parse", "refs/guildery/remote-main") == tip


def test_the_fetch_writes_no_tag_in_the_home(world):
    world.other_pushes("c")
    git(world.root / "other", "-c", "tag.gpgsign=false", "tag", "v1")
    git(world.root / "other", "push", "-q", "origin", "v1")
    vv.view()
    assert git(world.home, "tag", "--list") == ""


def test_diverged_histories_count_the_missing_commits(world):
    world.other_pushes("c")
    commit(world.home, "d")
    git(world.home, "fetch", "-q", "origin")
    core = vv.view().dump()["core"]
    assert core["relation"] == {"kind": "unknown"}   # la relation ne change pas : seul le compte est nouveau
    assert core["missing"] == 1


def test_ahead_only_misses_nothing(world):
    second = commit(world.home, "b")
    assert vv.view().dump()["core"] == {"sha": second[:7], "relation": {"kind": "ahead", "count": 1}, "missing": 0}


def test_no_origin_means_no_remote_tip_and_no_relation(world):
    git(world.home, "remote", "remove", "origin")
    v = vv.view(console=world.first[:7]).dump()
    assert v["remote"] == {"source": "none"}
    assert v["core"] == {"sha": world.first[:7], "relation": {"kind": "unknown"}}   # ni "missing" ni "local" sans pointe
    assert v["console"] == {"sha": world.first[:7], "relation": {"kind": "unknown"}, "stale": False}


def test_a_failing_fetch_falls_back_to_the_private_ref_then_origin_main(world, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(vv, "clock", lambda: now[0])
    tip = world.other_pushes("c")
    vv.view()   # écrit la ref privée
    git(world.home, "remote", "set-url", "origin", str(world.root / "disparu.git"))
    vv.reset()
    v = vv.view().dump()
    assert v["remote"]["source"] == "fetched" and v["remote"]["sha"] == tip[:7]
    assert v["core"]["relation"] == {"kind": "behind", "count": 1}
    git(world.home, "update-ref", "-d", "refs/guildery/remote-main")
    now[0] += vv.FAIL_TTL_S + 1
    v = vv.view().dump()
    assert v["remote"]["source"] == "fetched" and v["remote"]["sha"] == world.first[:7]   # refs/remotes/origin/main


def test_the_remote_tip_is_not_fetched_again_within_the_ttl(world, monkeypatch):
    seen = calls(monkeypatch)
    now = [1000.0]
    monkeypatch.setattr(vv, "clock", lambda: now[0])
    fetches = lambda: len([a for a in seen if "fetch" in a])   # les arguments commencent par -c gc.auto=0
    vv.view()
    vv.view()
    assert fetches() == 1
    now[0] += vv.TTL_S + 1
    vv.view()
    assert fetches() == 2


def test_the_remote_tip_is_kept_ten_minutes():
    assert vv.TTL_S == 600


def test_the_fetch_is_bounded_in_time(world, monkeypatch):
    seen: list[dict] = []
    real = vv._git
    monkeypatch.setattr(vv, "_git", lambda home, *a, **kw: (seen.append({"a": a, **kw}), real(home, *a, **kw))[1])
    vv.view()
    (fetch,) = [s for s in seen if "fetch" in s["a"]]
    assert fetch["timeout"] <= 30


def _fetch_env(monkeypatch) -> dict:
    seen: list[dict] = []
    real = subprocess.run

    def run(cmd, *a, **kw):
        if "fetch" in cmd:
            seen.append(kw["env"])
        return real(cmd, *a, **kw)

    monkeypatch.setattr(vv.subprocess, "run", run)
    vv.view()
    (env,) = seen
    return env


def test_the_fetch_never_prompts_for_an_ssh_passphrase(world, monkeypatch):
    monkeypatch.delenv("GIT_SSH_COMMAND", raising=False)
    env = _fetch_env(monkeypatch)
    assert env["GIT_TERMINAL_PROMPT"] == "0"
    assert "BatchMode=yes" in env["GIT_SSH_COMMAND"]


def test_the_fetch_keeps_the_ssh_command_the_user_already_set(world, monkeypatch):
    monkeypatch.setenv("GIT_SSH_COMMAND", "ssh -i /k")
    assert _fetch_env(monkeypatch)["GIT_SSH_COMMAND"] == "ssh -i /k"


def test_a_page_open_never_waits_for_the_remote(world, monkeypatch):
    seen = calls(monkeypatch)
    pending: list = []
    monkeypatch.setattr(vv, "_spawn", pending.append)   # le rafraîchissement n'a pas tourné
    world.other_pushes("c")
    git(world.home, "fetch", "-q", "origin")
    v = vv.view().dump()
    assert [a for a in seen if "fetch" in a] == []
    assert v["remote"]["source"] == "fetched" and len(pending) == 1
    vv.view()
    assert len(pending) == 1   # un seul rafraîchissement à la fois
    pending[0]()
    assert vv.view().dump()["remote"]["source"] == "live"


def test_the_gateway_commit_is_read_once_from_the_code_tree(world, tmp_path):
    assert vv._capture(world.home) == world.first
    assert vv._capture(tmp_path / "pas-un-depot") is None


def test_a_console_build_that_is_not_a_commit_is_ignored(world):
    assert "console" not in vv.view(console="dev").dump()
    assert "console" not in vv.view(console="--output=x").dump()
    assert vv.view(console="ab12cd3").dump()["console"] == {"sha": "ab12cd3", "relation": {"kind": "unknown"}}   # inconnue d'ici : pas de compte


def test_the_route_serves_the_view_read_only(world, client):
    r = client.get("/api/services", params={"console": world.first[:7]})
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert r.json()["console"] == {"sha": world.first[:7], "relation": {"kind": "same"}, "stale": False, "missing": 0}
    assert client.post("/api/services").status_code == 405


# ── console.stale et build : le build de la console est-il en retard sur son code ? (la règle de needs_build de bin/land) ──
def commit_at(repo: Path, path: str) -> str:
    f = repo / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(path)
    git(repo, "add", path)
    git(repo, "commit", "-q", "-m", path)
    return git(repo, "rev-parse", "HEAD")


def stale(world, console: str | None):
    return vv.view(console=console).dump().get("console", {}).get("stale", "absent")


def test_a_console_commit_after_the_build_makes_it_stale(world):
    built = commit_at(world.home, "core/console2/app/a.vue")
    assert stale(world, built[:7]) is False
    commit_at(world.home, "core/console2/app/b.vue")
    assert stale(world, built[:7]) is True


@pytest.mark.parametrize("path", ["core/console2/gateway/guildery_gateway/x.py", "core/console2/README.md", "core/console2/app/notes.md", "core/src/guildery/x.py"])
def test_commits_that_need_no_build_leave_the_console_fresh(world, path):
    built = commit_at(world.home, "core/console2/app/a.vue")
    commit_at(world.home, path)
    assert stale(world, built[:7]) is False


def test_an_unknown_or_non_ancestor_build_is_unknown_not_false(world):
    commit_at(world.home, "core/console2/app/a.vue")
    git(world.home, "checkout", "-q", "-b", "side", world.first)
    side = commit_at(world.home, "core/console2/app/side.vue")
    git(world.home, "checkout", "-q", "main")
    assert "stale" not in vv.view(console=side[:7]).dump()["console"]   # sur une autre branche : pas un ancêtre de HEAD
    assert "stale" not in vv.view(console="deadbeef").dump().get("console", {})   # sha inconnu
    assert "console" not in vv.view(console="dev").dump()                        # buildId de dev : pas un sha


def test_the_view_does_not_say_stale_for_the_gateway_nor_the_core(world):
    commit_at(world.home, "core/console2/app/a.vue")
    v = vv.view(console=world.first[:7]).dump()
    assert "stale" not in v["gateway"] and "stale" not in v["core"]


def write_build(world, text: str) -> None:
    f = world.home / "runtime/console2-build.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)


def test_build_is_the_state_json_as_written(world):
    write_build(world, '{"state":"failed","sha":"abc1234","at":"2026-11-07T10:00:00Z","error":"la reconstruction a échoué"}')
    assert vv.view().dump()["build"] == {"state": "failed", "sha": "abc1234", "at": "2026-11-07T10:00:00Z", "error": "la reconstruction a échoué"}
    write_build(world, '{"state":"ok","sha":"abc1234","at":"2026-11-07T10:00:00Z"}')
    assert vv.view().dump()["build"] == {"state": "ok", "sha": "abc1234", "at": "2026-11-07T10:00:00Z"}


@pytest.mark.parametrize("text", [None, "", "{pas du json", "[]", '{"state":"inconnu"}'])
def test_build_is_absent_when_the_json_is_missing_or_unreadable(world, text):
    if text is not None:
        write_build(world, text)
    assert "build" not in vv.view().dump()
