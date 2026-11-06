"""POST /api/command : les commandes servies sont `verdict`, `close` (même chose que le verdict `reject`), `problem` (le dépôt
d'une idée) et `comment` (un lot de retours sur le diff de branche d'une carte). Les trois premières passent par le ProposalFlow
(guildery.service.proposal_flow : `decide`, `idea`) : cette passerelle ne réécrit aucune règle de refus, elle traduit le contrat de
Debussy vers le service et son refus vers un reçu.

Mapping (MAPPING.md §§ 4, 12, 14 et 19) : validate -> go, adjust -> reframe (note obligatoire), reject et close -> close, later -> later (note facultative) ; problem -> ProposalFlow.idea ;
comment -> `bin/guildery tell <dernière session improve-<id>>` (en file si elle tourne, sinon une reprise), les retours en bloquants, puis gardés (diffs.record_comments).
`retry` (le « play » d'une carte) -> ProposalFlow.advance : une idée que personne ne cadre repart chez AIOps, un Go sans session est confié au maestro.
`answer` (une question du cadrage, d'un clic) -> un message `to: ops` dans le fil proposal-<id> (`question`, `answer`), AIOps recadre (MAPPING.md § 14c) ;
pour une carte orchestrée (`mode` de sa fiche), une ligne `answer` de son journal (ProposalFlow.journal : `question`, `option`, `text`, du Director), que le tick
livre à sa session, sans message dans bridge/inbox (le journal fait foi à tout stade : une question de cadrage ou d'une `card ask` en construction).
`answers` (le lot de réponses du Director à plusieurs questions ouvertes d'une carte orchestrée, brouillon envoyé d'un coup) -> N lignes `answer` du journal
et UN réveil du tick (une relance de la session au lieu de N) ; tout le lot est contrôlé avant la première écriture, 409 sur une carte classique.
`message` (le texte libre du Director à l'orchestrateur) -> une ligne `answer` à texte seul du journal d'une carte orchestrée ; 409 sur une carte classique.
Un Go du board Auto-amélioration peut dire où part sa session (`where`, local ou cloud, permis par le mode du board) ; `board-mode` règle
ce mode depuis l'en-tête du board -> ProposalFlow.modes.set (MAPPING.md § 10, proposition 2026-11-04-d16) ; `board-cards` règle le mode des
nouvelles cartes (classic ou orchestrated, `card_mode`) -> ProposalFlow.modes.set_cards (MAPPING.md § 29) ; `board-focus` (Mode présence, `card_focus`)
met en réserve les Go des cartes orchestrées -> ProposalFlow.modes.set_focus (proposition 2026-11-05-d32).
Le Go d'une entrée d'un contexte (la modale « Entrées » du board) est un `problem` dont la description est la référence de l'entrée,
<propriétaire>/<dépôt>#<n>, et le contexte celui qui a des entrées -> ContextIntakes.go (MAPPING.md § 28).
Hors de ce périmètre (`clarify` compris), « unsupported » (toute autre commande).

Contrôle d'accès : l'IP du client RÉEL (relayée par la console Nuxt dans X-Guildery-Client-Ip, crue seulement si le pair
direct est loopback) doit être locale (loopback ou LAN_NET) ou un appareil autorisé quand l'accès distant est ouvert
(`client()` et `Remote.allowed()` de la v1 ; jamais `Remote.admit()`, qui journalise le refus et compte l'usage : un
refus d'accès n'écrit RIEN). Voir MAPPING.md § 8.
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import secrets
import subprocess
import threading
from datetime import datetime, timezone
from typing import Any

from guildery.service.card_journal import CardRefused
from guildery.service.proposal_flow import BOARD_MODES, CARD_MODES, INTAKE_REF, WHERE, FlowRefused

from guildery.repository.state_store import StateStore

from . import auth, detail, diffs, flow, journal, production
from . import exchanges as exchanges_mod
from . import mail as mail_mod
from . import sessions as sess_mod
from . import thread as thread_mod
from .paths import state_home

CLIENT_IP_HEADER = "x-guildery-client-ip"
MAX_BODY = 32768                     # octets : un message de 4000 caractères tient dans ce plafond, même échappé en \uXXXX (6 octets chacun)
MAX_NOTE = 2000                      # contract.ts MAX_DESCRIPTION (la description d'une idée a le même plafond)
SERVED = ("verdict", "close", "problem", "later", "comment", "retry", "answer", "answers", "message")   # Snapshot.capabilities (`answers` et `message` : d'une carte orchestrée seulement, côté console `can.answers`, `can.message`)
MAX_ANSWERS = 10                     # un lot de réponses : autant de questions ouvertes qu'une carte en pose d'ordinaire
MAX_MESSAGE = 3000                   # card_log : le texte d'une réponse du Director
MAX_COMMENTS, MAX_FILE, MAX_HUNK, MAX_LINE = 50, 512, 10_000, 100_000   # contract.ts (un lot de retours sur le diff)
TELL_TIMEOUT_S = 60
TASK = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$", re.I)   # contract.ts TASK
VERDICTS = {"validate": "go", "adjust": "reframe", "reject": "close", "later": "later"}   # `later` : écart local du contrat (contract/LOCAL-PATCHES.md)
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]"}
ITEM = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$", re.I)   # contract.ts ITEM (une question, une option)
_answer_lock = threading.Lock()   # la garde « déjà répondue » et l'écriture, d'un tenant : un double clic n'écrit qu'une fois

# Les refus de act() de la v1 sont des ValueError dont le message est celui de la v1 (affiché tel quel) : les commandes `release-*` passent encore par elle.
V1_REFUSALS = (   # (début du message, code, champ)
    ("amélioration introuvable", "invalid", "task"),
    ("une note est requise", "invalid", "note"),
    ("réponse inconnue", "invalid", "verdict"),
    ("idée vide", "invalid", "description"),
)   # tout autre refus de la v1 : conflict


# Un refus du service (FlowRefused) : son genre donne le statut et le code du reçu.
STATUS = {"invalid": 400, "conflict": 409, "unavailable": 503}


def refusal(code: str, message: str, field: str | None = None) -> dict:
    return {"ok": False, "error": {"code": code, "message": message, **({"field": field} if field else {})}}


class Refused(Exception):
    """Un refus qui n'écrit rien : (statut HTTP, reçu)."""

    def __init__(self, status: int, receipt: dict):
        super().__init__(receipt["error"]["message"])
        self.status, self.receipt = status, receipt


