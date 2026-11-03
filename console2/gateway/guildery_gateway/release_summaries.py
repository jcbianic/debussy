"""Les résumés de release, « ce que ça change pour l'utilisateur » : une release, un texte, écrit par le modèle éclaireur (`scout`) d'après les tickets
de son jalon (avec leur trace L2) et ses PR, ou, quand Marketing a écrit les notes de version FR (release/<v>, frontend/content/release-notes/v<v>.md),
d'après elles seules. Rangé dans operating/release-summaries.json : {<version>: {text, generated_at, fingerprint, attempted_at, error}}.

Un changement du contenu du jalon (l'empreinte) le régénère de lui-même, au rythme (`auto`) ; « Régénérer » (`generate`) saute le rythme.

L'appel du modèle est une SESSION (`Sessions.open`, rôle `summary-<version>`, sans outils) et non un appel hors enregistrement : le coût et les jetons du résumé
entrent dans le grand livre comme ceux de toute session, et ce sont les règles de lancement d'une session qui disent s'il peut partir (pause, arrêt de quota,
rythme de la semaine : le contrôle `bin/usage check` de l'ancienne console). Le mode frugal de la semaine reste testé ici (une consigne du Directeur que
le rôle n'a pas à connaître). Jamais sur le chemin d'un rendu : toujours dans un fil des boucles.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import threading
from datetime import datetime, timedelta, timezone
from typing import Callable

from guildery.repository.github import Github
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.sessions import SessionError, Sessions

FILE = "operating/release-summaries.json"
PRIORITIES = "operating/release-priorities.json"
EVERY = timedelta(hours=1)   # at most one automatic attempt per release and hour
TIMEOUT_S = 180
LOT_KINDS = ("auto", "deps")
_DOC = "Release summaries written by the Guildery's console (scout model). Fingerprint = the milestone's issues and PRs (number, title, state)."


def _one_line(s, n: int = 200) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def fingerprint(rel: dict) -> str:
    items = sorted([("i", i["number"], i["title"], i["state"]) for i in rel["issues"]] + [("p", p["number"], p["title"], p["state"]) for p in rel["prs"]])
    return hashlib.sha1(json.dumps(items, ensure_ascii=False).encode()).hexdigest()[:16]


class Summaries:
    """Verbs: auto (the pace's turn: one summary at most) and generate (one release now)."""

    def __init__(self, store: StateStore, settings: Settings, github: Github, sessions: Callable[[], Sessions], *, repo: str,
                 clock: Callable[[], datetime] | None = None):
        self._store, self._settings, self._github, self._sessions, self._repo = store, settings, github, sessions, repo
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lock = threading.Lock()   # the file, and the versions in flight
        self._busy: set[str] = set()

    def auto(self) -> str:
        """Regenerate the summary of the first release whose milestone changed, when the pace allows: not in frugal week, not paused, not ahead of
        the weekly pace (the session's launch rules say it), one attempt per release and hour, one release per call. The version written, or ""."""
        if self._frugal():
            return ""
        saved = self._saved()
        for rel in self._releases():
            e = saved.get(rel["version"], {})
            tried = self._parse(e.get("attempted_at", ""))
            if (rel.get("kind") in LOT_KINDS or e.get("fingerprint") == fingerprint(rel) or rel["version"] in self._busy
                    or not (rel["issues"] or rel["prs"])):   # a lot has no milestone to summarise
                continue
            if tried and self._clock() - tried < EVERY:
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

    def _parse(self, s) -> datetime | None:
        try:
            d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        except ValueError:
            return None
        return d if d.tzinfo else d.replace(tzinfo=PARIS)

    def _frugal(self) -> bool:
        """The Director's budget instruction for the week is `frugal` and still in force."""
        until = self._parse(self._settings.get("BUDGET_WEEK_UNTIL"))
        return self._settings.get("BUDGET_WEEK") == "frugal" and until is not None and until > self._clock()

    def _write(self, rel: dict, *, quiet: bool) -> bool:
        """One summary, saved (its error too, the previous text staying). `quiet`: a refusal of the launch rules (pause, quota, pace) writes nothing."""
        version = rel["version"]
        with self._lock:
            if version in self._busy:
                return False
            self._busy.add(version)
        entry = {"attempted_at": self._clock().astimezone(PARIS).isoformat(timespec="seconds")}
        try:
            text = re.sub(r"\s*\n\s*", " ", self._ask(version, self._prompt(rel)))
            entry |= {"text": text, "generated_at": self._clock().astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                      "fingerprint": fingerprint(rel), "error": ""}
        except SessionError as e:
            if quiet and e.code == 3:
                return False
            entry["error"] = _one_line(e)
        except Exception as e:   # noqa: BLE001 : kept in the file, the previous text stays
            entry["error"] = _one_line(e)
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
            raise RuntimeError(_one_line(text) or "pas de réponse du modèle")
        return text

    def _notes(self, version: str) -> str:
        """The release notes (FR) Marketing wrote on release/<version>, else "": what the Director validated, so the summary follows them."""
        try:
            doc = self._github.api(f"repos/{self._repo}/contents/frontend/content/release-notes/v{version}.md?ref=release/{version}")
            return base64.b64decode(doc["content"]).decode("utf-8", "replace").strip() if isinstance(doc, dict) and doc.get("content") else ""
        except Exception:   # noqa: BLE001 : no notes, the titles make the summary
            return ""

    def _prompt(self, rel: dict) -> str:
        bodies: dict = {}
        if rel.get("milestone"):
            try:
                for i in self._github.issues(milestone=rel["milestone"]["title"], state="all", limit=100, fields="number,body"):
                    m = re.search(r"Trace:.*", i.get("body") or "", re.S)   # the L2 trace the shaper writes
                    bodies[i["number"]] = re.sub(r"\s+", " ", m.group(0)).strip()[:500] if m else ""
            except Exception:   # noqa: BLE001 : titles alone still make a summary
                pass
        lines = [f"- {i['title']} ({'terminé' if i['state'] == 'CLOSED' else 'en cours'}) {bodies.get(i['number'], '')}".rstrip() for i in rel["issues"]]
        known = {i["number"] for i in rel["issues"]}
        lines += [f"- {p['title']}" for p in rel["prs"] if not known & set(p.get("issues") or [])]
        prio = ((self._store.read(PRIORITIES) or {}).get("releases") or {}).get(rel["version"], {}).get("text", "")
        head = ("Tu rédiges, pour la version %s de l'application d'écriture, le résumé « ce que ça change pour "
                "l'utilisateur ». Le lecteur est une personne qui écrit : pas de jargon technique.\n"
                "Règles : 3 à 5 phrases, en français, un seul paragraphe de texte brut (ni liste, ni titre, ni markdown), "
                "AUCUN numéro d'issue, de PR ou de ticket, aucun nom de branche. Dis ce que la personne pourra faire "
                "de nouveau ou de mieux, pas ce qui a été codé. Ignore les travaux purement internes sans effet visible. "
                "Réponds par le résumé seul.\n\n") % rel["version"]
        if notes := self._notes(rel["version"]):
            # The notes decide what is announced: nothing outside them, and what they hold back stays unsaid.
            return (head + "Les notes de version validées sont la seule source : ne dis rien qui n'y figure pas, "
                    "et ne parle pas de ce qu'elles ne mentionnent pas.\n\nNotes de version :\n" + notes[:12000])
        if prio:
            head += ("Orientation générale de la release (contexte pour choisir ce qui compte ; ne la recopie pas telle "
                     "quelle, ne la cite pas) : " + prio + "\n\n")
        return head + "Travaux de la release :\n" + "\n".join(lines)[:12000]
