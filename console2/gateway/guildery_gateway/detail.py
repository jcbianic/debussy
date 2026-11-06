"""GET /api/card/:id (contract/detail.ts). Seulement ce que la v1 sait réellement d'une carte : les étapes (passages datés,
tirés des instants de improvements() et des sessions `improve-<id>`), la description, `deliveryMs`, les sessions de la carte
et un journal des faits datés (dont le `why` de la v1 pour l'étape courante). `usage` : les jetons et le coût des sessions qui
les ont dans leur enregistrement (MAPPING.md § 10, ligne 25). `diff` : celui de la branche de la carte tant qu'elle se construit ou attend
sa validation, celui des commits atterris une fois livrée (diffs.py) ; `comments` : les retours envoyés sur ce diff (MAPPING.md § 12, lignes
19 et 29) ; `questions` : celles du fichier de cadrage, leur réponse lue du journal de la carte (d'une archive : du fil), et les répondues que le recadrage a retirées (MAPPING.md § 12, ligne 28) ; `proto` : les écrans
du prototype déposés avant le Go (bridge/review/improve-<id>-proto-<écran>.png, `card-proto`) ; `deliverables` : ce que sa session a déposé hors
paires, prototype et légendes, sa note de preuve et le rapport de l'étude (`card-deliverables`) ; `exchanges` : le fil du journal d'une carte orchestrée (exchanges.py, `card-exchanges`) ; `timeline` : ses durées par phase (travail, attente du Director, système), pour la même carte (`timeline_of`, LOCAL-PATCHES.md n° 18). Absent : pistes, preuves (`unavailable` le dit).
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from guildery.domain import card_time

from . import diffs, landing
from . import media as media_mod
from . import metrics as metrics_mod
from . import thread as thread_mod
from . import sessions as sess_mod
from .clock import iso, utc
from .paths import CODE_ROOT, state_home
from .models import (
    BuildIterationView, CardDetailView, DeliverableView, DeliverablesView, CardQuestionView, QuestionAnswerView, QuestionOptionView, QuestionRecommendationView, CardJournalEntryView, CardSessionsView, CardStepView, CardUsageView, CardView, DeliveryDetailView,
    ModelUsageView, ProofKeyView, TimelineAgentView, TimelineAttemptView, TimelineCheckView, TimelineFrictionView, TimelinePhaseView, TimelineRunView, TimelineSignalView, TimelineView, TimelineWaitView, ProofVariantView, ProtoScreenView, ProtoView, SessionNodeView, PostmortemView, StepPassView, StoppedDetailView, UsageView, VisualView,
)
from .steps import BUILDING, CLOSED, DELIVERED, FRAMING, GO_SENT, LANDING, STEP_LABEL, STEPS, VALIDATION, VERDICT, adjusting, entered_at, step_of

PROOF_MAX = 12
PROOF_KIND = {"image": "image", "video": "vidéo", "md": "note"}
FLOW = [FRAMING, VERDICT, GO_SENT, BUILDING, VALIDATION, LANDING, DELIVERED]
PRE_LANDING = ("building", "validate")   # les `stage` de la v1 dont la branche improve-<id> est le diff : Go transmis, construction, « À valider »


def _t(s):
    return landing.ts(s) if s else None


def _passes(c: dict, runs: list[dict], cur: str, now: datetime, reframe_at: datetime | None = None) -> dict[str, list[tuple[datetime, datetime | None]]]:
    """Les passages par étape : (entrée, sortie) ; sortie None = en cours. Rien d'estimé : un passage sans ses deux bornes
    connues n'est ouvert que s'il est l'étape courante. `reframe_at` : l'instant où l'orchestrateur a été chargé de recadrer la carte (steps.adjusting),
    qui ferme l'attente du verdict et rouvre le cadrage."""
    out: dict[str, list[tuple[datetime, datetime | None]]] = {}
    reply = c.get("reply") or {}
    ans, t_ans = reply.get("answer"), _t(reply.get("at"))
    t_drop, t_framed, t_done = _t(c.get("dropped_at")), _t(c.get("framed_at")), _t(c.get("done_at"))

    def add(step, a, b):
        # Un passage ne reste ouvert que pour l'étape courante : ailleurs, sa sortie inconnue n'est pas devinée.
        if a is not None and (b is None and step == cur or b is not None and b >= a):
            out.setdefault(step, []).append((a, b))

    if t_drop:
        add(FRAMING, t_drop, t_framed if c.get("framed_at") else t_done)
    if t_framed and cur == FRAMING and reframe_at is not None:
        add(VERDICT, t_framed, reframe_at)
        add(FRAMING, reframe_at, None)   # l'orchestrateur recadre avec ta réponse ou ta note : la carte revient à « À trancher » au cadrage réécrit
    elif t_framed:
        left = t_ans if ans in ("go", "close") and t_ans and t_ans >= t_framed else (t_done if c["stage"] == "closed" and ans != "close" else None)
        add(VERDICT, t_framed, left)
    t_go = t_ans if ans == "go" else None
    mine = [r for r in runs if t_go is None or (_t(r.get("started_at")) or t_go) >= t_go]
    cursor = t_go
    for r in mine:
        t0, t1 = _t(r.get("started_at")), _t(r.get("ended_at"))
        if t0 is None:
            continue
        if cursor is not None:
            add(GO_SENT, cursor, t0)
        add(BUILDING, t0, None if r["status"] == "running" else t1)
        cursor = t1 if r["status"] != "running" else None
    if cur == BUILDING and c.get("orch_step") and t_go and BUILDING not in out:
        add(BUILDING, t_go, None)   # une construction orchestrée ne lance pas de session improve-<id> : son Go est son entrée
    if cur == GO_SENT and cursor is not None:
        add(GO_SENT, cursor, None)
    elif cur == VALIDATION and cursor is not None:
        add(VALIDATION, cursor, None)   # the session is done, the Director's look at its before/after is what is awaited
    elif cur == LANDING and cursor is not None:
        add(LANDING, cursor, None)   # la session est finie, sa branche attend bin/land
    elif c["stage"] == "landed" and cursor is not None and t_done and t_done > cursor:
        add(LANDING, cursor, t_done)   # appliquée, pas encore dans main : l'atterrissage
    if c["stage"] == "landed" and t_done:
        add(DELIVERED, t_done, t_done)
    if c["stage"] == "closed" and t_done:
        add(CLOSED, t_done, t_done)
    return out


