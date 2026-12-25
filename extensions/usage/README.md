# Usage

Self Analytics: the console's use, measured so that it can be improved. Intent only, as the template asks; the code comes with its
tickets (card 104, ADR 0086).

## Intent: why does it exist?
The Director improves the console without knowing how they use it: where they click, what they open or only scroll past, where they
write and what they drop, and how long each place costs them. The agents that rework the interface have only the code. With `usage`
on, the Director reads a digest of their own use, wipes it in one gesture, and may hand it to an agent through a card, after seeing
exactly what leaves.

## What it spares
The Director's guesswork, and the agents'. It spares the questions « does anyone open this? » and « where do I lose time? », which
the code cannot answer. It spares nothing else: it adds a page to read.

## What it asks of the core
Only what is missing today (ADR 0086):
- `onConsoleEvent`, a hook of a console layer (amends ADR 0057 D11): the keymap says `command {id, via}`, the composer says
  `compose {surface, outcome, files}`;
- `data-surface` on the composer's root, and a required `name` on `BaseFold`, rendered as its `data-test`: the words the extension
  may record;
- a way to read where the console's sources are (a function of the kernel, with the extension's first ticket).

Nothing else: the core never names `usage`. Clicks, scrolling and time are the layer's own, by delegated listeners, as the active field
is (ADR 0057 D11 d).

## What it must never do
- Record a text the Director wrote, **or its length**, a keystroke rhythm, a correction, the clipboard, a coordinate, an `aria-label`,
  a displayed text, a route parameter, a query value or a browser fingerprint. Only words of the code (route names, literal
  `data-test`, surfaces, command ids, fold names) enter the trace; any other word becomes `null` before it is written.
- Let anything leave the machine without the Director's act: the trace stays here, there is no routine and no automatic analysis. « Analyser »
  hands the summary to an agent through a card, after a plain-text preview; the agent reads exactly that preview (attached to the card's
  brief, ADR 0080), in a model session like any agent.
- Write in the instance's repository, which is pushed: the trace lives in `<runtime>/extensions/usage/`.
- Reach another origin: the layer talks to the gateway only.

## Off and removed
Off (the default: the instance turns it on in `debussy.toml`): no code in the built console, no listener, `/usage/*` answers 404, no
file under `<runtime>/extensions/usage/`. Removed: the folder `<runtime>/extensions/usage/` may stay, the Director deletes it; Debussy is whole, since the
core only offers a hook that nobody hears.

## Decided
- The board that receives the analysis is configured once (`[extensions.usage] board = "…"`, its id): without it, or if it does not exist, « Analyser… » is refused, and the page says why before the click.
- « Effacer » (confirmed) deletes the whole trace; files older than `days` go when the digest is read.
- A day's file is added up once, and again only when it has moved: a window of thirty days costs little more than one of seven. These counts stay in the gateway's memory, never written.
- The digest is read on demand and written in French; « Analyser… » hands the exact text of the preview (plain text, never rendered) to an agent, joined to a new card's brief.
- The page draws the digest's `figures` (each section a total and a drawing: columns by day, bars, a page for the scroll depth, stacked bars for the context, folds); the text it is written from stays below, folded, with « Copier ». The
  page draws nothing the text does not say, and measures nothing more.

## Not yet decided
- Whether the digest should ever be read by an agent on its own initiative: no, today (out of this card).
- Whether other instances' digests could be pooled: no, today (out of this card).

## The code skeleton
`debussy_usage/`: `events` (the vocabulary), `catalogue` (the words of the sources), `store` (the day files, retention), `digest`
(pure: aggregates, `figures` and Markdown), `service` (`Usage`), `views`, `gateway` (the routes); `console/` is its Nuxt layer (plugin, page `/usage`,
sidebar entry `g u` (`extensionNav`), catalogues `usage.`).
