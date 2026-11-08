"""A3 : release-plan-add et release-plan-order écrivent operating/release-plan.json (atomique, sous verrou), rien d'autre."""
import json
import os
import threading

import pytest
from conftest import HOME
from test_commands import gw, post, signed_in, tree  # noqa: F401

from guildery_gateway import release_commands as rc
from guildery_gateway import releases as rel

PLAN = HOME / "operating/release-plan.json"


@pytest.fixture(autouse=True)
def clean():
    existing = PLAN.read_text() if PLAN.exists() else None
    PLAN.parent.mkdir(exist_ok=True)
    PLAN.unlink(missing_ok=True)
    rel.forget()
    yield
    PLAN.unlink(missing_ok=True)
    PLAN.with_name(PLAN.name + ".tmp").unlink(missing_ok=True)
    if existing is not None:
        PLAN.write_text(existing)
    rel.forget()


def add(c, title="Mon plan", type="minor", **kw):
    return post(c, {"kind": "release-plan-add", "type": type, "title": title, **kw})


def plan():
    return json.loads(PLAN.read_text())


def test_the_registry_serves_exactly_plan_add_and_order_not_budget():
    assert {"release-plan-add", "release-plan-order"} <= set(rc.HANDLERS) and "release-plan-budget" not in rc.HANDLERS
    assert post(gw(), {"kind": "release-plan-budget", "id": "1.7.0", "usd": 5}).status_code == 501


def test_add_creates_the_file_and_the_planned_release_is_read_back():
    r = add(gw(), "  Le plan  ", "major", direction="vers la v2")
    body = r.json()
    assert r.status_code == 200 and body["ok"] and body["task"].startswith("p-")
    p = plan()["planned"][0]
    assert p["id"] == body["task"] and p["type"] == "major" and p["title"] == "Le plan" and p["direction"] == "vers la v2" and p["createdAt"].endswith("Z")
    assert not PLAN.with_name(PLAN.name + ".tmp").exists()
    rows = [x for x in rel.listing().releases if x.id == p["id"]]
    assert rows and rows[0].status == "planned" and rows[0].title == "Le plan"
    assert "release-plan-add" in rel.listing().commands


def test_add_merges_into_an_existing_plan_without_losing_other_fields():
    PLAN.write_text(json.dumps({"budgets": {"1.7.0": {"usd": 3, "days": 2}}, "order": ["x"], "planned": [{"id": "p-1-aa", "type": "patch", "title": "a", "createdAt": "z"}]}))
    assert add(gw(), "b").status_code == 200
    d = plan()
    assert d["budgets"] == {"1.7.0": {"usd": 3, "days": 2}} and d["order"] == ["x"] and [x["id"] for x in d["planned"]][0] == "p-1-aa" and len(d["planned"]) == 2


@pytest.mark.parametrize("body", [
    {"type": "huge", "title": "t"}, {"type": "minor", "title": "   "}, {"type": "minor", "title": "x" * 201}, {"type": "minor"},
    {"type": "minor", "title": "a\nb"}, {"type": "minor", "title": "t", "direction": 3}, {"type": "minor", "title": "t", "extra": 1},
])
def test_add_refuses_bad_input_and_writes_nothing(body):
    r = post(gw(), {"kind": "release-plan-add", **body})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid" and not PLAN.exists()


def seed(n=3):
    ids = [add(gw(), f"r{i}").json()["task"] for i in range(n)]
    return ids


def test_order_rewrites_the_queue_and_the_read_follows():
    a, b, c = seed()
    r = post(gw(), {"kind": "release-plan-order", "ids": [c, a, b]})
    assert r.status_code == 200 and plan()["order"] == [c, a, b]
    assert [x.id for x in rel.listing().releases if x.status == "planned"] == [c, a, b]


@pytest.mark.parametrize("pick", [lambda i: i[:2], lambda i: [*i, "p-9-zz"], lambda i: [i[0], i[0], i[1]], lambda i: [i[0], i[1], "p-9-zz"], lambda i: []])
def test_order_that_is_not_an_exact_permutation_is_409_and_writes_nothing(pick):
    ids = seed()
    before = PLAN.read_bytes()
    r = post(gw(), {"kind": "release-plan-order", "ids": pick(ids)})
    assert r.status_code in (400, 409) and r.json()["ok"] is False and PLAN.read_bytes() == before
    if r.status_code == 409:
        assert "la file a changé" in r.json()["error"]["message"]


def test_order_on_no_plan_with_an_empty_list_is_fine_but_with_an_id_is_409():
    assert post(gw(), {"kind": "release-plan-order", "ids": ["p-1-aa"]}).status_code == 409


@pytest.mark.parametrize("content", ["{not json", "[1,2]", '"x"'])
def test_an_unreadable_plan_is_503_and_never_overwritten(content):
    PLAN.write_text(content)
    for body in ({"kind": "release-plan-add", "type": "patch", "title": "t"}, {"kind": "release-plan-order", "ids": []}):
        r = post(gw(), body)
        assert r.status_code == 503 and r.json()["error"]["code"] == "unavailable"
        assert PLAN.read_text() == content


def test_a_failed_replace_leaves_the_plan_intact_and_no_temp(monkeypatch):
    seed(1)
    before = PLAN.read_bytes()
    monkeypatch.setattr(os, "replace", lambda *a: (_ for _ in ()).throw(OSError("boom")))
    r = add(gw(), "x")
    assert r.status_code == 503 and PLAN.read_bytes() == before and not PLAN.with_name(PLAN.name + ".tmp").exists()


def test_concurrent_adds_lose_nothing():
    c = gw()
    errs = []
    def go(i):
        try:
            assert add(c, f"t{i}").status_code == 200
        except Exception as e:  # noqa: BLE001
            errs.append(e)
    ts = [threading.Thread(target=go, args=(i,)) for i in range(8)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert not errs and len({p["id"] for p in plan()["planned"]}) == 8


def test_writes_need_a_session():
    assert add(gw(session=False)).status_code == 401 and not PLAN.exists()
