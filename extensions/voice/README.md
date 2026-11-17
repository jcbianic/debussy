# Voice

## Intent: why does it exist?
The Director is at the console and does not want to type: they press a key or a button in a text field, speak, and the words are
written in the field, as if typed. Nothing is sent: the Director reads, corrects and validates as always.

## What it spares
The time and the hands that typing a long message to a session takes, and the cost of leaving the thread of a thought to write it.

## What it asks of the core
Only what ADR 0057 gave it: a table `[extensions.voice]`, a route (`debussy.gateway`), its limits in `/limits`, a console layer
(`debussy.console`), the queue (a job fetches its model) and the settings (the runtime). Nothing is missing for this slice. Known
gap: no hook at the gateway's stop (the engine's child processes end by themselves, ADR 0058 D2).

## What it must never do
Send the audio anywhere **with the `local` engine**: it is understood on this machine by a local whisper (faster-whisper), kept in a private file only while the
engine reads it, never logged, nor its text. Download a model or open the microphone without the Director's gesture. Touch the core:
all of its code is in this folder.

## Off and removed
Off (`enabled = false`) or not declared: no route, no limit, no process, no microphone. Removed: the models it fetched stay in
`<runtime>/extensions/voice/models`, which the Director may delete; nothing else is left.

## Engines
`engine = "local"` (the default) is the whisper above, installed with `debussy-voice[local]`. `engine = "browser"` is the browser's own recognition
(Chrome, Edge): nothing to install, but the browser sends the audio to its vendor, which is the Director's explicit choice. There is never a
silent fall back from one to the other (ADR 0058, amendment D14, D15).

## Not yet decided
- A resident engine (a worker kept between dictations) if the latency of a process per dictation is too slow on the Director's machine (ADR 0058 D2).
- Default keys for `voice.dictate`: none until some are tried on the Director's Chrome and Edge, and an AZERTY keyboard (ADR 0058 D12).
- Reading the answers aloud: another card.

## The code

    pyproject.toml        the package's, its entry points (`debussy.extensions`, `debussy.gateway`) and its optional dependency on faster-whisper (the `local` extra)
    debussy_voice/        the package; its docstring names each file
    debussy_voice/console/   its console layer (`debussy.console`): the microphone near the active field, the command `voice.dictate`
    e2e/                  the e2e of the dictation (a fake microphone and stand-ins of faster-whisper and numpy), run by the console's `pnpm e2e`
    tests/                its tests: a fake engine, stand-ins for faster-whisper in a real child process, no model, no network

`uv run pytest` of the core runs the Python tests, `pnpm test` of the console those of the layer. The real engine is exercised by hand (a model is some hundreds of MB): ADR 0058 records what
was measured.
