"""release_summaries: the summary of each release, « ce que ça change pour l'utilisateur », written by the scout model.

One release, one text, from its milestone's issues (with their L2 trace) and PRs or, when Marketing wrote the FR release notes
(release/<v>, frontend/content/release-notes/v<v>.md), from them alone. Kept in operating/release-summaries.json:
{<version>: {text, generated_at, fingerprint, attempted_at, error}}. The rules (the fingerprint, when to write again, the prompt, the entry) are
`domain/release_summary`; this reads the GitHub cache `runtime/console-gh.json`, the issues and the notes, asks the model and saves.

  auto()          the pace's turn: the summary of the first release whose milestone changed, when the pace allows; the version written or ""
  generate(v)     one release now, pace or not (blocking: a thread's job); False when unknown or already in flight

The model call is a SESSION (`Sessions.open`, role `summary-<version>`, no tools), not a call off the record: its cost and tokens enter the ledger like
any session's, and the launch rules of a session say whether it may start (pause, quota hard stop, the week's pace). The frugal week stays tested here (a
Director's instruction the role does not know about). Never on the path of a render: always in a loop's thread.
"""
from __future__ import annotations

import base64
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping

from guildery.domain import release_summary as rules
from guildery.domain.moment import parse
from guildery.repository.github import Github, GhCli
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.sessions import SessionError, Sessions

FILE = "operating/release-summaries.json"
PRIORITIES = "operating/release-priorities.json"
TIMEOUT_S = 180
_DOC = "Release summaries written by the Guildery's console (scout model). Fingerprint = the milestone's issues and PRs (number, title, state)."


class Summaries:
    """Public verbs: auto and generate."""

    def __init__(self, store: StateStore, settings: Settings, github: Github, sessions: Callable[[], Sessions], *, repo: str,
                 clock: Callable[[], datetime] | None = None):
        self._store, self._settings, self._github, self._sessions, self._repo = store, settings, github, sessions, repo
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lock = threading.Lock()   # the file, and the versions in flight
        self._busy: set[str] = set()

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None, *, sessions: Callable[[], Sessions]) -> "Summaries":
        """The service on the real adapters: guildery.conf of the tree `code_root` (its GUILDERY_HOME the state), the product's repository by `gh`.
        `sessions` gives the Sessions a summary is run through (asked at each summary: the conf is read again)."""
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(Path(code_root), env)
        repo = settings.get("PRODUCT_REPO")
        return cls(StateStore(Path(settings.get("GUILDERY_HOME") or code_root)), settings, GhCli(repo, timeout=30, ttl=0), sessions, repo=repo)

    def auto(self) -> str:
        """Regenerate the summary of the first release whose milestone changed, when the pace allows: not in frugal week, not paused, not ahead of
        the weekly pace (the session's launch rules say it), one attempt per release and hour, one release per call. The version written, or ""."""
        if rules.frugal(self._settings.get("BUDGET_WEEK"), parse(self._settings.get("BUDGET_WEEK_UNTIL")), self._clock()):
            return ""
        saved = self._saved()
        for rel in self._releases():
            e = saved.get(rel["version"], {})
            if rel["version"] in self._busy or not rules.wanted(rel, e, parse(e.get("attempted_at", "")), self._clock()):
                continue
            return rel["version"] if self._write(rel, quiet=True) else ""
        return ""

    def generate(self, version: str) -> bool:
        """Write the summary of one release now (blocking: a thread's job), pace or not. False: unknown release or already in flight."""
        rel = next((r for r in self._releases() if r["version"] == version), None)
        return bool(rel) and self._write(rel, quiet=False)

    # ------------------------------------------------------------------ internal

    def _releases(self) -> list[dict]:
        d = self._store.read("runtime/console-gh.json")
        return [r for r in d["gh"] if isinstance(r, dict)] if isinstance(d, dict) and isinstance(d.get("gh"), list) else []

    def _saved(self) -> dict:
        d = self._store.read(FILE)
        return d.get("releases", {}) if isinstance(d, dict) and isinstance(d.get("releases"), dict) else {}

    def _save(self, version: str, entry: dict) -> None:
        with self._lock:
            cur = self._saved()
            cur[version] = cur.get(version, {}) | entry
            self._store.write(FILE, {"_doc": _DOC, "releases": cur})

    def _write(self, rel: dict, *, quiet: bool) -> bool:
        """One summary, saved (its error too, the previous text staying). `quiet`: a refusal of the launch rules (pause, quota, pace) writes nothing."""
        version = rel["version"]
        with self._lock:
            if version in self._busy:
                return False
            self._busy.add(version)
        started = self._clock()
        try:
            entry = rules.kept(rel, self._ask(version, self._prompt(rel)), started, self._clock())
        except SessionError as e:
            if quiet and e.code == 3:
                return False
            entry = rules.failed(e, started)
        except Exception as e:   # noqa: BLE001 : kept in the file, the previous text stays
            entry = rules.failed(e, started)
        finally:
            with self._lock:
                self._busy.discard(version)
        self._save(version, entry)
        return True

    def _ask(self, version: str, prompt: str) -> str:
        """One answer of the scout model, without tools: its text, else an error."""
        s = self._sessions()
        run = s.open(f"summary-{version}", prompt, model="scout", tools="")
        done = s.wait(run.id, timeout_s=TIMEOUT_S, poll_s=2.0)
        if done.status == "running":
            s.stop(run.id)
            raise RuntimeError("le modèle n'a pas répondu à temps")
        text = s.output(run.id, steps=0).result.strip()
        if done.status != "done" or not text:
            raise RuntimeError(rules.one_line(text) or "pas de réponse du modèle")
        return text

    def _notes(self, version: str) -> str:
        """The release notes (FR) Marketing wrote on release/<version>, else "": what the Director validated, so the summary follows them."""
        try:
            doc = self._github.api(f"repos/{self._repo}/contents/frontend/content/release-notes/v{version}.md?ref=release/{version}")
            return base64.b64decode(doc["content"]).decode("utf-8", "replace").strip() if isinstance(doc, dict) and doc.get("content") else ""
        except Exception:   # noqa: BLE001 : no notes, the titles make the summary
            return ""

    def _prompt(self, rel: dict) -> str:
        """What the model is asked: the notes when there are some, else the titles with the issues' traces and the release's orientation."""
        notes = self._notes(rel["version"])
        bodies: dict = {}
        if not notes and rel.get("milestone"):
            try:
                for i in self._github.issues(milestone=rel["milestone"]["title"], state="all", limit=100, fields="number,body"):
                    bodies[i["number"]] = rules.trace(i.get("body"))
            except Exception:   # noqa: BLE001 : titles alone still make a summary
                pass
        prio = ((self._store.read(PRIORITIES) or {}).get("releases") or {}).get(rel["version"], {}).get("text", "")
        return rules.prompt(rel, bodies=bodies, notes=notes, priority=prio)
