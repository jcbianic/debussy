"""Le DAG de session d'une carte orchestrée (MAPPING.md § 29) : GET /api/card/{task}/dag, ce que la session card-<id> a fait, assemblé des runs
(runtime/sessions), du transcript et de ses sous-agents (forme lue par ClaudeCli.events), du journal et des événements land.*. Lecture seule."""
import json

import pytest
from conftest import DAY, HOME, proposal, put
from test_card_exchanges import ARCHIVED, ID, JOURNAL, QUESTIONS, line, write   # noqa: F401 (fixtures)
from test_commands import gw, restore, signed_in, tree   # noqa: F401 (fixtures)

from guildery_gateway import dag as dag_mod

SESSION = "5b1f0c9e-0000-4000-8000-000000000001"
TRANSCRIPT = HOME / "claude" / f"{SESSION}.jsonl"


@pytest.fixture(autouse=True)
def cards():
    dag_mod.forget()
    proposal(ID, "Carte orchestrée", questions=QUESTIONS)
    proposal(ARCHIVED, "Carte archivée")
    yield
    for p in (JOURNAL, HOME / f"memory/log/proposals/{ID}.json", HOME / f"memory/log/proposals/{ARCHIVED}.json"):
        p.unlink(missing_ok=True)


def at(hm: str) -> str:
    return f"2026-11-04T{hm}:00Z"


def record(n: int, start: str, end: str | None, status="done", cost=0.5, **extra):
    rid = f"card-run-{n}"
    put(f"runtime/sessions/{rid}.json", json.dumps({
        "id": rid, "role": f"card-{ID}", "status": status, "started_at": at(start), **({"ended_at": at(end)} if end else {}), "cost_usd": cost,
        "model": "sonnet", "session": SESSION, "transcript": str(TRANSCRIPT), **extra}))


def tline(hm: str, kind: str, content) -> str:
    return json.dumps({"type": kind, "timestamp": at(hm), "message": {"role": kind, "content": content}})


def uline(hm: str, content, mid: str, inp: int, out: int, cache_read: int, cache_write: int) -> str:
    """Une ligne assistant d'un sous-agent, avec l'id du message, son modèle et son usage (de quoi estimer son coût)."""
    return json.dumps({"type": "assistant", "timestamp": at(hm), "message": {
        "role": "assistant", "id": mid, "model": "claude-sonnet-5-5", "content": content,
        "usage": {"input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": cache_read, "cache_creation_input_tokens": cache_write}}})


def transcript():
    put(f"claude/{SESSION}.jsonl", "\n".join([
        tline("10:00", "user", "Réveil : une idée"),
        tline("10:02", "assistant", [{"type": "tool_use", "id": "toolu_po", "name": "Agent", "input": {"description": "cadrer", "prompt": "Lis l'idée"}}]),
        tline("10:12", "assistant", [{"type": "text", "text": "Je garde le besoin"}]),
        tline("11:00", "user", "Les réponses"),
    ]) + "\n")
    put(f"claude/{SESSION}/subagents/agent-a1.meta.json", json.dumps({"toolUseId": "toolu_po", "agentType": "card-po", "description": "cadrer le besoin"}))
    put(f"claude/{SESSION}/subagents/agent-a1.jsonl", "\n".join([
        tline("10:03", "user", "Lis l'idée"),
        uline("10:04", [{"type": "tool_use", "id": "t1", "name": "Read", "input": {"file_path": "x"}}], "m1", 1200, 100, 10000, 300),
        uline("10:10", [{"type": "text", "text": "Besoin : le coût par carte"}], "m2", 0, 300, 700, 0),
    ]) + "\n")


def journal():
    write(line(0, "armed", "engine", mode="orchestrated", idea="Voir le coût", context=""),
          line(20, "frame", file=f"memory/log/proposals/{ID}.json", title="Cadrage", questions=["f1", "f2"]),
          line(40, "answer", "director", verdict="go"))


