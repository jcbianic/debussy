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

    debussy_template/__init__.py       the package: NAME, `wire(debussy)` (what Debussy calls at start), one placeholder using the core's public verbs
    tests/test_template.py             its tests, on the core's fake agent and an in-memory ledger
    pyproject.toml                     (to add) the package's, with its entry point, below

To start an extension called `<name>`, copy the folder to `extensions/<name>/`, rename `debussy_template/` to `debussy_<name>/` and
`tests/test_template.py` to `tests/test_<name>.py`, and replace `template` with `<name>` in those files. Then write the intent above
first, and the first test before the first line of code. The core's `pytest` runs every `extensions/*/tests`, so the tests of a new
extension run with the rest; keep test file names unique across extensions (`test_<name>.py`).

An extension is found, not registered (ADR 0057). Its package declares an entry point in the group `debussy.extensions`, named
after it, that designates `wire`:

    [project.entry-points."debussy.extensions"]
    <name> = "debussy_<name>:wire"

and the instance turns it on by declaring a table in its `debussy.toml` (`enabled = false` turns it off; the rest is the
extension's own configuration, which its `wire` validates and refuses by raising: Debussy then starts without it and
`debussy instance show` says why):

    [extensions.<name>]

`wire(debussy)` receives `Debussy`: every brick's interface, `debussy.settings` (the runtime, the instance) and
`debussy.extensions`. It is called once, at start. An extension that is not declared is not loaded, installed or not.
A route is added by a second entry point (`debussy.gateway`, ADR 0057 D8).
A route that acts takes `who: Who` (`from debussy_gateway import Who`, in the `gateway` module only) and hands it to the verb it calls
(`caller=who`): the card it creates is signed by the Director who asked. The files it keeps go in `kernel.extension.folder(runtime, NAME)`,
`<runtime>/extensions/<name>/`.

A console layer is added by a third, `debussy.console`, whose value is the package: the layer is the folder `debussy_<name>/console/`
of the package, a Nuxt layer (the wheel carries it, being in the package):

    [project.entry-points."debussy.console"]
    <name> = "debussy_<name>"

Its `nuxt.config.ts` declares its CSS (`css`: the palettes' tokens only, no colour written), its `app/app.config.ts` its keyboard
commands (`extensionCommands`, ids `<name>.<verb>`), and a plugin gives them their acts (`provideExtensionActs`), draws over the page
(`provideOverlay`), hears what the console does (`onConsoleEvent`: a command run, by key or by the palette, and how a draft ended, ADR 0086) and acts on the text field being typed in (`useActiveField`, `writeField`; a field says it takes nothing with
`data-no-extension`). `core/console/e2e/probe/` is a working one.

A console layer takes of the console only what `core/console/app/interface.json` offers (ADR 0104 D1): the frame (`AppPage`, `BaseFold`), in
which every page draws itself (the server's header waits for the page's: a page in no frame costs a second), reading and acting (`usePolledRead`,
through which a page reads all it draws, `when: (d) => d === undefined` for what it reads once, asked again only while it fails: read by hand,
it is asked by the server, then again by the browser; `useGateway`, `useAct`, `BaseComposer`), time and words (`useFormat`, `useNow`, `tk`),
the keyboard and the hooks above (`useCommands`, `provideExtensionActs`, `provideOverlay`, `useActiveField`, `writeField`, `onConsoleEvent`), and the
`app.config` keys it fills (`extensionCommands`, `extensionNav`), each with the types it has today: they change only by an amendment of the
ADR and a release note, so that the `debussy>=X,<Y` bound of a published extension holds. Nuxt UI and Vue are free; nothing else of the
console is, and nothing of a brick's layer. Draw a read's `data`, or follow it with a `watch`, never a `ref` filled once at setup: when the
browser brings a page back (Back, a tab it had put to sleep), the console reads its keys again, and that `ref` would keep the former answer.
`<UButton>` and `<NuxtLink>` are the console's own (ADR 0126). The button draws a label or its
default slot, `icon`, `trailing-icon`, `loading`, a color, a variant, a size, `to`; for the rest (`leading-icon`, `avatar`, `ui`, another
slot), import `UButton` from `@nuxt/ui/components/Button.vue`. A link that takes `active-class`, or the scope of its slot, is a
`<RouterLink>`. An extension's repository enforces what its layer takes with the rule the wheel carries, loaded from the Debussy it declares
(`debussy_cli/console/lint/debussy.mjs`): `plugins: { debussy: plugin }`, `rules: { "debussy/layer-calls": ["error", { extension: true }] }`,
on its layer's `*.ts` and `*.vue`, where `.nuxt/` is the one of the application that lints, the console being the installed one.
`core/console/eslint.config.mjs` lints the probe the same way.
