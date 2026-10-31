"""Port de `prStage` de la v1 (bridge/console/app.js) : l'étape d'une PR, sur les mêmes entrées.

La règle reste celle de la v1, que la console v1 calcule en JavaScript ; ce port doit la suivre. Le test de
concordance (tests/console2_prstage.test.mjs fige les cas sur app.js, console2/gateway/tests/test_pr_stage.py
les rejoue ici sur tests/fixtures/pr_stage_cases.json) casse quand l'un des deux change sans l'autre.

Entrées, comme `S` côté v1 : `pr` (une PR de bin/console : number, issues, state, merged, draft, head, review,
last_commit, demo_due), `running` (les sessions en cours, S.running = status running de bin/console), `verdicts`
(S.verdicts = pr_verdicts(msgs)[0], par numéro de PR) et `demos` (bin/console demos(), dont `num` et `kind`).
Sortie : (étape, clé de raison, arguments de raison). Les textes sont rendus par la console : la v1 les formate
avec des durées relatives à l'instant, ici on ne rend que les horodatages ISO bruts.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

STAGES = ("merged", "building", "review", "fixes", "mergeq", "proving", "ready")


def _t(iso: Any) -> float:
    """`t()` de la v1 en époque (ms) ; absent ou illisible vaut 0, comme un `""` comparé à une date en JS."""
    if not iso or not isinstance(iso, str):
        return 0.0
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return 0.0
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp() * 1000


def item_num(k: Any) -> str | None:
    m = re.fullmatch(r"(?:pr|issue)-(\d+)", k) if isinstance(k, str) else None
    return m.group(1) if m else None


def _items(s: dict) -> list:
    return (s.get("scope") or {}).get("items") or []


def pr_owns(pr: dict, s: dict) -> bool:
    cwd = s.get("cwd") or ""
    head = pr.get("head")
    return (any(item_num(k) == str(pr["number"]) for k in _items(s))
            or "/worktrees/" not in cwd
            or cwd.endswith("/" + ("undefined" if head is None else str(head))))


def pr_keys(pr: dict) -> list[int]:
    return [pr["number"], *(pr.get("issues") or [])]


def sessions_on(keys: list, running: list[dict], pr: dict | None = None) -> list[dict]:
    wanted = {str(k) for k in keys}
    return [s for s in running or []
            if any(k in wanted or item_num(k) in wanted for k in _items(s)) and (not pr or pr_owns(pr, s))]


def sessions_for(keys: list, running: list[dict], pr: dict | None = None) -> list[dict]:
    """Les chantiers (workers) seuls : ce qui déplace une carte d'une étape à l'autre."""
    return [s for s in sessions_on(keys, running, pr) if s.get("worker")]


def live_verdict(pr: dict, verdicts: dict) -> dict | None:
    """Son verdict, sauf « changes »/« question » suivi de commits, ou une « question » déjà traitée."""
    v = (verdicts or {}).get(str(pr["number"])) or (verdicts or {}).get(pr["number"])
    if v and v.get("verdict") in ("changes", "question") and pr.get("last_commit") and _t(pr["last_commit"]) > _t(v.get("at")):
        return None
    if v and v.get("verdict") == "question" and v.get("handled"):
        return None
    return v


def pr_demo_media(pr: dict, demos: list[dict]) -> list:
    ns = pr_keys(pr)
    return [d.get("path") for d in demos or [] if d.get("num") in ns and d.get("kind") != "md"]


def pr_stage(pr: dict, running: list[dict], verdicts: dict, demos: list[dict]) -> tuple[str, str, dict]:
    if pr.get("state") == "MERGED":
        return "merged", "merged", {"at": pr.get("merged")}
    runs = sessions_for(pr_keys(pr), running, pr)
    role = lambda s: s.get("role") or ""   # noqa: E731
    b = next((s for s in runs if role(s).startswith(("build", "fix"))), None)
    if b:
        return "building", "worker_running", {"since": b.get("started_at")}
    r = next((s for s in runs if role(s).startswith("review")), None)
    if r:
        return "review", "review_running", {"since": r.get("started_at")}
    if pr.get("draft"):
        return "building", "draft", {}
    rev, v = pr.get("review"), live_verdict(pr, verdicts)
    if v and v.get("verdict") == "approve":
        return "mergeq", "approved", {"at": v.get("at")}
    if v and v.get("verdict") in ("changes", "question") and (not rev or _t(v.get("at")) > _t(rev.get("at"))):
        return "fixes", "director_feedback", {"at": v.get("at")}
    if not rev:
        return "review", "never_reviewed", {}
    if pr.get("last_commit") and _t(pr["last_commit"]) > _t(rev.get("at")):
        return "review", "commits_unreviewed", {"at": pr["last_commit"]}
    if rev.get("base_blocked"):
        return "fixes", "base_blocked", {"wait": rev.get("base_wait") or None}
    if rev.get("needs_fixes"):
        return "fixes", "fixes_requested", {"at": rev.get("at")}
    d = next((s for s in sessions_on(pr_keys(pr), running, pr) if (s.get("role") or "").startswith("demo-")), None)
    if d:
        return "proving", "demo_running", {"since": d.get("started_at")}
    if pr.get("demo_due") and not pr_demo_media(pr, demos):
        return "proving", "demo_due", {}
    return "ready", "review_ok", {"at": rev.get("at")}