def client_ip(peer: str | None, header: str | None) -> str:
    """L'adresse du client réel. L'en-tête n'est cru que si le pair direct est loopback (la console Nuxt, sur cette
    machine) ; ailleurs il est ignoré. Un en-tête illisible venu d'un pair loopback : refus (ValueError)."""
    peer = peer or ""
    try:
        p = ipaddress.ip_address(peer)
        if p.version == 6 and p.ipv4_mapped:
            p = p.ipv4_mapped
    except ValueError:
        return peer   # pair inconnu : Rules.client le tiendra pour distant
    if not p.is_loopback or header is None:
        return str(p)
    try:
        a = ipaddress.ip_address(header.strip())
    except ValueError:
        raise ValueError(f"adresse du client illisible : {header[:60]!r}")
    return str(a.ipv4_mapped if a.version == 6 and a.ipv4_mapped else a)


def access(ip: str) -> str:
    """"" quand ce client peut émettre un verdict ; sinon pourquoi. Sans écrire (ni événement, ni état distant)."""
    refused = auth.rules().refusal(ip)
    return refused.message if refused else ""


def parse_verdict(raw: Any) -> tuple[str, str, str]:
    """(task, answer v1, note) d'une commande déjà reconnue comme un verdict ; Refused sinon. Son `where` : parse_where."""
    extra = sorted(set(raw) - {"kind", "task", "verdict", "note", "where"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    task = _task(raw)
    verdict = raw.get("verdict")
    if verdict not in VERDICTS:
        raise Refused(400, refusal("invalid", "verdict manquant ou inconnu", "verdict"))
    note = raw.get("note", "")
    if not isinstance(note, str) or len(note) > MAX_NOTE:
        raise Refused(400, refusal("invalid", f"note : texte de {MAX_NOTE} caractères au plus", "note"))
    return task, VERDICTS[verdict], note


def parse_where(raw: dict) -> str | None:
    """Le `where` d'un verdict (local ou cloud), None sans lui ; seul un Go (`validate`) le porte. Le mode du board, lui, est jugé par
    ProposalFlow.decide."""
    where = raw.get("where")
    if where is None:
        return None
    if where not in WHERE:
        raise Refused(400, refusal("invalid", "where : local ou cloud", "where"))
    if raw.get("verdict") != "validate":
        raise Refused(400, refusal("invalid", "where ne va qu'avec un Go", "where"))
    return where


def parse_board_mode(raw: dict) -> tuple[str, str, str | None]:
    """(contexte, mode, défaut) d'une commande `board-mode` : le mode d'exécution d'un board, réglé dans son en-tête."""
    extra = sorted(set(raw) - {"kind", "context", "mode", "default"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    ctx, mode, default = raw.get("context"), raw.get("mode"), raw.get("default")
    if not isinstance(ctx, str) or not ctx:
        raise Refused(400, refusal("invalid", "contexte manquant", "context"))
    if mode not in BOARD_MODES:
        raise Refused(400, refusal("invalid", "mode : local, cloud ou both", "mode"))
    if default is not None and default not in WHERE:
        raise Refused(400, refusal("invalid", "default : local ou cloud", "default"))
    return ctx, mode, default


def send_board_mode(context: str, mode: str, default: str | None) -> dict:
    """Le mode du board écrit par le service ; rend celui en vigueur, {mode, default}. Refused sinon (autre board, défaut incohérent).
    Pas de NO_IMPROVE ici : régler où partiront les Go n'en lance aucun."""
    try:
        m = flow.get().modes.set(context, mode, default)
    except FlowRefused as e:
        raise flow_refusal(e)
    return {"mode": m.mode, "default": m.default}


def parse_board_cards(raw: dict) -> tuple[str, str]:
    """(contexte, mode des cartes) d'une commande `board-cards` : comment naissent les nouvelles cartes d'un board, réglé dans son en-tête."""
    extra = sorted(set(raw) - {"kind", "context", "cards"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    ctx, cards = raw.get("context"), raw.get("cards")
    if not isinstance(ctx, str) or not ctx:
        raise Refused(400, refusal("invalid", "contexte manquant", "context"))
    if cards not in CARD_MODES:
        raise Refused(400, refusal("invalid", "cards : classic ou orchestrated", "cards"))
    return ctx, cards


def send_board_cards(context: str, cards: str) -> dict:
    """Le mode des cartes du board écrit par le service ; rend celui en vigueur, {cards}. Refused sinon (autre board ; orchestrated sans
    le prompt de l'orchestrateur : 409). Pas de NO_IMPROVE ici : régler comment naîtront les cartes n'en lance aucune."""
    try:
        m = flow.get().modes.set_cards(context, cards)
    except FlowRefused as e:
        raise flow_refusal(e)
    return {"cards": m.cards}


def parse_board_focus(raw: dict) -> tuple[str, bool]:
    """(contexte, Mode présence) d'une commande `board-focus` : le Go des cartes orchestrées en réserve ou non, réglé dans l'en-tête du board."""
    extra = sorted(set(raw) - {"kind", "context", "focus"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    ctx, focus = raw.get("context"), raw.get("focus")
    if not isinstance(ctx, str) or not ctx:
        raise Refused(400, refusal("invalid", "contexte manquant", "context"))
    if not isinstance(focus, bool):
        raise Refused(400, refusal("invalid", "focus : vrai ou faux", "focus"))
    return ctx, focus


def send_board_focus(context: str, focus: bool) -> dict:
    """Le Mode présence du board écrit par le service ; rend celui en vigueur, {focus}. Refused sinon (autre board). Pas de NO_IMPROVE ici :
    mettre les Go en réserve n'en lance aucun."""
    try:
        m = flow.get().modes.set_focus(context, focus)
    except FlowRefused as e:
        raise flow_refusal(e)
    return {"focus": m.focus}


def _task(raw: dict) -> str:
    task = raw.get("task")
    if not isinstance(task, str) or not TASK.match(task):
        raise Refused(400, refusal("invalid", "identifiant de tâche invalide", "task"))
    return task


def parse_close(raw: dict) -> str:
    """La tâche d'une commande `close` : même chemin que le verdict `reject` (answer `close` de la v1)."""
    extra = sorted(set(raw) - {"kind", "task"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    return _task(raw)


def parse_retry(raw: dict) -> str:
    """La tâche d'une commande `retry` (« play » : que cette carte avance)."""
    extra = sorted(set(raw) - {"kind", "task"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    return _task(raw)


def parse_problem(raw: dict) -> tuple[str, str, str | None, str]:
    """La description, le contexte, le mode (`cardMode`, None : le défaut du board) et la page (`screen`, "" : aucune, Self seulement) d'une commande `problem` (contract.ts : texte non vide, 2000 caractères au plus, rogné).
    Le contexte est `self` (rendu `""`) ou un contexte de production déclaré par l'instance (contexts/<id>.json)."""
    extra = sorted(set(raw) - {"kind", "description", "context", "cardMode", "screen"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    text = raw.get("description")
    if not isinstance(text, str) or not text.strip():
        raise Refused(400, refusal("invalid", "description manquante", "description"))
    if len(text.strip()) > MAX_NOTE:
        raise Refused(400, refusal("invalid", f"description trop longue ({MAX_NOTE} caractères max)", "description"))
    mode = raw.get("cardMode")
    if mode not in (None, "classic", "orchestrated"):
        raise Refused(400, refusal("invalid", "cardMode : classic ou orchestrated", "cardMode"))
    screen = raw.get("screen")
    if screen is not None and (not isinstance(screen, str) or not re.fullmatch(r"\S{1,200}", screen)):
        raise Refused(400, refusal("invalid", "screen : 200 caractères au plus, sans espace", "screen"))
    ctx = raw.get("context", "self")
    if ctx == "self":
        return text.strip(), "", mode, screen or ""
    if not isinstance(ctx, str) or ctx not in {c.id for c in production.declared()}:
        raise Refused(400, refusal("invalid", "contexte inconnu : « self » ou un contexte déclaré par l'instance (contexts/<id>.json)", "context"))
    if mode == "orchestrated":
        raise Refused(400, refusal("invalid", "orchestrée : Auto-amélioration seulement", "cardMode"))
    if screen is not None:
        raise Refused(400, refusal("invalid", "screen : Auto-amélioration seulement", "screen"))
    return text.strip(), ctx, mode, ""


def _answer_item(raw: dict, prefix: str = "") -> tuple[str, str | None, str | None]:
    """(question, option, texte) d'une réponse, validée comme contract.ts : une option, un texte, ou les deux. `prefix` : le chemin du champ d'un lot (`answers[1].`)."""
    for name in ("question", "optionId"):
        v = raw.get(name)
        if (name == "question" or v is not None) and (not isinstance(v, str) or not ITEM.match(v)):
            raise Refused(400, refusal("invalid", f"{name} : identifiant invalide", prefix + name))
    text = raw.get("text")
    if text is not None and (not isinstance(text, str) or not text.strip()):
        raise Refused(400, refusal("invalid", "text : texte vide", prefix + "text"))
    if text is not None and len(text.strip()) > MAX_NOTE:
        raise Refused(400, refusal("invalid", f"text : texte de {MAX_NOTE} caractères au plus", prefix + "text"))
    if raw.get("optionId") is None and text is None:
        raise Refused(400, refusal("invalid", "une réponse demande une option ou un texte", prefix + "optionId"))
    return raw["question"], raw.get("optionId"), text.strip() if text else None


def parse_answer(raw: dict) -> tuple[str, str, str | None, str | None]:
    """(tâche, question, option, texte) d'une commande `answer`, validée comme contract.ts : une option, un texte, ou les deux."""
    extra = sorted(set(raw) - {"kind", "task", "question", "optionId", "text"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    task = _task(raw)
    return (task, *_answer_item(raw))


def parse_answers(raw: dict) -> tuple[str, list[tuple[str, str | None, str | None]]]:
    """(tâche, [(question, option, texte)]) d'une commande `answers` : le lot du Director, 1 à MAX_ANSWERS réponses, chacune validée comme
    parse_answer, une question une seule fois. Rien n'est écrit ici."""
    extra = sorted(set(raw) - {"kind", "task", "answers"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    task = _task(raw)
    items = raw.get("answers")
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_ANSWERS:
        raise Refused(400, refusal("invalid", f"answers : de 1 à {MAX_ANSWERS} réponses", "answers"))
    rows, seen = [], set()
    for i, item in enumerate(items):
        at = f"answers[{i}]"
        if not isinstance(item, dict):
            raise Refused(400, refusal("invalid", f"{at} : une réponse attendue", at))
        extra = sorted(set(item) - {"question", "optionId", "text"})
        if extra:
            raise Refused(400, refusal("invalid", f"champ inconnu : {at}.{extra[0]}", f"{at}.{extra[0]}"))
        row = _answer_item(item, at + ".")
        if row[0] in seen:
            raise Refused(400, refusal("invalid", f"{at}.question : question déjà dans le lot", f"{at}.question"))
        seen.add(row[0])
        rows.append(row)
    return task, rows


def parse_message(raw: dict) -> tuple[str, str]:
    """(tâche, texte) d'une commande `message` : le message libre du Director à l'orchestrateur d'une carte (texte non vide, rogné, MAX_MESSAGE au plus)."""
    extra = sorted(set(raw) - {"kind", "task", "text"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    task = _task(raw)
    text = raw.get("text")
    if not isinstance(text, str) or not text.strip():
        raise Refused(400, refusal("invalid", "text : texte vide", "text"))
    if len(text.strip()) > MAX_MESSAGE:
        raise Refused(400, refusal("invalid", f"text : texte de {MAX_MESSAGE} caractères au plus", "text"))
    return task, text.strip()


def _journal_answers(task: str, rows: list[dict], field: str | None, only_open: list[str] | None = None) -> str:
    """Les lignes `answer` du Director dans le journal de la carte orchestrée (le seul écrivain : ProposalFlow.journal), puis le tick réveillé
    UNE fois, quel que soit le nombre de lignes ; rend `card-<id>@<instant de la dernière>`. Le journal garde : carte fermée ou question déjà
    répondue ou inconnue, 409 ; ligne invalide, 400 (`field` : son champ, `{}` y prend le rang de la ligne refusée). `only_open` (un lot) : les
    questions qui doivent toutes être ouvertes, lues une fois sous le verrou, avant la première écriture. Un lot arrêté après k lignes réveille
    quand même le tick (k > 0) et dit combien sont écrites."""
    done, entry = 0, None
    try:
        with _answer_lock:
            if only_open is not None:
                j = flow.get().journal.journals().get(task)
                if j is None or (shut := [q for q in only_open if q not in j.open_questions]):
                    raise CardRefused(3, "question déjà répondue ou inconnue" + (f" : {', '.join(shut)}" if j else "") + " : recharge la fiche, rien n'est enregistré")
            for fields in rows:
                entry = flow.get().journal.record(task, "answer", "director", **fields)
                done += 1
    except CardRefused as e:
        if done:
            flow.wake()
            raise Refused(503, refusal("unavailable", f"{done} réponses enregistrées sur {len(rows)} : {e}"))
        raise Refused({1: 400, 2: 400, 3: 409}.get(e.code, 503), refusal({1: "invalid", 2: "invalid", 3: "conflict"}.get(e.code, "unavailable"), str(e),
                                                                       field.format(done) if field and e.code in (1, 2) else None))
    flow.wake()
    return f"card-{task}@{entry['at']}"


def send_message(task: str, text: str, card: dict | None) -> str:
    """Le message libre du Director à l'orchestrateur d'une carte : une ligne `answer` à texte seul de son journal (ni verdict ni question), le
    tick réveillé. Refusé avant toute écriture : carte inconnue (400), carte classique (409 : pas d'orchestrateur à qui écrire),
    auto-amélioration en pause, carte fermée (409, le journal). Rend `card-<id>@<instant>`."""
    if card is None:
        raise Refused(400, refusal("invalid", "amélioration introuvable", "task"))
    if card.get("mode") != "orchestrated":
        raise Refused(409, refusal("conflict", "carte classique : pas d'orchestrateur à qui écrire"))
    if (state_home() / "operating/NO_IMPROVE").exists():
        raise Refused(409, refusal("conflict", "auto-amélioration en pause (operating/NO_IMPROVE) : aucun message"))
    return _journal_answers(task, [{"text": text}], "text")


def answer_message(task: str, q: dict, option: str | None, text: str | None) -> str:
    """Le message à AIOps : la question, l'option choisie, la consigne ; le texte libre en dernier (detail.PRECISION le relit)."""
    label = next((o["label"].strip() for o in q["options"] if o["id"] == option), None)
    parts = [f"Réponse du Director à ta question « {q['text'].strip()} » ({q['id']}, carte {task}) :",
             f"→ {label} (option {option})" if label else "→ aucune option : sa réponse est ci-dessous",
             "Recadre la carte avec cette réponse (charte AIOps § Answer to a question) : même id, la question tranchée retirée "
             "de `questions`, framing_check vert, puis dis-moi en trois lignes ce qui change."]
    return "\n\n".join(parts + ([f"Précision : {text}"] if text else []))


def _answer_fields(qid: str, option: str | None, text: str | None) -> dict:
    return {"question": qid, **({"option": option} if option else {}), **({"text": text} if text else {})}


def send_answers(task: str, rows: list[tuple[str, str | None, str | None]], card: dict | None) -> str:
    """Le lot de réponses du Director à des questions ouvertes d'une carte orchestrée : une ligne `answer` du journal par réponse, dans l'ordre
    envoyé, le tick réveillé une seule fois ; rend `card-<id>@<instant>`. Refusé avant toute écriture : carte inconnue (400), carte classique (409),
    auto-amélioration en pause (409), option inconnue de sa question (400, `answers[i].optionId`), question non ouverte (409, le journal fait foi,
    lu une fois sous le verrou). Un lot est entier ou refusé."""
    if card is None:
        raise Refused(400, refusal("invalid", "amélioration introuvable", "task"))
    if card.get("mode") != "orchestrated":
        raise Refused(409, refusal("conflict", "carte classique : pas de journal où écrire ces réponses"))
    if (state_home() / "operating/NO_IMPROVE").exists():
        raise Refused(409, refusal("conflict", "auto-amélioration en pause (operating/NO_IMPROVE) : aucune réponse"))
    for i, (qid, option, _) in enumerate(rows):
        opts = exchanges_mod.options_of(task, qid)
        if opts is not None and option is not None and option not in opts:
            raise Refused(400, refusal("invalid", "option inconnue pour cette question", f"answers[{i}].optionId"))
    return _journal_answers(task, [_answer_fields(*r) for r in rows], "answers[{}].question", only_open=[r[0] for r in rows])


def send_answer(task: str, qid: str, option: str | None, text: str | None, card: dict | None) -> str:
    """La réponse du Director à une question du cadrage, remise à AIOps dans le fil de la carte ; rend l'id du message. Refusée avant toute
    écriture : carte inconnue, auto-amélioration en pause, carte qui n'attend plus son verdict, question ou option inconnue, question déjà
    répondue (lue du fil, relu à l'instant). Une carte orchestrée : la réponse est écrite dans son journal (le journal fait foi, la question
    doit y être encore ouverte) et le tick est réveillé ; rend `card-<id>@<instant>`."""
    if card is None:
        raise Refused(400, refusal("invalid", "amélioration introuvable", "task"))
    if (state_home() / "operating/NO_IMPROVE").exists():
        raise Refused(409, refusal("conflict", "auto-amélioration en pause (operating/NO_IMPROVE) : aucun recadrage"))
    if card.get("mode") == "orchestrated":
        # Le journal fait foi, à tout stade : la question (du cadrage ou d'une `card ask`) doit y être encore ouverte ; ses options sont celles du
        # cadrage ou de l'`ask` qui l'a posée.
        opts = exchanges_mod.options_of(task, qid)
        if opts is not None and option is not None and option not in opts:
            raise Refused(400, refusal("invalid", "option inconnue pour cette question", "optionId"))
        return _journal_answers(task, [_answer_fields(qid, option, text)], "question")
    if card.get("stage") != "framed":
        raise Refused(409, refusal("conflict", "la carte n'attend plus de réponse à son cadrage : son verdict est donné ou elle n'est pas cadrée"))
    q = next((x for x in detail.framed_questions(task) if x["id"] == qid), None)
    if q is None:
        raise Refused(400, refusal("invalid", "question introuvable (le cadrage a changé ?) : recharge la fiche", "question"))
    if option is not None and option not in {o["id"] for o in q["options"]}:
        raise Refused(400, refusal("invalid", "option inconnue pour cette question", "optionId"))
    with _answer_lock:
        msgs = thread_mod.index([m.as_dict() for m in mail_mod.service().messages()]).get(task, [])
        if qid in detail.answers_of(msgs):
            raise Refused(409, refusal("conflict", "question déjà répondue : AIOps recadre la carte avec ta réponse"))
        meta = {"to": "ops", "thread": f"proposal-{task}", "question": qid, "answer": option or "text", "channel": "console"}
        try:
            return flow.get()._write_inbox(meta, answer_message(task, q, option, text))   # le seul écrivain de bridge/inbox (réveille le tick)
        except OSError as e:
            raise Refused(503, refusal("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}"))


def decode(body: bytes) -> dict:
    try:
        raw = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        raise Refused(400, refusal("invalid", "corps illisible : du JSON est attendu"))
    if not isinstance(raw, dict):
        raise Refused(400, refusal("invalid", "commande invalide : un objet est attendu"))
    return raw


def v1_refusal(e: ValueError) -> Refused:
    msg = str(e)
    for start, code, field in V1_REFUSALS:
        if msg.startswith(start):
            return Refused(400, refusal(code, msg, field))
    return Refused(409, refusal("conflict", msg))


def flow_refusal(e: FlowRefused) -> Refused:
    return Refused(STATUS[e.kind], refusal(e.kind, str(e), e.field))


def send_verdict(task: str, answer: str, note: str, where: str | None = None) -> str:
    """Le verdict par le service ; rend l'id du message écrit dans bridge/inbox (ou, pour une validation, le slug validé). Refused sinon.
    `where` : où part la session d'un Go (le défaut du mode du board sans lui)."""
    try:
        return flow.get().decide(task, answer, note, where)
    except FlowRefused as e:
        raise flow_refusal(e)


def send_retry(task: str) -> str:
    """Le « play » par le service ; rend l'id du message écrit. Refused si la carte n'a rien à avancer."""
    try:
        return flow.get().advance(task)
    except FlowRefused as e:
        raise flow_refusal(e)


def send_idea(text: str, context: str = "", mode: str | None = None, screen: str = "") -> str:
    """L'idée déposée par le service ; rend son id. Refused sinon. Rien n'est écrit en cas de refus (NO_IMPROVE et idée vide sont refusés avant toute écriture).
    Dans un contexte qui a des entrées, une description qui n'est que la référence d'une issue (<propriétaire>/<dépôt>#<n>) est le Go de cette
    entrée : ContextIntakes.go (l'entrée relue sur GitHub, refusée si elle n'en est plus une ou si elle est déjà lancée)."""
    try:
        if context and INTAKE_REF.match(text) and production.has_intake(context):
            pid = flow.get().intakes.go(context, text)
            production.forget_intake(context)
            return pid
        return flow.get().idea(text, context, mode, screen)
    except FlowRefused as e:
        raise flow_refusal(e)



def parse_comment(raw: dict) -> tuple[str, list[dict]]:
    """(tâche, retours) d'une commande `comment`, validée comme contract.ts : 1 à 50 retours, chacun {file, hunk, line, text}."""
    extra = sorted(set(raw) - {"kind", "task", "comments"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    task = _task(raw)
    items = raw.get("comments")
    if not isinstance(items, list) or not items:
        raise Refused(400, refusal("invalid", "au moins un retour attendu", "comments"))
    if len(items) > MAX_COMMENTS:
        raise Refused(400, refusal("invalid", f"{MAX_COMMENTS} retours au plus par lot", "comments"))
    out = []
    for i, x in enumerate(items):
        field = lambda name: f"comments[{i}].{name}"
        if not isinstance(x, dict):
            raise Refused(400, refusal("invalid", "objet attendu", f"comments[{i}]"))
        bad = sorted(set(x) - {"file", "hunk", "line", "text"})
        if bad:
            raise Refused(400, refusal("invalid", f"champ inconnu : {bad[0]}", field(bad[0])))
        f = x.get("file")
        if not isinstance(f, str) or not f.strip() or len(f) > MAX_FILE or re.search(r"[\x00-\x1f]", f):
            raise Refused(400, refusal("invalid", "fichier invalide", field("file")))
        for name, top in (("hunk", MAX_HUNK), ("line", MAX_LINE)):
            v = x.get(name)
            if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= top:
                raise Refused(400, refusal("invalid", f"{name} : entier entre 0 et {top}", field(name)))
        t = x.get("text")
        if not isinstance(t, str) or not t.strip():
            raise Refused(400, refusal("invalid", f"{field('text')} : texte vide", field("text")))
        if len(t.strip()) > MAX_NOTE:
            raise Refused(400, refusal("invalid", f"{field('text')} : texte de {MAX_NOTE} caractères au plus", field("text")))
        out.append({"file": f, "hunk": x["hunk"], "line": x["line"], "text": t.strip()})
    return task, out


def _builder_message(slug: str, items: list[dict]) -> str:
    """Le lot tel que la session de la carte le lit : chaque retour avec sa ligne citée, à traiter avant de rendre la carte."""
    sign = {"add": "+", "del": "-", "ctx": " "}
    parts = [f"Retours du Director sur le diff de {slug} ({len(items)}), envoyés de la console à l'étape de revue. "
             "Ils sont bloquants : traite chacun avant de rendre la carte."]
    for n, c in enumerate(items, 1):
        a = c["anchor"]
        parts.append(f"{n}. {c['file']}:{a['n']} ({a['header']})\n   {sign[a['t']]}{a['quote']}\n   → {c['text']}")
    parts.append(f"Corrige dans ton worktree (.worktrees/{slug}), commite sur {slug}, relance bin/test ; si la carte doit une preuve "
                 "avant/après, redépose-la (bridge/review/) : elle repasse « À valider » et le Director relit le diff.")
    return "\n\n".join(parts)


def _tell(session: str, message: str) -> str:
    """`bin/guildery tell <session> -- <message>` du dépôt de l'état (le superviseur : la reprise est réglée par lui, jamais par la
    passerelle, qui ne lance rien elle-même) ; rend sa ligne « queued <session> » ou « resumed <run> ». Refused (503) s'il échoue."""
    home = state_home()
    try:
        r = subprocess.run([str(home / "bin/guildery"), "tell", session, "--", message], capture_output=True, text=True, timeout=TELL_TIMEOUT_S,
                           stdin=subprocess.DEVNULL, env={**os.environ, "GUILDERY_HOME": str(home)}, cwd=str(home))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Refused(503, refusal("unavailable", f"la session de la carte n'a pas pu être jointe ({e.__class__.__name__}) : rien n'est envoyé"))
    if r.returncode:
        why = re.sub(r"\s+", " ", r.stderr or r.stdout).strip()[:300] or f"code {r.returncode}"
        raise Refused(503, refusal("unavailable", f"bin/guildery tell a échoué : {why}"))
    return r.stdout.strip()


def send_comments(task: str, items: list[dict], card: dict | None, sess: list[dict]) -> str:
    """Le lot remis au builder de la carte, puis gardé et journalisé ; rend « queued » (la session tourne : il l'attend) ou « resumed ».
    Refusé avant toute écriture : carte inconnue, auto-amélioration en pause, carte livrée (un retour y ouvre un correctif, pas une reprise)
    ou hors construction, pas de diff de branche, un retour qui ne tombe plus sur le diff du moment, aucune session de la carte."""
    if card is None:
        raise Refused(400, refusal("invalid", "amélioration introuvable", "task"))
    home = state_home()
    if (home / "operating/NO_IMPROVE").exists():
        raise Refused(409, refusal("conflict", "auto-amélioration en pause (operating/NO_IMPROVE) : aucune reprise"))
    if card.get("stage") == "landed":
        raise Refused(409, refusal("conflict", "carte livrée : un retour sur son diff ouvre un correctif (dépose une idée), pas une reprise"))
    if card.get("stage") not in ("building", "validate"):
        raise Refused(409, refusal("conflict", "pas de construction en cours : aucune session à qui renvoyer ces retours"))
    view = diffs.branch_diff(task)
    if view is None:
        raise Refused(409, refusal("conflict", f"pas de diff de branche : {diffs.branch_of(task)} absente ou sans commit en avance sur main"))
    for i, c in enumerate(items):
        c["anchor"] = diffs.anchor(view, c["file"], c["hunk"], c["line"])
        if c["anchor"] is None:
            raise Refused(409, refusal("conflict", "le diff a changé depuis ce retour : recharge la fiche", f"comments[{i}]"))
    runs = sorted((s for s in sess_mod.exposed(sess) if sess_mod.task_of(s["role"]) == task), key=lambda s: str(s.get("started_at") or ""))
    if not runs:
        raise Refused(409, refusal("conflict", "aucune session de la carte à reprendre"))
    slug = diffs.branch_of(task)
    told = _tell(runs[-1]["id"], _builder_message(slug, items))
    outcome = told.split()[0] if told else "queued"
    now = datetime.now(timezone.utc)
    at, batch = now.strftime("%Y-%m-%dT%H:%M:%SZ"), f"{now.strftime('%Y%m%dT%H%M%S')}-{secrets.token_hex(2)}"
    try:
        diffs.record_comments(task, [{"id": f"{batch}-{n}", "at": at, "batch": batch, "session": runs[-1]["id"], "outcome": outcome,
                                      "file": c["file"], "hunk": c["hunk"], "line": c["line"], "text": c["text"], "quote": c["anchor"]["quote"]}
                                     for n, c in enumerate(items)])
        StateStore(home).log("improve.comments", slug=slug, n=len(items), session=runs[-1]["id"], outcome=outcome, batch=batch)
    except OSError as e:   # remis à la session : le reçu le dit, seule la trace manque
        journal.emit("warn", "comments", what=f"retours remis à {slug} mais non gardés : {e.strerror or e}")
    return outcome
