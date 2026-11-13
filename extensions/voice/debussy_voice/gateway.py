"""gateway: the extension's routes, the module that speaks HTTP (found by the entry point `debussy.gateway`, ADR 0056 D8).

GET  /voice/status               {state: ready | no-engine | no-model, language, model}: read when asked, never polled
POST /voice/transcriptions       the body is the audio, raw `audio/wav` (16 kHz mono 16-bit PCM, no base64): {text, language, duration_s};
                                 422 TOO_BIG before a byte is read when `Content-Length` says so, 422 FORMAT / TOO_LONG, 404 ENGINE /
                                 MODEL, 409 BUSY / TIMEOUT / ENGINE_FAILED
POST /voice/model                fetch the model as a job of the queue: {job, model}; 409 MODEL_PRESENT / DOWNLOADING / MODEL_PATH

LIMITS (`audio_bytes`, `audio_seconds`) is what `GET /limits` serves the console under `extensions.voice`."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool

from debussy.build import Debussy
from debussy.kernel.errors import invalid
from debussy_voice import wav
from debussy_voice.engine import FasterWhisper
from debussy_voice.service import Engines, Voice
from debussy_voice.views import Download, Status, Transcription

LIMITS = {"audio_bytes": wav.MAX_BYTES, "audio_seconds": wav.MAX_SECONDS}
TOO_BIG = f"l'audio dépasse {wav.MAX_BYTES // 1000} ko"


def router(bricks: Callable[[], Debussy], engines: Engines = FasterWhisper) -> APIRouter:
    r = APIRouter(prefix="/voice", tags=["voice"])
    voice = Voice(lambda: bricks().settings, lambda: bricks().queue, engines)

    @r.get("/status", response_model=Status)
    def status() -> Status:
        return voice.status()

    @r.post("/transcriptions", response_model=Transcription)
    async def transcriptions(request: Request) -> Transcription:
        if int(request.headers.get("content-length") or 0) > wav.MAX_BYTES:
            raise invalid("TOO_BIG", TOO_BIG)
        body = bytearray()
        async for chunk in request.stream():
            body += chunk
            if len(body) > wav.MAX_BYTES:  # no Content-Length (chunked), or a lying one
                raise invalid("TOO_BIG", TOO_BIG)
        return await run_in_threadpool(voice.transcribe, bytes(body))

    @r.post("/model", response_model=Download)
    def model() -> Download:
        return voice.download()

    return r
