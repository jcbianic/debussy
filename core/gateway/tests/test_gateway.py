import os
import re
import subprocess
import time
import warnings

import pytest
from fastapi.testclient import TestClient

from debussy.board import BoardLimits
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.instance import Instance, debussy_version
from debussy.kernel.instance import read as read_instance
from debussy.kernel.settings import Settings
from debussy.schema import MIGRATIONS
from debussy.session import Kit, LaunchTerms, SessionLimits, Start, Tell
from debussy_gateway import openapi
from debussy_gateway.app import create_app


def test_a_session_is_created_told_stopped_and_archived_as_the_director(client, world):
    r = client.post("/sessions", json={"name": "alpha", "text": "salut", "start": {"cwd": "/w"}})
    assert r.status_code == 201 and r.json()["outcome"] == "started" and r.json()["name"] == "alpha"
    assert world.sessions.get("alpha").session.requester == "director"
    assert client.post("/sessions/alpha/messages", json={"text": "encore"}).json()["outcome"] == "queued"
    assert world.sessions.get("alpha").messages[-1].sender == "director"  # the Director, the route's caller
    stopped = client.post("/sessions/alpha/stop", json={"reason": "fin"}).json()
    assert stopped["killed"] and client.get("/sessions/alpha").json()["runs"][-1]["stop_reason"] == "fin"
    assert client.post("/sessions/alpha/stop").status_code == 200  # a reason is optional
    archived = client.post("/sessions/alpha/archive", json={"reason": "rangée"}).json()
    assert archived["name"] == "alpha" and archived["archived_at"]
    assert client.post("/sessions/alpha/archive").status_code == 200


def test_a_run_is_served_with_the_debussy_that_launched_it(client, contract):
    client.post("/sessions", json={"name": "alpha", "text": "salut", "start": {"cwd": "/w"}})
    run = client.get("/sessions/alpha").json()["runs"][-1]
    assert run["debussy"].startswith(debussy_version())
    assert "debussy" in contract["components"]["schemas"]["RunView"]["required"]


def test_a_session_is_served_with_the_text_in_force_and_a_resume_with_another_text_is_not_applied(client, world):
    alma = Kit(agent="lead", persona="Tu t'appelles Alma.", instructions="Tu mènes.")
    bruno = Kit(agent="lead", persona="Tu t'appelles Bruno.", instructions="Tu mènes.")
    world.sessions._terms = lambda owner, role: LaunchTerms(at=0.7, kit=alma)
    told = world.sessions.tell(
        Tell(owner="ticket:7", role="lead", name="s", text="go", start=Start(cwd="/w", instructions="Brief.", kit=alma)), DIRECTOR
    )
    world.agent.finish(told.run)
    world.sessions.sweep()
    world.sessions._terms = lambda owner, role: LaunchTerms(at=0.7, kit=bruno)
    world.sessions.tell(Tell(name="s", text="encore"), DIRECTOR)
    body = client.get("/sessions/s").json()
    assert [r["applied"] for r in body["runs"]] == [True, False]
    assert body["instructions"] == {
        "kept": True,
        "agent": "lead",
        "run": 1,
        "persona": "Tu t'appelles Alma.",
        "text": "Tu mènes.",
        "brief": "Brief.",
    }


def test_a_session_is_created_without_a_start_a_name_or_an_effort_and_is_told_by_name_or_id(client):
    r = client.post("/sessions", json={"text": "salut"})  # no `start`: the route gives the default one
    assert r.status_code == 201 and r.json()["name"].startswith("session-")
    assert client.post("/sessions", json={"text": "x", "start": {"effort": "high"}}).status_code == 201
    assert client.get(f"/sessions/{r.json()['session']}").json()["session"]["name"] == r.json()["name"]
    filed = client.post("/sessions", json={"files": [{"name": "n.txt", "data": "bm90ZXM="}]})  # base64, and files alone are a first message
    assert filed.status_code == 201
    assert client.get(f"/sessions/{filed.json()['session']}").json()["messages"][-1]["files"][0]["name"].endswith("n.txt")


def test_a_refusal_of_a_brick_is_404_422_or_409_with_its_code_and_reason(client, world):
    missing = client.get("/sessions/ghost")
    assert (missing.status_code, missing.json()["code"]) == (404, "NOT_FOUND") and missing.json()["detail"]
    invalid = client.post("/sessions", json={"name": "Bad Name", "text": "x"})
    assert invalid.status_code == 422 and invalid.json()["code"] and invalid.json()["detail"]
    world.paused = True
    refused = client.post("/sessions", json={"name": "a", "text": "x"})
    assert refused.status_code == 409 and refused.json()["detail"]
    for verb in ("messages", "stop", "archive", "annotate"):
        assert client.post(f"/sessions/ghost/{verb}", json={"text": "x"}).status_code == 404
    for path in ("trace", "tree"):
        assert client.get(f"/sessions/ghost/{path}").status_code == 404


