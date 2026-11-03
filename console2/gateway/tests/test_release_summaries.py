"""Les résumés de release (release_summaries.Summaries) : l'appel du modèle est une session `summary-<version>` ; un état temporaire, un agent factice,
un GitHub factice, une horloge fixe."""
import base64
import json
from datetime import datetime, timedelta, timezone

import pytest

from guildery.repository.agent_fake import FakeAgent
from guildery.repository.github_fake import FakeGithub
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.ledger import Ledger
from guildery.service.sessions import Sessions
from guildery_gateway.paths import CODE_ROOT
from guildery_gateway.release_summaries import Summaries, fingerprint

NOW = datetime(2026, 11, 2, 12, 0, 0, tzinfo=timezone.utc)
REL = {"version": "1.7.0", "kind": "", "milestone": {"title": "v1.7.0"}, "prs": [{"number": 9, "title": "Un export", "state": "MERGED", "issues": [5]}],
       "issues": [{"number": 5, "title": "Exporter en PDF", "state": "CLOSED"}]}


class Answering(FakeAgent):
    def __init__(self, text="Vous pouvez exporter en PDF.", rc=0):
        super().__init__()
        self.text, self.rc = text, rc

    def start(self, launch):
        ref = super().start(launch)
        self.finish(launch.id, result=self.text, cost=0.01, rc=self.rc, error=bool(self.rc))
        return ref


def make(home, agent=None, rest=None, releases=(REL,), pause=False):
    (home / "runtime").mkdir(exist_ok=True)
    (home / "runtime/console-gh.json").write_text(json.dumps({"gh": list(releases)}))
    if pause:
        (home / "operating").mkdir(exist_ok=True)
        (home / "operating/PAUSE").write_text("")
    win = lambda u, h: {"utilization": u, "resets_at": (NOW + timedelta(hours=h)).isoformat(), "limit_dollars": None, "locked_reason": None}   # noqa: E731
    (home / "runtime/usage.json").write_text(json.dumps({"fetched_at": int(NOW.timestamp()), "five_hour": win(10.0, 3), "seven_day": win(40.0, 50)}))
    settings = Settings.load(CODE_ROOT, {"GUILDERY_HOME": str(home)})
    store = StateStore(home)
    agent = agent or Answering()
    sessions = Sessions(store, settings, agent, Ledger(store, settings, home=home, clock=lambda: NOW), home=home, clock=lambda: NOW, sleep=lambda s: None)
    gh = FakeGithub(rest=rest or {}, issues=[])
    return Summaries(store, settings, gh, lambda: sessions, repo="o/r", clock=lambda: NOW), agent


def saved(home):
    return json.loads((home / "operating/release-summaries.json").read_text())["releases"]


def test_generate_writes_the_summary_of_a_session_without_tools(tmp_path):
    s, agent = make(tmp_path)
    assert s.generate("1.7.0") is True
    e = saved(tmp_path)["1.7.0"]
    assert e["text"] == "Vous pouvez exporter en PDF." and e["error"] == "" and e["fingerprint"] == fingerprint(REL) and e["generated_at"] == "2026-11-02T12:00:00Z"
    (launch, _), = agent.launches
    assert launch.tools == ""
    prompt = launch.prompt_file.read_text()
    assert "1.7.0" in prompt and "Exporter en PDF (terminé)" in prompt and "Un export" not in prompt   # la PR liée à un ticket n'est pas redite
    assert s.generate("9.9.9") is False


def test_the_validated_notes_are_the_only_source_when_they_exist(tmp_path):
    notes = base64.b64encode("# 1.7.0\nL'export PDF arrive.".encode()).decode()
    path = "repos/o/r/contents/frontend/content/release-notes/v1.7.0.md?ref=release/1.7.0"
    s, agent = make(tmp_path, rest={path: {"content": notes}})
    s.generate("1.7.0")
    prompt = agent.launches[0][0].prompt_file.read_text()
    assert "Notes de version :" in prompt and "L'export PDF arrive." in prompt and "Exporter en PDF" not in prompt


def test_a_failed_run_is_recorded_and_the_previous_text_stays(tmp_path):
    s, _ = make(tmp_path)
    s.generate("1.7.0")
    s2, _ = make(tmp_path, agent=Answering(text="boom", rc=1))
    s2.generate("1.7.0")
    e = saved(tmp_path)["1.7.0"]
    assert e["text"] == "Vous pouvez exporter en PDF." and e["error"] == "boom"


def test_a_refused_launch_is_an_error_when_asked_and_silent_on_the_pace(tmp_path):
    s, agent = make(tmp_path, pause=True)
    assert s.auto() == "" and not (tmp_path / "operating/release-summaries.json").exists() and agent.launches == []
    assert s.generate("1.7.0") is True
    assert "PAUSE" in saved(tmp_path)["1.7.0"]["error"] or "pause" in saved(tmp_path)["1.7.0"]["error"].lower()


def test_auto_takes_one_release_whose_milestone_changed_once_an_hour(tmp_path):
    other = {**REL, "version": "1.8.0", "milestone": {"title": "v1.8.0"}}
    lot = {**REL, "version": "auto-2026-11-01", "kind": "auto"}
    s, agent = make(tmp_path, releases=(lot, REL, other))
    assert s.auto() == "1.7.0"            # le lot n'a pas de résumé, une release par appel
    assert s.auto() == "1.8.0"
    assert s.auto() == "" and len(agent.launches) == 2   # rien n'a changé
    changed = {**REL, "issues": [*REL["issues"], {"number": 6, "title": "Nouveau", "state": "OPEN"}]}
    s, agent = make(tmp_path, releases=(changed, other))
    assert s.auto() == ""                 # une tentative par release et par heure
    s._clock = lambda: NOW + timedelta(minutes=61)
    assert s.auto() == "1.7.0"


def test_frugal_week_stops_the_automatic_pass(tmp_path):
    (tmp_path / "operating").mkdir()
    (tmp_path / "operating/budget.json").write_text(json.dumps({"week": {"mode": "frugal", "until": "2099-01-01T00:00:00Z"}}))
    s, agent = make(tmp_path)
    assert s.auto() == "" and agent.launches == []
