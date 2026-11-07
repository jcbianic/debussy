"""voice: the Voix extension (core/etc/modules.json, id `voix`): dictation (Whisper) and read-aloud (Piper), with no HTTP in it.
Each console only does the transport.

  parse_from(partial, raw)          (module) the `from` of a partial pass: seconds into the recording, -1 when unreadable or out of range
  transcribe(audio, partial, from_s) {text}, or {segments, audio_s} for a partial pass; raises Refused
  speak_request(d, message_body)    (voice, sample, text) of a reading request; raises Refused
  speak(voice, text, sample)        an iterator of WAV chunks: Refused before the first one, Cut after it
  warm(voice)                       the read-aloud worker woken, never waited for; raises Refused (unknown voice)
  status()                          what is installed and the install's state (`bin/voice status`, the setup run)
  install()                         `bin/voice setup` started in the background; raises Refused (already running, or installed)
  close()                           the workers stopped
  turn(voice, switches, on)         (module) the voice cut (VOICE_OFF written, the workers closed) or turned back on; raises Refused 409
                                    when it already is. While it is cut, transcribe, warm, speak_request and speak refuse 409
  uninstall(voice)                  (module) the workers stopped, then `bin/voice remove` (several GB gone); refuses 409 while an install,
                                    a dictation or a reading runs, or when another bin/voice process does; returns {dir, removed}

`bin/voice` does the work (setup, Whisper, Piper); `repository.voice` keeps its two resident workers; this holds the locks that make
it one at a time (the GPU's), the one-shot fallbacks, the events and the status each failure answers. Nothing of an audio or of its
text is logged: voice.transcribe and voice.speak hold lengths and times.

Dictation (proposals 2026-10-03-d52, 2026-10-04-d6): the audio in a temp file in memory (/dev/shm) deleted in a finally; the worker keeps
Whisper loaded, started at the first dictation, gone after 10 min without one; a partial pass is a quick one on the recording so far.
Read-aloud (proposals 2026-10-03-d53, 2026-10-04-d10): the text is a Guildery message as the console has it on disk (never a text from
the page), its markdown removed, the audio streamed as Piper finishes each sentence and held in memory only."""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Callable, Iterator, Mapping

from guildery.domain.speakable import lexicon_of, speakable
from guildery.repository import command
from guildery.repository.settings import Settings
from guildery.repository.voice import DictationWorker, ReadingWorker, SetupRun, SpeakProcess, wav_header
from guildery.service.switches import Already, Switches

MAX_BYTES, TIMEOUT = 4 * 1024 * 1024, 60   # 3 min of audio at most: bin/voice refuses longer (code 4)
PARTIAL_TIMEOUT = 20   # s for a partial pass (beam 1: 0.1 to 1 s once loaded); its loading has TIMEOUT
FROM_MAX = 300         # s: past any recording (3 min)
VOICES = ("fr_FR-siwis-medium", "fr_FR-upmc-medium", "fr_FR-tom-medium")   # bin/voice VOICES
SAMPLE = "Bonjour, je suis la voix de la Guildery. Voici le point de la journée."   # a voice's sample (the page's choice)
SPEAK_TIMEOUT = 300    # s; 1 528 characters took 1.6 s on the GPU, 8 to 21 s on the CPU (runtime.md)
SPEAK_LOAD_TIMEOUT = 60   # s to a reading's first sentence by the worker, loading included; else the one-shot process
OFF_TEXT = "la voix est coupée"   # the 409 of every voice route while VOICE_OFF holds


def parse_from(partial: bool, raw: str) -> float:
    """The `from` of a partial pass: seconds into the recording, -1 when unreadable or out of range (0 when it is not a partial pass)."""
    try:
        from_s = float(raw) if partial else 0.0
    except ValueError:
        return -1.0
    return from_s if 0 <= from_s <= FROM_MAX else -1.0


class Refused(Exception):
    """A request turned down, or failed before any answer: its HTTP status and the message the page shows."""

    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status, self.msg = status, msg


class Cut(Exception):
    """A reading that failed after its first chunk: the stream is cut, not closed (the page sees it fail)."""