def test_health(client):
    assert client.get("/health").json() == {"ok": True}


def test_the_limits_are_the_bricks_own(client):
    limits = SessionLimits()
    assert client.get("/limits").json() == {
        "session": {"title": limits.title, "file_bytes": limits.file_bytes, "files": limits.files},
        "board": {"id": BoardLimits().id, "icons": BoardLimits().icons, "colors": BoardLimits().colors},
        "extensions": {},
    }


def test_the_listing_passes_its_filters_to_the_brick_and_hides_the_archived_unless_asked(client):
    client.post("/sessions", json={"name": "alpha", "text": "x", "start": {"thread": "fil-1", "role": "checker", "owner": "ticket:3"}})
    client.post("/sessions", json={"name": "beta", "text": "x"})
    client.post("/sessions/beta/archive")
    names = lambda **params: [x["name"] for x in client.get("/sessions", params=params).json()["sessions"]]  # noqa: E731
    assert names() == ["alpha"] and sorted(names(all="true")) == ["alpha", "beta"]
    for params in ({"thread": "fil-1"}, {"role": "checker"}, {"owner": "ticket:3"}, {"q": "alpha"}, {"status": "ongoing"}):
        assert names(**params) == ["alpha"]
    assert names(roots=True, sort="name", asc=True, limit=1, offset=0) == ["alpha"]


def test_the_listing_is_a_page_of_at_most_200_and_a_bad_filter_is_a_422(client):
    assert client.get("/sessions", params={"limit": 200}).status_code == 200
    assert client.get("/sessions", params={"limit": 201}).status_code == 422  # a page is never the whole ledger
    assert client.get("/sessions", params={"limit": -1}).status_code == 422
    assert client.get("/sessions", params={"offset": -1}).status_code == 422
    for bad in ({"status": "sleeping"}, {"owner": "engine:x"}, {"sort": "size"}):
        assert client.get("/sessions", params=bad).status_code == 422


def test_the_detail_is_light_and_its_steps_are_asked_for(client, world):
    run = client.post("/sessions", json={"name": "alpha", "text": "salut"}).json()["run"]
    world.agent.say(run, "je lis")
    light = client.get("/sessions/alpha").json()
    assert set(light) == {"session", "runs", "messages", "steps", "instructions"} and light["steps"] == []
    assert client.get("/sessions/alpha", params={"steps": 20}).json()["steps"] == [
        {"kind": "say", "text": "je lis", "at": "", "line": "je lis"}
    ]
    assert client.get("/sessions/alpha", params={"steps": -1}).status_code == 422


def test_the_detail_shows_the_context_kept_at_the_last_run_s_end(client, world):
    run = client.post("/sessions", json={"name": "alpha", "text": "salut"}).json()["run"]
    assert client.get("/sessions/alpha").json()["session"]["context"] is None
    world.agent.usage(run, used=50_000, window=200_000)
    world.agent.finish(run)
    world.sessions.sweep()
    context = client.get("/sessions/alpha").json()["session"]["context"]
    assert context == {"used": 50_000, "window": 200_000, "model": "", "share": 0.25, "level": "ok"}


def test_the_trace_the_tree_and_the_annotation_are_their_own_routes(client):
    client.post("/sessions", json={"name": "alpha", "text": "salut", "start": {"cwd": "/w"}})
    assert client.get("/sessions/alpha/trace").json()["cwd"] == "/w"
    t = client.get("/sessions/alpha/tree").json()
    assert [s["name"] for s in t["sessions"]] == ["alpha"] and t["focus"] == t["root"]
    r = client.post("/sessions/alpha/annotate", json={"title": "Un titre"})
    assert r.status_code == 200 and r.json()["title"] == "Un titre"
    assert client.post("/sessions/alpha/annotate", json={}).json()["title"] == ""  # no title clears it


def test_the_verbatim_of_a_step_is_served_whole_and_a_step_without_its_run_is_a_422(client, world):
    run = client.post("/sessions", json={"name": "alpha", "text": "salut"}).json()["run"]
    world.agent.write(run, "/w/big.py", "w" * 5000, output="o" * 7000)
    r = client.get("/sessions/alpha/verbatim", params={"run": 1, "step": 0})
    assert r.status_code == 200
    [only] = r.json()["runs"]
    assert only["read"] is True and only["told"] == [] and only["steps"][0]["tool"]["input"]["content"] == "w" * 5000
    assert client.get("/sessions/alpha/verbatim").json()["runs"][0]["told"][0]["body"] == "salut"
    assert client.get("/sessions/alpha/verbatim", params={"step": 0}).status_code == 422
    assert client.get("/sessions/nope/verbatim").status_code == 404


