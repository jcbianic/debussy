import re
import time

from fastapi.testclient import TestClient

from debussy.board import BoardLimits
from debussy.kernel.caller import Caller
from debussy.kernel.director import Credentials
from debussy.kernel.instance import Instance, debussy_version
from debussy.kernel.instance import read as read_instance
from debussy.kernel.settings import Settings
from debussy.session import SessionLimits, Start, Tell
from debussy_gateway import director, openapi
from debussy_gateway.app import create_app


def client(world):
    return TestClient(create_app(world.debussy, sweep_every=0))


def test_create_list_detail_message_stop_archive(world):
    c = client(world)
    r = c.post("/sessions", json={"name": "alpha", "text": "salut", "start": {"cwd": "/w"}})
    assert r.status_code == 201 and r.json()["outcome"] == "started"
    run = r.json()["run"]
    listing = c.get("/sessions").json()
    assert listing["sessions"][0]["name"] == "alpha" and listing["capacity"]["running"] == 1
    world.agent.say(run, "en cours")
    world.agent.finish(run, result="fait", cost=0.1)
    world.sessions.sweep()
    d = c.get("/sessions/alpha").json()
    assert d["session"]["status"] == "done" and d["runs"][0]["result"] == "fait"
    r = c.post("/sessions/alpha/messages", json={"text": "encore"})
    assert r.json()["outcome"] == "resumed"
    stopped = c.post("/sessions/alpha/stop", json={"reason": "fin"}).json()
    assert stopped["killed"] and c.get("/sessions/alpha").json()["runs"][-1]["stop_reason"] == "fin"
    archived = c.post("/sessions/alpha/archive", json={"reason": "rangée"}).json()
    assert archived["name"] == "alpha" and archived["archived_at"]
    assert c.get("/sessions").json()["sessions"] == []


def test_errors_map_to_http(world):
    c = client(world)
    assert c.get("/sessions/ghost").status_code == 404
    assert c.post("/sessions/ghost/messages", json={"text": "x"}).status_code == 404
    assert c.post("/sessions", json={"name": "Bad Name", "text": "x"}).status_code == 422
    assert c.post("/sessions", json={"name": "a", "text": "x", "start": {"title": "a\nb"}}).status_code == 422
    world.paused = True
    assert c.post("/sessions", json={"name": "a", "text": "x"}).status_code == 409
    assert c.post("/sessions", json={"name": "a", "text": ""}).status_code == 422


def test_creating_reuses_the_name_of_an_archived_session(world):
    c = client(world)
    c.post("/sessions", json={"name": "alpha", "text": "x"})
    assert c.post("/sessions", json={"name": "alpha", "text": "y"}).status_code == 409  # not archived
    c.post("/sessions/alpha/archive")
    assert c.post("/sessions", json={"name": "alpha", "text": "y"}).status_code == 201


def test_health(world):
    assert client(world).get("/health").json() == {"ok": True}


def test_the_limits_are_the_bricks_own_and_hide_no_session(world):
    c = client(world)
    assert c.get("/limits").json() == {"session": {"title": SessionLimits().title}, "board": {"id": BoardLimits().id}}
    c.post("/sessions", json={"name": "limits", "text": "x", "start": {"cwd": "/w"}})
    assert c.get("/sessions/limits").json()["session"]["name"] == "limits"


def test_the_listing_carries_id_owner_role_thread_and_archived_ones_on_demand(world):
    c = client(world)
    c.post("/sessions", json={"name": "alpha", "text": "x", "start": {"thread": "fil-1", "role": "checker", "owner": "ticket:3"}})
    c.post("/sessions", json={"name": "beta", "text": "x"})
    c.post("/sessions/beta/archive", json={"reason": "fin"})
    s = c.get("/sessions").json()["sessions"]
    assert [x["name"] for x in s] == ["alpha"]
    assert (s[0]["owner"], s[0]["requester"], s[0]["role"], s[0]["thread"]) == ("ticket:3", "director", "checker", "fil-1")
    assert s[0]["id"].startswith("id-")
    every = c.get("/sessions", params={"all": "true"}).json()["sessions"]
    assert {x["name"]: x["archived"] for x in every} == {"alpha": False, "beta": True}
    for params in ({"thread": "fil-1"}, {"role": "checker"}, {"owner": "ticket:3"}):
        assert [x["name"] for x in c.get("/sessions", params=params).json()["sessions"]] == ["alpha"]
    assert c.get("/sessions", params={"status": "sleeping"}).status_code == 422
    assert c.get("/sessions", params={"owner": "engine:x"}).status_code == 422


