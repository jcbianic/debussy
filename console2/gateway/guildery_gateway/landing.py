"""Les atterrissages d'une carte (bin/land) : les événements `land.*` de memory/log/events, lus sans rien écrire.

`land.ok` (atterri), `land.refused` (rebase, test, fichier de test supprimé…), `land.held` (branche retenue : chemins protégés,
en attente du Director) et `land.approved` (reprise après approbation, qui peut encore échouer : `landed: false`) disent chacun
leur instant, leurs commits, leurs vérifications (`checks`, dont « tests: N (S s) ») et, pour un refus, `reason` et `detail`.
Le slug est `improve-<id de la carte>`. Rien n'est deviné : un champ absent reste absent.
Les événements sont lus par le service (ProposalFlow.landings) ; ce module en fait des vues et des raisons d'arrêt.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from . import flow
from .clock import utc
from .models import LandingAttemptView

DETAIL_MAX = 400
PARIS = ZoneInfo("Europe/Paris")
EPOCH = datetime.min.replace(tzinfo=timezone.utc)


def ts(s) -> datetime | None:
    """Un instant ISO (avec ou sans fuseau ; sans, heure de Paris), ou None."""
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=PARIS)


def by_slug() -> dict[str, list[dict]]:
    """Les événements de chaque slug, du plus ancien au plus récent."""
    return flow.get().landings()


def events_of(pid: str) -> list[dict]:
    return flow.get().landings(pid)[f"improve-{pid}"]


def forget() -> None:
    flow.reset()


def is_success(e: dict) -> bool:
    return e["kind"] == "land.ok" or (e["kind"] == "land.approved" and e.get("landed") is True)


def tests_of(e: dict) -> int | None:
    """Le nombre de tests de la vérification « tests: N (S s) » de bin/land ; absent si elle n'y est pas."""
    for c in e.get("checks") or []:
        m = re.match(r"tests: (\d+)\b", str(c))
        if m:
            return int(m[1])
    return None


REASON = {"conflict": "conflit au rebase", "test": "tests en échec", "tests": "nombre de tests en baisse", "lock": "un autre atterrissage en cours",
          "worktree": "copie de travail non propre", "usage": "appel incorrect", "protected": "chemins protégés"}


def why(e: dict) -> str | None:
    """Ce que bin/land a dit d'un refus ou d'une retenue : « refusé, <raison> : <détail> » (`reason` en français, `detail` tel quel)."""
    if is_success(e):
        return None
    reason, detail = str(e.get("reason") or "").strip(), re.split(r";\s*resolve in ", str(e.get("detail") or ""))[0].strip()[:DETAIL_MAX]   # sans le chemin du worktree
    head = "retenue pour revue" if e["kind"] == "land.held" else "refusé" + (f", {REASON.get(reason, reason)}" if reason else "")
    return f"{head} : {detail}" if detail else head


def attempt_view(e: dict) -> LandingAttemptView:
    out = dict(at=utc(e["ts"]) or "", outcome="succeeded" if is_success(e) else "refused", branch=e["slug"])
    if (r := why(e)):
        out["reason"] = r
    if (n := tests_of(e)) is not None:
        out["tests"] = n
    m = re.search(r"ran (\d+) tests, (\d+) at the last land\.ok", str(e.get("detail") or ""))
    if m:   # « bin/test ran 323 tests, 326 at the last land.ok » : le nombre de tests a baissé
        out["after"], out["before"] = int(m[1]), int(m[2])
    return LandingAttemptView(**out)


def stop_of(evs: list[dict], since) -> tuple[str, str] | None:
    """(raison, instant ISO UTC) si le DERNIER événement d'atterrissage depuis `since` (datetime ou None) est un refus ou une retenue :
    la branche est arrêtée là, rien ne l'atterrit seul. Un succès, ou aucun événement, ne dit rien."""
    t = ts
    last = next((e for e in reversed(evs) if since is None or (t(e["ts"]) or since) >= since), None)
    if not last or is_success(last):
        return None
    return f"atterrissage {why(last)}", utc(last["ts"]) or ""


BLOCKED_RUNS = {"failed": "échouée", "lost": "perdue", "stopped": "arrêtée"}


def blocked_of(c: dict, evs: list[dict]) -> tuple[str, str] | None:
    """(raison, instant) quand une carte au `stage` building n'avance plus sans une action humaine : sa dernière session a échoué
    (« le maestro reprend »), ou sa branche a été refusée ou retenue à l'atterrissage depuis le Go. Le plus récent des deux l'emporte.
    « En file » et « transmis » n'en sont pas."""
    if c["stage"] != "building":
        return None
    t, run, reply = ts, c.get("run"), c.get("reply") or {}
    found = []
    if run and run["status"] in BLOCKED_RUNS:
        found.append((f"application {BLOCKED_RUNS[run['status']]} : le maestro reprend", utc(run.get("ended_at") or run.get("started_at")) or ""))
    if not (run and run["status"] == "running"):
        go = t(reply.get("at")) if reply.get("answer") == "go" else None
        if (stop := stop_of(evs, go)):
            found.append(stop)
    return max(found, key=lambda x: t(x[1]) or EPOCH) if found else None
