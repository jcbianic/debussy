"""L'application FastAPI. Elle écrit par POST /api/command (commands.py, release_commands.py) et, avec GATEWAY_LOOPS=auto et la v1 arrêtée, par les
boucles de fond de la v1 (loops.py : accès distant, GitHub, archives, quota, portes, résumés).
Les routes suivent src/gateway/http.ts de Debussy (mêmes chemins, mêmes formes d'erreur)."""
from __future__ import annotations

import asyncio
import ipaddress
import json
import os
import re
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from starlette.concurrency import run_in_threadpool

from . import access as access_mod
from . import auth as auth_mod
from . import board_files as board_files_mod
from . import commands
from . import release_commands as rc_mod
from . import consumption as cons_mod
from . import dag as dag_mod
from . import switches as switches_mod
from . import versions_view as versions_mod
from . import voice as voice_mod
from . import detail as detail_mod
from . import extensions as ext_mod
from . import host as host_mod
from . import host_history as host_history_mod
from . import journal
from . import loops as loops_mod
from . import mail as mail_mod
from . import production as prod_mod
from . import roles as roles_mod
from . import media as media_mod
from . import presence as presence_mod
from . import releases as rel_mod
from . import incidents as inc_mod
from . import postmortems as pm_mod
from . import supervision as sup_mod
from .models import CONTRACT_VERSION
from . import sessions as sess_mod
from . import settings as settings_mod
from . import stream
from .paths import state_home
from .state import SOURCE, logo

@asynccontextmanager
async def lifespan(_: FastAPI):
    # Le premier calcul à froid coûte ~6 s (7 300 sessions, git pour les vieilles cartes) : fait au démarrage, pas à la 1re requête.
    warm = asyncio.create_task(run_in_threadpool(SOURCE.current))   # noqa: F841 (gardée vivante jusqu au yield)
    journal.started(SOURCE)
    loops_mod.LOOPS.start()   # ne fait rien en GATEWAY_LOOPS=off (défaut) ; en auto, un thread démon, sans bloquer le démarrage
    try:
        yield
    finally:
        loops_mod.LOOPS.stop()
        journal.stopped(SOURCE)


