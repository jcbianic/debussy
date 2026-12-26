"""The contract of the gateway: each route reaches its brick verb with what the request carries, and answers its status and a part of its view.

One case per route (`CASES`), in a world with a board, a card, its handler and an agent: the case says the request, the status and the part of
the JSON that proves the arguments reached the verb. A refusal is admitted only with the `code` of the brick (a 404 of the router would pass
for a verb reached). A test of a brick's rule lives with the brick (`domain/tests/`); the tests of an edge keep what the edge does itself.
Every route has a case, but the routes `PROVED_ELSEWHERE`."""

from typing import Any

import pytest
from fastapi.routing import iter_route_contexts

from debussy_gateway.app import create_app

FILL = {
    "id": 1,
    "n": 1,
    "artifact": 1,
    "line": 1,
    "name": "x",
    "key": "assignment:1",
    "word": "ravel",
    "w": "ravel",
    "session": "card-1",
    "board": "idea",
    "agent": "reviewer",
    "type": "preview",
    "post": "board-steward",
    "routine": "x",
    "group": "g",
    "lot": "1.9.0",
    "harness": "vibe",
}

# (method, route as served with its query, body, status, part of the JSON: `{"code": ...}` for a refusal)
CASES: list[tuple[str, str, dict[str, Any] | None, int, object]] = [
    ("GET", "/cards", None, 200, {"cards": [{"id": 1}]}),
    ("GET", "/cards?board=idea&routine=x&all=true&limit=5", None, 200, {"cards": [], "total": 0}),
    ("GET", "/cards?paused=true", None, 200, {"cards": [], "total": 0}),
    ("GET", "/cards?routine=x", None, 422, {"code": "BOARD"}),
    ("GET", "/cards/of-boards?board=idea&board=none&ended_days=7", None, 200, [{"cards": [{"id": 1}]}, {"board": "none", "cards": []}]),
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
    ("POST", "/cards/board/{board}/clone/tidy", {"branches": []}, 404, {"code": "CLONE"}),
    ("GET", "/cards/board/{board}/stays", None, 200, {"board": "idea"}),
    ("GET", "/cards/board/{board}/quality", None, 200, {"board": "idea", "points": []}),
    ("GET", "/cards/board/{board}/waiting", None, 200, {"board": "idea", "cards": []}),
    ("GET", "/cards/board/{board}/issues", None, 422, {"code": "GROUP"}),
    ("GET", "/cards/board/{board}/pulls", None, 422, {"code": "GROUP"}),
    ("GET", "/cards/board/{board}/pull?address=x", None, 422, {"code": "PULL"}),
    ("GET", "/cards/home?session=id-0001", None, 200, {"card": 1, "board": "idea"}),
    ("GET", "/cards/{id}", None, 200, {"card": {"id": 1, "board": "idea"}}),
    ("GET", "/cards/{id}/diff", None, 200, {"card": 1, "files": []}),
    ("GET", "/cards/{id}/timeline", None, 200, {"card": 1, "live": True}),
    ("GET", "/cards/{id}/recap", None, 200, None),
    ("POST", "/cards/{id}/prune", None, 409, {"code": "NOT_FINISHED"}),
    ("GET", "/cards/{id}/cost", None, 200, {"card": 1, "total_usd": 0.0}),
    ("GET", "/cards/{id}/relations", None, 200, {"card": 1, "root": "assignment:1"}),
    ("GET", "/cards/{id}/delegations", None, 200, {"card": 1, "delegations": []}),
    ("GET", "/cards/{id}/instruments", None, 200, {"card": 1, "party": "assignment:1"}),
    ("GET", "/cards/{id}/tree", None, 200, {"sessions": [{"name": "card-1"}]}),
    ("POST", "/cards/{id}/title", {"title": "Trois"}, 200, {"id": 1, "title": "Trois"}),
    ("POST", "/cards/{id}/theme", {"to": "nuit"}, 200, {"id": 1}),
    ("POST", "/cards/{id}/lot", {"to": "1.9.0"}, 422, {"code": "LOT"}),
    ("POST", "/cards/{id}/block", {"by": 1}, 422, {"code": "SELF_BLOCK"}),
    ("POST", "/cards/{id}/type", {"to": "idea"}, 200, {"id": 1}),
    ("POST", "/cards/{id}/archive", {"reason": "en double"}, 200, {"id": 1}),
    ("POST", "/cards/{id}/pause", None, 200, {"id": 1}),
    ("GET", "/cards/{id}/servers/{type}", None, 422, {"code": "ARTIFACT"}),
    ("POST", "/cards/{id}/servers/{type}", None, 422, {"code": "ARTIFACT"}),
    ("DELETE", "/cards/{id}/servers/{type}", None, 422, {"code": "ARTIFACT"}),
    ("POST", "/cards/{id}/relieve", None, 409, {"code": "WORKING"}),
    ("POST", "/cards/{id}/pulls/{artifact}/merge", None, 409, {"code": "PR"}),
    ("POST", "/cards/{id}/pulls/{artifact}/publish", None, 409, {"code": "PR"}),
    ("POST", "/cards/{id}/resume", None, 200, {"id": 1}),
    ("POST", "/cards/{id}/unarchive", None, 200, {"id": 1}),
    ("POST", "/cards/{id}/decisions", {"decision": "validation", "option": "ok", "seen": 1}, 409, {"code": "STALE"}),
    ("POST", "/cards/{id}/demand", {"required": []}, 422, {"code": "DEMAND"}),
    ("POST", "/cards/{id}/answers", {"artifact": 1, "question": "tri"}, 404, {"code": "QUESTIONNAIRE"}),
    ("POST", "/cards/{id}/comments", {"artifact": 1, "text": "Alors ?"}, 404, {"code": "CAPTURE"}),
    ("POST", "/cards/{id}/review", {"path": "a.py", "line": 1, "text": "Alors ?"}, 422, {"code": "DIFF_FILE"}),
    ("POST", "/cards/{id}/walk", {"artifact": 1, "step": 1}, 422, {"code": "WALK"}),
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
    ("GET", "/assignments/calls?day=1999-01-01", None, 200, []),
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
    ("GET", "/connectors", None, 200, {"entries": [], "to_fix": 0}),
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
    ("GET", "/boards", None, 200, {"total": 3, "pending": []}),
    ("POST", "/boards", {"name": "Livraison", "brief": "Trois états."}, 201, {"outcome": "started"}),
    ("POST", "/boards/check", {"text": "x"}, 422, {"code": "DEFINITION"}),
    ("GET", "/boards/{id}", None, 200, {"board": {"id": "idea", "name": "Produit"}}),
    ("GET", "/boards/{id}/versions", None, 200, {"absent": "no_repository", "versions": []}),
    ("GET", "/boards/{id}/removal", None, 200, {"board": "idea", "cards": 1}),
    ("DELETE", "/boards/{id}", None, 200, {"board": "idea", "cards": 1}),
    ("GET", "/boards/{id}/recruits", None, 200, [{"agent": "board-steward"}, {"agent": "card-handler"}]),
    ("GET", "/boards/{id}/recruitable", None, 200, [{"agent": "reviewer"}]),
    ("POST", "/boards/{id}/recruits", {"agent": "reviewer"}, 200, {"id": "idea"}),
    ("DELETE", "/boards/{id}/recruits/{agent}", None, 404, {"code": "RECRUIT"}),
    ("POST", "/boards/{id}/recruits/{agent}/conversations", {"text": "Alors ?"}, 409, {"code": "NOT_RECRUIT"}),
    ("GET", "/boards/{id}/recruits/{agent}/conversations", None, 200, {"conversations": []}),
    ("GET", "/boards/{id}/file", None, 200, {"status": "same"}),
    ("GET", "/boards/{id}/workflow", None, 200, {"board": "idea"}),
    ("GET", "/boards/{id}/card-type?type=idea", None, 200, {"board": "idea", "type": "idea"}),
    ("PUT", "/boards/{id}/definition", {"text": "x"}, 422, {"code": "DEFINITION"}),
    ("PATCH", "/boards/{id}", {"name": "Autre"}, 200, {"id": "idea", "name": "Autre"}),
    ("POST", "/boards/{id}/steward", {"text": "Alors ?"}, 200, {"outcome": "started", "name": "steward-idea"}),
    ("GET", "/boards/{id}/steward", None, 200, []),
    ("GET", "/boards/{id}/recruits/{agent}/work", None, 200, {"board": "idea", "agent": "reviewer"}),
    ("GET", "/boards/{id}/stewards", None, 200, {"board": "idea", "at_work": ["card-handler"]}),
    ("PUT", "/boards/{id}/stewards/{post}", {"on": False}, 404, {"code": "STEWARD"}),
    ("POST", "/boards/{id}/stewards/{post}/relieve", {"reason": "x"}, 404, {"code": "STEWARD"}),
    ("GET", "/boards/{id}/routines", None, 200, {"board": "idea", "routines": []}),
    ("POST", "/boards/{id}/routines/{routine}/run", None, 404, {"code": "ROUTINE"}),
    ("PUT", "/boards/{id}/routines/{routine}", {"on": False}, 404, {"code": "ROUTINE"}),
    ("PUT", "/boards/{id}/capacity", {"value": 2}, 200, {"board": "idea", "capacity": 2}),
    ("PUT", "/boards/{id}/preset", {"name": "x"}, 404, {"code": "PRESET"}),
    ("GET", "/boards/{id}/queue-share", None, 200, {"board": "idea", "share": 0}),
    ("PUT", "/boards/{id}/queue-share", {"value": 1}, 200, {"board": "idea", "share": 1}),
    ("GET", "/boards/{id}/test", None, 200, []),
    ("PUT", "/boards/{id}/hidden", None, 409, {"code": "NO_LOGIN"}),
    ("DELETE", "/boards/{id}/hidden", None, 409, {"code": "NO_LOGIN"}),
    ("PUT", "/boards/{id}/pause", {"paused": True}, 200, {"board": "idea", "paused": True}),
    ("POST", "/boards/{id}/types", {"id": "x", "brief": "y"}, 200, {"outcome": "started"}),
    ("PUT", "/boards/{id}/clone", {"path": "/nulle/part"}, 200, {"path": "/nulle/part", "designated": True}),
    ("PUT", "/boards/{id}/groups", {"id": "g"}, 200, {"groups": [{"id": "g"}]}),
    ("DELETE", "/boards/{id}/groups/{group}", None, 404, {"code": "GROUP"}),
    ("PUT", "/boards/{id}/lots", {"name": "1.9.0", "goal": "g"}, 200, {"lots": [{"name": "1.9.0", "state": "open"}]}),
    ("DELETE", "/boards/{id}/lots/{lot}", None, 404, {"code": "LOT"}),
    ("POST", "/boards/{id}/lots/{lot}/rename", {"to": "y"}, 404, {"code": "LOT"}),
    ("POST", "/boards/{id}/lots/{lot}/conversations", {"text": "x"}, 404, {"code": "LOT"}),
    ("GET", "/boards/{id}/lots/{lot}/conversations", None, 404, {"code": "LOT"}),
    ("GET", "/library/boards", None, 409, {"code": "NO_INSTANCE"}),
    ("GET", "/library/boards/{word}/preview?source=x", None, 409, {"code": "NO_INSTANCE"}),
    ("POST", "/library/boards/{word}/pull", {"source": "/nulle/part"}, 409, {"code": "NO_INSTANCE"}),
    ("GET", "/sessions", None, 200, {"sessions": [{"name": "card-1", "owner": "assignment:1"}]}),
    ("POST", "/sessions", {"name": "alpha", "text": "salut"}, 201, {"outcome": "started", "name": "alpha"}),
    ("GET", "/sessions/ceilings", None, 200, {"cap": 4, "cap_source": "default"}),
    ("PUT", "/sessions/ceilings", {"cap": 3}, 200, {"cap": 3, "cap_source": "ledger"}),
    ("GET", "/sessions/{key}", None, 200, {"session": {"name": "card-1"}, "runs": [{"n": 1}]}),
    ("GET", "/sessions/{key}/trace", None, 200, {"session": "id-0001", "runs": [{"n": 1}]}),
    ("GET", "/sessions/{key}/verbatim", None, 200, {"session": "id-0001", "runs": [{"n": 1}]}),
    ("GET", "/sessions/{key}/tree", None, 200, {"sessions": [{"name": "card-1"}]}),
    ("POST", "/sessions/{key}/annotate", {"title": "T"}, 200, {"name": "card-1", "title": "T"}),
    ("POST", "/sessions/{key}/messages", {"text": "x"}, 200, {"outcome": "queued", "name": "card-1"}),
    ("GET", "/sessions/{key}/files/{name}", None, 404, {"code": "FILE"}),
    ("POST", "/sessions/{key}/stop", {"reason": "r"}, 200, {"name": "card-1", "killed": "id-0002"}),
    ("POST", "/sessions/{key}/archive", {"reason": "r"}, 200, {"name": "card-1"}),
    ("GET", "/plan", None, 200, {"cut": {"columns": "horizon"}}),
    ("GET", "/plan/counts", None, 200, {"yours": 0, "triage": 0}),
    ("GET", "/plan/issues", None, 200, {"issues": [], "failure": ""}),
    ("POST", "/plan/issues", {"board": "idea", "group": "g", "number": 1}, 422, {"code": "GROUP"}),
    ("GET", "/plan/intakes/{id}/arming", None, 404, {"code": "NOT_FOUND"}),
    ("POST", "/plan/intakes/{id}/arm", None, 404, {"code": "NOT_FOUND"}),
    ("POST", "/plan/ideas", {"title": "x"}, 201, {"key": "intake:1", "title": "x", "triage": "raw"}),
    ("POST", "/plan/features", {"title": "x"}, 201, {"key": "feature:1", "title": "x"}),
    ("POST", "/plan/releases", {"name": "x"}, 201, {"key": "release:1", "name": "x"}),
    ("GET", "/plan/addressees", None, 200, []),
    ("GET", "/plan/recruits", None, 200, []),
    ("POST", "/plan/recruits/{agent}/conversations", {"text": "x"}, 409, {"code": "NOT_RECRUIT"}),
    ("GET", "/plan/recruits/{agent}/conversations", None, 200, {"conversations": []}),
    ("POST", "/plan/changes", {"key": "intake:9", "change": {"kind": "dropped"}}, 404, {"code": "NOT_FOUND"}),
    ("GET", "/journal?scope=card:1", None, 200, {"lines": [{"owner": "card:1", "kind": "created"}, {"kind": "state", "text": "framing"}]}),
    ("GET", "/journal/digest?scope=*", None, 200, {"owners": [{"owner": "card:1"}]}),
    ("GET", "/host", None, 200, {"cores": 4, "level": "ok"}),
    ("GET", "/host/history", None, 200, {"period": "24h", "step": 300, "points": []}),
    ("GET", "/queue/jobs", None, 200, []),
    ("GET", "/queue/jobs/{id}", None, 404, {"code": "JOB"}),
    ("GET", "/queue/jobs/{id}/output", None, 404, {"code": "JOB"}),
    ("GET", "/queue/jobs/{id}/output/raw", None, 404, {"code": "JOB"}),
    ("POST", "/queue/jobs/{id}/cancel", None, 404, {"code": "JOB"}),
    ("GET", "/queue/ceilings", None, 200, {"cap": 1, "cap_source": "default"}),
    ("PUT", "/queue/ceilings", {"cap": 2}, 200, {"cap": 2, "cap_source": "ledger"}),
    ("POST", "/queue/pause", None, 200, {"cap": 1}),
    ("POST", "/queue/resume", None, 200, {"cap": 1}),
    ("GET", "/account", None, 200, {"logged_in": True, "method": "claude.ai"}),
    ("POST", "/account/check", None, 200, {"account": {"logged_in": True}}),
    ("POST", "/account/login", {}, 200, {"wants": "code"}),
    ("POST", "/account/mcp/{name}/login", None, 404, {"code": "NO_SERVER"}),
    ("DELETE", "/account/mcp/{name}/login", None, 204, None),
    ("POST", "/account/mcp/{name}/login/code", {"code": "c"}, 404, {"code": "NO_LOGIN"}),
    ("POST", "/account/login/code", {"code": "c"}, 404, {"code": "NO_LOGIN"}),
    ("POST", "/account/logout", None, 409, {"code": "RUNNING"}),
    ("PUT", "/account/expected", {"email": "a@b.c"}, 200, {"logged_in": True}),
    (
        "GET",
        "/account/providers",
        None,
        200,
        [{"harness": "claude", "name": "Claude Code", "added": True}, {"harness": "vibe", "name": "Mistral Vibe", "added": True}],
    ),
    ("PUT", "/account/providers/{harness}", None, 200, {"harness": "vibe", "added": True}),
    ("DELETE", "/account/providers/{harness}", None, 204, None),
    ("GET", "/account/found", None, 200, {"logged_in": False}),
    ("POST", "/account/adopt", None, 422, {"code": "NOTHING_FOUND"}),
    ("GET", "/account/quota", None, 200, {"level": "neutral", "fresh": False}),
    ("POST", "/account/quota/probe", {}, 200, {"level": "neutral"}),
    ("PUT", "/account/pace", {"mode": "x", "kind": "y"}, 422, {"code": "PACING"}),
    ("GET", "/account/quota/history", None, 200, {"period": "24h", "series": []}),
    ("GET", "/director", None, 200, {"director": True, "asks": "login"}),
    ("GET", "/director/persona", None, 200, {"key": "director", "name": "", "has_avatar": False}),
    ("GET", "/director/avatar", None, 404, {"code": "AVATAR"}),
    ("PUT", "/director/avatar", None, 409, {"code": "NO_DIRECTORS"}),
    ("DELETE", "/director/avatar", None, 409, {"code": "NO_DIRECTORS"}),
    ("GET", "/instance", None, 200, {"instance": None}),
    ("POST", "/instance/align", None, 404, {"code": "NO_INSTANCE"}),
    ("GET", "/instance/artifacts", None, 200, {"first": [], "problem": ""}),
    ("GET", "/instance/conversations", None, 200, {"conversations": []}),
    ("GET", "/instance/conversations/counts", None, 200, {"director": 0}),
    ("GET", "/instance/curtain", None, 200, {"layers": 0}),
    ("GET", "/instance/draft", None, 200, {"armed": False, "count": 0}),
    ("POST", "/instance/draft/publish", None, 409, {"code": "NO_DRAFT"}),
    ("GET", "/instance/extensions", None, 200, []),
    ("POST", "/instance/extensions/sessions", {}, 404, {"code": "NO_INSTANCE"}),
    ("GET", "/instance/favicon", None, 404, {"code": "NO_INSTANCE"}),
    ("GET", "/instance/icon", None, 404, {"code": "NO_INSTANCE"}),
    ("GET", "/instance/repository", None, 200, {"state": "none"}),
    ("GET", "/instance/setup", None, 404, {"code": "NO_INSTANCE"}),
    ("POST", "/instance/setup/sessions", {}, 404, {"code": "NO_INSTANCE"}),
    ("GET", "/instance/shortcuts", None, 200, {"chosen": {}}),
    ("PUT", "/instance/shortcuts", {}, 404, {"code": "NO_INSTANCE"}),
    ("POST", "/instance/shortcuts/sessions", {}, 404, {"code": "NO_INSTANCE"}),
    ("GET", "/instance/update", None, 200, {"by": "tag", "channel": "stable"}),
    ("POST", "/instance/update", None, 404, {"code": "NO_INSTANCE"}),
    ("GET", "/instance/upkeep", None, 200, {"sessions": [], "changed": False}),
    ("POST", "/instance/reload", None, 200, {"boards": [], "agents": [{"id": "reviewer"}]}),
    ("POST", "/instance/restart", None, 404, {"code": "NO_INSTANCE"}),
    ("POST", "/instance/sessions", {}, 404, {"code": "NO_INSTANCE"}),
    ("GET", "/palettes", None, 200, []),
    ("GET", "/palettes/{word}/preview?source=x", None, 404, {"code": "NO_SOURCE"}),
    ("GET", "/styles", None, 200, []),
    ("GET", "/styles/{word}/preview?source=x", None, 404, {"code": "NO_SOURCE"}),
]