def test_detail_has_messages_runs_and_steps(world):
    c = client(world)
    run = c.post("/sessions", json={"name": "alpha", "text": "salut"}).json()["run"]
    world.agent.say(run, "je lis")
    d = c.get("/sessions/alpha", params={"steps": 5}).json()
    assert d["messages"][0]["body"] == "salut" and d["messages"][0]["sender"] == "director"
    assert d["runs"][0]["n"] == 1 and d["steps"] == [{"kind": "say", "text": "je lis"}]
    assert c.get("/sessions/alpha", params={"steps": 0}).json()["steps"] == []


def test_a_message_to_a_busy_session_is_queued(world):
    c = client(world)
    c.post("/sessions", json={"name": "alpha", "text": "x"})
    assert c.post("/sessions/alpha/messages", json={"text": "y"}).json()["outcome"] == "queued"
    assert c.get("/sessions/alpha").json()["session"]["pending"] == 1


def test_a_message_to_an_archived_session_wakes_it(world):
    c = client(world)
    run = c.post("/sessions", json={"name": "alpha", "text": "x"}).json()["run"]
    world.agent.finish(run)
    world.sessions.sweep()
    c.post("/sessions/alpha/archive")
    assert c.post("/sessions/alpha/messages", json={"text": "y"}).json()["outcome"] == "resumed"
    assert c.post("/sessions/ghost/stop").status_code == 404 and c.post("/sessions/ghost/archive").status_code == 404


def test_the_session_is_addressable_by_uuid(world):
    c = client(world)
    sid = c.post("/sessions", json={"name": "alpha", "text": "x"}).json()["session"]
    assert c.get(f"/sessions/{sid}").json()["session"]["name"] == "alpha"


def test_a_held_message_is_reported_with_its_reason(world):
    small = type(world)(cap=1)
    c = TestClient(create_app(small.debussy, sweep_every=0))
    c.post("/sessions", json={"name": "a", "text": "x"})
    t = c.post("/sessions", json={"name": "b", "text": "y"}).json()
    assert t["outcome"] == "held" and "1 sessions en cours" in t["why"]
    assert c.get("/sessions").json()["capacity"] == {"running": 1, "cap": 1, "waiting": 1, "paused": False}


def test_the_background_pass_settles_runs(world):
    import time

    with TestClient(create_app(world.debussy, sweep_every=0.05)) as c:
        run = c.post("/sessions", json={"name": "alpha", "text": "x"}).json()["run"]
        world.agent.finish(run, result="fait")
        for _ in range(60):
            if c.get("/sessions/alpha").json()["session"]["status"] == "done":
                break
            time.sleep(0.05)
        assert c.get("/sessions/alpha").json()["runs"][0]["result"] == "fait"


def test_stop_without_a_reason_kills_the_run_and_keeps_the_session(world):
    c = client(world)
    c.post("/sessions", json={"name": "alpha", "text": "x"})
    stopped = c.post("/sessions/alpha/stop").json()
    assert stopped["killed"]
    d = c.get("/sessions/alpha").json()
    assert d["session"]["status"] == "stopped" and not d["session"]["archived"]
    assert c.post("/sessions/alpha/messages", json={"text": "reprends"}).json()["outcome"] == "resumed"


def test_a_session_can_be_created_without_a_name_and_with_an_effort(world):
    c = client(world)
    r = c.post("/sessions", json={"text": "salut", "start": {"cwd": "/w", "model": "opus", "effort": "high"}})
    assert r.status_code == 201 and r.json()["name"].startswith("session-")
    assert c.get(f"/sessions/{r.json()['name']}").json()["session"]["effort"] == "high"
    assert c.post("/sessions", json={"text": "x", "start": {"effort": "enormous"}}).status_code == 422