app = FastAPI(title="guildery-gateway", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


def respond(body, status: int = 200) -> JSONResponse:
    return JSONResponse(body, status_code=status, headers={"cache-control": "no-store"})


app.add_middleware(journal.Journal, source=SOURCE)
app.include_router(pm_mod.router)   # GET /api/postmortems, /api/postmortems/{id} (SUP-17, postmortems.py)


@app.get("/api/health")
def health() -> dict:
    """Vivante, et de quoi comprendre une coupure : depuis quand, combien a coûté le dernier recalcul, quel âge a le snapshot, combien de flux
    SSE sont ouverts, combien de threads attendent le verrou. Ne recalcule rien (une santé qui attend un recalcul ne dirait rien)."""
    age, took = SOURCE.age_s(), SOURCE.last_compute_s
    return {"ok": True, "v": CONTRACT_VERSION, "pid": os.getpid(), "uptimeS": round(time.monotonic() - journal.STARTED),
            "recomputeMs": None if took is None else round(took * 1000), "snapshotAgeS": None if age is None else round(age, 1),
            "sseClients": stream.CLIENTS, "waiting": SOURCE.waiting, "loops": loops_mod.LOOPS.health()}


@app.get("/api/access")
def access(request: Request, ip: str = "", host: str = "") -> JSONResponse:
    """La décision d'accès pour un client de la console (access.py). Réservée à la console, sur cette machine : un pair non loopback
    n'a pas à demander (et ne peut pas sonder les appareils autorisés)."""
    if not from_loopback(request):
        return respond({"allow": False, "status": 403, "reason": "peer", "message": "réservé à la console de cette machine"}, 403)
    # La session (cookie guildery_console2 de la console) n'est crue que d'un pair loopback : on est ici derrière ce contrôle.
    return respond(access_mod.decide(ip, host, request.headers.get(SESSION_HEADER)))


SESSION_HEADER = "x-guildery-session"


def from_loopback(request: Request) -> bool:
    try:
        return ipaddress.ip_address(commands.client_ip(request.client.host if request.client else None, None)).is_loopback
    except ValueError:
        return False


@app.post("/api/login")
async def login(request: Request) -> JSONResponse:
    """Le login de la console (auth.py) : {user, password, ip} -> {ok, cookie, maxAge}. Réservé à la console de cette machine (pair loopback,
    Host local, sans Origin, JSON) ; l'IP du client réel vient du corps, jamais journalisée avec le mot de passe."""
    try:
        if not from_loopback(request):
            raise auth_mod.Refused(403, "réservé à la console de cette machine")
        if request.headers.get("origin") is not None:
            raise auth_mod.Refused(403, "requête de navigateur refusée : cette passerelle ne parle qu'à la console (sans Origin)")
        if re.sub(r":\d+$", "", request.headers.get("host", "")).lower() not in commands.LOCAL_HOSTS:
            raise auth_mod.Refused(403, "Host non admis : la passerelle ne répond que sur 127.0.0.1")
        if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            raise auth_mod.Refused(415, "Content-Type application/json attendu")
        try:
            raw = await read_body(request)
        except commands.Refused as r:
            raise auth_mod.Refused(r.status, r.receipt["error"]["message"])
        try:
            data = json.loads(raw)
        except ValueError:
            data = None
        if not isinstance(data, dict) or not all(isinstance(data.get(k), str) for k in ("user", "password")):
            raise auth_mod.Refused(400, "user et password (texte) attendus")
        ip = data.get("ip") if isinstance(data.get("ip"), str) else ""
        cookie, max_age = await run_in_threadpool(auth_mod.login, data["user"], data["password"], ip)
        return respond({"ok": True, "cookie": cookie, "maxAge": max_age})
    except auth_mod.Refused as r:
        return respond({"ok": False, "error": {"code": "conflict" if r.status in (403, 409) else "invalid", "message": r.message}}, r.status)


@app.get("/api/state")
def state() -> JSONResponse:
    return respond(SOURCE.current().dump())


@app.get("/api/host")
def host() -> JSONResponse:
    SOURCE.current()
    return respond(host_mod.host_view(SOURCE.running).dump())


@app.get("/api/stream")
async def api_stream() -> StreamingResponse:
    return StreamingResponse(stream.events(SOURCE), media_type="text/event-stream",
                             headers={"cache-control": "no-store", "connection": "keep-alive"})


NOT_FOUND = {"ok": False, "error": {"code": "invalid", "message": "inconnu"}}


@app.get("/api/brand/icon")
def brand_icon() -> Response:
    """Le logo de la v1 (state.logo : image("logo"), un PNG lisible) ; 404 sans lui, la console retombe sur l'icône de Debussy."""
    f = logo()
    try:
        body = f.read_bytes() if f else None
    except OSError:
        body = None
    if body is None:
        return respond(NOT_FOUND, 404)
    return Response(body, media_type="image/png", headers={"cache-control": "no-store"})


@app.get("/api/sessions")
def sessions() -> JSONResponse:
    """Les sessions `improve-<id>` seulement (sessions.py) : 50 au plus, les plus récentes d'abord."""
    raw = SOURCE.pair()
    return respond({"sessions": [sess_mod.session_view(s).dump() for s in sess_mod.listed(raw.sessions)]})


@app.get("/api/session/{ident}")
def session(ident: str) -> JSONResponse:
    raw = SOURCE.pair()
    s = next((x for x in sess_mod.exposed(raw.sessions) if x["id"] == ident), None)
    return respond(sess_mod.detail_view(s).dump()) if s else respond(NOT_FOUND, 404)


@app.get("/api/session/{ident}/thread")
def session_thread(ident: str) -> JSONResponse:
    """Le fil d'une session (écart local n° 2, sessions.thread_view) : seule une session exposée (improve-*) l'a, sinon 404 avant toute lecture
    de transcript ; `steps` vide quand son transcript ne se trouve pas. Lecture seule."""
    raw = SOURCE.pair()
    s = next((x for x in sess_mod.exposed(raw.sessions) if x["id"] == ident), None)
    return respond(sess_mod.thread_view(s).dump()) if s else respond(NOT_FOUND, 404)


@app.get("/api/consumption")
def consumption(days: str | None = None) -> JSONResponse:
    """Une ConsumptionRow par session terminée des `days` derniers jours (1 à 90, 7 par défaut ; consumption.py), tirée des
    sessions du snapshot en cache : aucune relecture du journal par appel. Hors bornes : 400, comme src/gateway/http.ts de Debussy."""
    n = cons_mod.parse_days(days)
    if n is None:
        return respond({"ok": False, "error": {"code": "invalid", "message": f"days : entier entre 1 et {cons_mod.DAYS_MAX}", "field": "days"}}, 400)
    return respond({"days": n, "rows": [r.dump() for r in cons_mod.rows(SOURCE.pair().sessions, n)]})


@app.get("/api/extensions")
def extensions() -> JSONResponse:
    """Les extensions de l'instance (extensions.py) : les modules de operating/modules.json, et l'état de la voix (installée, installation en cours)."""
    return respond(ext_mod.view())


@app.get("/api/roles")
def roles() -> JSONResponse:
    """Rôles et modèles (roles.py, capacité roles-models) : le template des rôles de session et la vue de chaque board, avec la source de chaque valeur. Lecture seule."""
    try:
        return respond(roles_mod.view())
    except ValueError as e:
        return respond({"ok": False, "error": {"code": "unavailable", "message": str(e)}}, 503)


@app.get("/api/host/history")
def host_history(period: str = "24h") -> JSONResponse:
    """L'historique de la charge de la machine (host_history.py) : 24h, 7d (un relevé toutes les 5 min) ou 30d (un par heure). Autre période : 400. Lecture seule."""
    if period not in host_history_mod.PERIODS:
        return respond({"ok": False, "error": {"code": "invalid", "message": "period : 24h, 7d ou 30d", "field": "period"}}, 400)
    return respond(host_history_mod.history(state_home(), period, datetime.now(timezone.utc)))


@app.get("/api/switches")
def switches() -> JSONResponse:
    """L'état des interrupteurs de la v1 (switches.py, extension Guildery) : les drapeaux de operating/, lus sans rien écrire."""
    return respond(switches_mod.view().dump())


@app.get("/api/supervision")
async def supervision() -> JSONResponse:
    """Le panneau Supervision (supervision.view, SUP-12, contract-guildery/supervision.ts) : les task-masters, leurs cartes, le Board Master.
    Des instants seulement, aucun âge ; lecture seule."""
    return respond((await run_in_threadpool(sup_mod.view)).dump())


@app.get("/api/supervision/instances/{iid}")
async def supervisor_detail(iid: str) -> JSONResponse:
    """Le détail d'un superviseur (supervision.detail, SUP-16) : ses gestes des 7 derniers jours, ses réveils, ses notes, ses questions de
    côté, sa dépense du jour. 400 un id invalide, 404 un superviseur inconnu ; lecture seule (la console ne le relit que fiche ouverte)."""
    try:
        return respond((await run_in_threadpool(sup_mod.detail, iid)).dump())
    except commands.Refused as r:
        return respond(r.receipt, r.status)


@app.get("/api/incidents")
async def incidents(days: str | None = None, cause: str | None = None, card: str | None = None, board: str | None = None,
                    instance: str | None = None) -> JSONResponse:
    """Les incidents des `days` derniers jours (incidents.py, SUP-12) : liste (200 au plus, les plus récents d'abord) et agrégat, filtrés par
    cause, carte, board, et la garde d'un task-master (`instance`, SUP-16). Un filtre invalide : 400 qui nomme son champ. Lecture seule."""
    try:
        args = inc_mod.parse(days, cause, card, board, instance)
    except commands.Refused as r:
        return respond(r.receipt, r.status)
    return respond((await run_in_threadpool(inc_mod.view, *args)).dump())


@app.get("/api/services")
def services_versions(console: str | None = None) -> JSONResponse:
    """Le commit de chaque pièce (console, passerelle, cœur et tick) et la pointe de origin/main (versions_view.py) : lecture seule, jamais le réseau dans la
    requête. `console` : le commit du build de la console, que seule elle connaît ; ignoré s'il n'est pas un SHA."""
    return respond(versions_mod.view(console).dump())


@app.get("/api/settings")
def settings() -> JSONResponse:
    """Réglages › Général en lecture (settings.py, settings-read) : la valeur effective des clés de l'onglet et leur source. Rien n'est écrit."""
    return respond(settings_mod.values().dump())


@app.get("/api/settings/schema")
def settings_schema() -> JSONResponse:
    return respond(settings_mod.schema().dump())


@app.get("/api/releases")
def releases() -> JSONResponse:
    """Les releases du produit (releases.py, extension Guildery) : lues dans le cache GitHub de la v1, sans appel réseau."""
    if not rel_mod.available():
        return respond(NOT_FOUND, 404)
    return respond(rel_mod.listing().dump())


@app.get("/api/release/{ident}")
def release(ident: str) -> JSONResponse:
    body = rel_mod.detail(ident) if rel_mod.available() else None
    return respond(body.dump()) if body else respond(NOT_FOUND, 404)


def _release_pr(n: str) -> int | None:
    return int(n) if n.isdigit() and len(n) <= 6 else None


@app.get("/api/release/{ident}/pr/{n}")
def release_pr(ident: str, n: str) -> JSONResponse:
    num = _release_pr(n)
    body = rel_mod.pull_detail(ident, num) if num is not None and rel_mod.available() else None
    return respond(body.dump()) if body else respond(NOT_FOUND, 404)


@app.get("/api/release/{ident}/pr/{n}/diff")
def release_pr_diff(ident: str, n: str, ctx: str = "3") -> JSONResponse:
    """Le diff d'une PR de la release (`pr_diff` de la v1 : le checkout local du produit). ctx hors 3|fn|all : 400, comme la v1."""
    num = _release_pr(n)
    if num is None or not rel_mod.available():
        return respond(NOT_FOUND, 404)
    if ctx not in rel_mod.DIFF_CTX:
        return respond({"ok": False, "error": {"code": "invalid", "message": "ctx : 3, fn ou all", "field": "ctx"}}, 400)
    d = rel_mod.pull_diff(ident, num, ctx)
    if d is None:
        return respond(NOT_FOUND, 404)
    if "error" in d:
        return respond({"ok": False, "error": {"code": "invalid", "message": str(d["error"])}}, 404)
    return respond(d)


@app.get("/api/mail")
def mail() -> JSONResponse:
    """Le courrier du Directeur (mail.py) : asks ouvertes et fermées, conversations, destinataires, commandes servies. Lecture seule."""
    return respond(mail_mod.listing())


@app.get("/api/mail/thread/{tid}")
def mail_thread(tid: str) -> JSONResponse:
    body = mail_mod.thread(tid)
    return respond(body) if body else respond(NOT_FOUND, 404)


@app.get("/api/review/media")
def review_media(path: str = "") -> Response:
    """Une démo (image ou vidéo) de bridge/review/, lue en lecture seule : le chemin est celui d'une fiche de PR, relatif à HOME (media.py :
    liste blanche stricte, pas de `..`, pas de lien symbolique, types fixes). Range pris en charge (la vidéo se déplace). Tout refus : 404."""
    hit = media_mod.resolve(path)
    if not hit:
        return respond(NOT_FOUND, 404)
    return FileResponse(hit[0], media_type=hit[1], headers={"cache-control": "private, no-cache", "x-content-type-options": "nosniff",
                                                          "content-disposition": "inline", "content-security-policy": "sandbox"})


@app.get("/api/card/{task}/artifact/{name}")
def card_artifact(task: str, name: str) -> Response:
    """Un fichier de la carte : une capture avant/après (detail.visual_of), un écran du prototype (detail.proto_of) ou un livrable
    (detail.deliverables_of : image, vidéo ou texte brut ; `note`, sa note de preuve ; `rapport`, le rapport de l'étude), par les listes
    blanches de media.py ; le nom doit commencer par la tâche, jamais celui d'une autre carte. Tout refus : 404."""
    if not re.fullmatch(r"[\w-]+", task) or not (name.startswith(f"improve-{task}-") or name in (detail_mod.NOTE, detail_mod.REPORT)):
        return respond(NOT_FOUND, 404)
    c = SOURCE.pair().cards.get(task) if name == detail_mod.REPORT else {"id": task}
    hit = detail_mod.deliverable_file(c, name) if c else None
    if not hit:
        return respond(NOT_FOUND, 404)
    return FileResponse(hit[0], media_type=hit[1], headers={"cache-control": "private, no-cache", "x-content-type-options": "nosniff",
                                                          "content-disposition": "inline", "content-security-policy": "sandbox"})


@app.get("/api/context/{ident}/intake")
def context_intake(ident: str, fresh: str = "") -> JSONResponse:
    """Les entrées d'un contexte de production (production.intake_view, MAPPING.md § 28) : ses issues à faire entrer dans le flow, groupées par
    leur statut au projet GitHub. Lues sur GitHub à la demande (gardées TTL_S, `fresh=1` relit). 404 : contexte inconnu ou sans entrées."""
    view = prod_mod.intake_view(ident, fresh=fresh == "1") if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,31}", ident) else None
    return respond(view.dump()) if view else respond(NOT_FOUND, 404)


