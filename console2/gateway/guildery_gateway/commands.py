"""POST /api/command : les commandes servies sont `verdict`, `close` (même chose que le verdict `reject`) et `problem` (le dépôt
d'une idée). Elles passent par les règles de la v1 (`act("/api/proposal", …)`, `act("/api/idea", …)` de bin/console, en processus) :
cette passerelle ne réécrit aucune règle de refus, elle traduit le contrat de Debussy vers la v1 et la réponse de la v1 vers un reçu.

Mapping (MAPPING.md §§ 4, 14 et 19) : validate -> go, adjust -> reframe (note obligatoire), reject et close -> close, later -> later (note facultative) ; problem -> /api/idea.
Hors de ce périmètre, « unsupported » (toute autre commande, dont `retry` que la v1 ne sait pas faire).

Contrôle d'accès : l'IP du client RÉEL (relayée par la console Nuxt dans X-Guildery-Client-Ip, crue seulement si le pair
direct est loopback) doit être locale (loopback ou LAN_NET) ou un appareil autorisé quand l'accès distant est ouvert
(`client()` et `Remote.allowed()` de la v1 ; jamais `Remote.admit()`, qui journalise le refus et compte l'usage : un
refus d'accès n'écrit RIEN). Voir MAPPING.md § 8.
"""
from __future__ import annotations

import ipaddress
import json
import re
import threading
import time
from datetime import datetime, timezone
from typing import Any

from . import production, v1
from .steps import BUILDING, GO_SENT, LANDING, step_of

CLIENT_IP_HEADER = "x-guildery-client-ip"
MAX_BODY = 32768                     # octets : un message de 4000 caractères tient dans ce plafond, même échappé en \uXXXX (6 octets chacun)
MAX_NOTE = 2000                      # contract.ts MAX_DESCRIPTION (la description d'une idée a le même plafond)
DUPLICATE_IDEA_S = 300               # la même idée redéposée dans ce délai : double clic ou onglet périmé, refusée (conflict)
SERVED = ("verdict", "close", "problem", "later")   # Snapshot.capabilities
TASK = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$", re.I)   # contract.ts TASK
V1_ID_MAX = 40                       # act() tronque l'id à 40 caractères : au-delà il désignerait une autre carte
VERDICTS = {"validate": "go", "adjust": "reframe", "reject": "close", "later": "later"}   # `later` : écart local du contrat (contract/LOCAL-PATCHES.md)
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]"}

# Les refus de act() sont des ValueError dont le message est celui de la v1 (affiché tel quel). Leur code de reçu :
V1_REFUSALS = (   # (début du message, code, champ)
    ("amélioration introuvable", "invalid", "task"),
    ("une note est requise", "invalid", "note"),
    ("réponse inconnue", "invalid", "verdict"),
    ("idée vide", "invalid", "description"),
)   # tout autre refus de la v1 (auto-amélioration suspendue, pas encore cadrée, déjà livrée ou fermée) : conflict

_lock = threading.Lock()   # un verdict à la fois : la garde « déjà tranchée » et l'écriture ne se croisent pas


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
        return peer   # pair inconnu : v1.client() le tiendra pour distant
    if not p.is_loopback or header is None:
        return str(p)
    try:
        a = ipaddress.ip_address(header.strip())
    except ValueError:
        raise ValueError(f"adresse du client illisible : {header[:60]!r}")
    return str(a.ipv4_mapped if a.version == 6 and a.ipv4_mapped else a)


def access(ip: str) -> str:
    """"" quand ce client peut émettre un verdict ; sinon pourquoi. Sans écrire (ni événement, ni état distant)."""
    m = v1.load()
    addr, remote = m.client(ip)
    if not remote:
        return ""
    if not m.REMOTE.allowed(addr):
        return m.remote_refusal("unknown" if addr not in m.devices() else "closed", addr)
    return ""


def parse_verdict(raw: Any) -> tuple[str, str, str]:
    """(task, answer v1, note) d'une commande déjà reconnue comme un verdict ; Refused sinon."""
    extra = sorted(set(raw) - {"kind", "task", "verdict", "note"})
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