def test_a_failing_pass_is_logged_and_the_next_one_runs(world, caplog):
    import time

    calls = []

    def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("boom")
        return {}

    object.__setattr__(world.debussy, "sweep", flaky)  # a frozen dataclass: its pass replaced for this test only
    with TestClient(create_app(world.debussy, sweep_every=0.02)):
        for _ in range(100):
            if len(calls) >= 2:
                break
            time.sleep(0.02)
    assert len(calls) >= 2 and "the engine's pass failed" in caplog.text


def test_main_serves_on_the_gateway_port_and_asks_the_director_s_key(monkeypatch, tmp_path):
    import uvicorn

    from debussy_gateway import app

    seen: dict[str, object] = {}
    monkeypatch.setattr(uvicorn, "run", lambda a, host, port: seen.update(app=a, host=host, port=port))
    monkeypatch.setenv("DEBUSSY_GATEWAY_PORT", "4123")
    monkeypatch.setenv("DEBUSSY_RUNTIME", str(tmp_path))
    app.main()
    assert (seen["host"], seen["port"]) == ("127.0.0.1", 4123)
    c = TestClient(seen["app"])  # type: ignore[arg-type]
    assert c.get("/limits").status_code == 401
    key = Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path)}).director.key()  # the one it read, made at its first need
    assert c.post("/director", json={"key": key}).status_code == 204 and c.get("/limits").status_code == 200


def door(world, tmp_path, monkeypatch=None):
    """The gateway with the Director's credentials in `tmp_path/director`, its key `la-cle`, no login set; no pause after a wrong try."""
    credentials = Credentials(tmp_path / "director")
    (tmp_path / "director").mkdir(exist_ok=True)
    (tmp_path / "director" / "director.key").write_text("la-cle\n")
    if monkeypatch:
        monkeypatch.setattr(director, "PAUSE", 0)
    return TestClient(create_app(world.debussy, credentials=credentials, sweep_every=0)), credentials


def test_without_the_director_s_key_every_route_but_health_and_director_answers_401(world, tmp_path):
    c, _ = door(world, tmp_path)
    for method, path in (("get", "/sessions"), ("post", "/sessions"), ("get", "/instance"), ("get", "/nowhere"), ("get", "/docs")):
        r = c.request(method, path, json={"name": "a", "text": "x"})
        assert r.status_code == 401 and r.json()["code"] == "UNAUTHENTICATED", path
    assert c.get("/health").json() == {"ok": True}
    assert c.get("/director").json() == {"director": False, "asks": "key"}
    assert c.get("/sessions", headers={"cookie": f"{director.cookie('la-cle')}=une-autre"}).status_code == 401


def test_the_key_given_sets_the_cookie_that_opens_every_route(world, tmp_path, monkeypatch):
    c, _ = door(world, tmp_path, monkeypatch)
    wrong = c.post("/director", json={"key": "une autre"})
    assert wrong.status_code == 401 and wrong.json()["code"] == "WRONG_KEY" and not wrong.cookies
    r = c.post("/director", json={"key": "la-cle"})
    assert r.status_code == 204
    set_cookie = r.headers["set-cookie"]
    assert set_cookie.startswith(director.cookie("la-cle") + "=") and "HttpOnly" in set_cookie and "samesite=lax" in set_cookie.lower()
    assert "Max-Age=86400" in set_cookie and "la-cle" not in set_cookie  # a day's session, not the key
    assert c.get("/director").json() == {"director": True, "asks": "key"}  # the client keeps the cookie, as a browser does
    assert c.post("/sessions", json={"name": "alpha", "text": "salut", "start": {"cwd": "/w"}}).status_code == 201


def test_a_session_lasts_a_day_and_the_gateway_holds_its_end(world, tmp_path):
    (c, _), name = door(world, tmp_path), director.cookie("la-cle")
    over = director.session("la-cle", now=time.time() - director.AGE - 1)  # given a day ago and a second
    assert c.get("/sessions", headers={"cookie": f"{name}={over}"}).status_code == 401  # whatever the browser keeps
    fresh = director.session("la-cle", now=time.time())
    assert c.get("/sessions", headers={"cookie": f"{name}={fresh}"}).status_code == 200
    until, _, signature = fresh.partition(".")
    later = f"{int(until) + director.AGE}.{signature}"  # an end pushed back, without the key to sign it
    assert c.get("/director", headers={"cookie": f"{name}={later}"}).json()["director"] is False
    assert c.get("/director", headers={"cookie": f"{name}=la-cle"}).json()["director"] is False  # the key itself is no session