def _steps(c: dict, runs: list[dict], cur: str, now: datetime, reframe_at: datetime | None = None) -> list[CardStepView]:
    passes = _passes(c, runs, cur, now, reframe_at)
    order = [s.id for s in STEPS]
    flow = [s for s in order if s in FLOW or s == CLOSED]
    keep = []
    for sid in flow:
        if sid == CLOSED:
            if cur == CLOSED:
                keep.append(sid)
        elif sid in (FRAMING, VERDICT) or sid in passes or sid == cur or (cur != CLOSED and order.index(sid) > order.index(cur)):
            keep.append(sid)
    label = {s.id: s for s in STEPS}
    out = []
    for sid in keep:
        ps = passes.get(sid, [])
        ms = sum(int(((b or now) - a).total_seconds() * 1000) for a, b in ps)
        status = "now" if sid == cur and cur not in (DELIVERED, CLOSED) else "done" if (ps or order.index(sid) < order.index(cur)) else "planned"
        out.append(CardStepView(
            id=sid, label=label[sid].label, status=status,
            passes=[StepPassView(enteredAt=iso(a), leftAt=iso(b) if b else None) for a, b in ps],
            ms=ms, humanWaitMs=ms if label[sid].waitCause == "verdict" else 0, waitCause=label[sid].waitCause))
    return out


