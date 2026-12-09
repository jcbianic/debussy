"""The contract of the gateway: each route reaches its brick verb with what the request carries, and answers its status and a part of its view.

One case per route (`CASES`), in a world with a board, a card, its handler and an agent: the case says the request, the status and the part of
the JSON that proves the arguments reached the verb. A refusal is admitted only with the `code` of the brick (a 404 of the router would pass
for a verb reached). A test of a brick's rule lives with the brick (`domain/tests/`); the tests of an edge keep what the edge does itself.
Every route has a case, but the bricks `NOT_YET` passed and the routes `PROVED_ELSEWHERE`."""

from typing import Any

import pytest
from fastapi.routing import iter_route_contexts

from debussy_gateway.app import create_app

FILL = {
    "id": 1,
    "n": 1,
    "line": 1,
    "name": "x",
    "key": "assignment:1",
    "word": "ravel",
    "w": "ravel",
    "session": "card-1",
    "board": "idea",
    "agent": "reviewer",
    "type": "preview",
}

# (method, route as served with its query, body, status, part of the JSON: `{"code": ...}` for a refusal)
CASES: list[tuple[str, str, dict[str, Any] | None, int, object]] = [
    ("GET", "/cards", None, 200, {"cards": [{"id": 1}]}),
    ("GET", "/cards/stats", None, 200, {"boards": [{"board": "idea", "running": 1}]}),
    ("GET", "/cards/search?q=un", None, 200, {"cards": [{"id": 1, "board": "idea"}]}),
    ("GET", "/cards/tuning?board=idea", None, 422, {"code": "NOT_TUNABLE"}),
    ("GET", "/cards/servers", None, 200, {"servers": []}),
    ("POST", "/cards", {"title": "Deux", "board": "idea"}, 201, {"id": 2, "title": "Deux"}),
    ("POST", "/cards/requests", {"text": "Un filtre"}, 409, {"code": "NO_SELF_BOARD"}),
    ("POST", "/cards/arm", {"board": "idea", "issue": 1}, 422, {"code": "GROUP"}),
    ("GET", "/cards/board/{board}", None, 200, {"board": "idea"}),
    ("GET", "/cards/counts", None, 200, {"boards": {"idea": {"framing": 1}}}),
    ("GET", "/cards/awaiting", None, 200, {"cards": []}),
    ("GET", "/cards/board/{board}/delivered", None, 200, {"board": "idea", "total": 0}),
    ("GET", "/cards/board/{board}/releases", None, 200, {"board": "idea", "tags": []}),
    ("GET", "/cards/board/{board}/stats", None, 200, {"board": "idea", "running": 1, "by_type": [{"type": "idea"}]}),
    ("GET", "/cards/board/{board}/clone", None, 200, {"board": "idea", "repository": "product"}),
    ("GET", "/cards/board/{board}/stays", None, 200, {"board": "idea"}),
    ("GET", "/cards/board/{board}/quality", None, 200, {"board": "idea", "points": []}),
    ("GET", "/cards/board/{board}/waiting", None, 200, {"board": "idea", "cards": []}),
    ("GET", "/cards/board/{board}/issues", None, 422, {"code": "GROUP"}),
    ("GET", "/cards/home?session=id-0001", None, 200, {"card": 1, "board": "idea"}),
    ("GET", "/cards/{id}", None, 200, {"card": {"id": 1, "board": "idea"}}),
    ("GET", "/cards/{id}/diff", None, 200, {"card": 1, "files": []}),
    ("GET", "/cards/{id}/timeline", None, 200, {"card": 1, "live": True}),
    ("GET", "/cards/{id}/recap", None, 200, None),
    ("POST", "/cards/{id}/prune", None, 409, {"code": "NOT_FINISHED"}),
    ("GET", "/cards/{id}/cost", None, 200, {"card": 1, "total_usd": 0.0}),
    ("GET", "/cards/{id}/relations", None, 200, {"card": 1, "root": "assignment:1"}),
    ("GET", "/cards/{id}/instruments", None, 200, {"card": 1, "party": "assignment:1"}),
    ("GET", "/cards/{id}/tree", None, 200, {"sessions": [{"name": "card-1"}]}),
    ("POST", "/cards/{id}/title", {"title": "Trois"}, 200, {"id": 1, "title": "Trois"}),
    ("POST", "/cards/{id}/theme", {"to": "nuit"}, 200, {"id": 1}),
    ("POST", "/cards/{id}/type", {"to": "idea"}, 200, {"id": 1}),
    ("POST", "/cards/{id}/archive", {"reason": "en double"}, 200, {"id": 1}),
    ("POST", "/cards/{id}/pause", None, 200, {"id": 1}),
    ("GET", "/cards/{id}/servers/{type}", None, 422, {"code": "ARTIFACT"}),
    ("POST", "/cards/{id}/servers/{type}", None, 422, {"code": "ARTIFACT"}),
    ("DELETE", "/cards/{id}/servers/{type}", None, 422, {"code": "ARTIFACT"}),
    ("POST", "/cards/{id}/relieve", None, 409, {"code": "WORKING"}),
    ("POST", "/cards/{id}/resume", None, 200, {"id": 1}),
    ("POST", "/cards/{id}/unarchive", None, 200, {"id": 1}),
    ("POST", "/cards/{id}/decisions", {"decision": "validation", "option": "ok", "seen": 1}, 409, {"code": "STALE"}),
    ("POST", "/cards/{id}/demand", {"required": []}, 422, {"code": "DEMAND"}),
    ("POST", "/cards/{id}/answers", {"artifact": 1, "question": "tri"}, 404, {"code": "QUESTIONNAIRE"}),
    ("POST", "/cards/{id}/comments", {"artifact": 1, "text": "Alors ?"}, 404, {"code": "CAPTURE"}),
    ("POST", "/cards/{id}/review", {"path": "a.py", "line": 1, "text": "Alors ?"}, 422, {"code": "DIFF_FILE"}),
    ("GET", "/cards/{id}/artifacts/{n}", None, 404, {"code": "ARTIFACT"}),
    ("GET", "/cards/{id}/files/{name}", None, 404, {"code": "FILE"}),
    ("GET", "/cards/{id}/artifacts/{n}/source", None, 404, {"code": "ARTIFACT"}),
    ("GET", "/cards/{id}/links", None, 200, {"links": []}),
    ("POST", "/cards/{id}/journal", {"kind": "note", "text": "Une note"}, 422, {"code": "KIND"}),
    ("POST", "/cards/{id}/handler", {"text": "Alors ?"}, 200, {"outcome": "queued", "name": "card-1"}),
    ("POST", "/cards/{id}/journal/{line}/retell", None, 422, {"code": "LINE"}),
    ("POST", "/cards/{id}/agents/{agent}/conversations", {"text": "Alors ?"}, 201, {"outcome": "started"}),
    ("POST", "/cards/{id}/relaunch", None, 200, {"outcome": "queued", "name": "card-1"}),
    ("GET", "/assignments", None, 200, {"total": 1, "assignments": [{"key": "assignment:1"}]}),
    ("GET", "/assignments/{key}", None, 200, {"assignment": {"current": {"name": "card-1"}}}),
    ("POST", "/assignments/{key}/close", {"outcome": "done"}, 409, {"code": "WORKING"}),
    ("GET", "/assignments/{key}/persona", None, 200, {"id": "card-handler"}),
    (
        "GET",
        "/agents",
        None,
        200,
        {"agents": [{"id": "board-steward"}, {"id": "card-handler"}, {"id": "reviewer", "declared_by": ["instance"]}]},
    ),
    ("GET", "/agents/{id}", None, 200, {"agent": {"id": "reviewer"}}),
    ("GET", "/agents/{id}/strict", None, 200, {"account": 0, "keeps": []}),
    ("GET", "/agents/{id}/assignments", None, 200, {"total": 0, "assignments": []}),
    ("GET", "/agents/{id}/delegations", None, 200, {"given": 0, "partners": []}),
    ("GET", "/agents/{id}/costs", None, 200, {"agent": "reviewer", "own_usd": 0.0}),
    ("GET", "/agents/{id}/skills/usage", None, 200, []),
    ("GET", "/connectors", None, 200, {}),
    ("GET", "/connectors/{name}", None, 404, {"code": "NO_SERVER"}),
    ("GET", "/skills/sources", None, 200, []),
    ("GET", "/skills/sources/usage", None, 200, []),
    ("POST", "/skills/sources", {"source": "/nulle/part"}, 422, {"code": "NO_FOLDER"}),
    ("POST", "/skills/sources/remove", {"source": "/nulle/part"}, 404, {"code": "NO_SOURCE"}),
    ("POST", "/skills/sources/update", {"source": "/nulle/part"}, 404, {"code": "NO_SOURCE"}),
    ("GET", "/skills", None, 200, []),
    ("GET", "/skills/{name}", None, 404, {"code": "NO_SKILL"}),
    ("POST", "/skills/pull", {"skills": ["x"]}, 404, {"code": "NO_SKILL"}),
    ("POST", "/skills/upgrade", {"skills": ["x"]}, 409, {"code": "NOT_PULLED"}),
    ("POST", "/skills/drop", {"skills": ["x"]}, 404, {"code": "NO_SKILL"}),
    ("POST", "/skills/write", {"name": "x"}, 201, {"skill": {"name": "x", "state": "own"}}),
    ("POST", "/skills/{name}/own", None, 409, {"code": "NOT_PULLED"}),
    ("POST", "/skills/{name}/unlock", None, 404, {"code": "NO_SKILL"}),
    ("PUT", "/skills/{name}", {"text": "t"}, 409, {"code": "NOT_OWN"}),
    ("GET", "/agents/{id}/documents", None, 200, {"agent": "reviewer", "documents": []}),
    ("GET", "/agents/{id}/documents/read?path=x", None, 422, {"code": "DOCUMENT"}),
    ("PUT", "/agents/{id}/documents", {"path": "x", "text": "t"}, 422, {"code": "DOCUMENT"}),
    ("GET", "/agents/{id}/instructions", None, 200, {"text": "Tu relis."}),
    ("PATCH", "/agents/{id}", {"title": "Relecteur"}, 200, {"agent": {"id": "reviewer", "title": "Relecteur"}}),
    ("GET", "/personas", None, 200, []),
    ("GET", "/personas/offered", None, 200, []),
    ("POST", "/personas/pull", {"words": ["x"]}, 404, {"code": "NO_PERSONA"}),
    ("GET", "/personas/{word}/upstream", None, 404, {"code": "NO_PERSONA"}),
    ("POST", "/personas/{word}/replace", None, 404, {"code": "NO_PERSONA"}),
    ("POST", "/personas/{word}/keep", None, 404, {"code": "NO_PERSONA"}),
    ("POST", "/personas", {"word": "ravel", "name": "Ravel"}, 201, {"word": "ravel"}),
    ("PUT", "/personas/{word}", {"word": "ravel", "name": "Ravel"}, 404, {"code": "NO_PERSONA"}),
    ("POST", "/personas/{word}/rename", {"to": "ravel2"}, 404, {"code": "NO_PERSONA"}),
    ("DELETE", "/personas/{word}", None, 404, {"code": "NO_PERSONA"}),
    ("POST", "/agents/rewordings", {"draft": "Un brouillon", "surface": "card"}, 201, {"outcome": "started"}),
    ("GET", "/agents/rewordings/{session}", None, 404, {"code": "REWORD"}),
    ("POST", "/agents/{id}/conversations", {"text": "Alors ?"}, 201, {"outcome": "started"}),
    ("POST", "/agents/{id}/discuss", {"text": "Alors ?"}, 404, {"code": "NO_INSTANCE"}),
    ("GET", "/agents/{id}/face", None, 404, {"code": "NO_FACE"}),
    ("GET", "/templates", None, 200, [{"id": "archivist", "state": "to_pull"}] + [{}] * 6),
    ("GET", "/templates/{word}/preview?source=/nulle/part", None, 404, {"code": "NO_SOURCE"}),
    ("POST", "/templates/{word}/pull", {"source": "/nulle/part"}, 404, {"code": "NO_SOURCE"}),
    ("GET", "/avatars", None, 200, []),
    ("POST", "/avatars/pull", {"avatars": ["x"]}, 404, {"code": "NO_AVATAR"}),
    ("GET", "/avatars/{w}", None, 404, {"code": "NO_AVATAR"}),
    ("GET", "/avatars/{w}/upstream", None, 404, {"code": "NO_AVATAR"}),
    ("POST", "/avatars/{w}/replace", None, 404, {"code": "NO_AVATAR"}),
    ("POST", "/avatars/{w}/keep", None, 404, {"code": "NO_AVATAR"}),
    ("POST", "/agents/{id}/learn", {"among": "all"}, 409, {"code": "NO_SELF_BOARD"}),
]