@app.get("/api/board/{kind}/files")
async def board_files(kind: str) -> JSONResponse:
    """Les fichiers qui définissent un board, en lecture seule (board_files.listing). 404 : un board sans liste (« self » seul)."""
    view = await run_in_threadpool(board_files_mod.listing, kind)
    return respond(view.dump()) if view else respond(NOT_FOUND, 404)


@app.get("/api/board/{kind}/file")
async def board_file(kind: str, path: str = "") -> JSONResponse:
    """Le texte brut d'un fichier de cette liste (board_files.content). Tout refus (hors liste, lien, trop gros, secret) : 404, sans dire pourquoi."""
    view = await run_in_threadpool(board_files_mod.content, kind, path)
    return respond(view.dump()) if view else respond(NOT_FOUND, 404)


@app.get("/api/board/{kind}/flow")
async def board_flow(kind: str) -> JSONResponse:
    """Le board décrit par operating/board-self.yaml : colonnes, étapes, entrées et sorties (board_files.flow). 404 : un board autre que « self », fichier absent ou YAML invalide."""
    view = await run_in_threadpool(board_files_mod.flow, kind)
    return respond(view.dump()) if view else respond(NOT_FOUND, 404)


@app.get("/api/card/{task}/dag")
async def card_dag(task: str) -> JSONResponse:
    """Le DAG de session d'une carte orchestrée (dag.dag_view, MAPPING.md § 29). 404 : tâche mal formée, carte classique ou inconnue."""
    view = await run_in_threadpool(dag_mod.dag_view, task) if re.fullmatch(r"[\w-]+", task) else None
    return respond(view.dump()) if view else respond(NOT_FOUND, 404)