def test_once_the_director_s_login_is_set_it_opens_the_door_and_the_key_no_more(world, tmp_path, monkeypatch):
    c, credentials = door(world, tmp_path, monkeypatch)
    credentials.set_login("jc", "un mot de passe")
    assert c.get("/director").json() == {"director": False, "asks": "login"}
    for given in ({"key": "la-cle"}, {"name": "jc", "password": "un autre"}, {"name": "quelqu'un", "password": "un mot de passe"}):
        wrong = c.post("/director", json=given)
        assert wrong.status_code == 401 and wrong.json()["code"] == "WRONG_LOGIN" and not wrong.cookies, given
    r = c.post("/director", json={"name": "jc", "password": "un mot de passe"})
    assert r.status_code == 204 and r.headers["set-cookie"].startswith(director.cookie("la-cle") + "=")  # signed by the key
    assert c.get("/director").json() == {"director": True, "asks": "login"} and c.get("/sessions").status_code == 200


def test_a_wrong_try_waits_before_it_is_answered(world, tmp_path, monkeypatch):
    c, _ = door(world, tmp_path)
    monkeypatch.setattr(director, "PAUSE", 0.2)
    began = time.monotonic()
    assert c.post("/director", json={"key": "une autre"}).status_code == 401
    assert time.monotonic() - began >= 0.2


def test_two_instances_keep_their_cookies_apart():
    assert director.cookie("une") != director.cookie("autre") and director.cookie("une").startswith("debussy-")


def test_without_a_key_asked_everyone_is_the_director(world):
    c = client(world)
    assert c.get("/director").json() == {"director": True, "asks": "key"}
    r = c.post("/director", json={"key": "n'importe"})
    assert r.status_code == 204 and "set-cookie" not in r.headers


def test_the_detail_is_light_and_the_trace_is_its_own_route(world):
    c = client(world)
    run = c.post("/sessions", json={"name": "alpha", "text": "salut", "start": {"cwd": "/w"}}).json()["run"]
    world.agent.call(run, "Read", "/w/a.py", output="42 lignes")
    world.agent.edit(run, "/w/a.py", "x\n", "y\n")
    world.agent.init(run, model="claude-sonnet-x")
    world.agent.usage(run, used=1000, window=200_000)
    light = c.get("/sessions/alpha").json()
    assert set(light) == {"session", "runs", "messages", "steps"} and "tools" not in light["runs"][0]
    t = c.get("/sessions/alpha/trace").json()
    assert t["runs"][0]["tools"][0]["name"] == "Read" and t["runs"][0]["tools"][0]["output"] == "42 lignes"
    assert t["changes"][0]["path"] == "/w/a.py" and (t["changes"][0]["added"], t["changes"][0]["removed"]) == (1, 1)
    assert t["context"] == {"used": 1000, "window": 200_000, "model": "claude-sonnet-x"} and t["workspace"]["cwd"] == "/w"
    assert c.get("/sessions/ghost/trace").status_code == 404


def test_the_tree_of_a_session_is_its_family_from_the_root(world):
    c = client(world)
    mother = c.post("/sessions", json={"name": "lead", "text": "pilote", "start": {"cwd": "/w"}}).json()
    kid = world.sessions.tell(
        Tell(name="impl", text="le brief exact", start=Start(cwd="/w", title="Partie A", role="writer")),
        Caller("session", mother["session"]),
    )
    t = c.get("/sessions/impl/tree").json()
    assert (t["root"], t["focus"], t["partial"]) == (mother["session"], kid.session, False)
    assert [(s["name"], s["depth"], s["title"], s["role"]) for s in t["sessions"]] == [
        ("lead", 0, "", ""),
        ("impl", 1, "Partie A", "writer"),
    ]
    brief = t["messages"][-1]
    assert (brief["body"], brief["sender_name"], brief["sender_run"], brief["session"], brief["run"]) == (
        "le brief exact",
        "lead",
        1,
        kid.session,
        1,
    )
    assert t["links"] == [
        {
            "owner": mother["session"],
            "session": kid.session,
            "steps": [{"at": brief["at"], "message": brief["id"], "run": None}],
            "down": 1,
            "up": 0,
            "results": 0,
        }
    ]
    assert brief["link"] == 0 and t["sessions"][1]["link"] == 0 and t["messages"][0]["link"] is None


