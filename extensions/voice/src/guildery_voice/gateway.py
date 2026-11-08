"""L'extension Voix (core/etc/modules.json, id `voix`) servie par la passerelle : dictée et lecture à voix haute.

Le chargeur de la passerelle (guildery_gateway.plugins) importe ce module et appelle `register(ctx)` ; le cœur n'en sait rien. Tout le code est
`guildery_voice.service` (workers Whisper et Piper, verrous, texte lisible, lexique) : ici le transport seul (mêmes gardes que /api/command,
mêmes réponses que la v1 : `{error}` et le statut de `Refused`). Le service est celui de l'état lu : voix par défaut de la conf, lexique de
l'instance, événements voice.* dans son journal. Rien d'un enregistrement ni de son texte n'est gardé ni journalisé.
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from starlette.concurrency import run_in_threadpool

from guildery_gateway.plugins import Ctx, Plugin
from guildery_voice.service import MAX_BYTES, Cut, Refused, Voice, parse_from  # noqa: F401  (Refused et Cut : ce que les routes attrapent)
from guildery_voice.service import turn as _turn
from guildery_voice.service import uninstall

FLAG = "VOICE_OFF"
_lock = threading.Lock()
_voice: Voice | None = None
_ctx: Ctx | None = None


def ctx() -> Ctx:
    if _ctx is None:
        raise RuntimeError("guildery_voice.gateway: register(ctx) n'a pas été appelé")
    return _ctx


def voice_bin() -> Path:
    return ctx().code_root / "bin/voice"


def present() -> bool:
    """bin/voice est dans le code lu : la page Extensions offre d'installer, de couper et de rallumer la voix. Installée ou non
    (`bin/voice setup`), c'est le premier appel qui le dit (503, « pas installé ») : la console n'a pas à le deviner."""
    return voice_bin().is_file()


def available() -> bool:
    """Annoncée dans `Snapshot.features` (« voice ») : bin/voice est là ET la voix n'est pas coupée (VOICE_OFF). Coupée, la console
    masque le micro et la lecture ; `present()` garde pourtant « Rallumer » et « Installer » offerts."""
    return present() and not ctx().switches(ctx().state_home()).on(FLAG)


def turn(enabled: bool) -> None:
    """Coupe (`enabled` faux) ou rallume la voix : le drapeau VOICE_OFF, les workers fermés, voice.off / voice.on au journal.
    Refused 409 si elle l'est déjà."""
    _turn(service(), ctx().switches(ctx().state_home()), enabled)


def service() -> Voice:
    """Le service voix de ce processus, un seul : ses workers résidents et ses verrous (le GPU n'en sert qu'un) vivent avec lui."""
    global _voice
    with _lock:
        if _voice is None:
            c = ctx()
            _voice = Voice.open(c.code_root, c.state_home(), log=c.ledger.for_tree(c.code_root, {**os.environ, "GUILDERY_HOME": str(c.state_home())}).record)
        return _voice


def message_body(thread: str, name: str) -> str | None:
    """Le texte d'un message de Guildery (fichier `name` de la conversation `thread`) tel que la console l'a sur disque, jamais un
    texte venu de la page ; None si ce n'est pas un message de Guildery."""
    m = next((m for m in ctx().talk().messages() if m.thread == thread and m.file == name and m.who == "guildery"), None)
    return m.body if m else None


def voice_error(status: int, message: str) -> JSONResponse:
    return ctx().respond({"error": message}, status)


async def voice_json(request: Request, limit: int = 4000):
    """Le corps JSON d'un POST voix (objet, {} si vide), après les gardes. None s'il est illisible. Refused (reçu) sinon."""
    await ctx().guard_write(request)
    raw = await ctx().read_body(request, limit, f"requête trop grande ({limit} octets au plus)")
    try:
        return json.loads(raw or b"{}")
    except ValueError:
        return None


router = APIRouter()


@router.post("/api/voice/transcribe")
async def voice_transcribe(request: Request, partial: str = "") -> Response:
    """L'enregistrement (webm/opus de MediaRecorder) en corps : `{text}` pour le brouillon, jamais envoyé de lui-même ; ?partial=1&from=<s> :
    `{segments, audio_s}` de l'enregistrement jusqu'ici (dictée en direct). Pas de Content-Type imposé : c'est de l'audio."""
    c = ctx()
    voice = service()
    is_partial = partial == "1"
    from_s = parse_from(is_partial, request.query_params.get("from", "0"))
    try:
        await c.guard_write(request, content_type=None)
        if from_s < 0:
            return voice_error(400, "from illisible")
        audio = await c.read_body(request, MAX_BYTES, "enregistrement trop gros (4 Mo au plus)")
        return c.respond(await run_in_threadpool(voice.transcribe, audio, is_partial, from_s))
    except c.refused as r:
        return voice_error(r.status, r.receipt["error"]["message"])
    except Refused as r:
        return voice_error(r.status, r.msg)