@app.get("/api/card/{task}/agent/{agent}/thread")
async def card_agent_thread(task: str, agent: str) -> JSONResponse:
    """Le fil, en lecture seule, d'un sous-agent du dernier run d'une carte orchestrée (dag.agent_thread, MAPPING.md § 29). 404 : tâche ou id mal formés, carte classique ou inconnue, fichier absent."""
    view = await run_in_threadpool(dag_mod.agent_thread, task, agent) if re.fullmatch(r"[\w-]+", task) else None
    return respond(view.dump()) if view else respond(NOT_FOUND, 404)


@app.get("/api/card/{task}")
def card(task: str) -> JSONResponse:
    raw = SOURCE.pair()
    c, view = raw.cards.get(task), next((x for x in raw.snap.cards if x.task == task), None)
    return respond(detail_mod.card_detail(c, raw.sessions, view, raw.threads.get(task), list(raw.cards.values())).dump()) if c and view else respond(NOT_FOUND, 404)


async def read_body(request: Request, limit: int = commands.MAX_BODY, too_big: str = f"commande trop grande ({commands.MAX_BODY} octets au plus)") -> bytes:
    """Le corps, jusqu'à `limit` octets : au-delà, refus sans lire le reste."""
    if int(request.headers.get("content-length") or 0) > limit:
        raise commands.Refused(413, commands.refusal("invalid", too_big))
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > limit:
            raise commands.Refused(413, commands.refusal("invalid", too_big))
    return body