class Voice:
    def __init__(self, binary: Path | str, lexicon: Path | str, *, tts: str = VOICES[0], device: str = "cuda",
                 log: Callable[..., None] = lambda kind, **data: None, retry_s: float = 60, setup_log: Path | str | None = None,
                 off: Callable[[], bool] = lambda: False):
        self._bin, self._lexicon, self._log, self._off = Path(binary), Path(lexicon), log, off
        self._setup = SetupRun(self._bin, setup_log or Path(tempfile.gettempdir()) / "voice-setup.log")
        self.tts = tts if tts in VOICES else VOICES[0]   # the read-aloud's default voice (guildery.conf), the page's choice over it
        self._device = device if device in ("cuda", "cpu") else "cuda"
        self._tmp = "/dev/shm" if os.path.isdir("/dev/shm") else None
        self._dictation, self._reader = DictationWorker(self._bin, retry_s), ReadingWorker(self._bin, self._device, retry_s)
        self._dictating, self._reading = threading.Lock(), threading.Lock()
        self._partials: list[tuple[float, float, object]] = []   # (when, secs, code) of each partial pass since the last final

    @classmethod
    def open(cls, home: Path | str, state: Path | str | None = None, environ: Mapping[str, str] | None = None,
             log: Callable[..., None] = lambda kind, **data: None) -> "Voice":
        """The extension on the real files: `bin/voice` of the code tree `home`, the lexicon and the voices of the state read
        (`state`, default GUILDERY_HOME of guildery.conf, else `home`)."""
        settings = Settings.load(Path(home), dict(os.environ if environ is None else environ))
        state = Path(state or settings.get("GUILDERY_HOME") or home)
        return cls(Path(home) / "bin/voice", state / "extensions/voice/voice-lexicon.tsv", tts=settings.get("VOICE_TTS"),
                   device=settings.get("VOICE_TTS_DEVICE"), log=log, setup_log=state / "runtime/logs/voice-setup.log",
                   off=lambda: Switches(state).on("VOICE_OFF"))

    def close(self) -> None:
        self._dictation.stop()
        self._reader.stop()

    def _guard(self) -> None:
        """VOICE_OFF holds: nothing of the voice starts, bin/voice is not launched."""
        if self._off():
            raise Refused(409, OFF_TEXT)

    # -------------------------------------------------------------------- install

    def status(self) -> dict:
        """{dir, dictation, reading, gpu, setup: {state, tail}}. dictation / reading: set up (`bin/voice status`; both false when it
        cannot answer, with `error`); gpu: why the GPU cannot take a job now, or ""; setup.state: idle (never run) | running | done |
        failed, tail the last lines of its output."""
        r = command.run([str(self._bin), "status"], timeout=15)
        try:
            out = json.loads(r.out)
        except ValueError:
            out = {"dir": "", "dictation": False, "reading": False, "gpu": "", "error": (r.err.strip().splitlines() or ["bin/voice ne répond pas"])[-1]}
        tail = self._setup.tail()
        ended = next((x for x in reversed(tail) if x.startswith("voice-setup: exit ")), "")
        state = "running" if self._setup.running() else "idle" if not tail else "done" if ended.endswith(" 0") else "failed"
        return {**out, "setup": {"state": state, "tail": tail}}

    def install(self) -> None:
        """`bin/voice setup` started in the background (the venv, Whisper, the three voices: several GB). Never twice at once, and not
        when both are set up already."""
        s = self.status()
        if s["setup"]["state"] == "running":
            raise Refused(409, "l'installation est déjà en cours")
        if s["dictation"] and s["reading"]:
            raise Refused(409, "la voix est déjà installée")
        if not self._setup.start():
            raise Refused(503, "bin/voice ne démarre pas")

    # ------------------------------------------------------------------ dictation

    def transcribe(self, audio: bytes, partial: bool, from_s: float) -> dict:
        """The recording (webm/opus from MediaRecorder) as text, for the draft, never sent on its own: {text}, by the resident worker
        (beam 5), else by the one-shot bin/voice transcribe. partial: a quick pass (beam 1, worker only) on the recording so far,
        after from_s: {segments: [{start, end, text}], audio_s}. One voice.transcribe per dictation, at its final: length, time,
        exit code, whether the worker served it, and its partial passes' count, median and slowest times and failure codes."""
        self._guard()
        if not audio:
            raise Refused(400, "enregistrement vide")
        if not self._dictating.acquire(blocking=False):
            raise Refused(429, "une transcription est déjà en cours : réessaie dans un instant")
        t0, tmp, code, out, res, worker, passes = time.monotonic(), None, None, None, {}, True, []
        try:
            try:
                fd, tmp = tempfile.mkstemp(prefix="voice-", dir=self._tmp)   # 0600
                with os.fdopen(fd, "wb") as f:
                    f.write(audio)
                del audio
                r = self._dictation.ask({"path": tmp, "from_s": from_s, "final": not partial}, PARTIAL_TIMEOUT if partial else TIMEOUT)
                if r is not None:
                    code, res = r.get("code", 0), r
                elif partial:
                    code = "worker"
                else:   # the worker failed: the one-shot process, as before it
                    worker = False
                    out = command.run([str(self._bin), "transcribe", "--json", tmp], timeout=TIMEOUT)
                    code = {124: "timeout", 127: "oserror"}.get(out.code, out.code)
            except OSError:   # /dev/shm full
                code = "oserror"
        finally:
            if tmp:
                Path(tmp).unlink(missing_ok=True)
            secs = round(time.monotonic() - t0, 2)
            if partial:
                self._partials.append((time.monotonic(), secs, code))
            else:   # this dictation's passes (an abandoned one's are older than a recording)
                passes = [(s, c) for at, s, c in self._partials if at > t0 - 300]
                self._partials.clear()
            self._dictating.release()
        if not worker and code == 0:
            try:
                res = json.loads(out.out)
            except ValueError:
                code = "badoutput"
        if partial and code == 0:
            return {"segments": res.get("segments", []), "audio_s": res.get("audio_s")}
        if not partial:
            times = sorted(s for s, _ in passes)
            self._log("voice.transcribe", audio_s=res.get("audio_s"), secs=secs, code=code, worker=worker,
                      partials=len(passes), partial_p50_s=times[(len(times) - 1) // 2] if times else None,
                      partial_max_s=times[-1] if times else None,
                      partial_codes=dict(Counter(str(c) for _, c in passes if c != 0)) or None)
        if code == 0:
            return {"text": " ".join(s["text"] for s in res.get("segments", [])).strip() if worker else res.get("text", "")}
        why = res.get("error", "") if worker else \
            (out.err.strip().splitlines() or [""])[-1].removeprefix("voice: ")[:300] if out else ""
        if code == "worker":
            why = "dictée en direct indisponible" + (f" : {w}" if (w := self._dictation.why()) else "")
        status, why = {2: (503, why), 3: (503, why), 4: (413, why), "worker": (503, why),
                       "timeout": (504, f"transcription trop longue (plus de {TIMEOUT} s)")}.get(code, (500, why or "transcription impossible"))
        raise Refused(status, why or "transcription impossible")

    # ----------------------------------------------------------------- read-aloud

    def warm(self, voice: str | None) -> None:
        """The page at the Director's first sign of activity (proposal 2026-10-04-d10): the read-aloud worker started, or told to load
        this voice, never waited for. A reading under way: the worker is up already. Not set up: it exits 2 and is not tried again
        for a minute."""
        self._guard()
        voice = str(voice or self.tts)
        if voice not in VOICES:
            raise Refused(400, f"voix inconnue : {voice}")
        if self._reading.acquire(blocking=False):
            try:
                self._reader.warm(voice)
            finally:
                self._reading.release()

    def speak_request(self, d, message_body: Callable[[str, str], str | None]) -> tuple[str, bool, str]:
        """{thread, message, voice?}: the Guildery's message `message` (its file name) of conversation `thread`, read from the console's
        files (message_body(thread, file): its markdown, None when it is not a message of the Guildery); {sample: true, voice?}: SAMPLE.
        Returns (voice, sample, the text to read)."""
        self._guard()
        if not isinstance(d, dict):
            raise Refused(400, "requête illisible")
        voice, sample = str(d.get("voice") or self.tts), bool(d.get("sample"))
        if voice not in VOICES:
            raise Refused(400, f"voix inconnue : {voice}")
        if sample:
            return voice, True, SAMPLE
        body = message_body(str(d.get("thread") or ""), str(d.get("message") or ""))
        if body is None:
            raise Refused(404, "message introuvable")
        text = self._speakable(body)
        if not text:
            raise Refused(400, "rien à lire dans ce message")
        return voice, False, text

    def _speakable(self, md: str) -> str:
        """A message as it is read aloud, the lexicon read at each reading (a new pronunciation needs no restart)."""
        try:
            lexicon = lexicon_of(self._lexicon.read_text())
        except OSError:
            lexicon = {}
        return speakable(md, lexicon)

    def speak(self, voice: str, text: str, sample: bool = False) -> Iterator[bytes]:
        """A reading, as the iterator of the WAV's chunks (the header, then each sentence as it is ready): the resident worker's, else
        the one-shot bin/voice speak. Refused before the first chunk: nothing was sent, the page can show the error. Cut after it: the
        stream failed midway. Closing the iterator is the page stopping: the worker's remaining frames are read and dropped up to the
        last (synthesis takes < 3 s on the GPU), so it stays in step; past SPEAK_TIMEOUT it is killed. voice.speak records lengths,
        device, times and `worker`, no content."""
        gen = self._read(voice, text, sample)
        first = next(gen)   # Refused, or the audio's start

        def chunks():
            try:
                yield first
                yield from gen
            finally:
                gen.close()
        return chunks()

    def _read(self, voice: str, text: str, sample: bool) -> Iterator[bytes]:
        self._guard()
        if not self._reading.acquire(timeout=5):   # the previous reading ends when its page stops reading
            raise Refused(429, "une lecture est déjà en cours : réessaie dans un instant")
        t0, proc, code, ttfb, errs, st, worker, ok = time.monotonic(), None, None, None, [], {}, False, False
        try:
            head = self._reader.ask({"voice": voice, "text": text}, SPEAK_LOAD_TIMEOUT)
            if head:
                worker, ttfb, deadline = True, time.monotonic() - t0, t0 + SPEAK_TIMEOUT
                data = wav_header(head["rate"])
                while data:
                    if code is None:
                        try:
                            yield data
                        except GeneratorExit:   # the page stopped listening: the rest is drained
                            code = "stopped"
                    data = self._reader.frame(deadline)
                st = self._reader.line(deadline) if data == b"" else None
                if not isinstance(st, dict):   # cut short, or past SPEAK_TIMEOUT
                    self._reader.stop(failed=True)
                    code, st = code or ("timeout" if time.monotonic() >= deadline else "worker"), {}
                elif "error" in st:   # the synthesis failed midway: a cut stream
                    code = code or st.get("code", 1)
                else:
                    code = code or 0
                    ok = code == 0
            else:
                proc = SpeakProcess([str(self._bin), "speak", "--voice", voice, "--device", self._device, "--format", "wav", "--stats"],
                                    SPEAK_TIMEOUT)
                if not proc.start(text):
                    code, proc = "oserror", None
                else:
                    data = proc.read()
                    if data:
                        ttfb = time.monotonic() - t0
                        try:
                            while data:
                                yield data
                                data = proc.read()
                        except GeneratorExit:   # the page stopped listening
                            code = "stopped"
                    end, errs = proc.end()
                    code = code or end
                    ok = ttfb is not None and code == 0
        finally:
            if proc:
                proc.end()
            self._reading.release()
        try:   # the worker's stats line; bin/voice --stats: its last stderr line
            st = st if worker else json.loads(next((x for x in reversed(errs) if x.startswith("{")), "{}"))
        except ValueError:
            st = {}
        why = next((x.removeprefix("voice: ")[:300] for x in reversed(errs) if x.startswith("voice: ")), "")
        self._log("voice.speak", voice=voice, sample=sample, chars=len(text), device=st.get("device"),
                  fallback=st.get("fallback") if worker else any(x.endswith("synthèse sur CPU") for x in errs),
                  load_s=st.get("load_s"), first_s=st.get("first_s"), total_s=st.get("total_s"),
                  audio_s=st.get("audio_s"), ttfb_s=round(ttfb, 2) if ttfb else None,
                  secs=round(time.monotonic() - t0, 2), code=code, worker=worker)
        if ttfb is None:   # nothing sent yet: an error the page can show
            raise Refused({2: 503, "timeout": 504}.get(code, 500),
                          f"lecture trop longue (plus de {SPEAK_TIMEOUT} s)" if code == "timeout" else why or "lecture impossible")
        if not ok and code != "stopped":
            raise Cut(code)


def turn(voice: Voice, switches: Switches, on: bool) -> None:
    """The Director cuts the voice (`on` False) or turns it back on: VOICE_OFF is written or removed, a cut closes the workers (they would
    hold Whisper and Piper in memory for nothing), and voice.off / voice.on is journaled. Refused 409 with the switches' sentence when
    the voice already is as asked. Nothing installed is touched."""
    try:
        switches.turn("voice", on)
    except Already as e:
        raise Refused(409, str(e)) from None
    if not on:
        voice.close()
    voice._log("voice.on" if on else "voice.off")


REMOVE_TIMEOUT = 600   # s: deleting several GB of venv and models


def uninstall(voice: Voice) -> dict:
    """The voice removed from the disk: the workers stopped, then `bin/voice remove` (only what setup put under its folder). Refused 409
    while an install, a dictation or a reading runs (those locks are held until it is done), and with bin/voice's own line when another
    bin/voice process runs (exit 5). voice.remove journals the folder and the sub-folders removed, nothing of their content."""
    if voice._setup.running():
        raise Refused(409, "l'installation est en cours")
    held = [lock for lock in (voice._dictating, voice._reading) if lock.acquire(blocking=False)]
    try:
        if len(held) < 2:
            raise Refused(409, "une dictée ou une lecture est en cours")
        voice.close()
        r = command.run([str(voice._bin), "remove"], timeout=REMOVE_TIMEOUT)
        why = (r.err.strip().splitlines() or [""])[-1].removeprefix("voice: ")[:300]
        if r.code == 5:
            raise Refused(409, why or "un autre processus bin/voice tourne")
        try:
            out = json.loads(r.out) if r.code == 0 else None
        except ValueError:
            out = None
        if not isinstance(out, dict):
            raise Refused(503 if r.code == 127 else 504 if r.code == 124 else 500, why or "désinstallation impossible")
    finally:
        for lock in held:
            lock.release()
    voice._log("voice.remove", dir=out.get("dir"), removed=out.get("removed", []))
    return out