def _journal(c: dict, runs: list[dict], cur: str, evs: list[dict]) -> list[CardJournalEntryView]:
    rows: list[tuple[str, str, str, str, str, str | None]] = []   # (at, kind, who, text, step, ref)
    reply = c.get("reply") or {}
    who_idea = "humain" if c.get("origin") == "director" else str(c.get("origin") or "humain")
    if c.get("dropped_at"):
        rows.append((utc(c["dropped_at"]), "framing", who_idea, "Idée déposée", FRAMING, None))
    t_ans, t_framed = _t(reply.get("at")), _t(c.get("framed_at"))
    # framed_at est la date du fichier de cadrage (mtime) : un Go ou une fermeture plus ancien la contredit, elle n'est alors pas datée ici.
    if t_framed and not (reply.get("answer") in ("go", "close") and t_ans and t_ans < t_framed):
        rows.append((utc(c["framed_at"]), "framing", "cadreur", "Cadrage rédigé", VERDICT, None))
    if reply.get("answer") in thread_mod.ANSWER_TEXT and reply.get("at"):
        rows.append((utc(reply["at"]), "verdict", "humain", thread_mod.verdict_text(reply["answer"], reply.get("note")), VERDICT, None))
    for r in runs:
        word = sess_mod.ENDED_WORD.get(r["status"])
        rows.append((utc(r.get("started_at")), "session", sess_mod.PROFILE, "Session démarrée", BUILDING, r["id"]))
        if word and r.get("ended_at"):
            rows.append((utc(r["ended_at"]), "session", sess_mod.PROFILE, f"Session {word}" + (f" · {ct}" if (ct := sess_mod.cost_text(r)) else ""), BUILDING, r["id"]))
    for e in evs:   # les atterrissages refusés ou retenus (le réussi est dit par `done_at`, ci-dessous)
        if not landing.is_success(e):
            rows.append((utc(e["ts"]), "landing", "moteur", f"Atterrissage {landing.why(e)}", LANDING, str((e.get("commits") or [None])[0] or "") or None))
    # Les preuves que la session a déposées (bridge/review/improve-<id>*) : une ligne par fichier, la note et les médias ; pas de galerie
    # (le contrat des écrans veut appareil, langue, thème et commit de capture, que ces fichiers ne disent pas).
    # Un écran du prototype (improve-<id>-proto-…) n'est pas une preuve : il a son onglet, pas de ligne ici.
    proofs = sorted((f for f in c.get("proof_files") or [] if utc(f.get("mtime")) and not _is_proto(c["id"], f)), key=lambda f: f["mtime"])
    for f in proofs[:PROOF_MAX]:
        rows.append((utc(f["mtime"]), "other", sess_mod.PROFILE, f"Preuve déposée : {f['name']} ({PROOF_KIND.get(f['kind'], f['kind'])})", BUILDING, f["path"]))
    if len(proofs) > PROOF_MAX:
        rows.append((utc(proofs[PROOF_MAX]["mtime"]), "other", sess_mod.PROFILE, f"et {len(proofs) - PROOF_MAX} autres preuves déposées", BUILDING, None))
    if c["stage"] == "landed" and c.get("report") and c.get("done_at"):
        rows.append((utc(c["done_at"]), "other", "moteur", f"Rapport d'étude livré : {c['report']}", DELIVERED, c["report"]))
    if c["stage"] == "landed" and c.get("done_at"):
        rows.append((utc(c["done_at"]), "landing", "moteur", "Atterrie dans main", DELIVERED, None))
    if c["stage"] == "closed" and c.get("done_at") and reply.get("answer") != "close":
        rows.append((utc(c["done_at"]), "other", "moteur", str(c.get("why") or "fermée"), CLOSED, None))
    refused = cur in (GO_SENT, LANDING) and (stop := landing.stop_of(evs, None)) is not None and landing.blocked_of(c, evs) == stop
    # Le `why` de la v1 pour une branche refusée à l'atterrissage (« le maestro vérifie ») serait faux : la ligne d'atterrissage le dit.
    if cur in (GO_SENT, BUILDING, LANDING) and c.get("why") and not refused:
        # Le `why` de la v1 pour l'étape courante, tel quel (« Go en file : pool plein »…) : le contrat n'a pas de champ par carte.
        rows.append((entered_at(c), "other", "moteur", str(c["why"]), cur, None))
    rows = sorted((r for r in rows if r[0]), key=lambda r: r[0])
    rank: dict[tuple[str, str], int] = {}
    out = []
    for at, kind, who, text, step, ref in rows:
        n = rank[(at, kind)] = rank.get((at, kind), -1) + 1
        out.append(CardJournalEntryView(id=f"{at}:{kind}:{n}", at=at, step=step, kind=kind, who=who, text=text, ref=ref))
    return out