async def guard_write(request: Request, content_type: str | None = "application/json") -> str:
    """Les contrôles de toute écriture, avant de lire un corps ; rend l'IP du navigateur. Refused (reçu) au premier qui échoue."""
    # Protection des POST : un navigateur envoie toujours Origin (même vers 127.0.0.1) et ne peut envoyer du JSON
    # cross-origin sans préalable (que cette passerelle ne répond pas) ; Host local contre le DNS rebinding.
    if request.headers.get("origin") is not None:
        raise commands.Refused(403, commands.refusal("conflict", "requête de navigateur refusée : cette passerelle ne parle qu'à la console (sans Origin)"))
    if re.sub(r":\d+$", "", request.headers.get("host", "")).lower() not in commands.LOCAL_HOSTS:
        raise commands.Refused(403, commands.refusal("conflict", "Host non admis : la passerelle ne répond que sur 127.0.0.1"))
    if content_type and request.headers.get("content-type", "").split(";")[0].strip().lower() != content_type:
        raise commands.Refused(415, commands.refusal("invalid", f"Content-Type {content_type} attendu"))
    try:
        ip = commands.client_ip(request.client.host if request.client else None, request.headers.get(commands.CLIENT_IP_HEADER))
    except ValueError as e:
        raise commands.Refused(403, commands.refusal("conflict", str(e)))
    why = await run_in_threadpool(commands.access, ip)
    if why:
        raise commands.Refused(403, commands.refusal("conflict", why))
    # Le login, revérifié à CHAQUE écriture (le cache de 5 s de la console a pu admettre une session depuis expirée ou révoquée par `passwd`).
    if await run_in_threadpool(auth_mod.level, ip, request.headers.get(SESSION_HEADER)) != "ok":
        raise commands.Refused(401, commands.refusal("conflict", "Session absente ou expirée : reconnecte-toi."))
    return ip


