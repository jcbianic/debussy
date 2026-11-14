"""worker: the child that transcribes one WAV, `python -m debussy_voice.worker <model folder> <wav> <language>`, and prints one JSON line:
`{"text": …}`, or `{"error": <class name>}` and exit code 1. It owns the heavy imports (faster-whisper, numpy), so the gateway has none.

The WAV is read here (the gateway checked its format) and handed over as samples: faster-whisper's own decoding needs PyAV, which
breaks with its latest releases and is not needed for 16 kHz PCM. It exits by itself when its parent is gone."""

from __future__ import annotations

import json
import os
import sys
import threading
import time
import wave


def _watch_parent() -> None:
    parent = os.getppid()
    while os.getppid() == parent:
        time.sleep(1)
    os._exit(1)  # the gateway is gone: nothing is waiting for the answer


def main(argv: list[str]) -> int:
    folder, path, language = argv
    threading.Thread(target=_watch_parent, daemon=True).start()
    try:
        import numpy as np
        from faster_whisper import WhisperModel

        with wave.open(path) as wav:
            samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
        model = WhisperModel(folder, device="cpu", compute_type="int8", cpu_threads=min(4, os.cpu_count() or 1))
        segments, _ = model.transcribe(samples, language=None if language == "auto" else language, beam_size=1)
        text = "".join(segment.text for segment in segments).strip()
    except Exception as error:
        print(json.dumps({"error": type(error).__name__}))
        return 1
    print(json.dumps({"text": text}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