def _delivery(c: dict, runs: list[dict], evs: list[dict]) -> DeliveryDetailView | None:
    """La livraison : le Go, une itération par session de la carte, les atterrissages de bin/land, l'arrêt (même règle que
    `CardView.blocked`). Absente tant que la carte n'a ni Go, ni session, ni atterrissage."""
    reply = c.get("reply") or {}
    if not (reply.get("answer") == "go" or runs or evs):
        return None
    t = landing.ts
    its = []
    for n, r in enumerate(runs, 1):
        prev_end = t(runs[n - 2].get("ended_at")) if n > 1 else None
        # La cause n'est dite que quand un événement la prouve : un atterrissage refusé entre la fin de la session précédente et celle-ci.
        refused = n > 1 and any(not landing.is_success(e) and prev_end and prev_end <= (t(e["ts"]) or prev_end) <= (t(r.get("started_at")) or prev_end) for e in evs)
        its.append(BuildIterationView(iteration=n, startedAt=utc(r.get("started_at")) or "", branch=f"improve-{c['id']}", cause="landing-refused" if refused else None))
    stop = landing.blocked_of(c, evs)
    return DeliveryDetailView(goAt=utc(reply["at"]) if reply.get("answer") == "go" and reply.get("at") else None, iterations=its,
                              landings=[landing.attempt_view(e) for e in evs],
                              stopped=StoppedDetailView(at=stop[1], reason=stop[0]) if stop else None)


def _postmortem(c: dict, runs: list[dict], card: CardView) -> PostmortemView | None:
    """Pour une carte livrée : « à écrire » avec ce qui est déterministe (l'effet attendu du cadrage, le délai du Go à l'atterrissage, le coût
    des sessions). L'issue et le constaté ne viennent que d'un humain, et Guildery n'a aucun lieu où les écrire : jamais « écrit »."""
    if c["stage"] != "landed":
        return None
    out = dict(status="à écrire", expected=str(c.get("expected_effect") or "").strip() or None, deliveryMs=card.deliveryMs, costUsd=metrics_mod._cost(runs))
    return PostmortemView(**out)


def _sum(us: list[UsageView]) -> UsageView | None:
    """La somme de plusieurs usages (modèles fusionnés, `turns` de ceux qui en ont) ; None sans usage."""
    if not us:
        return None
    models: dict[str, ModelUsageView] = {}
    for u in us:
        for name, mu in (u.models or {}).items():
            prev = models.get(name)
            models[name] = mu if prev is None else ModelUsageView(costUsd=prev.costUsd + mu.costUsd, in_=prev.in_ + mu.in_, out=prev.out + mu.out)
    turns = [u.turns for u in us if u.turns is not None]
    return UsageView(in_=sum(u.in_ for u in us), out=sum(u.out for u in us), cacheRead=sum(u.cacheRead for u in us),
                     cacheWrite=sum(u.cacheWrite for u in us), costUsd=sum(u.costUsd for u in us),
                     turns=sum(turns) if turns else None, models=models or None)


def _usage(nodes: list[SessionNodeView], steps: list[CardStepView]) -> CardUsageView | None:
    """Le total et le détail par nœud des sessions qui ont un `usage`, et sur chaque étape celui de ses sessions (la console fait ses
    totaux de la fiche à partir des étapes) ; None quand aucune n'en a (une carte d'avant : le coût seul)."""
    by = {n.id: n.usage for n in nodes if n.usage}
    if not by:
        return None
    for s in steps:
        s.usage = _sum([n.usage for n in nodes if n.usage and n.step == s.id])
    return CardUsageView(total=_sum(list(by.values())), bySession=by)


