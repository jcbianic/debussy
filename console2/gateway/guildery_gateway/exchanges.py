"""Les échanges d'une carte orchestrée (`card-exchanges`, LOCAL-PATCHES.md n° 9) : son journal, memory/log/cards/<id>.jsonl, lu en
lecture seule par guildery.service.card_journal.CardJournal (`journals`, `thread` : jamais `record`), et servi en `CardDetailView.exchanges`.
Une ligne du journal donne une `ExchangeView`, dans l'ordre du fichier, sauf une ligne d'un genre que le fil ne montre pas (`run`, `agent`, `check`) : elle est sautée ; une `note` du taskmaster (un superviseur) en est une aussi,
avec son `topic` et son `by`, sans rien changer à l'état servi (`awaiting`, `openQuestions`, `ready` : le pli du journal l'ignore). Rien ici n'écrit : les gestes du Director passent par la session de la carte."""
from __future__ import annotations

import os
from pathlib import Path
from typing import get_args

from guildery.domain.card_log import Journal, is_design_file
from guildery.service.card_journal import CARDS_DIR, CardJournal, CardRefused

from . import detail
from .clock import parse
from .models import (
    ExchangeAnswerView, ExchangeAskView, ExchangeOptionView, ExchangeProofView, ExchangesView, ExchangeView, QuestionRecommendationView,
)
from .paths import CODE_ROOT, state_home

ENTRIES_MAX = 400   # les plus récentes : le fil d'une longue carte reste léger
NOTE = "note"       # la note de preuve, sous la route `artifact` de la carte (detail.NOTE)
SHOWN = frozenset(get_args(ExchangeView.model_fields["kind"].annotation))   # les lignes que le fil montre ; `run`, `agent`, `check` (le lecteur des durées, card_time) n'en sont pas
VERDICT_WORD = {"go": "Go", "reframe": "Ajuster", "close": "Rejeter", "later": "Pas maintenant", "validate": "Valider", "refuse": "Refuser"}


def service() -> CardJournal:
    """Le journal de l'état lu, reconstruit à chaque appel (la conf se relit), comme sessions.service()."""
    home = state_home()
    return CardJournal.for_tree(CODE_ROOT, {**os.environ, "GUILDERY_HOME": str(home)})


def orchestrated() -> dict[str, Journal]:
    """Les cartes dont le journal est en mode orchestrated ; {} sur toute erreur (la fiche reste lisible)."""
    try:
        return {k: j for k, j in service().journals().items() if j.mode == "orchestrated"}
    except Exception:
        return {}


def thread_of(task: str) -> list[dict] | None:
    try:
        return service().thread(task)
    except (CardRefused, OSError):
        return None


def fingerprint(task: str) -> tuple | None:
    """(mtime_ns, taille) du journal : une ligne de plus change le `rev` de la carte, la fiche se relit."""
    try:
        st = (state_home() / CARDS_DIR / f"{task}.jsonl").stat()
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


def options_of(task: str, qid: str) -> set[str] | None:
    """Les options de la question `qid` d'une carte orchestrée : celles de sa dernière `ask` (hors demande de validation), sinon celles de sa question du
    cadrage ; None si aucune ne la connaît (le journal la refusera)."""
    entries = thread_of(task) or []
    asks = [e for e in entries if e.get("kind") == "ask" and e.get("id") == qid and not e.get("validate")]
    if asks:
        return {o["id"] for o in asks[-1]["options"]}
    q = next((x for x in detail.framed_questions(task) if x["id"] == qid), None)
    return {o["id"] for o in q["options"]} if q else None


def pending(task: str, entries: list[dict], item: str, since: str | None = None) -> tuple[str, str]:
    """Le geste qu'attend l'item `item` du Director (SUP-5, `waitingDirector`) et la phrase qui le dit : `verdict` -> go (« Le cadrage attend ton
    Go : <titre> ») ; une demande de validation -> validate (son texte) ; une question (ask ou question du cadrage) -> answer (son texte et l'option
    recommandée). La dernière note `flag` d'un superviseur écrite à `since` ou après (des instants ISO comparés en instants) ET sur cet item remplace
    la phrase : son `episode` (`<carte>:<classe>:<item>`, celui que `supervise note` enregistre) nomme l'item ; une note sur un autre item, ou qui
    n'en nomme aucun, ne parle jamais pour celui-ci (deux questions ouvertes, la note sur A ne devient pas l'appel de B une fois A répondue)."""
    if item == "verdict":
        frame = next((e for e in reversed(entries) if e.get("kind") == "frame"), None)
        gesture, text = "go", f"Le cadrage attend ton Go : {frame['title']}" if frame else "Le cadrage attend ton Go"
    elif (a := next((e for e in reversed(entries) if e.get("kind") == "ask" and e.get("id") == item), None)) and a.get("validate"):
        gesture, text = "validate", a["text"]
    else:
        q = a or next((x for x in detail.framed_questions(task) if x["id"] == item), None)
        gesture, text = "answer", _with_recommendation(q) if q else ""
    t0 = parse(since) if since else None
    flags = [e for e in entries if e.get("kind") == "note" and e.get("topic") == "flag" and _item_of(e) == item
             and t0 and (t := parse(str(e.get("at") or ""))) and t >= t0]
    return gesture, (flags[-1]["text"] if flags else text)


