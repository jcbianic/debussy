"""debussy_voice: dictation. You speak into a text field of the console and the words are written in it, understood on this machine
by a local whisper (faster-whisper): the audio never leaves it.

An extension of Debussy (ADR 0056, ADR 0057); the core names none of it. Its files:

    config.py     `[extensions.voice]`: language, model, path (pure)       catalog.py   the models, pinned: commit, sizes, sha256 (pure)
    wav.py        what it asks of the audio, from the header (pure)         views.py     what its routes answer (pure)
    engine.py     `Engine`, and `FasterWhisper`: the child process          fake.py      the engine of the tests
    worker.py     the child that loads the model and transcribes            fetch.py     the job that downloads a model, checked
    service.py    `Voice`: status, transcribe, download                     gateway.py   its routes, and the limits they serve
    console/      its console layer (a Nuxt layer, ADR 0057 D9): plugins/voice.ts (the overlay and the command's act), components/DictationButton.vue
                  (the presenter), composables/useDictation.ts (the gesture to the text), utils/voiceCapture.ts (the microphone), voiceWav.ts
                  (the WAV, pure), voiceState.ts (the states and their words, pure), app.config.ts (the command), assets/voice.css

`wire` only validates the configuration: nothing is started, loaded or downloaded at start. This file imports nothing of the core, so
that the child processes (`worker`, `fetch`), which import the package, stay light."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from debussy.build import Debussy

NAME = "voice"


def wire(debussy: Debussy) -> None:
    """Called once at start: read the table `[extensions.voice]` and refuse by raising what it does not hold right (Debussy then starts
    without the extension and `debussy instance show` says why)."""
    from debussy.kernel.extension import config  # here, not above: the child processes import this package and need none of the core
    from debussy_voice.config import read

    read(config(debussy.settings.instance, NAME))