def test_a_blank_text_is_the_bricks_refusal_served_as_a_422(client):
    client.post("/sessions", json={"name": "alpha", "text": "salut"})
    for text in ("   ", ""):
        r = client.post("/sessions/alpha/messages", json={"text": text})
        assert r.status_code == 422 and r.json()["code"] == "TEXT"


def test_a_request_a_brick_builds_and_pydantic_rejects_is_a_422_shaped_like_a_refusal(client, world, monkeypatch):
    def malformed(*_a, **_k):
        Tell.model_validate({"name": 5})

    monkeypatch.setattr(world.debussy.sessions, "get", malformed)
    r = client.get("/sessions/alpha")
    assert r.status_code == 422 and r.json()["code"] == "INVALID" and r.json()["detail"].startswith("name: ")


def test_the_background_pass_settles_runs_and_a_failing_one_is_logged_then_goes_on(gateway, world, caplog):
    with gateway(sweep_every=0.05) as c:
        run = c.post("/sessions", json={"name": "alpha", "text": "x"}).json()["run"]
        world.agent.finish(run, result="fait")
        for _ in range(60):
            if c.get("/sessions/alpha").json()["session"]["status"] == "done":
                break
            time.sleep(0.05)
        assert c.get("/sessions/alpha").json()["session"]["status"] == "done"
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("boom")
        return {}

    object.__setattr__(world.debussy, "sweep", flaky)  # a frozen dataclass: its pass replaced for this test only
    with gateway(sweep_every=0.02):
        for _ in range(100):
            if len(calls) >= 2:
                break
            time.sleep(0.02)
    assert len(calls) >= 2 and "the engine's pass failed" in caplog.text


