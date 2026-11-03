"""Les portes de publication d'une release fusionnée : merged dans main -> paquets poussés (le brouillon de release GitHub, créé par ship.sh une fois les
images poussées) -> publiée (le brouillon rendu public après le déploiement) -> en ligne (la page des notes de version porte `data-version="<x.y.z>"`).

Le dossier de la release (`bridge/archives/<v>.release.json`) garde l'heure UTC de chaque porte franchie (`gates`) et la dernière lecture qui a
trouvé la suivante encore fermée (`gates_checked`). Un dossier archivé avant ces champs reçoit merged/packages/published de GitHub à la première
passe, jamais `live` (`gates_backfilled` : l'heure d'une lecture n'est pas celle où la page a changé). Un lot auto n'a pas de portes. Les portes
suivies sont celles de operating/pipeline.json (`guildery.domain.release_model.gate_state` : la règle), les quatre à défaut.

Une passe (`refresh`, par les boucles toutes les 600 s tant qu'une porte est ouverte) lit les dernières releases du dépôt, brouillons compris, et la
page des notes une fois qu'une release n'attend plus que `live`. Une erreur de gh ne change rien ; une page illisible laisse `live` et
`gates_checked` tels quels. Chaque porte franchie est un événement `release.gate` ; `live` poste aussi les heures des portes dans la conversation de
la release (un message de la console, rangé tel quel dans outbox/sent : rien à envoyer, pas de réveil).

Pas de `check_gates` ici (le clic « vérifier » de la page de l'ancienne console) : la passerelle n'a pas de route pour lui.
"""
from __future__ import annotations

import re
import subprocess
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from urllib.request import Request, urlopen

from guildery.domain.release_model import gate_state
from guildery.repository.github import Github
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.ledger import Ledger

ARCHIVES = "bridge/archives"
GATES_FR = {"merged": "mergée dans main", "packages": "paquets poussés (brouillon de release)", "published": "publiée", "live": "en ligne"}
PAGE_MAX = 4 * 1024 * 1024
RELEASES_PER_PAGE = 20


def _stamp(d: datetime) -> str:
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(s) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=PARIS)


def _gap(s: float) -> str:
    """Une durée comme la page l'écrit : « 40 min », « 3 h 22 »."""
    m = max(0, round(s / 60))
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d}"


def fetch_page(url: str) -> str | None:
    """Le HTML de la page des notes, None quand elle ne se lit pas."""
    try:
        with urlopen(Request(url, headers={"User-Agent": "guildery-console"}), timeout=20) as r:
            return r.read(PAGE_MAX).decode("utf-8", "replace")
    except (OSError, ValueError):
        return None


class Gates:
    """Verbs: pending (the records with a gate open) and refresh (one pass over them)."""

    def __init__(self, store: StateStore, settings: Settings, github: Github, ledger: Ledger, *, home: Path | str, repo: str,
                 page: Callable[[str], str | None] = fetch_page, conversation: Callable[[str], str] | None = None,
                 clock: Callable[[], datetime] | None = None):
        self._store, self._settings, self._github, self._ledger = store, settings, github, ledger
        self._home, self._repo, self._page = Path(home), repo, page
        self._conversation = conversation or self._current_thread
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lock = threading.Lock()   # one pass at a time

    def pending(self) -> list[tuple[str, dict]]:
        """(version, record) of the releases (not the auto lots) merged into main with a gate still open."""
        pipeline = self._store.read("operating/pipeline.json")
        out = []
        for p in sorted((self._home / ARCHIVES).glob("*.release.json")):
            rec = self._store.read(p)
            if isinstance(rec, dict) and gate_state(pipeline, rec).pending:
                out.append((p.name.removesuffix(".release.json"), rec))
        return out

    def refresh(self) -> bool:
        """One pass over the open gates. False when a pass already runs, or when there is nothing to do."""
        if not self._lock.acquire(blocking=False):
            return False
        try:
            if recs := self.pending():
                self._pass(recs)
                return True
            return False
        finally:
            self._lock.release()

    # ------------------------------------------------------------------ internal

    def _pass(self, recs: list[tuple[str, dict]]) -> None:
        try:
            rels = {r.get("tag_name"): r for r in self._github.api(f"repos/{self._repo}/releases?per_page={RELEASES_PER_PAGE}") or []}
        except Exception:   # noqa: BLE001 : an error of gh changes nothing
            return
        pipeline = self._store.read("operating/pipeline.json")
        url = self._settings.get("RELEASE_NOTES_URL")
        page: str | None = ""   # "" not read yet, None unreadable
        for v, rec in recs:
            mm = rec["merged_main"]
            gates = gate_state(pipeline, rec).gates
            backfill = rec.get("gates") is None
            g, crossed, checked = dict(rec.get("gates") or {"merged": mm["merged"]}), [], True
            r = rels.get(f"v{v}") or {}
            if "packages" in gates and r.get("created_at") and not g.get("packages"):
                g["packages"] = r["created_at"]
                crossed.append("packages")
            if "published" in gates and r.get("published_at") and not r.get("draft") and not g.get("published"):
                g["published"] = r["published_at"]
                crossed.append("published")
            if ("live" in gates and (g.get("published") or "published" not in gates) and not g.get("live")
                    and not (backfill or rec.get("gates_backfilled"))):
                if page == "":
                    page = self._page(url)
                if page is None:
                    checked = False
                elif f'data-version="{v}"' in page:
                    g["live"] = _stamp(self._clock())
                    crossed.append("live")
            rec["gates"] = g
            if backfill:
                rec["gates_backfilled"] = _stamp(self._clock())
            if checked:
                rec["gates_checked"] = _stamp(self._clock())
            self._store.write(f"{ARCHIVES}/{v}.release.json", rec)
            merged = _parse(mm["merged"])
            for k in crossed:
                self._ledger.record("release.gate", version=v, gate=k, at=g[k], minutes=round((_parse(g[k]) - merged).total_seconds() / 60))
            if "live" in crossed:
                self._announce(v, mm, g, gates, url)

    def _announce(self, v: str, mm: dict, g: dict, gates: tuple, url: str) -> None:
        """The gates' times of a release now live: a console message in its conversation, filed straight into outbox/sent/ (nothing to send, no wake)."""
        lines, prev = [], None
        for k in (k for k in gates if g.get(k)):
            at = _parse(g[k])
            gap = "" if prev is None else f", {_gap((at - prev).total_seconds())} après"
            lines.append(f"- {GATES_FR[k]} : {at.astimezone(PARIS).strftime('%d/%m %H:%M')}{gap}"
                         + (f" (#{mm['number']})" if k == "merged" else " (à 10 min près)" if k == "live" else ""))
            prev = at
        body = (f"Release {v} en ligne : {url} la montre. "
                f"De la merge à la page, {_gap((_parse(g['live']) - _parse(g['merged'])).total_seconds())}.\n\n" + "\n".join(lines))
        head = {"thread": self._conversation(v), "release": v, "channel": "console", "at": _stamp(self._clock())}
        self._store.post(self._home / "bridge/outbox/sent", "console", body, f"gates-{v}", head)

    def _current_thread(self, v: str) -> str:
        """The release's current conversation (`bin/conversation --current release-<v>`), else `release-<v>`."""
        try:
            out = subprocess.run([str(self._home / "bin/conversation"), "--current", f"release-{v}"], capture_output=True, text=True, timeout=30).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            out = ""
        return out if re.fullmatch(rf"release-{re.escape(v)}(-\d{{8}}-\d{{6}})?", out) else f"release-{v}"
