"""release_summary: when a release's summary is written again, what the model is asked, and what is kept of its answer.

A release's summary is « ce que ça change pour l'utilisateur »: one text, written by the scout model from the milestone's issues (with their L2 trace)
and PRs or, when Marketing wrote the validated release notes (FR), from them alone. Rangé dans operating/release-summaries.json :
{<version>: {text, generated_at, fingerprint, attempted_at, error}}. Pure: the release (a row of the GitHub cache, `{version, kind, milestone, issues,
prs}`), the saved entry, the notes, the issues' bodies and the instant are inputs; reading them and asking the model is the caller's.

Public interface: fingerprint, wanted, frugal, prompt, kept, failed, one_line. EVERY is the pace of the automatic attempts.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta

from guildery.domain.moment import PARIS, z

EVERY = timedelta(hours=1)   # at most one automatic attempt per release and hour
LOT_KINDS = ("auto", "deps")


def one_line(s, n: int = 200) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def fingerprint(rel: dict) -> str:
    """What the summary is of: the milestone's issues and PRs (number, title, state). A change of it asks for a new summary."""
    items = sorted([("i", i["number"], i["title"], i["state"]) for i in rel["issues"]] + [("p", p["number"], p["title"], p["state"]) for p in rel["prs"]])
    return hashlib.sha1(json.dumps(items, ensure_ascii=False).encode()).hexdigest()[:16]


def wanted(rel: dict, entry: dict, tried: datetime | None, now: datetime) -> bool:
    """Whether the pace's turn writes this release's summary now: not a lot (it has no milestone to summarise), the milestone has content, it changed
    since the saved `entry` (its fingerprint), and the last attempt (`tried`) is more than EVERY old."""
    if rel.get("kind") in LOT_KINDS or not (rel["issues"] or rel["prs"]) or entry.get("fingerprint") == fingerprint(rel):
        return False
    return not (tried and now - tried < EVERY)


def frugal(mode: str, until: datetime | None, now: datetime) -> bool:
    """The Director's budget instruction for the week is `frugal` and still in force."""
    return mode == "frugal" and until is not None and until > now


def trace(body: str | None) -> str:
    """The L2 trace the shaper writes at the end of an issue's body (`Trace: …`), on one line and at most 500 characters; "" without one."""
    m = re.search(r"Trace:.*", body or "", re.S)
    return re.sub(r"\s+", " ", m.group(0)).strip()[:500] if m else ""


def prompt(rel: dict, *, bodies: dict | None = None, notes: str = "", priority: str = "") -> str:
    """What the scout model is asked for `rel`. `bodies`: {issue: its trace} (see `trace`), `notes`: the release notes Marketing wrote and the Director
    validated, which then decide what is announced; `priority`: the release's general orientation."""
    bodies = bodies or {}
    lines = [f"- {i['title']} ({'terminé' if i['state'] == 'CLOSED' else 'en cours'}) {bodies.get(i['number'], '')}".rstrip() for i in rel["issues"]]
    known = {i["number"] for i in rel["issues"]}
    lines += [f"- {p['title']}" for p in rel["prs"] if not known & set(p.get("issues") or [])]
    head = ("Tu rédiges, pour la version %s de l'application d'écriture, le résumé « ce que ça change pour "
            "l'utilisateur ». Le lecteur est une personne qui écrit : pas de jargon technique.\n"
            "Règles : 3 à 5 phrases, en français, un seul paragraphe de texte brut (ni liste, ni titre, ni markdown), "
            "AUCUN numéro d'issue, de PR ou de ticket, aucun nom de branche. Dis ce que la personne pourra faire "
            "de nouveau ou de mieux, pas ce qui a été codé. Ignore les travaux purement internes sans effet visible. "
            "Réponds par le résumé seul.\n\n") % rel["version"]
    if notes:
        # The notes decide what is announced: nothing outside them, and what they hold back stays unsaid.
        return (head + "Les notes de version validées sont la seule source : ne dis rien qui n'y figure pas, "
                "et ne parle pas de ce qu'elles ne mentionnent pas.\n\nNotes de version :\n" + notes[:12000])
    if priority:
        head += ("Orientation générale de la release (contexte pour choisir ce qui compte ; ne la recopie pas telle "
                 "quelle, ne la cite pas) : " + priority + "\n\n")
    return head + "Travaux de la release :\n" + "\n".join(lines)[:12000]


def kept(rel: dict, answer: str, started: datetime, now: datetime) -> dict:
    """The entry saved for a summary written: its text (one line), when the attempt began and when it ended, what it was of; the error cleared."""
    return {"attempted_at": started.astimezone(PARIS).isoformat(timespec="seconds"), "text": re.sub(r"\s*\n\s*", " ", answer),
            "generated_at": z(now), "fingerprint": fingerprint(rel), "error": ""}


def failed(error, started: datetime) -> dict:
    """The entry saved for an attempt that failed: the attempt and its error; the previous text stays (the entries are merged)."""
    return {"attempted_at": started.astimezone(PARIS).isoformat(timespec="seconds"), "error": one_line(error)}