def test_an_orchestrated_card_serves_its_dag_with_runs_agents_and_edges(restore, monkeypatch):   # noqa: F811
    monkeypatch.setenv("MODEL_PRICES", json.dumps({"*": {"in": 2, "out": 10, "cacheRead": 0.1, "cacheWrite5m": 2.5, "cacheWrite1h": 4}}))
    journal()
    transcript()
    record(1, "10:00", "10:20", cost=0.5)
    record(2, "11:00", None, status="running", cost=0.25, resumed_from="card-run-1")
    put(f"memory/log/events/dag-land.jsonl", json.dumps({"kind": "land.ok", "slug": f"improve-{ID}", "ts": "2026-11-04T13:00:00+01:00"}) + "\n")
    r = gw().get(f"/api/card/{ID}/dag")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["task"] == ID and d["live"] is True and [(x["n"], x["state"], x["costUsd"]) for x in d["runs"]] == [(1, "done", 0.5), (2, "running", 0.25)]
    assert d["runs"][0]["startedAt"] == "2026-11-04T10:00:00Z" and d["runs"][0]["session"] == "card-run-1"
    nodes = {n["label"]: n for n in d["nodes"]}
    po = nodes["po"]
    assert po["lane"] == "po" and po["kind"] == "agent" and po["brief"] == "Lis l'idée" and po["returned"] == "Besoin : le coût par carte"
    assert po["transcript"] == "subagents/agent-a1.jsonl" and po["tools"] == [{"name": "Read", "n": 1}] and po["caption"] == "1 appels · 0,01 $"
    assert po["agentId"] == "a1" and po["tokens"] == {"in": 1200, "out": 400, "cacheRead": 10700, "cacheWrite": 300}
    assert po["costUsd"] == pytest.approx(0.00822) and "costApprox" not in po and only_agents_carry_a_budget(nodes)
    retire = nodes["Retenu"]
    assert retire["digest"] is True and retire["kept"] == "Je garde le besoin"
    assert nodes["Lit idée"]["note"] == "Réveil : une idée" and nodes["↺ Reprise"]["running"] is True
    assert nodes["Go"]["lane"] == "director" and nodes["Go"]["step"] == "go-sent" and nodes["Go"]["waitFrom"] == nodes["Frame"]["id"]
    assert nodes["land ✓"]["kind"] == "land"
    kinds = {(e["from"], e["to"]): e["kind"] for e in d["edges"]}
    assert kinds[(nodes["Lit idée"]["id"], po["id"])] == "dispatch" and kinds[(po["id"], retire["id"])] == "return"
    assert d["stats"]["runs"] == 2 and d["stats"]["agents"] == 1 and d["stats"]["costUsd"] == 0.75 and d["stats"]["waitMs"] == 20 * 60 * 1000
    assert "partial" not in d


def only_agents_carry_a_budget(nodes):
    """Seuls les nœuds d'agent portent un budget : ni id, ni coût, ni jetons ailleurs."""
    return all(not {"agentId", "costUsd", "tokens", "costApprox", "artifacts", "artifactsPartial"} & n.keys() for n in nodes.values() if n["kind"] != "agent")


def test_a_sub_agent_file_read_in_part_marks_its_cost_approximate(restore, monkeypatch):   # noqa: F811
    from guildery.repository import agent_runner
    monkeypatch.setenv("MODEL_PRICES", json.dumps({"*": {"in": 2, "out": 10, "cacheRead": 0.1, "cacheWrite5m": 2.5, "cacheWrite1h": 4}}))
    journal()
    transcript()
    record(1, "10:00", "10:20")
    with (HOME / f"claude/{SESSION}/subagents/agent-a1.jsonl").open("a") as f:
        f.write("".join(tline("10:11", "user", "x" * 300) + "\n" for _ in range(40)))
        f.write(uline("10:12", [{"type": "text", "text": "fin"}], "m3", 0, 5000, 0, 0) + "\n")
    monkeypatch.setattr(agent_runner, "SUBAGENT_BYTES", 2000)
    po = {n["label"]: n for n in gw().get(f"/api/card/{ID}/dag").json()["nodes"]}["po"]
    assert po["costApprox"] is True and po["caption"].endswith("≈0,05 $") and po["agentId"] == "a1"