@app.post("/api/command")
async def command(request: Request) -> JSONResponse:
    """Le reçu de contract.ts (`Receipt`) : toujours un corps `{ok, ...}`, le statut HTTP en plus (400, 409, 501, 503 comme
    server/api/command.post.ts ; 403 pour l'accès, 413 pour la taille). Rien n'est écrit tant qu'un contrôle n'est pas passé."""
    try:
        await guard_write(request)
        body = await read_body(request)
        raw = commands.decode(body)
        kind = raw.get("kind")
        if rc_mod.is_release(kind):
            fields = await run_in_threadpool(rc_mod.dispatch, raw)
            snap = await run_in_threadpool(SOURCE.fresh)
            return respond({"ok": True, **fields, "rev": snap.rev})
        if kind == "problem":
            pid = await run_in_threadpool(commands.send_idea, *commands.parse_problem(raw))
            snap = await run_in_threadpool(SOURCE.fresh)
            return respond({"ok": True, "task": pid, "rev": snap.rev})
        if kind == "comment":
            task, items = commands.parse_comment(raw)
            pair = await run_in_threadpool(SOURCE.pair)
            await run_in_threadpool(commands.send_comments, task, items, pair.cards.get(task), pair.sessions)
            snap = await run_in_threadpool(SOURCE.fresh)
            return respond({"ok": True, "task": task, "rev": snap.rev})
        if kind == "retry":
            task = commands.parse_retry(raw)
            await run_in_threadpool(commands.send_retry, task)
            snap = await run_in_threadpool(SOURCE.fresh)
            return respond({"ok": True, "task": task, "rev": snap.rev})
        if kind == "answer":
            task, qid, option, text = commands.parse_answer(raw)
            pair = await run_in_threadpool(SOURCE.pair)
            await run_in_threadpool(commands.send_answer, task, qid, option, text, pair.cards.get(task))
            snap = await run_in_threadpool(SOURCE.fresh)
            return respond({"ok": True, "task": task, "rev": snap.rev})
        if kind == "answers":
            task, rows = commands.parse_answers(raw)
            pair = await run_in_threadpool(SOURCE.pair)
            await run_in_threadpool(commands.send_answers, task, rows, pair.cards.get(task))
            snap = await run_in_threadpool(SOURCE.fresh)
            return respond({"ok": True, "task": task, "rev": snap.rev})
        if kind == "message":
            task, text = commands.parse_message(raw)
            pair = await run_in_threadpool(SOURCE.pair)
            await run_in_threadpool(commands.send_message, task, text, pair.cards.get(task))
            snap = await run_in_threadpool(SOURCE.fresh)
            return respond({"ok": True, "task": task, "rev": snap.rev})
        if kind == "board-mode":
            mode = await run_in_threadpool(commands.send_board_mode, *commands.parse_board_mode(raw))
            snap = await run_in_threadpool(SOURCE.fresh)
            return respond({"ok": True, **mode, "rev": snap.rev})
        if kind == "board-cards":
            mode = await run_in_threadpool(commands.send_board_cards, *commands.parse_board_cards(raw))
            snap = await run_in_threadpool(SOURCE.fresh)
            return respond({"ok": True, **mode, "rev": snap.rev})
        if kind == "board-focus":
            mode = await run_in_threadpool(commands.send_board_focus, *commands.parse_board_focus(raw))
            snap = await run_in_threadpool(SOURCE.fresh)
            return respond({"ok": True, **mode, "rev": snap.rev})
        if kind not in ("verdict", "close"):
            raise commands.Refused(501, commands.refusal("unsupported", "commande non prise en charge : cette passerelle sert verdict, close, problem, comment, retry, answer, answers et message"))
        task, answer, note = commands.parse_verdict(raw) if kind == "verdict" else (commands.parse_close(raw), "close", "")
        await run_in_threadpool(commands.send_verdict, task, answer, note, commands.parse_where(raw) if kind == "verdict" else None)
        snap = await run_in_threadpool(SOURCE.fresh)
        return respond({"ok": True, "task": task, "rev": snap.rev})
    except commands.Refused as r:
        return respond(r.receipt, r.status)