# The modules of the routes whose bricks have not passed yet: each leaves with its ticket, and the list with the last.
NOT_YET = {
    "debussy_gateway.board",
    "debussy_gateway.instance",
    "debussy_gateway.session",
    "debussy_gateway.plan",
    "debussy_gateway.account",
    "debussy_gateway.queue",
    "debussy_gateway.director",
    "debussy_gateway.runners",
    "debussy_gateway.journal",
    "debussy_gateway.host",
    "debussy_gateway.app",
    "debussy_gateway.limits",
    "debussy_gateway.changes",
    "debussy_gateway.cli",
}

# A route whose contract another test proves: the route, and the test.
PROVED_ELSEWHERE: dict[tuple[str, str], str] = {}


def uncontracted(verbs, cases, not_yet, elsewhere):
    """The routes (`verb` → its module) with no case, whose module has not still to pass and that no other test proves."""
    return sorted(v for v, module in verbs.items() if v not in cases and module not in not_yet and v not in elsewhere)


def test_the_guard_of_completeness_bites():
    verbs = {("GET", "/a"): "m", ("GET", "/b"): "m", ("GET", "/c"): "later", ("GET", "/d"): "m"}
    assert uncontracted(verbs, {("GET", "/a")}, {"later"}, {("GET", "/d"): "test_d"}) == [("GET", "/b")]
    assert uncontracted(verbs, set(verbs), set(), {}) == []