def _framing_check():
    """bin/lib/framing_check.py, la seule règle d'une `questions` bien formée (AIOps la passe avant d'écrire son cadrage)."""
    spec = importlib.util.spec_from_file_location("framing_check", CODE_ROOT / "bin/lib/framing_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FRAMING_CHECK = _framing_check()
PRECISION = re.compile(r"\n\nPrécision : (.*)\Z", re.S)   # le texte libre du Director, en fin de message (le fil d'une archive : l'ancien flux le déposait ainsi)


def framed_questions(task: str) -> list[dict]:
    """Les `questions` du cadrage de la carte (memory/log/proposals/<id>.json, le fichier d'une idée), telles qu'écrites ; [] sans fichier,
    sans questions ou si framing_check les refuse (une question mal formée n'est jamais servie : la fiche reste lisible)."""
    try:
        doc = json.loads((state_home() / "memory/log/proposals" / f"{task}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    p = next((x for x in (doc.get("proposals") or [] if isinstance(doc, dict) else []) if isinstance(x, dict) and x.get("id") == task), None)
    qs = (p or {}).get("questions")
    return qs if qs and not FRAMING_CHECK.question_faults(qs) else []


def answers_of(msgs: list[dict]) -> dict[str, dict]:
    """La dernière réponse du Director à chaque question, lue du fil d'une archive : un message `question: <id>`, `answer: <option>|text`
    (l'ancien flux, retiré). {question: {optionId?, text?, at}}. Une carte orchestrée lit les siennes de son journal (exchanges.journal_answers)."""
    out: dict[str, dict] = {}
    for m in msgs:
        if m.get("who") != "director" or m.get("proposal") or not m.get("question") or not (at := utc(m.get("at"))):
            continue
        hit = PRECISION.search(m.get("body") or "")
        out[m["question"]] = {"optionId": m["answer"] if m.get("answer") and m["answer"] != "text" else None,
                              "text": hit[1].strip() if hit and hit[1].strip() else None, "at": at}
    return out


ASKED = re.compile(r"\A.*?question « (?P<text>.*?) » \(")   # la question, citée en tête du message (l'ancien flux)
PICKED = re.compile(r"^→ (?P<label>.*) \(option (?P<id>[^)]+)\)$", re.M)   # l'option choisie et son libellé


def answered_in_thread(msgs: list[dict]) -> dict[str, dict]:
    """Ce que le fil garde d'une question répondue, même retirée du cadrage par le recadrage (proposition 2026-11-04-d6) : son texte et le
    libellé de l'option choisie, cités dans la réponse du Director (l'ancien flux). {question: {text, label?}}."""
    out: dict[str, dict] = {}
    for m in msgs:
        if m.get("who") != "director" or m.get("proposal") or not m.get("question"):
            continue
        body = m.get("body") or ""
        q, o = ASKED.search(body), PICKED.search(body)
        out[m["question"]] = {"text": (q["text"].strip() if q else "") or m["question"], "label": o["label"].strip() if o and o["id"] == m.get("answer") else None}
    return out


def questions_of(task: str, msgs: list[dict], version: int, answers: dict[str, dict] | None = None) -> list[CardQuestionView] | None:
    """Les questions du cadrage, chacune « answered » dès qu'une réponse du Director est dans le journal (le fil, d'une archive), puis celles que le
    recadrage a retirées, répondues, lues du fil ; None sans question."""
    got = answers if answers is not None else answers_of(msgs)   # carte orchestrée : les réponses sont celles du journal
    out = []
    for q in framed_questions(task):
        a = got.get(q["id"])
        out.append(CardQuestionView(
            id=q["id"], text=q["text"].strip(), context=(q.get("context") or "").strip() or None,
            options=[QuestionOptionView(id=o["id"], label=o["label"].strip(), hint=(o.get("hint") or "").strip() or None) for o in q["options"]],
            recommendation=QuestionRecommendationView(optionId=q["recommendation"]["option"], why=q["recommendation"]["why"].strip()),
            status="answered" if a else "open", answer=QuestionAnswerView(**a) if a else None, asAtVersion=version))
    # Recadrée, la question tranchée est retirée du cadrage : l'onglet la garde, avec la réponse, telle que le fil la cite. Le contrat veut une
    # recommandation : celle du cadrage n'est plus écrite nulle part, la réponse du Director tient lieu de ce que la carte retient.
    kept, framed = answered_in_thread(msgs), {x.id for x in out}
    for qid, a in sorted(got.items(), key=lambda kv: kv[1]["at"]):
        if qid in framed or qid not in kept:
            continue
        pick = a["optionId"] or "text"
        label = kept[qid]["label"] or a["text"] or pick
        out.append(CardQuestionView(
            id=qid, text=kept[qid]["text"], options=[QuestionOptionView(id=pick, label=label)],
            recommendation=QuestionRecommendationView(optionId=pick, why="Ta réponse, retenue par le recadrage."),
            status="answered", answer=QuestionAnswerView(**a), asAtVersion=version))
    return out or None


_PROTO = r"-proto-(?P<screen>[a-z0-9][a-z0-9-]*)\.[a-z0-9]+$"
CAPTION_MAX = 300   # la légende d'un écran, comme l'attendu d'une paire (operating/proofs.json, capture-console)


def _is_proto(pid: str, f: dict) -> bool:
    return (f.get("name") or "").startswith(f"improve-{pid}-proto-")


def proto_of(raw: dict) -> ProtoView | None:
    """Le prototype d'une carte (`card-proto`) : les images bridge/review/improve-<id>-proto-<écran>.<ext> de ses `proof_files`, une par écran,
    dans l'ordre des noms ; la légende est le .txt du même nom (CAPTION_MAX caractères au plus), absente sans fichier. None sans écran."""
    pid = raw["id"]
    shot = re.compile(f"^improve-{re.escape(pid)}{_PROTO}")
    root = (state_home() / "bridge/review").resolve()
    screens = []
    for f in sorted(raw.get("proof_files") or [], key=lambda f: f.get("name") or ""):
        m = shot.match(f.get("name") or "")
        if not m or f.get("kind") != "image" or any(s.id == m["screen"] for s in screens):
            continue
        txt = root / f"improve-{pid}-proto-{m['screen']}.txt"
        try:
            caption = txt.read_text(encoding="utf-8")[:CAPTION_MAX].strip() if txt.is_file() and not txt.is_symlink() else ""
        except (OSError, ValueError):
            caption = ""
        screens.append(ProtoScreenView(id=m["screen"], name=m["screen"].replace("-", " ").capitalize(), url=f"/api/card/{pid}/artifact/{f['name']}",
                                       caption=caption or None, capturedAt=utc(f.get("mtime")) or ""))
    return ProtoView(screens=screens) if screens else None


_SHOT = r"-(?P<screen>[a-z0-9][a-z0-9-]*?)(?:-(?P<device>mobile|desktop))?-(?P<side>avant|apres)\.[a-z0-9]+$"


def visual_of(raw: dict) -> VisualView | None:
    """Les paires avant/après d'une carte (bridge/review/improve-<id>-<écran>[-mobile|-desktop]-avant|apres.<ext>, les `proof_files` de la v1) :
    un écran par `<écran>`, une variante par appareil (bureau sans suffixe), langue fr et thème clair (la v1 n'en capture pas d'autres).
    Une paire sans son « après » est écartée ; un « avant » sans « après » ne passe pas pour un écran nouveau. None sans paire."""
    pid, pairs = raw["id"], {}
    shot = re.compile(f"^improve-{re.escape(pid)}{_SHOT}")
    for f in raw.get("proof_files") or []:
        m = shot.match(f.get("name") or "")
        if not m or f.get("kind") != "image" or _is_proto(pid, f):   # un écran du prototype n'est jamais la moitié d'une paire
            continue
        pairs.setdefault((m["screen"], m["device"] or "desktop"), {})[m["side"]] = f
    screens: dict[str, list[ProofVariantView]] = {}
    seen: dict[str, str] = {}
    for (screen, device), p in sorted(pairs.items()):
        if "avant" not in p or "apres" not in p:
            continue
        url = lambda f: f"/api/card/{pid}/artifact/{f['name']}"
        screens.setdefault(screen, []).append(ProofVariantView(device=device, lang="fr", theme="light", beforeUrl=url(p["avant"]), afterUrl=url(p["apres"])))
        seen[screen] = max(seen.get(screen, ""), p["apres"]["mtime"])
    keys = [ProofKeyView(id=s, name=s.replace("-", " ").capitalize(), expected=str(raw.get("expected_effect") or ""), commit="", capturedAt=seen[s],
                         devices=sorted({v.device for v in vs}, reverse=True), langs=["fr"], themes=["light"], variants=vs) for s, vs in screens.items()]
    return VisualView(keys=keys) if keys else None


DELIVERABLE_KIND = {".png": "image", ".jpg": "image", ".jpeg": "image", ".gif": "image", ".webp": "image", ".webm": "video", ".mp4": "video",
                    ".md": "text", ".txt": "text", ".log": "text"}   # ni PDF, ni SVG : rien d'autre n'est un livrable
DELIVERABLES_MAX = 60
NOTE, REPORT = "note", "rapport"   # la note de preuve et le rapport d'étude, sous la route `artifact` de la carte (app.card_artifact)


def deliverable_file(raw: dict, name: str) -> tuple[Path, str] | None:
    """(fichier, type) d'un livrable servi par la route `artifact` de la carte : `note` (bridge/review/improve-<id>.md), `rapport` (le champ
    `report` de la carte, departments/<dept>/<nom>.md), ou un fichier improve-<id>-* de bridge/review (image, vidéo, texte brut) ; sinon None."""
    pid = raw["id"]
    if name == NOTE:
        return media_mod.resolve(f"{media_mod.PREFIX}improve-{pid}.md", text=True)
    if name == REPORT:
        return media_mod.resolve_report(raw.get("report") or "")
    return media_mod.resolve(media_mod.PREFIX + name, text=True) if name.startswith(f"improve-{pid}-") else None


def deliverables_of(raw: dict) -> DeliverablesView | None:
    """Les livrables d'une carte (`card-deliverables`, proposition 2026-11-04-d18), lus de bridge/review et non des `proof_files` de la v1 (sans
    .txt ni .log) : sa note de preuve improve-<id>.md, puis ce que sa session a déposé (improve-<id>-*, dans l'ordre des noms) hors paires
    avant/après (Écrans), prototype (Prototype) et légendes (le .txt d'une paire ou d'un écran du prototype), puis le rapport de l'étude.
    Chacun passe la liste blanche de media.py (pas de lien symbolique, extensions fixes) : listé = servable. None sans livrable."""
    pid = raw["id"]
    if not re.fullmatch(r"[\w-]+", pid):
        return None
    head = f"improve-{pid}-"
    try:
        with os.scandir(state_home() / "bridge/review") as it:
            names = sorted(e.name for e in it if e.name.startswith(head))
    except OSError:
        names = []
    pair = re.compile(f"^improve-{re.escape(pid)}{_SHOT}")
    stems = {n.rsplit(".", 1)[0] for n in names}
    out: list[DeliverableView] = []

    def add(ident: str, name: str, source: str) -> None:
        hit = deliverable_file(raw, ident)
        kind = DELIVERABLE_KIND.get(Path(name).suffix.lower())
        if not hit or not kind or len(out) >= DELIVERABLES_MAX:
            return
        at = datetime.fromtimestamp(hit[0].stat().st_mtime, timezone.utc)
        out.append(DeliverableView(id=ident, name=name, kind=kind, source=source, url=f"/api/card/{pid}/artifact/{ident}", at=iso(at)))

    add(NOTE, f"improve-{pid}.md", "note")
    for n in names:
        stem = n.rsplit(".", 1)[0]
        legend = n.endswith(".txt") and (f"{stem}-avant" in stems or f"{stem}-apres" in stems)
        if pair.match(n) or n.startswith(f"{head}proto-") or legend:
            continue
        add(n, n, "session")
    if raw.get("report"):
        add(REPORT, str(raw["report"]).rsplit("/", 1)[-1], "report")
    return DeliverablesView(files=out) if out else None


def _z(t: datetime | None) -> str | None:
    return iso(t) if t else None


def _signal(x: card_time.Signal) -> TimelineSignalView:
    return TimelineSignalView(kind=x.kind, at=iso(x.at), label=x.label, seconds=x.seconds)


def _timeline_view(t: card_time.Timeline) -> TimelineView:
    phases = [TimelinePhaseView(
        label=p.label, start=iso(p.start), end=iso(p.end), open=p.open, durationSec=p.duration_s, workSec=p.work_s, waitSec=p.wait_s, systemSec=p.system_s,
        costUsd=p.cost_usd, raw=list(p.raw), actors=list(p.actors),
        agents=[TimelineAgentView(type=a.type, label=a.label, start=_z(a.start), end=_z(a.end), durationSec=a.duration_s, costUsd=a.cost_usd, id=a.id, source=a.source) for a in p.agents],
        lands=[TimelineAttemptView(at=iso(a.at), outcome=a.outcome, reason=a.reason, code=a.code, detail=a.detail, testsSec=a.tests_s) for a in p.lands],
        checks=[TimelineCheckView(at=iso(c.at), label=c.label, ok=c.ok, durationSec=c.duration_s) for c in p.checks],
        waits=[TimelineWaitView(start=iso(w.start), end=iso(w.end), kind=w.kind, seconds=w.seconds, open=w.open) for w in p.waits],
        signals=[_signal(x) for x in p.signals]) for p in t.phases]
    return TimelineView(
        start=iso(t.start), end=iso(t.end), live=t.live, totalSec=t.total_s, workSec=t.work_s, waitSec=t.wait_s, systemSec=t.system_s, costUsd=t.cost_usd,
        heldSec=t.held_s, friction=[TimelineFrictionView(kind=k, count=n) for k, n in t.friction], frictionCount=t.friction_count, phases=phases,
        signals=[_signal(x) for x in t.signals],
        runs=[TimelineRunView(n=r.n, id=r.id, start=iso(r.start), end=_z(r.end), durationSec=r.duration_s, costUsd=r.cost_usd, status=r.status, session=r.session) for r in t.runs])


def timeline_of(task: str, entries: list[dict], sess: list[dict], lands: list[dict], now: datetime) -> TimelineView | None:
    """Les phases et les durées d'une carte orchestrée (`guildery.domain.card_time.timeline`, pur) : son journal (`exchanges.thread_of`), les runs de son rôle
    `card-<id>` (`sessions.records`, ici `sess`), les événements `land.*` d'improve-<id> et ses sous-agents (les nœuds `agent` de `dag.dag_view`, en cache : le
    transcript se lit jusqu'à 32 Mo). None sans journal armé (une archive)."""
    from . import dag as dag_mod   # dag lit exchanges, qui lit detail : import tardif
    view = dag_mod.dag_view(task)
    agents = [{"agent_type": n.label, "description": n.title, "started_at": n.at, "ended_at": n.endedAt, "agent_id": n.agentId,
               **({"usage": {"costUsd": n.costUsd}} if n.costUsd is not None else {})} for n in view.nodes if n.kind == "agent"] if view else []
    runs = [r for r in sess if r.get("role") == f"card-{task}" and r.get("id") and r.get("started_at")]
    t = card_time.timeline(entries, runs, lands, agents, now)
    return _timeline_view(t) if t.start else None


def card_detail(raw: dict, sess: list[dict], card: CardView, msgs: list[dict] | None = None, cards: list[dict] | None = None) -> CardDetailView:
    """`raw` : la carte de improvements() ; `sess` : sessions() de la même lecture ; `card` : sa CardView du snapshot (rev, deliveryMs)."""
    from . import exchanges as exchanges_mod   # exchanges lit detail (cadrage, types de livrables) : import tardif
    now = datetime.now(timezone.utc)
    exchanges_view = exchanges_mod.exchanges_of(raw["id"])
    entries = exchanges_mod.thread_of(raw["id"]) or [] if exchanges_view else []
    answers = exchanges_mod.journal_answers(entries) if exchanges_view else None
    cur = step_of(raw)
    adj = adjusting(raw) if cur == FRAMING else None
    runs = sorted((s for s in sess_mod.exposed(sess) if sess_mod.task_of(s["role"]) == raw["id"]), key=lambda s: landing.ts(s.get("started_at")) or now)
    evs = landing.events_of(raw["id"])
    timeline = timeline_of(raw["id"], entries, sess, evs, now) if exchanges_view else None
    nodes = [SessionNodeView(id=s["id"], kind="session", label=STEP_LABEL[BUILDING], profile=sess_mod.PROFILE, sessionId=s["id"], step=BUILDING,
                             state=(v := sess_mod.session_view(s)).state, startedAt=v.startedAt, finishedAt=v.finishedAt, durationMs=v.durationMs,
                             error=v.error, usage=v.usage) for s in runs]
    diff = diffs.landed_diff(raw["id"]) if raw["stage"] == "landed" else diffs.branch_diff(raw["id"]) if raw["stage"] in PRE_LANDING else None
    steps = _steps(raw, runs, cur, now, adj[1] if adj else None)
    usage = _usage(nodes, steps)
    return CardDetailView(
        task=raw["id"], rev=card.rev or "", at=iso(now), description=card.description, deliveryMs=card.deliveryMs,
        steps=steps, journal=_journal(raw, runs, cur, evs), delivery=_delivery(raw, runs, evs),
        thread=thread_mod.entries(msgs or []) or None,
        questions=questions_of(raw["id"], msgs or [], card.framing.version if card.framing else 1, answers),
        diff=diff, comments=diffs.comments_of(raw["id"], runs), metrics=metrics_mod.metrics_of(raw, runs, diff if diff and diff.source == "landed" else None, cards or [raw], sess), visual=visual_of(raw), proto=proto_of(raw), deliverables=deliverables_of(raw), exchanges=exchanges_view, timeline=timeline, postmortem=_postmortem(raw, runs, card),
        sessions=CardSessionsView(nodes=nodes, edges=[]), usage=usage,
    )