def test_the_tree_of_a_session_that_does_not_exist_is_a_404(world):
    assert client(world).get("/sessions/ghost/tree").status_code == 404


def test_annotate_changes_the_title_and_maps_its_errors(world):
    c = client(world)
    c.post("/sessions", json={"name": "alpha", "text": "x", "start": {"cwd": "/w"}})
    r = c.post("/sessions/alpha/annotate", json={"title": "Un titre"})
    assert r.status_code == 200 and r.json()["title"] == "Un titre" and r.json()["name"] == "alpha"
    assert c.get("/sessions/alpha").json()["session"]["title"] == "Un titre"
    assert c.post("/sessions/alpha/annotate", json={"title": ""}).json()["title"] == ""
    assert c.post("/sessions/alpha/annotate", json={"title": "a\nb"}).status_code == 422
    assert c.post("/sessions/ghost/annotate", json={"title": "x"}).status_code == 404


def test_the_listing_is_a_page_with_a_total_a_search_and_status_groups(world):
    c = client(world)
    for n in "abcde":
        c.post("/sessions", json={"name": n, "text": "x", "start": {"cwd": f"/work/{n}"}})
    page = c.get("/sessions", params={"limit": 2, "offset": 2}).json()
    assert [s["name"] for s in page["sessions"]] == ["c", "b"] and page["total"] == 5
    assert c.get("/sessions", params={"q": "/work/d"}).json()["total"] == 1
    assert c.get("/sessions", params={"status": "ongoing"}).json()["total"] == 5
    assert c.get("/sessions", params={"status": "ended"}).json()["total"] == 0
    assert c.get("/sessions", params={"status": "sleeping"}).status_code == 422
    assert c.get("/sessions", params={"limit": -1}).status_code == 422
    assert c.get("/sessions", params={"limit": 500}).status_code == 422  # a page is never the whole ledger
    assert len(c.get("/sessions").json()["sessions"]) == 5 and "total" in c.get("/sessions").json()


def test_the_listing_gives_the_roots_their_sub_sessions_an_order_and_the_state_of_the_sessions(world):
    c = client(world)
    c.post("/sessions", json={"name": "root", "text": "x", "start": {}})
    c.post("/sessions", json={"name": "sub", "text": "x", "start": {"owner": "session:root"}})
    roots = c.get("/sessions", params={"roots": True}).json()
    assert [(s["name"], s["sub_sessions"]) for s in roots["sessions"]] == [("root", 1)] and roots["total"] == 1
    assert [s["name"] for s in c.get("/sessions", params={"owner": "session:root"}).json()["sessions"]] == ["sub"]
    assert [s["name"] for s in c.get("/sessions", params={"sort": "name", "asc": True}).json()["sessions"]] == ["root", "sub"]
    assert c.get("/sessions", params={"sort": "size"}).status_code == 422
    assert roots["summary"] == {"statuses": {"starting": 2}, "spent_day": 0.0, "spent_week": 0.0}


def test_instance_says_which_debussy_runs_and_for_which_instance(world, tmp_path):
    bare = {
        "debussy": debussy_version(),
        "checkout": None,
        "commit": None,
        "instance": None,
        "runtime": "/nonexistent/runtime",
        "updatable": False,
    }
    assert client(world).get("/instance").json() == bare
    i = Instance(folder=tmp_path, id="acme", name="Acme", version="0.1.0")
    src = world.remote("jcbianic/debussy")  # Debussy's checkout: a repository with a commit
    d = world.debussy_for(Settings(home=src, runtime=tmp_path / "state", instance=i))
    j = TestClient(create_app(d, sweep_every=0)).get("/instance").json()
    assert (j["checkout"], j["runtime"], j["updatable"]) == (str(src), str(tmp_path / "state"), True)
    assert re.fullmatch(r"[0-9a-f]{7,}", j["commit"])  # the commit that runs, its short hash
    assert j["instance"] == {
        "folder": str(tmp_path),
        "id": "acme",
        "name": "Acme",
        "version": "0.1.0",
        "icon": None,
        "product": None,
        "dev": False,
    }