def test_an_agent_node_serves_its_whole_brief_its_reply_and_the_files_it_wrote(restore, monkeypatch):   # noqa: F811
    from guildery.repository import agent_runner
    journal()
    transcript()
    record(1, "10:00", "10:20")
    brief = "Lis l'idée\n\n## Consigne\n- cadre le besoin"
    reply = '```json\n{"status": "done",\n "notes": "ok"}\n```'
    agent = HOME / f"claude/{SESSION}/subagents/agent-a1.jsonl"
    wrote = [
        tline("10:04", "assistant", [{"type": "tool_use", "id": "t1", "name": "Write", "input": {"file_path": "/w/.worktrees/improve-x/a.py", "content": "x"}}]),
        tline("10:05", "assistant", [{"type": "tool_use", "id": "t2", "name": "Edit", "input": {"file_path": "/w/.worktrees/improve-x/b.py"}}]),
        tline("10:10", "assistant", [{"type": "text", "text": reply}]),
    ]
    agent.write_text("\n".join([tline("10:03", "user", brief), *wrote]) + "\n")
    po = {n["label"]: n for n in gw().get(f"/api/card/{ID}/dag").json()["nodes"]}["po"]
    assert po["brief"] == brief and "\n" in po["brief"] and po["returned"] == reply
    assert po["artifacts"] == ["/w/.worktrees/improve-x/a.py", "/w/.worktrees/improve-x/b.py"] and "artifactsPartial" not in po
    dag_mod.forget()
    monkeypatch.setattr(agent_runner, "SUBAGENT_BYTES", 2000)   # head and tail only: the writes sit in the tail, the middle is filler
    agent.write_text("\n".join([tline("10:03", "user", brief), *(tline("10:03", "user", "x" * 300) for _ in range(40)), *wrote]) + "\n")
    po = {n["label"]: n for n in gw().get(f"/api/card/{ID}/dag").json()["nodes"]}["po"]
    assert po["artifactsPartial"] is True and po["artifacts"] == ["/w/.worktrees/improve-x/a.py", "/w/.worktrees/improve-x/b.py"]


def test_without_a_transcript_the_dag_has_the_journal_nodes_only(restore):   # noqa: F811
    journal()
    record(1, "10:00", "10:20")
    r = gw().get(f"/api/card/{ID}/dag")
    assert r.status_code == 200
    d = r.json()
    assert [n["kind"] for n in d["nodes"]].count("agent") == 0 and {"Armée", "Frame", "Go", "Lit idée"} <= {n["label"] for n in d["nodes"]}


def test_a_card_with_no_run_yet_still_answers(restore):   # noqa: F811
    journal()
    d = gw().get(f"/api/card/{ID}/dag").json()
    assert d["runs"] == [] and d["live"] is False and d["nodes"][0]["label"] == "Armée"


def test_an_archived_unknown_or_malformed_task_is_404(restore):   # noqa: F811
    journal()
    c = gw()
    assert c.get(f"/api/card/{ARCHIVED}/dag").status_code == 404
    assert c.get(f"/api/card/{DAY}-zz/dag").status_code == 404
    assert c.get("/api/card/a.b/dag").status_code == 404
    assert c.get("/api/card/..%2Fx/dag").status_code == 404


def test_the_dag_is_cached_until_the_journal_or_the_transcript_changes(restore, monkeypatch):   # noqa: F811
    journal()
    transcript()
    record(1, "10:00", "10:20")
    calls = []
    real = dag_mod.card_dag.build
    monkeypatch.setattr(dag_mod.card_dag, "build", lambda *a: calls.append(1) or real(*a))
    c = gw()
    c.get(f"/api/card/{ID}/dag")
    c.get(f"/api/card/{ID}/dag")
    assert len(calls) == 1
    with JOURNAL.open("a") as f:
        f.write(line(50, "ready") + "\n")
    c.get(f"/api/card/{ID}/dag")
    assert len(calls) == 2


def test_the_dag_writes_nothing(restore):   # noqa: F811
    journal()
    transcript()
    record(1, "10:00", "10:20")
    before = tree()
    gw().get(f"/api/card/{ID}/dag")
    assert tree() == before


# ── Le fil d'un sous-agent : GET /api/card/{task}/agent/{agent}/thread (lecture seule, MAPPING § 29) ──
def thread(c, agent="a1", task=ID):
    return c.get(f"/api/card/{task}/agent/{agent}/thread")


def test_a_sub_agent_thread_serves_its_steps_in_order(restore):   # noqa: F811
    journal()
    transcript()
    record(1, "10:00", "10:20")
    r = thread(gw())
    assert r.status_code == 200, r.text
    d = r.json()
    assert [s["kind"] for s in d["steps"]] == ["prompt", "tool", "say"]
    assert d["steps"][0] == {"at": "2026-11-04T10:03:00Z", "kind": "prompt", "text": "Lis l'idée"}
    assert d["steps"][1]["text"].startswith("Read") and d["steps"][2]["text"] == "Besoin : le coût par carte"
    assert set(d) == {"live", "steps"}