def parse_problem(raw: dict) -> str:
    """La description et le contexte d'une commande `problem` (contract.ts : texte non vide, 2000 caractères au plus, rogné).
    Le contexte est `self` (rendu `""`) ou un contexte de production déclaré par l'instance (contexts/<id>.json)."""
    extra = sorted(set(raw) - {"kind", "description", "context"})
    if extra:
        raise Refused(400, refusal("invalid", f"champ inconnu : {extra[0]}", extra[0]))
    text = raw.get("description")
    if not isinstance(text, str) or not text.strip():
        raise Refused(400, refusal("invalid", "description manquante", "description"))
    if len(text.strip()) > MAX_NOTE:
        raise Refused(400, refusal("invalid", f"description trop longue ({MAX_NOTE} caractères max)", "description"))
    ctx = raw.get("context", "self")
    if ctx == "self":
        return text.strip(), ""
    if not isinstance(ctx, str) or ctx not in {c.id for c in production.declared()}:
        raise Refused(400, refusal("invalid", "contexte inconnu : « self » ou un contexte déclaré par l'instance (contexts/<id>.json)", "context"))
    return text.strip(), ctx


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


def send_verdict(task: str, answer: str, note: str) -> str:
    """Le verdict par la fonction de la v1 ; rend l'id du message écrit dans bridge/inbox. Refused sinon."""
    m = v1.load()
    with _lock:
        card = next((x for x in m.improvements(m.messages(), m.sessions()) if x["id"] == task), None) if len(task) <= V1_ID_MAX else None
        if card is None:
            raise Refused(400, refusal("invalid", "amélioration introuvable", "task"))
        # Garde propre à cette passerelle (la v1 la laisse passer) : une carte déjà en construction a reçu son Go,
        # un second go/recadrage dupliquerait l'ordre au governor (double clic, onglet périmé). Fermer reste possible.
        if step_of(card) in (GO_SENT, BUILDING, LANDING) and answer != "close":
            raise Refused(409, refusal("conflict", "déjà tranchée : le Go est transmis, la carte est en construction"))
        if card["stage"] == "validate":
            # « À valider » (v1, ux_gate) : sa session a fini, il ne reste que son avant/après. Valider n'est pas un Go (un Go ne valide rien :
            # la carte repart « Go transmis », sans `land.valid`, le tick ne la lande jamais) ; ajuster, c'est la refuser avec sa note.
            answer = {"go": "validate", "reframe": "refuse"}.get(answer, answer)
        try:
            out = m.act("/api/proposal", {"id": task, "answer": answer, "note": note})
        except ValueError as e:
            raise v1_refusal(e)
        except OSError as e:
            raise Refused(503, refusal("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}"))
        return out.get("id") or out["validated"]   # `validate` n'écrit aucun message : la v1 rend le slug validé


def send_idea(text: str, context: str = "") -> str:
    """L'idée déposée par la fonction de la v1 (`act("/api/idea")`) ; rend son id. Refused sinon. Rien n'est écrit en cas de refus
    (NO_IMPROVE et idée vide sont refusés par la v1 avant toute écriture)."""
    m = v1.load()
    with _lock:
        wanted, now = m.clean(text, 4000), time.time()
        for x in m.messages():   # garde propre à cette passerelle : la v1 laisse déposer deux fois la même idée
            if x["inbound"] and x["idea"] and x["body"].split(m.IDEA_TAIL)[0].strip() == wanted and now - (m.parse_ts(x["at"]) or datetime.fromtimestamp(0, timezone.utc)).timestamp() < DUPLICATE_IDEA_S:
                raise Refused(409, refusal("conflict", f"idée déjà déposée à l'instant ({x['idea']}) : elle est en cours de cadrage"))
        try:
            return m.act("/api/idea", {"text": text, **({"context": context} if context else {})})["id"]
        except ValueError as e:
            raise v1_refusal(e)
        except OSError as e:
            raise Refused(503, refusal("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}"))