def test_update_check_lists_the_versions_published_above_the_running_one(world):
    c = client(world)
    assert c.get("/instance/update").json()["up_to_date"] is True
    world.published[:] = ["0.0.0", "0.1.0", "0.0.1"]
    j = c.get("/instance/update", params={"fresh": True}).json()
    assert (j["by"], j["running"], j["latest"], j["behind"], j["up_to_date"]) == ("tag", "0.0.0", "0.1.0", ["0.0.1", "0.1.0"], False)


def test_an_unreachable_upstream_is_404(world):
    world.upstream_down = True
    r = client(world).get("/instance/update")
    assert r.status_code == 404 and r.json()["code"] == "UPSTREAM"


def kept_client(world, tmp_path):
    """The gateway for an instance defined in `tmp_path/demo`, its state in `tmp_path/state`."""
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "debussy.toml").write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n')
    d = world.debussy_for(Settings(home=None, runtime=tmp_path / "state", instance=read_instance(tmp_path / "demo")))
    return TestClient(create_app(d, sweep_every=0))


def test_the_console_starts_sessions_of_the_instance_one_per_subject(world, tmp_path):
    c = kept_client(world, tmp_path)
    defined = c.get("/instance").json()["instance"]
    st = c.get("/instance/upkeep").json()
    assert st == {
        "sessions": [],
        "defined": defined,
        "problem": "",
        "changed": False,
        "changes": [],
        "restarting": False,
        "updating": False,
        "last": None,
        "paused": False,
        "product": None,
        "attention": st["attention"],
    }
    assert [(a["kind"], a["act"]) for a in st["attention"]] == [("no_product", "start"), ("no_session", "start")]
    first = c.post("/instance/sessions", json={})
    assert first.status_code == 200 and first.json()["outcome"] == "started"
    second = c.post("/instance/sessions", json={"text": "Et le README ?"}).json()
    assert second["outcome"] == "started" and second["session"] != first.json()["session"]
    sessions = c.get("/instance/upkeep").json()["sessions"]
    assert [(s["role"], s["title"]) for s in sessions] == [("instance", "Et le README ?"), ("instance", "L'instance Démo")]


def test_the_console_asks_a_restart_and_sees_it_asked(world, tmp_path):
    c = kept_client(world, tmp_path)
    r = c.post("/instance/restart")
    assert r.status_code == 202 and r.json()["asked_at"] and c.get("/instance/upkeep").json()["restarting"] is True
    (tmp_path / "demo" / "debussy.toml").write_text("[instance]\n")
    assert c.post("/instance/restart").status_code == 422 and c.get("/instance/upkeep").json()["problem"]


def test_bare_there_is_no_instance_to_keep(world):
    c = client(world)
    assert c.post("/instance/sessions", json={"text": "x"}).status_code == 404
    assert c.post("/instance/restart").status_code == 404
    assert c.get("/instance/icon").status_code == 404 and c.get("/instance/product").status_code == 404


def test_the_console_checks_the_product_and_finds_it_in_what_waits(world, tmp_path):
    c = kept_client(world, tmp_path)
    assert c.get("/instance/product").json()["code"] == "NO_PRODUCT"  # « Démo » has none
    (tmp_path / "demo" / "debussy.toml").write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\nproduct = "acme/demo"\n')
    d = world.debussy_for(Settings(home=None, runtime=tmp_path / "state", instance=read_instance(tmp_path / "demo")))
    c = TestClient(create_app(d, sweep_every=0))
    world.product_down = "remote: Repository not found."
    j = c.get("/instance/product").json()
    assert (j["product"], j["reachable"], j["why"]) == ("acme/demo", False, "remote: Repository not found.") and j["checked_at"]
    st = c.get("/instance/upkeep").json()
    assert st["product"] == j and st["attention"][0]["kind"] == "unreachable"