def test_main_serves_on_the_gateway_port_asks_the_director_s_session_and_waits_a_second_for_the_streams_at_stop(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from debussy_gateway import app

    seen: dict[str, object] = {}
    monkeypatch.setattr(app, "serve", lambda a, **options: seen.update(app=a, **options))
    monkeypatch.setenv("DEBUSSY_GATEWAY_PORT", "4123")
    monkeypatch.setenv("DEBUSSY_RUNTIME", str(tmp_path))
    app.main()
    assert (seen["host"], seen["port"]) == ("127.0.0.1", 4123)
    assert seen["timeout_graceful_shutdown"] == 1, "a console's /changes never ends: the stop does not wait for it"
    assert seen["access_log"] is False, "a line a request in gateway.log, which nobody reads, grows it without end"
    c = TestClient(seen["app"])  # type: ignore[arg-type]
    assert c.get("/limits").status_code == 401
    key = Settings.from_env({"DEBUSSY_RUNTIME": str(tmp_path)}).directors.key()  # the one it read, made at its first need
    assert (
        c.post("/director/found", json={"key": key, "login": "jc", "password": "un mot de passe assez long"}).status_code == 204
        and c.get("/limits").status_code == 200
    )


@pytest.mark.slow
def test_the_server_wakes_once_a_second_at_rest_and_stops_at_once_when_asked(monkeypatch):
    import signal
    import socket
    import threading
    import urllib.request

    from fastapi import FastAPI

    from debussy_gateway import app

    servers, ticks = [], []

    class Counted(app.Server):
        def __init__(self, config):
            super().__init__(config)
            servers.append(self)

        async def on_tick(self, counter):
            ticks.append(counter)
            return await super().on_tick(counter)

    monkeypatch.setattr(app, "Server", Counted)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    served = FastAPI()
    served.get("/health")(lambda: {"ok": True})
    options = {"host": "127.0.0.1", "port": port, "log_level": "error"}
    thread = threading.Thread(target=app.serve, args=(served,), kwargs=options, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not (servers and servers[0].started) and thread.is_alive() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert servers and servers[0].started, "the server did not start (its port taken?)"
    try:
        assert urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5).read() == b'{"ok":true}'
        before = len(ticks)
        time.sleep(2)
        assert len(ticks) - before <= 3, "uvicorn's own loop would have looked 20 times"
        asked = time.monotonic()
        servers[0].handle_exit(signal.SIGTERM, None)  # what the signal's handler calls
        thread.join(5)
        assert not thread.is_alive() and time.monotonic() - asked < 0.5
    finally:
        servers[0].should_exit = True


def test_a_stop_asked_before_the_server_loops_is_kept_and_a_ctrl_c_ends_it_quietly(monkeypatch):
    import signal

    import uvicorn
    from fastapi import FastAPI

    from debussy_gateway import app

    early = app.Server(uvicorn.Config(FastAPI()))
    early.handle_exit(signal.SIGTERM, None)  # no loop to wake yet: its first look sees it
    assert early.should_exit

    def interrupted(self):
        raise KeyboardInterrupt

    monkeypatch.setattr(app.Server, "run", interrupted)
    app.serve(FastAPI())  # returns, as uvicorn.run does: no traceback for a gateway run by hand


def test_instance_says_which_debussy_runs_and_for_which_instance(client, gateway, world, tmp_path):
    bare = client.get("/instance").json()
    assert (bare["debussy"], bare["instance"], bare["updatable"]) == (debussy_version(), None, False)
    i = Instance(folder=tmp_path, id="acme", name="Acme", version="0.1.0")
    src = world.remote("jcbianic/debussy")  # Debussy's checkout: a repository with a commit
    d = world.debussy_for(Settings(home=src, runtime=tmp_path / "state", instance=i))
    j = gateway(d).get("/instance").json()
    assert (j["checkout"], j["runtime"], j["updatable"]) == (str(src), str(tmp_path / "state"), False)  # never updated
    assert re.fullmatch(r"[0-9a-f]{7,}", j["commit"]) and j["instance"]["id"] == "acme" and "dev" not in j["instance"]
    assert j["instance"]["ports"] == {"gateway": 3151, "console": 3150}  # where it listens, for the console's definition panel
    assert "dev" not in j


def test_update_check_serves_the_last_check_or_a_fresh_one_and_an_unreachable_upstream_is_404(client, world):
    world.published[:] = ["0.1.0"]
    assert client.get("/instance/update").json()["behind"] == ["0.1.0"]  # nothing known yet: checked now
    world.published[:] = ["0.1.0", "0.2.0"]
    assert client.get("/instance/update").json()["behind"] == ["0.1.0"]  # the last check, as the gateway keeps it
    assert client.get("/instance/update", params={"fresh": True}).json()["behind"] == ["0.1.0", "0.2.0"]
    world.upstream_down = True
    r = client.get("/instance/update", params={"fresh": True})
    assert r.status_code == 404 and r.json()["code"] == "UPSTREAM"


def test_the_instance_lists_its_conversations_each_with_whose_turn_it_is(demo):
    assert demo.get("/instance/conversations").json() == {"conversations": []}
    subject = demo.post("/instance/sessions", json={"text": "Un sujet."}).json()
    [one] = demo.get("/instance/conversations").json()["conversations"]
    assert one["kind"] == "instance" and one["assignment"]["name"] == subject["name"] and one["assignment"]["hand"]["who"]
    assert (one["board"], one["about"]) == ("", "")


def test_the_console_starts_sessions_of_the_instance_and_reads_what_its_upkeep_says(demo):
    st = demo.get("/instance/upkeep").json()
    assert st["defined"] == demo.get("/instance").json()["instance"] and st["sessions"] == [] and st["attention"]
    assert st["ledger"] == st["reads"] == len(MIGRATIONS) and "ledger_mismatch" not in [a["kind"] for a in st["attention"]]
    first = demo.post("/instance/sessions", json={})
    assert first.status_code == 200 and first.json()["outcome"] == "started"
    second = demo.post("/instance/sessions", json={"text": "Et le README ?"}).json()
    sent = demo.post("/instance/sessions", json={"files": [{"name": "n.txt", "data": "bm90ZXM="}]}).json()  # base64
    assert demo.get(f"/sessions/{sent['session']}").json()["messages"][-1]["files"][0]["name"].endswith("n.txt")
    assert [s["id"] for s in demo.get("/instance/upkeep").json()["sessions"]] == [
        sent["session"],
        second["session"],
        first.json()["session"],
    ]


def test_the_instance_steward_is_read_at_its_assignment_and_the_former_name_no_longer_answers(demo):
    demo.post("/instance/sessions", json={"text": "Bonjour"})
    assert demo.get("/assignments/instance-steward").status_code == 200
    assert demo.get("/assignments/instance-master").status_code in (404, 405)


def test_the_console_asks_a_restart_and_a_definition_that_does_not_read_is_a_422(demo, demo_folder):
    r = demo.post("/instance/restart")
    assert r.status_code == 202 and r.json()["asked_at"] and demo.get("/instance/upkeep").json()["phase"]["state"] == "asked"
    (demo_folder / "debussy.toml").write_text("[instance]\n")
    assert demo.post("/instance/restart").status_code == 422 and demo.get("/instance/upkeep").json()["problem"]


def test_a_reload_says_what_needs_no_restart_and_what_does(demo, demo_folder):
    r = demo.post("/instance/reload")
    assert r.status_code == 200 and r.json()["restart"] == [] and r.json()["problem"] == ""
    (demo_folder / "debussy.toml").write_text((demo_folder / "debussy.toml").read_text().replace("Démo", "Démo II"))
    done = demo.post("/instance/reload").json()
    assert [c["field"] for c in done["applied"]] == ["name"] and done["restart"] == []
    assert demo.get("/instance").json()["instance"]["name"] == "Démo II"


def test_the_console_reads_writes_and_has_a_session_edit_the_instance_s_shortcuts(demo, demo_folder):
    assert demo.get("/instance/shortcuts").json() == {"chosen": {}, "problem": ""}
    r = demo.put("/instance/shortcuts", json={"chosen": {"go.instance": ["G D"], "palette": []}})
    assert r.status_code == 200 and r.json() == {"chosen": {"go.instance": ["g d"], "palette": []}, "problem": ""}
    assert demo.get("/instance/shortcuts").json()["chosen"] == {"go.instance": ["g d"], "palette": []}  # at once, no restart
    assert demo.put("/instance/shortcuts", json={"chosen": {"palette": ["cmd+k"]}}).status_code == 422
    assert demo.put("/instance/shortcuts", json={"chosen": {"a": ["g s"], "b": ["g s"]}}).status_code == 422
    assert demo.put("/instance/shortcuts", json={"chosen": {}}).json()["chosen"] == {}  # no table left
    (demo_folder / "debussy.toml").write_text('shortcuts.palette = "?"\n' + (demo_folder / "debussy.toml").read_text())
    assert demo.put("/instance/shortcuts", json={"chosen": {}}).status_code == 409  # chosen elsewhere than in a table
    commands = [{"id": "go.sessions", "label": "Sessions", "keys": ["g s"]}, {"id": "session.tree", "label": "Arbre", "page": "Session"}]
    told = demo.post("/instance/shortcuts/sessions", json={"text": "g p pour le produit", "commands": commands})
    assert told.status_code == 200 and told.json()["outcome"] == "started"
    assert demo.get("/instance/upkeep").json()["sessions"][0]["title"] == "g p pour le produit"


def test_bare_there_is_no_icon_to_send(client):
    assert client.put("/instance/icon", content=b"x", headers={"content-type": "image/png"}).status_code == 404


def test_the_instance_s_icon_is_served_with_a_policy_that_runs_nothing_and_sent_as_a_file(demo, demo_folder, instance_of):
    assert demo.get("/instance/icon").json()["code"] == "NO_ICON"
    svg = b"<svg xmlns='http://www.w3.org/2000/svg'/>"
    sent = demo.put("/instance/icon", content=svg, headers={"content-type": "image/svg+xml"})
    assert sent.status_code == 200 and sent.json()["icon"] == "icon.svg" and (demo_folder / "icon.svg").read_bytes() == svg
    bad = demo.put("/instance/icon", content=b"plain", headers={"content-type": "image/png"})
    assert bad.status_code == 422 and bad.json()["code"] == "BAD_ICON"
    restarted = instance_of('icon = "icon.svg"\n')  # the definition names it
    icon = restarted.get("/instance/icon")
    assert icon.status_code == 200 and icon.headers["content-type"].startswith("image/svg")
    assert "sandbox" in icon.headers["content-security-policy"]
    favicon = restarted.get("/instance/favicon")
    assert favicon.headers["content-type"].startswith("image/svg+xml") and "data:image/svg+xml;base64," in favicon.text


def refs(node):
    """The schemas a piece of the OpenAPI document names (`$ref`), at any depth."""
    if isinstance(node, dict):
        if "$ref" in node:
            yield node["$ref"].rsplit("/", 1)[-1]
        for v in node.values():
            yield from refs(v)
    elif isinstance(node, list):
        for v in node:
            yield from refs(v)


def answered(doc):
    """Every schema the gateway answers with (a success's body, and all it holds), by name."""
    todo = [
        r
        for path in doc["paths"].values()
        for op in path.values()
        for code, res in op["responses"].items()
        if code[0] == "2"
        for r in refs(res)
    ]
    seen: set[str] = set()
    while todo:
        if (name := todo.pop()) not in seen:
            seen.add(name)
            todo += refs(doc["components"]["schemas"][name])
    return seen


def test_every_view_the_gateway_answers_with_says_every_field_is_there(contract):
    # A view derives from `kernel.views.View`: its OpenAPI schema requires every field, so the console's generated types never make
    # optional a field that is always there (ADR 0016). Every model a route answers with, at any depth, not a sample of them.
    doc = contract
    schemas = doc["components"]["schemas"]
    partial = sorted(n for n in answered(doc) if set(schemas[n].get("required", [])) != set(schemas[n].get("properties", {})))
    assert not partial, f"answered with a model that is no View (some fields optional in the console's types): {partial}"
    assert {"SessionView", "Tree", "CardView", "UpkeepState", "Instance"} <= answered(doc)
    assert "owner" not in schemas["Start"].get("required", [])  # a request's defaults stay optional


def test_the_contract_is_drawn_without_a_warning():
    # A view builds on first use (kernel.views); FastAPI's adapter of one taken as a request body too, outside FastAPI's filter.
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        doc = openapi.document()
    assert {"NewIdea", "TakeIssue"} <= doc["components"]["schemas"].keys()  # views the gateway takes as request bodies


def test_the_gateway_checks_the_updates_at_start_and_logs_a_failed_check(gateway, world, caplog):
    world.published[:] = ["0.3.0"]
    with gateway(update_every=0.02):
        for _ in range(100):
            if world.debussy.runtime.last() is not None:
                break
            time.sleep(0.02)
    last = world.debussy.runtime.last()
    assert last is not None and last.latest == "0.3.0"

    world.upstream_down = True
    with gateway(update_every=0.02):
        for _ in range(100):
            if "the update check failed" in caplog.text:
                break
            time.sleep(0.02)
    last = world.debussy.runtime.last()
    assert "the update check failed" in caplog.text and last is not None and last.latest == "0.3.0"  # the last check stays


def test_the_console_cannot_update_a_checkout(instance_of, demo_folder, gateway, world, tmp_path):
    instance_of()
    defined = read_instance(demo_folder)
    checkout = gateway(world.debussy_for(Settings(home=tmp_path / "src", runtime=tmp_path / "state", instance=defined)))
    assert checkout.get("/instance").json()["updatable"] is False
    for body in (None, {"version": "0.2.0"}):
        r = checkout.post("/instance/update", json=body) if body else checkout.post("/instance/update")
        assert r.status_code == 409 and r.json()["code"] == "FROM_CHECKOUT"
    assert checkout.get("/instance/upkeep").json()["phase"]["kind"] != "update"


def test_the_console_asks_an_installed_debussy_to_reach_a_version_its_channel_offers(
    instance_of, demo_folder, gateway, world, tmp_path, monkeypatch
):
    monkeypatch.setattr("debussy_gateway.instance.locked", lambda folder: None)  # `uv lock` is the network's
    instance_of()
    (demo_folder / "pyproject.toml").write_text('[tool.uv.sources]\ndebussy-cli = { git = "https://x/d.git", tag = "v0.0.0" }\n')
    world.published = ["0.1.0", "0.2.0"]
    installed = gateway(world.debussy_for(Settings(home=None, runtime=tmp_path / "state2", instance=read_instance(demo_folder))))
    assert installed.get("/instance").json()["updatable"] is True
    r = installed.post("/instance/update", json={"version": "0.9.0"})
    assert r.status_code == 422 and r.json()["code"] == "BAD_VERSION"
    assert installed.get("/instance/upkeep").json()["phase"]["state"] == "nothing"
    r = installed.post("/instance/update", json={"version": "0.1.0"})
    assert r.status_code == 202
    phase = installed.get("/instance/upkeep").json()["phase"]
    assert (phase["state"], phase["kind"], phase["target"], phase["stage"]) == ("asked", "update", "0.1.0", "")
    assert installed.post("/instance/update").status_code == 202  # no body: the last the channel offers
    assert installed.get("/instance/upkeep").json()["phase"]["target"] == "0.2.0"


def test_an_installed_debussy_with_no_pin_to_move_or_up_to_date_is_refused(instance_of, demo_folder, gateway, world, tmp_path):
    instance_of()
    installed = gateway(world.debussy_for(Settings(home=None, runtime=tmp_path / "state2", instance=read_instance(demo_folder))))
    world.published = ["0.1.0"]
    r = installed.post("/instance/update")
    assert r.status_code == 409 and r.json()["code"] == "NO_PIN"  # its instance pins no tag: nothing to move
    (demo_folder / "pyproject.toml").write_text('debussy-cli = { git = "https://x/d.git", tag = "v0.0.0" }\n')
    world.published = []
    r = installed.post("/instance/update")
    assert r.status_code == 409 and r.json()["code"] == "UP_TO_DATE"


def test_a_message_carries_files_and_each_is_served_by_its_name(client, world):
    client.post("/sessions", json={"name": "alpha", "text": "un", "start": {"cwd": "/w"}})
    body = {"files": [{"name": "photo.png", "data": "iVBORw0K"}]}  # no text: the file alone is the message
    assert client.post("/sessions/alpha/messages", json=body).status_code == 200
    [f] = client.get("/sessions/alpha").json()["messages"][-1]["files"]
    served = client.get(f"/sessions/alpha/files/{f['name']}")
    assert served.status_code == 200 and served.content == b"\x89PNG\r\n" and served.headers["content-type"] == "image/png"
    assert client.get("/sessions/alpha/files/nothing.png").status_code == 404
    assert client.post("/sessions/alpha/messages", json={"files": [{"name": "x", "data": ""}]}).status_code == 422


def test_a_session_started_with_a_file_keeps_its_original_bytes(client):
    body = {"name": "alpha", "files": [{"name": "photo.png", "data": "iVBORw0K"}], "start": {"cwd": "/w"}}
    assert client.post("/sessions", json=body).status_code in (200, 201)
    [f] = client.get("/sessions/alpha").json()["messages"][-1]["files"]
    assert client.get(f"/sessions/alpha/files/{f['name']}").content == b"\x89PNG\r\n"


def test_a_card_created_with_a_file_serves_it_by_its_name_and_no_other(client, world):
    world.add_board("b", "todo")
    made = client.post("/cards", json={"title": "Une carte", "board": "b", "files": [{"name": "photo.png", "data": "iVBORw0K"}]})
    assert made.status_code == 201
    [f] = made.json()["brief_files"]
    assert f["image"] is True
    served = client.get(f"/cards/{made.json()['id']}/files/{f['name']}")
    assert served.status_code == 200 and served.content == b"\x89PNG\r\n" and "sandbox" in served.headers["content-security-policy"]
    other = client.post("/cards", json={"title": "Autre", "board": "b"}).json()["id"]
    assert client.get(f"/cards/{other}/files/{f['name']}").status_code == 404
    assert client.get(f"/cards/{made.json()['id']}/files/inconnu.png").status_code == 404
    refused = client.post("/cards", json={"title": "Vide", "board": "b", "files": [{"name": "x", "data": ""}]})
    assert refused.status_code == 422 and refused.json()["code"] == "FILES"


def test_every_response_says_its_lock_time(client):
    holds = []
    for _ in range(20):
        r = client.get("/cards/counts")
        timing = dict(part.strip().split(";dur=") for part in r.headers["server-timing"].split(","))
        assert set(timing) == {"lock-wait", "lock-hold", "total"}
        holds.append(float(timing["lock-hold"]))
        if holds[-1] > 0:
            break
    if os.environ.get("DEBUSSY_TEST_LEDGER") != "file":  # on a file a GET reads apart and takes no lock
        # the header says tenths of a millisecond: a read that holds the lock under 50 µs says 0.0, so about one read in thirty did; twenty in a row do not
        assert max(holds) > 0


def _held_ledger(world):
    """A thread that holds the ledger's lock until the returned `release` is set: what a pass, or a slow write, does."""
    import threading

    held, release = threading.Event(), threading.Event()

    def hold():
        with world.ledger.lock:
            held.set()
            release.wait(10)

    t = threading.Thread(target=hold)
    t.start()
    held.wait(5)
    return release, t


def _waited(response) -> float:
    return float(dict(p.strip().split(";dur=") for p in response.headers["server-timing"].split(","))["lock-wait"])


@pytest.mark.parametrize(
    "path",
    [
        "/cards/awaiting",
        "/boards",
        "/agents",
        "/sessions",
        "/journal?scope=*",
        "/host",
        "/queue/jobs",
        "/instance/upkeep",
        "/extra/hello",
    ],
)
def test_every_get_but_changes_reads_apart(file_world, tmp_path, path):
    """With the ledger's lock held, a GET of every router (and of a mounted extension) answers without waiting for it."""
    from types import SimpleNamespace

    from fastapi import APIRouter
    from fastapi.testclient import TestClient

    from debussy.kernel.instance import read as read_instance
    from debussy.kernel.settings import Settings
    from debussy_gateway.app import create_app

    def extra_edge() -> SimpleNamespace:
        def router(bricks):
            r = APIRouter()

            @r.get("/extra/hello")
            def hello() -> dict[str, int]:
                return {"cards": len(bricks().cards.reads.counts().boards)}

            return r

        return SimpleNamespace(router=router, LIMITS={})

    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / "debussy.toml").write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n[extensions.extra]\n')
    settings = Settings(home=None, runtime=tmp_path / "state", instance=read_instance(folder))
    debussy = file_world.debussy_for(settings)
    debussy.extensions.load(settings.instance, debussy, found=lambda: {"extra": lambda: lambda _: None})
    app = create_app(debussy, sweep_every=0, update_every=0, repository_every=0, watch_every=0, found=lambda: {"extra": extra_edge})
    release, t = _held_ledger(file_world)
    try:
        with TestClient(app) as client:
            response = client.get(path)
        assert response.status_code == 200, response.text
        assert _waited(response) < 50
    finally:
        release.set()
        t.join()