def _item_of(note: dict) -> str:
    """L'item d'une note de superviseur : le dernier champ de son `episode` `<carte>:<classe>:<item>` (supervise_caps.default_episode), "" sans."""
    parts = str(note.get("episode") or "").split(":", 2)
    return parts[2].split("@", 1)[0] if len(parts) == 3 else ""   # `<item>@<instant d'ouverture>` pour les classes d'attente du Director


def _with_recommendation(q: dict) -> str:
    """« <question> · recommandé : <libellé> » (une ask : `recommendation.option`, une question du cadrage : la même forme)."""
    rec = (q.get("recommendation") or {}).get("option")
    label = next((o["label"].strip() for o in q.get("options") or [] if o.get("id") == rec), None)
    return f"{q['text'].strip()} · recommandé : {label}" if label else q["text"].strip()


def journal_answers(entries: list[dict]) -> dict[str, dict]:
    """La dernière réponse du Director à chaque question (cadrage ou ask), lue des lignes `answer{question}` : {qid: {optionId?, text?, at}}."""
    out: dict[str, dict] = {}
    for e in entries:
        if e.get("kind") == "answer" and e.get("question"):
            out[e["question"]] = {"optionId": e.get("option"), "text": e.get("text") or None, "at": e["at"]}
    return out


def _answer(e: dict) -> ExchangeAnswerView:
    return ExchangeAnswerView(verdict=e.get("verdict"), question=e.get("question"), optionId=e.get("option"), text=e.get("text") or None, at=e["at"])


def _proof(task: str, e: dict) -> ExchangeProofView | None:
    name = str(e["file"]).rsplit("/", 1)[-1]
    kind = detail.DELIVERABLE_KIND.get(Path(name).suffix.lower())
    if not kind:
        return None
    return ExchangeProofView(name=name, url=f"/api/card/{task}/artifact/{NOTE if e['note'] else name}", kind=kind, note=e["note"], caption=e.get("caption") or None,
                             topic="conception" if is_design_file(name) else None)


def _ask(e: dict, later: list[dict]) -> ExchangeAskView:
    """Une `ask` : ouverte tant qu'aucune réponse ne la suit (`answer{question}`, ou `answer{verdict validate|refuse}` pour une validation)."""
    hit = next((a for a in later if a.get("kind") == "answer" and (a.get("verdict") in ("validate", "refuse") if e["validate"] else a.get("question") == e["id"])), None)
    rec = e["recommendation"]
    return ExchangeAskView(
        id=e["id"], text=e["text"], options=[ExchangeOptionView(id=o["id"], label=o["label"]) for o in e["options"]],
        recommendation=QuestionRecommendationView(optionId=rec["option"], why=rec["why"]), validate_=e["validate"],
        status="answered" if hit else "open", answer=_answer(hit) if hit else None, topic=e.get("topic"))


def _frame_asks(task: str, e: dict, answers: dict[str, dict]) -> list[ExchangeAskView]:
    out = []
    for q in detail.framed_questions(task):
        if q["id"] not in e["questions"]:
            continue
        a = answers.get(q["id"])
        out.append(ExchangeAskView(
            id=q["id"], text=q["text"].strip(), context=(q.get("context") or "").strip() or None,
            options=[ExchangeOptionView(id=o["id"], label=o["label"].strip()) for o in q["options"]],
            recommendation=QuestionRecommendationView(optionId=q["recommendation"]["option"], why=q["recommendation"]["why"].strip()),
            status="answered" if a else "open",
            answer=ExchangeAnswerView(question=q["id"], optionId=a["optionId"], text=a["text"], at=a["at"]) if a else None))
    return out


def _view(task: str, rank: int, e: dict, later: list[dict], answers: dict[str, dict]) -> ExchangeView | None:
    kind = e["kind"]
    if kind not in SHOWN:   # `run`, `agent`, `check`, `child` (une mère découpée) ou un genre inconnu : la ligne n'est pas montrée, la fiche ne casse pas
        return None
    out = dict(id=f"{e['at']}:{rank}", at=e["at"], kind=kind, **{"from": e["from"]})
    if kind == "armed":
        out["text"] = e["idea"]
    elif kind == "say":
        out |= {"say": e["type"], "text": e["text"]}
    elif kind == "frame":
        out |= {"title": e["title"], "asks": _frame_asks(task, e, answers)}
    elif kind == "ask":
        out["ask"] = _ask(e, later)
    elif kind == "answer":
        out["answer"] = _answer(e)
    elif kind == "phase":
        out["label"] = e["label"]
    elif kind == "proof":
        if not (proof := _proof(task, e)):
            return None
        out["proof"] = proof
    elif kind == "build":
        out["text"] = e["worktree"]
    elif kind == "blocked":
        out["text"] = e["why"]
    elif kind == "note":   # l'avis d'un superviseur : une ligne à part, qui ne touche ni l'attente ni les questions
        out |= {"text": e["text"], "topic": e["topic"], "by": e["by"]}
    return ExchangeView(**out)


def exchanges_of(task: str) -> ExchangesView | None:
    """Le fil de la carte ; None sans journal, en mode classic, ou refusé (CardRefused)."""
    j = orchestrated().get(task)
    entries = thread_of(task) if j else None
    if j is None or entries is None:
        return None
    answers = journal_answers(entries)
    rows = [v for n, e in enumerate(entries) if (v := _view(task, n, e, entries[n + 1:], answers))]
    return ExchangesView(phase=j.phase or None, awaiting=j.awaiting == "director", validating=j.validating, ready=j.ready,
                         blocked=j.blocked or None, openQuestions=list(j.open_questions), entries=rows[-ENTRIES_MAX:])