def test_the_instance_s_icon_is_served_from_its_folder(world, tmp_path):
    c = kept_client(world, tmp_path)
    assert c.get("/instance/icon").json()["code"] == "NO_ICON"
    (tmp_path / "demo" / "logo.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    with (tmp_path / "demo" / "debussy.toml").open("a") as f:
        f.write('icon = "logo.svg"\n')
    d = world.debussy_for(Settings(home=None, runtime=tmp_path / "state", instance=read_instance(tmp_path / "demo")))
    r = TestClient(create_app(d, sweep_every=0)).get("/instance/icon")
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg") and r.text.startswith("<svg")
    assert "sandbox" in r.headers["content-security-policy"]  # opened on its own, it runs nothing


def test_the_console_sends_a_new_icon_and_the_favicon_is_drawn_from_it(world, tmp_path):
    c = kept_client(world, tmp_path)
    assert c.get("/instance/favicon").json()["code"] == "NO_ICON"
    svg = b"<svg xmlns='http://www.w3.org/2000/svg'/>"
    r = c.put("/instance/icon", content=svg, headers={"content-type": "image/svg+xml"})
    assert r.status_code == 200 and r.json()["icon"] == "icon.svg"
    assert (tmp_path / "demo" / "icon.svg").read_bytes() == svg
    assert c.get("/instance/upkeep").json()["changes"] == [{"field": "icon", "running": None, "defined": "icon.svg"}]
    bad = c.put("/instance/icon", content=b"plain", headers={"content-type": "image/png"})
    assert bad.status_code == 422 and bad.json()["code"] == "BAD_ICON"
    d = world.debussy_for(Settings(home=None, runtime=tmp_path / "state", instance=read_instance(tmp_path / "demo")))
    f = TestClient(create_app(d, sweep_every=0)).get("/instance/favicon")  # restarted: the definition names it
    assert f.status_code == 200 and f.headers["content-type"].startswith("image/svg+xml") and "data:image/svg+xml;base64," in f.text


def test_bare_there_is_no_icon_to_send(world):
    assert client(world).put("/instance/icon", content=b"x", headers={"content-type": "image/png"}).status_code == 404


def test_the_openapi_says_every_field_of_a_view_is_there():
    schemas = openapi.document()["components"]["schemas"]
    for view in ("SessionView", "Tree", "Trace", "CardView", "Limits", "SessionLimits"):
        assert set(schemas[view]["required"]) == set(schemas[view]["properties"]), view  # the console never guesses a missing field
    assert "owner" not in schemas["Start"].get("required", [])  # a request's defaults stay optional


def test_update_gives_the_last_check_and_a_fresh_one_on_demand(world):
    c = client(world)
    world.published[:] = ["0.1.0"]
    assert c.get("/instance/update").json()["behind"] == ["0.1.0"]  # nothing known yet: checked now
    world.published[:] = ["0.1.0", "0.2.0"]
    assert c.get("/instance/update").json()["behind"] == ["0.1.0"]  # the last check, as the gateway keeps it
    assert c.get("/instance/update", params={"fresh": True}).json()["behind"] == ["0.1.0", "0.2.0"]


def test_the_gateway_checks_the_updates_at_start_and_logs_a_failed_check(world, caplog):
    world.published[:] = ["0.3.0"]
    with TestClient(create_app(world.debussy, sweep_every=0, update_every=0.02)):
        for _ in range(100):
            if world.instance._updates.last is not None:
                break
            time.sleep(0.02)
    assert world.instance._updates.last is not None and world.instance._updates.last.latest == "0.3.0"

    world.upstream_down = True
    with TestClient(create_app(world.debussy, sweep_every=0, update_every=0.02)):
        for _ in range(100):
            if "the update check failed" in caplog.text:
                break
            time.sleep(0.02)
    assert "the update check failed" in caplog.text and world.instance._updates.last.latest == "0.3.0"  # the last check stays


def test_the_console_asks_an_update_of_a_debussy_run_from_its_checkout(world, tmp_path):
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "debussy.toml").write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n')
    defined = read_instance(tmp_path / "demo")
    checkout = world.debussy_for(Settings(home=tmp_path / "src", runtime=tmp_path / "state", instance=defined))
    c = TestClient(create_app(checkout, sweep_every=0))
    r = c.post("/instance/update")
    assert r.status_code == 202 and r.json()["asked_at"] and c.get("/instance/upkeep").json()["updating"] is True
    installed = world.debussy_for(Settings(home=None, runtime=tmp_path / "state2", instance=defined))
    r = TestClient(create_app(installed, sweep_every=0)).post("/instance/update")
    assert r.status_code == 409 and r.json()["code"] == "INSTALLED"
    assert client(world).post("/instance/update").status_code == 404  # bare