@app.post("/api/presence")
async def presence(request: Request) -> Response:
    """Le battement de présence du Directeur (presence.py, SUP-4) : {route, active}, rien d'autre. 204 ; un refus est un reçu, comme
    /api/command (mêmes gardes : Origin absente, Host local, JSON, accès, session)."""
    try:
        ip = await guard_write(request)
        route, active = presence_mod.parse(await read_body(request, presence_mod.MAX_BODY, f"présence trop grande ({presence_mod.MAX_BODY} octets au plus)"))
        await run_in_threadpool(presence_mod.record, route, active, ip)
        return Response(status_code=204, headers={"cache-control": "no-store"})
    except commands.Refused as r:
        return respond(r.receipt, r.status)


@app.post("/api/supervision/message")
async def supervision_message(request: Request) -> JSONResponse:
    """Un message du Director à un superviseur (supervision.send, SUP-12) : {to, text}, déposé dans sa boîte ; personne n'est réveillé.
    {ok, to, file, at} ; un refus est un reçu, comme /api/command (mêmes gardes : Origin absente, Host local, JSON, accès, session)."""
    try:
        await guard_write(request)
        to, text = sup_mod.parse_message(await read_body(request, sup_mod.MESSAGE_BODY, f"message trop grand ({sup_mod.MESSAGE_BODY} octets au plus)"))
        return respond(await run_in_threadpool(sup_mod.send, to, text))
    except commands.Refused as r:
        return respond(r.receipt, r.status)


# ------------------------------------------------------------------ extension Voix
# Mêmes gardes que /api/command (guard_write), mêmes réponses que la v1 : `{error}` et le statut de guildery.service.voice.Refused. Le code est
# celui du service (workers, verrous, texte lisible) ; ici, le transport seul.

def voice_error(status: int, message: str) -> JSONResponse:
    return respond({"error": message}, status)


async def voice_json(request: Request, limit: int = 4000):
    """Le corps JSON d'un POST voix (objet, {} si vide), après les gardes. None s'il est illisible. Refused (reçu) sinon."""
    await guard_write(request)
    raw = await read_body(request, limit, f"requête trop grande ({limit} octets au plus)")
    try:
        return json.loads(raw or b"{}")
    except ValueError:
        return None


@app.post("/api/voice/transcribe")
async def voice_transcribe(request: Request, partial: str = "") -> Response:
    """L'enregistrement (webm/opus de MediaRecorder) en corps : `{text}` pour le brouillon, jamais envoyé de lui-même ; ?partial=1&from=<s> :
    `{segments, audio_s}` de l'enregistrement jusqu'ici (dictée en direct). Pas de Content-Type imposé : c'est de l'audio."""
    voice = voice_mod.service()
    is_partial = partial == "1"
    from_s = voice_mod.parse_from(is_partial, request.query_params.get("from", "0"))
    try:
        await guard_write(request, content_type=None)
        if from_s < 0:
            return voice_error(400, "from illisible")
        audio = await read_body(request, voice_mod.MAX_BYTES, "enregistrement trop gros (4 Mo au plus)")
        return respond(await run_in_threadpool(voice.transcribe, audio, is_partial, from_s))
    except commands.Refused as r:
        return voice_error(r.status, r.receipt["error"]["message"])
    except voice_mod.Refused as r:
        return voice_error(r.status, r.msg)


