"""Les portes d'une release fusionnée (release_gates.Gates) sur un état temporaire : un GitHub factice, une page des notes factice, une horloge fixe."""
import json
from datetime import datetime, timezone

import pytest

from guildery.repository.github_fake import FakeGithub
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.ledger import Ledger
from guildery_gateway.paths import CODE_ROOT
from guildery_gateway.release_gates import Gates

V = "1.8.0"
MERGED = "2026-11-02T08:00:00Z"
NOW = datetime(2026, 11, 2, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture()
def home(tmp_path):
    return tmp_path


def archive(home, gates="absent", **extra):
    rec = {"version": V, "merged_main": {"number": 42, "merged": MERGED}, **extra}
    if gates != "absent":
        rec["gates"] = gates
    p = home / f"bridge/archives/{V}.release.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rec))
    return p


def make(home, releases, page="<html></html>", pipeline=None):
    settings = Settings.load(CODE_ROOT, {"GUILDERY_HOME": str(home)})
    store = StateStore(home)
    if pipeline:
        (home / "operating").mkdir(exist_ok=True)
        (home / "operating/pipeline.json").write_text(json.dumps(pipeline))
    gh = FakeGithub(rest={"repos/o/r/releases?per_page=20": releases})
    return Gates(store, settings, gh, Ledger(store, settings, home=home), home=home, repo="o/r", page=lambda url: page,
                 conversation=lambda v: f"release-{v}", clock=lambda: NOW)


def read(p):
    return json.loads(p.read_text())


def events(home):
    return [json.loads(x) for f in (home / "memory/log/events").glob("*.jsonl") for x in f.read_text().splitlines()]


def test_nothing_is_pending_without_an_open_gate(home):
    archive(home, {"merged": MERGED, "packages": "a", "published": "b", "live": "c"})
    (home / "bridge/archives/auto-2026-11-01.release.json").write_text(json.dumps({"kind": "auto", "merged_main": {"merged": MERGED}}))
    g = make(home, [])
    assert g.pending() == [] and g.refresh() is False


def test_a_draft_crosses_packages_then_the_published_release_crosses_published(home):
    p = archive(home, {"merged": MERGED})
    g = make(home, [{"tag_name": f"v{V}", "created_at": "2026-11-02T09:00:00Z", "draft": True, "published_at": None}])
    assert g.refresh() is True
    rec = read(p)
    assert rec["gates"] == {"merged": MERGED, "packages": "2026-11-02T09:00:00Z"} and rec["gates_checked"] == "2026-11-02T12:00:00Z"
    assert [(e["kind"], e["gate"], e["minutes"]) for e in events(home)] == [("release.gate", "packages", 60)]
    g = make(home, [{"tag_name": f"v{V}", "created_at": "2026-11-02T09:00:00Z", "draft": False, "published_at": "2026-11-02T10:30:00Z"}])
    g.refresh()
    assert read(p)["gates"]["published"] == "2026-11-02T10:30:00Z" and "live" not in read(p)["gates"]


def test_live_is_crossed_when_the_page_shows_the_version_and_the_times_are_posted(home):
    p = archive(home, {"merged": MERGED, "packages": "2026-11-02T09:00:00Z", "published": "2026-11-02T10:30:00Z"})
    g = make(home, [{"tag_name": f"v{V}"}], page=f'<main data-version="{V}"></main>')
    g.refresh()
    assert read(p)["gates"]["live"] == "2026-11-02T12:00:00Z"
    (msg,) = (home / "bridge/outbox/sent").glob("*-gates-1.8.0.md")
    head, body = StateStore.frontmatter(msg.read_text())
    assert head["thread"] == f"release-{V}" and head["from"] == "console" and head["release"] == V
    assert "Release 1.8.0 en ligne" in body and "De la merge à la page, 4 h 00." in body and "- mergée dans main : 02/11 09:00 (#42)" in body
    assert "- en ligne : 02/11 13:00, 1 h 30 après (à 10 min près)" in body
    assert g.pending() == []


def test_an_unreadable_page_keeps_live_and_the_last_check(home):
    p = archive(home, {"merged": MERGED, "packages": "a", "published": "b"}, gates_checked="2026-11-01T00:00:00Z")
    g = make(home, [{"tag_name": f"v{V}"}], page=None)
    g.refresh()
    rec = read(p)
    assert "live" not in rec["gates"] and rec["gates_checked"] == "2026-11-01T00:00:00Z"


def test_a_record_without_gates_is_backfilled_and_never_live(home):
    p = archive(home)
    g = make(home, [{"tag_name": f"v{V}", "created_at": "2026-11-02T09:00:00Z", "published_at": "2026-11-02T10:00:00Z", "draft": False}],
             page=f'data-version="{V}"')
    g.refresh()
    rec = read(p)
    assert rec["gates_backfilled"] == "2026-11-02T12:00:00Z" and set(rec["gates"]) == {"merged", "packages", "published"}
    assert g.pending() == []   # un dossier rattrapé n'attend plus `live`


def test_a_failing_github_changes_nothing(home):
    p = archive(home, {"merged": MERGED})
    before = p.read_text()
    g = make(home, [])
    g._github.fail = "gh: HTTP 502"
    g.refresh()
    assert p.read_text() == before


def test_only_the_gates_of_the_pipeline_are_followed(home):
    p = archive(home, {"merged": MERGED})
    g = make(home, [{"tag_name": f"v{V}", "created_at": "2026-11-02T09:00:00Z", "published_at": "2026-11-02T10:00:00Z", "draft": False}],
             pipeline={"gates": ["merged", "published"]})
    g.refresh()
    assert set(read(p)["gates"]) == {"merged", "published"}