# A route whose contract another test proves: the route, and the test.
PROVED_ELSEWHERE: dict[tuple[str, str], str] = {
    ("POST", "/cli"): "test_cli_gateway.py and test_cli_launcher.py",
    ("GET", "/changes"): "test_changes_gateway.py",
    ("GET", "/health"): "test_gateway.py",
    ("GET", "/limits"): "test_gateway.py",
    ("POST", "/director"): "test_director_gateway.py",
    ("POST", "/director/found"): "test_director_gateway.py",
    ("POST", "/director/welcome"): "test_director_gateway.py",
    ("GET", "/director/logins"): "test_logins_gateway.py",
    ("POST", "/director/logins/{login}/invite"): "test_logins_gateway.py",
    ("POST", "/director/logins/{login}/revoke"): "test_logins_gateway.py",
    ("PUT", "/instance/icon"): "test_gateway.py::test_the_instance_s_icon_is_served_with_a_policy_that_runs_nothing_and_sent_as_a_file",
    ("POST", "/palettes/{word}/pull"): "test_palette_gateway.py",
    ("POST", "/styles/{word}/pull"): "test_style_gateway.py",
    ("GET", "/runners"): "test_runners_door.py and test_hub_http.py",
    ("POST", "/runners/join"): "test_runners_door.py and test_hub_http.py",
    ("GET", "/runners/{id}/orders"): "test_runners_door.py and test_hub_http.py",
    ("POST", "/runners/{id}/orders/{n}/take"): "test_runners_door.py and test_hub_http.py",
    ("POST", "/runners/{id}/orders/{n}/report"): "test_runners_door.py and test_hub_http.py",
    ("PUT", "/runners/{id}/orders/{n}/stream"): "test_runners_door.py and test_hub_http.py",
    ("GET", "/runners/{id}/files/{key:path}"): "test_runners_door.py and test_hub_http.py",
}


def uncontracted(verbs, cases, elsewhere):
    """The routes with no case that no other test proves."""
    return sorted(v for v in verbs if v not in cases and v not in elsewhere)


def test_the_guard_of_completeness_bites():
    verbs = {("GET", "/a"), ("GET", "/b"), ("GET", "/d")}
    assert uncontracted(verbs, {("GET", "/a")}, {("GET", "/d"): "test_d"}) == [("GET", "/b")]
    assert uncontracted(verbs, verbs, {}) == []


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
    assert uncontracted(served(), cases, PROVED_ELSEWHERE) == []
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
@pytest.mark.proves("470:C8")
@pytest.mark.parametrize(("method", "template", "body", "status", "expected"), CASES, ids=[f"{c[0]} {c[1]}" for c in CASES])
def test_every_route_keeps_its_contract(at_work, method, template, body, status, expected):
    got = at_work.request(
        method,
        template.format(
            **FILL
            | (
                {"id": "reviewer"}
                if template.startswith("/agents")
                else {"id": "idea"}
                if template.startswith("/boards")
                else {"key": "card-1"}
                if template.startswith("/sessions")
                else {}
            )
        ),
        json=body,
    )
    assert got.status_code == status, got.text
    assert part(expected, got.json() if got.content else None), got.text
