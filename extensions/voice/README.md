# Voice

## Intent: why does it exist?
The Director is at the console and does not want to type: they press a key or a button in a text field, speak, and the words are
written in the field, as if typed. Nothing is sent: the Director reads, corrects and validates as always.

## What it spares
The time and the hands that typing a long message to a session takes, and the cost of leaving the thread of a thought to write it.

## What it asks of the core
Only what ADR 0057 gave it: a table `[extensions.voice]`, a route (`debussy.gateway`), its limits in `/limits`, a console layer
(`debussy.console`) and the settings (the runtime); the queue too, once a job fetches its model (the next slice). Nothing is missing for this slice. Known
gap: no hook at the gateway's stop (the engine's child processes end by themselves, ADR 0058 D2).

## What it must never do
Send the audio anywhere: it is understood on this machine by a local whisper (faster-whisper), kept in a private file only while the
engine reads it, never logged, nor its text. Download a model or open the microphone without the Director's gesture. Touch the core:
all of its code is in this folder.

## Off and removed
Off (`enabled = false`) or not declared: no route, no limit, no process, no microphone. Removed: the models it fetched stay in
`<runtime>/extensions/voice/models`, which the Director may delete; nothing else is left.

## Not yet decided
- A resident engine (a worker kept between dictations) if the latency of a process per dictation is too slow on the Director's machine (ADR 0058 D2).
- The dictation's client in the console (the next slice): microphone, WAV encoding, button, command.
- Reading the answers aloud: another card.

## The code

    pyproject.toml        the package's, its entry points (`debussy.extensions`, `debussy.gateway`) and its dependency on faster-whisper
    debussy_voice/        the package; its docstring names each file
    tests/                its tests: a fake engine, stand-ins for faster-whisper in a real child process, no model, no network

`uv run pytest` of the core runs them. The real engine is exercised by hand (a model is some hundreds of MB): ADR 0058 records what
was measured.
