# <Extension name>

Copy this folder to `extensions/<name>/` and answer each section in a few lines. If a section cannot be answered, the extension is not
ready to be built.

## Intent: why does it exist?
What can the person do with it that they could not, or would not, do without it? Say it as one situation, in the person's words,
not as a feature list.

## What it spares
Which attention, time or budget does it save, and for whom? If it spares none, say what it gives instead.

## What it asks of the core
The smallest set of things the core must provide for it to exist (a session, a message, a place in the console, a flag). Name only what
is missing today. The core never names an extension; an extension names the core.

## What it must never do
What it must not change or reach, whether it is on or off, installed or removed: the decisions that stay the person's, the data that
stays private, the parts of the core it must not touch.

## Off and removed
What the person sees when it is turned off, and what is left behind when it is removed. Removing it must leave Debussy whole.

## Not yet decided
The questions still open. One line each. Leave this section empty only when nothing is open.

## The code skeleton

    src/debussy_template/__init__.py   the package: NAME, and one placeholder using the core's public verbs
    tests/test_template.py             its tests, on the core's fake agent and an in-memory ledger

To start an extension called `<name>`, copy the folder to `extensions/<name>/`, rename `src/debussy_template` to `src/debussy_<name>` and
`tests/test_template.py` to `tests/test_<name>.py`, and replace `template` with `<name>` in those files. Then write the intent above
first, and the first test before the first line of code. The core's `pytest` runs every `extensions/*/tests`, so the tests of a new
extension run with the rest; keep test file names unique across extensions (`test_<name>.py`).

How the core discovers, turns on and removes an extension is not decided: nothing in the core loads an extension yet, and the skeleton
assumes nothing about it.
