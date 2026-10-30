"""Les atterrissages d'une carte (bin/land) : les événements `land.*` de memory/log/events, lus sans rien écrire.

`land.ok` (atterri), `land.refused` (rebase, test, fichier de test supprimé…), `land.held` (branche retenue : chemins protégés,
en attente du Director) et `land.approved` (reprise après approbation, qui peut encore échouer : `landed: false`) disent chacun
leur instant, leurs commits, leurs vérifications (`checks`, dont « tests: N (S s) ») et, pour un refus, `reason` et `detail`.
Le slug est `improve-<id de la carte>`. Rien n'est deviné : un champ absent reste absent.
"""
from __future__ import annotations

import json
import re

from . import v1
from .clock import utc
from .models import LandingAttemptView

KINDS = ("land.ok", "land.refused", "land.held", "land.approved")
DETAIL_MAX = 400
_CACHE: dict = {}   # fichier d'événements -> (mtime_ns, taille, {slug: [événements]})


def _scan(path) -> dict[str, list[dict]]:
    found: dict[str, list[dict]] = {}
    try:
        text = path.read_text(errors="replace")
    except OSError:
        return found
    for line in text.splitlines():
        if '"land.' not in line:
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("kind") in KINDS and isinstance(e.get("slug"), str) and e.get("ts"):
            found.setdefault(e["slug"], []).append(e)
    return found


def by_slug() -> dict[str, list[dict]]:
    """Les événements de chaque slug, du plus ancien au plus récent ; les fichiers de jour mis en cache sur leur mtime."""
    out: dict[str, list[dict]] = {}
    for f in sorted((v1.load().LOG / "events").glob("*.jsonl")):
        try:
            st = f.stat()
        except OSError:
            continue
        key = (st.st_mtime_ns, st.st_size)
        hit = _CACHE.get(f)
        if not hit or hit[0] != key:
            _CACHE[f] = hit = (key, _scan(f))
        for slug, evs in hit[1].items():
            out.setdefault(slug, []).extend(evs)
    t = v1.load().parse_ts
    for evs in out.values():
        evs.sort(key=lambda e: t(e["ts"]) or 0)
    return out


def events_of(pid: str) -> list[dict]:
    return by_slug().get(f"improve-{pid}", [])


def forget() -> None:
    _CACHE.clear()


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
    t = v1.load().parse_ts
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
    t, run, reply = v1.load().parse_ts, c.get("run"), c.get("reply") or {}
    found = []
    if run and run["status"] in BLOCKED_RUNS:
        found.append((f"application {BLOCKED_RUNS[run['status']]} : le maestro reprend", utc(run.get("ended_at") or run.get("started_at")) or ""))
    if not (run and run["status"] == "running"):
        go = t(reply.get("at")) if reply.get("answer") == "go" else None
        if (stop := stop_of(evs, go)):
            found.append(stop)
    return max(found, key=lambda x: t(x[1]) or 0) if found else None