@router.post("/api/voice/warm")
async def voice_warm(request: Request) -> Response:
    """Le worker de lecture réveillé (voix {voice?}), sans l'attendre : 204 tout de suite."""
    voice = service()
    try:
        d = await voice_json(request)
        await run_in_threadpool(voice.warm, d.get("voice") if isinstance(d, dict) else "")
        return Response(status_code=204)
    except ctx().refused as r:
        return voice_error(r.status, r.receipt["error"]["message"])
    except Refused as r:
        return voice_error(r.status, r.msg)


@router.post("/api/voice/speak")
async def voice_speak(request: Request) -> Response:
    """{thread, message, voice?} ou {sample: true, voice?} : un WAV en flux, une phrase après l'autre. Le message est relu sur le disque
    de la console, jamais un texte de la page. Une lecture qui échoue après son premier morceau coupe le flux (la page le voit échouer)."""
    voice = service()
    try:
        d = await voice_json(request)
        voice_, sample, text = await run_in_threadpool(voice.speak_request, d, message_body)
        chunks = await run_in_threadpool(voice.speak, voice_, text, sample)
    except ctx().refused as r:
        return voice_error(r.status, r.receipt["error"]["message"])
    except Refused as r:
        return voice_error(r.status, r.msg)

    async def stream():
        # Fermer le flux (page partie, flux coupé) ferme le générateur : le worker vide ses trames restantes (Voice.speak).
        try:
            while (data := await run_in_threadpool(next, chunks, None)) is not None:
                yield data
        finally:
            await run_in_threadpool(chunks.close)
    return StreamingResponse(stream(), media_type="audio/wav", headers={"cache-control": "no-store", "x-content-type-options": "nosniff"})


@router.post("/api/voice/state")
async def voice_state(request: Request) -> Response:
    """{enabled: bool} : coupe la voix (faux) ou la rallume (vrai). Le drapeau VOICE_OFF (rien n'est désinstallé), les workers fermés ; 409 si elle
    l'est déjà ; 400 si `enabled` n'est pas un booléen ; 503 si le disque refuse le drapeau. L'état se lit sur GET /api/extensions et dans `features` (« voice »)."""
    c = ctx()
    try:
        d = await voice_json(request)
        if not isinstance(d, dict) or not isinstance(d.get("enabled"), bool):
            return voice_error(400, "enabled doit être vrai ou faux")
        await run_in_threadpool(turn, d["enabled"])
        await run_in_threadpool(c.refresh)   # l'annonce « voice » de /api/state suit tout de suite
        return c.respond({"ok": True, "enabled": d["enabled"]})
    except c.refused as r:
        return voice_error(r.status, r.receipt["error"]["message"])
    except Refused as r:
        return voice_error(r.status, r.msg)
    except OSError as e:   # le disque refuse le drapeau : rien n'a changé
        return voice_error(503, f"écriture impossible dans l'état de Guildery : {e.strerror or e}")


@router.post("/api/voice/setup")
async def voice_setup(request: Request) -> Response:
    """Lance `bin/voice setup` en arrière-plan (le venv, Whisper et les trois voix : plusieurs Go). 202 ; 409 si elle tourne déjà ou si la voix
    est installée. L'état se lit sur GET /api/extensions."""
    voice = service()
    try:
        await voice_json(request)
        await run_in_threadpool(voice.install)
        return ctx().respond({"ok": True}, 202)
    except ctx().refused as r:
        return voice_error(r.status, r.receipt["error"]["message"])
    except Refused as r:
        return voice_error(r.status, r.msg)


@router.post("/api/voice/remove")
async def voice_remove(request: Request) -> Response:
    """Désinstalle la voix : `bin/voice remove` supprime ce que l'installation a mis sous son dossier (plusieurs Go : le venv, les modèles,
    les voix). 200 {ok, removed} ; 409 pendant l'installation, une dictée ou une lecture, ou si un autre bin/voice tourne."""
    voice = service()
    try:
        await voice_json(request)
        out = await run_in_threadpool(uninstall, voice)
        return ctx().respond({"ok": True, "removed": out.get("removed", [])})
    except ctx().refused as r:
        return voice_error(r.status, r.receipt["error"]["message"])
    except Refused as r:
        return voice_error(r.status, r.msg)


def commands() -> list[str]:
    return ["voice-setup", "voice-state", "voice-remove"] if present() else []


def register(c: Ctx) -> Plugin:
    global _ctx
    _ctx = c
    return Plugin(id="voix", router=router, features=lambda: ["voice"] if available() else [], view=lambda: service().status(), key="voice", commands=commands)
