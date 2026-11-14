"""wav: what the extension asks of the audio it is sent, read from its header alone (pure): RIFF/WAVE, PCM, 16 kHz, mono, 16 bits.

`check(body)` returns the length in seconds or raises `INVALID`: FORMAT (not that format) or TOO_LONG (more than `MAX_SECONDS`)."""

from __future__ import annotations

import struct

from debussy.kernel.errors import invalid

RATE = 16000
MAX_SECONDS = 120
MAX_BYTES = MAX_SECONDS * RATE * 2 + 4096  # the samples of the longest dictation, and room for a header with a few chunks


def check(body: bytes) -> float:
    """The duration of `body` if it is a 16 kHz mono 16-bit PCM WAV of at most `MAX_SECONDS`."""
    fmt, data = _chunks(body)
    if fmt is None or data is None or len(fmt) < 16:
        raise invalid("FORMAT", "l'audio doit être un WAV (PCM 16 bits, 16 kHz, mono)")
    tag, channels, rate, _, _, bits = struct.unpack("<HHIIHH", fmt[:16])
    if (tag, channels, rate, bits) != (1, 1, RATE, 16):
        raise invalid("FORMAT", "l'audio doit être un WAV PCM 16 bits, 16 kHz, mono")
    seconds = data / (RATE * 2)
    if seconds > MAX_SECONDS:
        raise invalid("TOO_LONG", f"l'audio dure plus de {MAX_SECONDS} secondes")
    return seconds


def _chunks(body: bytes) -> tuple[bytes | None, int | None]:
    """The `fmt ` chunk and the size of the `data` one, as the chunks say (the data's size is cut to what the body holds)."""
    if body[:4] != b"RIFF" or body[8:12] != b"WAVE":
        return None, None
    fmt, at = None, 12
    while at + 8 <= len(body):
        name, size = body[at : at + 4], struct.unpack("<I", body[at + 4 : at + 8])[0]
        if name == b"data":
            return fmt, min(size, len(body) - at - 8)
        if name == b"fmt ":
            fmt = body[at + 8 : at + 8 + size]
        at += 8 + size + size % 2
    return fmt, None


def silence(seconds: float) -> bytes:
    """A valid WAV of `seconds` of silence (for tests and checks)."""
    data = b"\0\0" * int(RATE * seconds)
    head = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(data), b"WAVE", b"fmt ", 16, 1, 1, RATE, RATE * 2, 2, 16, b"data", len(data))
    return head + data