def served():
    app = create_app(None, sweep_every=0, update_every=0, repository_every=0, watch_every=0)
    return {
        (method, r.path): r.endpoint.__module__
        for r in iter_route_contexts(app.routes)
        if r.endpoint
        for method in (r.methods or ())
        if method != "HEAD"
    }


@pytest.mark.proves("437:C5")
def test_every_verb_has_a_contract_case():
    cases = {(method, template.split("?")[0]) for method, template, *_ in CASES}
    assert uncontracted(served(), cases, NOT_YET, PROVED_ELSEWHERE) == []
    assert cases <= served().keys()  # a case for a route that is gone is a case that proves nothing


def part(expected, got):
    """Whether `expected` is a part of `got`: the keys of an object, an array's elements one by one (and as many)."""
    if isinstance(expected, dict):
        return isinstance(got, dict) and all(k in got and part(v, got[k]) for k, v in expected.items())
    if isinstance(expected, list):
        return isinstance(got, list) and len(got) == len(expected) and all(part(e, g) for e, g in zip(expected, got, strict=True))
    return expected == got


@pytest.fixture
def at_work(world, client):
    """The world of the cases: a board `idea` with its card 1 and its handler, and the agent `reviewer`."""
    world.board("idea")
    assert client.post("/cards", json={"title": "Un", "board": "idea"}).status_code == 201
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "reviewer.toml").write_text('instructions = "Tu relis."\n')
    return client


@pytest.mark.proves("437:C5")
@pytest.mark.parametrize(("method", "template", "body", "status", "expected"), CASES, ids=[f"{c[0]} {c[1]}" for c in CASES])
def test_every_route_keeps_its_contract(at_work, method, template, body, status, expected):
    got = at_work.request(method, template.format(**FILL | ({"id": "reviewer"} if template.startswith("/agents") else {})), json=body)
    assert got.status_code == status, got.text
    assert part(expected, got.json()), got.text