@app.post("/api/voice/warm")
async def voice_warm(request: Request) -> Response:
    """Le worker de lecture réveillé (voix {voice?}), sans l'attendre : 204 tout de suite."""
    voice = voice_mod.service()
    try:
        d = await voice_json(request)
        await run_in_threadpool(voice.warm, d.get("voice") if isinstance(d, dict) else "")
        return Response(status_code=204)
    except commands.Refused as r:
        return voice_error(r.status, r.receipt["error"]["message"])
    except voice_mod.Refused as r:
        return voice_error(r.status, r.msg)


@app.post("/api/voice/speak")
async def voice_speak(request: Request) -> Response:
    """{thread, message, voice?} ou {sample: true, voice?} : un WAV en flux, une phrase après l'autre. Le message est relu sur le disque
    de la console, jamais un texte de la page. Une lecture qui échoue après son premier morceau coupe le flux (la page le voit échouer)."""
    voice = voice_mod.service()
    try:
        d = await voice_json(request)
        voice_, sample, text = await run_in_threadpool(voice.speak_request, d, voice_mod.message_body)
        chunks = await run_in_threadpool(voice.speak, voice_, text, sample)
    except commands.Refused as r:
        return voice_error(r.status, r.receipt["error"]["message"])
    except voice_mod.Refused as r:
        return voice_error(r.status, r.msg)

    async def stream():
        # Fermer le flux (page partie, flux coupé) ferme le générateur : le worker vide ses trames restantes (Voice.speak).
        try:
            while (data := await run_in_threadpool(next, chunks, None)) is not None:
                yield data
        finally:
            await run_in_threadpool(chunks.close)
    return StreamingResponse(stream(), media_type="audio/wav", headers={"cache-control": "no-store", "x-content-type-options": "nosniff"})


@app.post("/api/voice/state")
async def voice_state(request: Request) -> Response:
    """{enabled: bool} : coupe la voix (faux) ou la rallume (vrai). Le drapeau VOICE_OFF (rien n'est désinstallé), les workers fermés ; 409 si elle
    l'est déjà ; 400 si `enabled` n'est pas un booléen ; 503 si le disque refuse le drapeau. L'état se lit sur GET /api/extensions et dans `features` (« voice »)."""
    try:
        d = await voice_json(request)
        if not isinstance(d, dict) or not isinstance(d.get("enabled"), bool):
            return voice_error(400, "enabled doit être vrai ou faux")
        await run_in_threadpool(voice_mod.turn, d["enabled"])
        await run_in_threadpool(SOURCE.fresh)   # l'annonce « voice » de /api/state suit tout de suite
        return respond({"ok": True, "enabled": d["enabled"]})
    except commands.Refused as r:
        return voice_error(r.status, r.receipt["error"]["message"])
    except voice_mod.Refused as r:
        return voice_error(r.status, r.msg)
    except OSError as e:   # le disque refuse le drapeau : rien n'a changé
        return voice_error(503, f"écriture impossible dans l'état de Guildery : {e.strerror or e}")


@app.post("/api/voice/setup")
async def voice_setup(request: Request) -> Response:
    """Lance `bin/voice setup` en arrière-plan (le venv, Whisper et les trois voix : plusieurs Go). 202 ; 409 si elle tourne déjà ou si la voix
    est installée. L'état se lit sur GET /api/extensions."""
    voice = voice_mod.service()
    try:
        await voice_json(request)
        await run_in_threadpool(voice.install)
        return respond({"ok": True}, 202)
    except commands.Refused as r:
        return voice_error(r.status, r.receipt["error"]["message"])
    except voice_mod.Refused as r:
        return voice_error(r.status, r.msg)


@app.post("/api/voice/remove")
async def voice_remove(request: Request) -> Response:
    """Désinstalle la voix : `bin/voice remove` supprime ce que l'installation a mis sous son dossier (plusieurs Go : le venv, les modèles,
    les voix). 200 {ok, removed} ; 409 pendant l'installation, une dictée ou une lecture, ou si un autre bin/voice tourne."""
    voice = voice_mod.service()
    try:
        await voice_json(request)
        out = await run_in_threadpool(voice_mod.uninstall, voice)
        return respond({"ok": True, "removed": out.get("removed", [])})
    except commands.Refused as r:
        return voice_error(r.status, r.receipt["error"]["message"])
    except voice_mod.Refused as r:
        return voice_error(r.status, r.msg)