def test_the_console_reads_the_scene_of_the_waiting_screen_and_the_reason_it_is_refused(demo, demo_folder):
    layer = (
        '<svg class="curtain__layer" viewBox="0 0 4 4" style="--sk-x:0;--sk-y:0;--sk-w:4;--sk-h:4" aria-hidden="true">'
        '<path class="curtain__ink" d="M0 0h4v1h-4z"/></svg>\n'
    )
    assert demo.get("/instance/curtain").json() == {"file": None, "scene": None, "layers": 0, "bytes": 0}  # none declared: the lake
    toml = (demo_folder / "debussy.toml").read_text()
    (demo_folder / "debussy.toml").write_text(toml.replace("[instance]\n", '[instance]\ncurtain = "curtain.svg"\n', 1))
    (demo_folder / "curtain.svg").write_text(layer)
    assert demo.get("/instance/curtain").json() == {"file": "curtain.svg", "scene": layer, "layers": 1, "bytes": len(layer)}
    (demo_folder / "curtain.svg").write_text("<script>x</script>\n")
    bad = demo.get("/instance/curtain")
    assert bad.status_code == 422 and bad.json()["code"] == "BAD_CURTAIN" and "<script> n'est pas un calque" in bad.text


def git(folder, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-C", str(folder), *args],
        check=True,
        capture_output=True,
    )