def test_the_thread_is_live_while_the_agent_and_the_run_are_unfinished(restore):   # noqa: F811
    journal()
    transcript()
    meta = HOME / f"claude/{SESSION}/subagents/agent-a1.meta.json"
    base = {"toolUseId": "toolu_po", "agentType": "card-po", "description": "cadrer le besoin"}
    record(1, "10:00", None, status="running")
    meta.write_text(json.dumps({**base, "finished": False}))
    assert thread(gw()).json()["live"] is True
    meta.write_text(json.dumps({**base, "finished": True}))
    assert thread(gw()).json()["live"] is False
    meta.write_text(json.dumps({**base, "finished": False}))
    record(1, "10:00", "10:20", status="done")
    assert thread(gw()).json()["live"] is False


@pytest.mark.parametrize("agent", ["zz", "a.b", "..%2Fx", "a%20b", "x" * 65])
def test_a_missing_or_malformed_agent_is_404(restore, agent):   # noqa: F811
    journal()
    transcript()
    record(1, "10:00", "10:20")
    assert thread(gw(), agent).status_code == 404


def test_an_archived_unknown_or_transcriptless_card_has_no_thread(restore):   # noqa: F811
    journal()
    transcript()
    record(1, "10:00", "10:20")
    c = gw()
    assert thread(c, task=ARCHIVED).status_code == 404
    assert thread(c, task=f"{DAY}-zz").status_code == 404
    assert thread(c, task="a.b").status_code == 404
    assert thread(c, task="..%2Fx").status_code == 404
    record(1, "10:00", "10:20", transcript="")
    assert thread(c).status_code == 404


def test_an_agent_id_that_resolves_outside_the_subagents_folder_is_refused(restore, monkeypatch):   # noqa: F811
    journal()
    transcript()
    record(1, "10:00", "10:20")
    put(f"claude/{SESSION}/subagents/agent-x/y.jsonl", tline("10:03", "user", "dans un sous-dossier") + "\n")
    assert dag_mod.agent_thread(ID, "x/y") is None   # le motif refuse déjà la barre
    monkeypatch.setattr(dag_mod, "AGENT_ID", __import__("re").compile(r"[\w/-]{1,64}"))   # même si le motif la laissait passer, le dossier parent est contrôlé
    assert dag_mod.agent_thread(ID, "x/y") is None
    assert dag_mod.agent_thread(ID, "a1") is not None


def test_the_thread_is_read_once_until_the_file_changes(restore, monkeypatch):   # noqa: F811
    journal()
    transcript()
    record(1, "10:00", "10:20")
    calls = []
    real = dag_mod.run_reading.steps
    monkeypatch.setattr(dag_mod.run_reading, "steps", lambda *a: calls.append(1) or real(*a))
    c = gw()
    thread(c)
    thread(c)
    assert len(calls) == 1
    with (HOME / f"claude/{SESSION}/subagents/agent-a1.jsonl").open("a") as f:
        f.write(tline("10:11", "assistant", [{"type": "text", "text": "Encore"}]) + "\n")
    d = thread(c).json()
    assert len(calls) == 2 and d["steps"][-1]["text"] == "Encore"


def test_only_the_tail_of_a_big_agent_file_is_read(restore, monkeypatch):   # noqa: F811
    journal()
    transcript()
    record(1, "10:00", "10:20")
    with (HOME / f"claude/{SESSION}/subagents/agent-a1.jsonl").open("a") as f:
        f.write("".join(tline("10:11", "assistant", [{"type": "text", "text": f"étape {i:03d}"}]) + "\n" for i in range(300)))
    monkeypatch.setattr(dag_mod, "AGENT_TAIL_BYTES", 2000)
    texts = [s["text"] for s in thread(gw()).json()["steps"]]
    assert texts[-1] == "étape 299" and "Lis l'idée" not in texts and 0 < len(texts) < 40 and all(t.startswith("étape") for t in texts)


def test_the_thread_keeps_the_last_200_steps(restore):   # noqa: F811
    journal()
    transcript()
    record(1, "10:00", "10:20")
    with (HOME / f"claude/{SESSION}/subagents/agent-a1.jsonl").open("a") as f:
        f.write("".join(tline("10:11", "assistant", [{"type": "text", "text": f"étape {i:03d}"}]) + "\n" for i in range(250)))
    steps = thread(gw()).json()["steps"]
    assert len(steps) == 200 and steps[0]["text"] == "étape 050" and steps[-1]["text"] == "étape 249"


def test_the_thread_writes_nothing(restore):   # noqa: F811
    journal()
    transcript()
    record(1, "10:00", "10:20")
    before = tree()
    thread(gw())
    assert tree() == before