@pytest.fixture
def cloned(tmp_path):
    """The instance's folder, cloned from a bare repository; `push` makes a commit from another clone and pushes it."""
    bare, folder, other = tmp_path / "bare.git", tmp_path / "demo", tmp_path / "other"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    subprocess.run(["git", "clone", "-q", str(bare), str(other)], check=True, capture_output=True)
    (other / "debussy.toml").write_text("x")
    git(other, "add", ".")
    git(other, "commit", "-qm", "first")
    git(other, "push", "-q", "origin", "HEAD:main")
    subprocess.run(["git", "clone", "-q", str(bare), str(folder)], check=True, capture_output=True)

    def push(name):
        git(other, "commit", "-q", "--allow-empty", "-m", name)
        git(other, "push", "-q", "origin", "HEAD:main")

    return push


@pytest.mark.proves("343:C1")
@pytest.mark.proves("343:C2")
def test_a_merge_not_pulled_shows_behind_after_a_fresh_check_and_leaves_once_pulled(cloned, demo_folder, instance_of):
    demo = instance_of()
    cloned("Card 1: merged")
    assert demo.get("/instance/repository").json()["gap"] == ""  # nothing fetched: nothing known
    r = demo.get("/instance/repository", params={"fresh": True}).json()
    assert (r["state"], r["gap"], r["behind"], r["incoming"][0]["subject"]) == ("tracked", "behind", 1, "Card 1: merged")
    [a] = [a for a in demo.get("/instance/upkeep").json()["attention"] if a["kind"] == "repo_behind"]
    assert (a["count"], a["source"], a["command"]) == (1, "origin/main", r["command"])
    assert r["command"].endswith("pull --ff-only")
    git(demo_folder, "pull", "-q", "--ff-only")
    r = demo.get("/instance/repository").json()
    assert (r["gap"], r["behind"], r["commit"] != "") == ("", 0, True)
    assert demo.get("/instance/repository").json()["failed"] is False
    demo.get("/instance/repository")  # the attention follows the last reading
    assert "repo_behind" not in [a["kind"] for a in demo.get("/instance/upkeep").json()["attention"]]


def test_the_repository_loop_fetches_after_its_delay_then_on_its_period(world, tmp_path):
    asked = []
    s = Settings(home=None, runtime=tmp_path / "state", instance=Instance(folder=tmp_path, id="a", name="A", version="0.1.0"))
    d = world.debussy_for(s)
    d.instance.repository = lambda fresh=False: asked.append((fresh, time.monotonic()))  # the verb the loop asks, noted
    t0 = time.monotonic()
    with TestClient(create_app(d, sweep_every=0, update_every=0, repository_every=0.05, repository_delay=0.15, watch_every=0)):
        deadline = time.monotonic() + 10
        while len(asked) < 3 and time.monotonic() < deadline:
            time.sleep(0.02)
    assert len(asked) >= 3 and all(fresh for fresh, _ in asked)
    assert asked[0][1] - t0 >= 0.15  # not at the start: the pin's push may be running


@pytest.mark.proves("421:C3")
def test_the_instance_setup_is_read_in_one_route_and_bare_there_is_none(instance_of, client):
    got = instance_of('product = "acme/app"\n').get("/instance/setup")
    assert got.status_code == 200
    body = got.json()
    assert [s["id"] for s in body["steps"]] == ["product", "library", "steward", "proposal", "board", "agents", "card"]
    assert (body["steps"][0], body["next"], body["count"], body["open"]) == (
        {"id": "product", "done": True, "detail": "acme/app", "session": ""},
        "library",
        1,
        True,
    )
    assert client.get("/instance/setup").status_code == 404


@pytest.mark.proves("421:C5")
def test_setup_sessions_opens_the_stewards_proposal_and_bare_there_is_none(instance_of, client):
    c = instance_of('product = "acme/app"\n')
    told = c.post("/instance/setup/sessions", json={"text": ""})
    assert told.status_code == 200 and told.json()["session"]
    assert next(s for s in c.get("/instance/setup").json()["steps"] if s["id"] == "proposal")["session"] == told.json()["session"]
    assert client.post("/instance/setup/sessions", json={"text": ""}).status_code == 404
