// The files are given in memory under a path that says where they would live: the rules' scope depends on it.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { ESLint } from "eslint";
import stylelint from "stylelint";
import { DOOR, NARROW, ROOT, WHY, WIDE, plugin } from "./debussy.mjs";
import { declaredInterface, owners } from "./nuxt-maps.mjs";

// An instance computes the configuration of a folder once: the tests share them.
const eslint = new ESLint({ cwd: ROOT });
const EXTENSIONS = resolve(ROOT, "../../extensions");
const installed = new ESLint({ cwd: EXTENSIONS, overrideConfigFile: resolve(ROOT, "eslint.extensions.config.mjs") });   // the layers outside this folder have their own, with the i18n rules alone

async function eslintRules(path, code) {
  const [r] = await eslint.lintText(code, { filePath: resolve(ROOT, path) });
  return r.messages.map((m) => m.ruleId ?? m.message);
}

async function styleRules(path, code) {
  const { results } = await stylelint.lint({ code, codeFilename: resolve(ROOT, path), cwd: ROOT });
  return results[0].warnings.map((w) => w.rule);
}

test("the report counts the complexity of the files the lint reads, parsed as it parses them, with no other rule", async () => {
  const report = new ESLint({ cwd: ROOT, overrideConfigFile: "eslint.complexity.config.mjs", overrideConfig: { rules: { complexity: ["error", 10] } } });
  for (const file of ["app/layouts/default.vue", "app/utils/format.ts", "layers/card/app/pages/cards/[id].vue", "e2e/env.mjs", "i18n/locales/fr.json"]) {
    const [lint, count] = [await eslint.calculateConfigForFile(file), await report.calculateConfigForFile(file)];
    assert.deepEqual(count.languageOptions, lint.languageOptions, file);
    assert.deepEqual(count.rules, { complexity: [2, 10] }, file);
  }
  for (const engine of [eslint, report]) assert.equal(await engine.isPathIgnored(".output/server/index.mjs"), true);
  const { lessRules } = await import("../eslint.complexity.config.mjs");
  assert.deepEqual(lessRules({ ignores: ["a/**"], rules: {} }), { files: ["**/*"], ignores: ["a/**"] }, "ignored by its rules alone, not everywhere");
});

const vue = (script, template = "<p>ok</p>", extra = "") => `<script setup lang="ts">\n${script}\n</script>\n\n<template>\n  ${template}\n</template>\n${extra}`;

test("a .vue file with a <style> block is refused", async () => {
  assert.ok((await eslintRules("app/components/base/Bad.vue", vue("", "<p>x</p>", "<style>p { color: red; }</style>\n"))).includes("vue/no-restricted-block"));
});

test("a Tailwind utility class in a template is refused, the project's own classes are not", async () => {
  assert.ok((await eslintRules("app/components/base/Bad.vue", vue("", '<p class="flex gap-2">x</p>'))).includes("vue/no-restricted-class"));
  assert.ok((await eslintRules("app/components/base/Bad.vue", vue("", '<p class="md:hidden">x</p>'))).includes("vue/no-restricted-class"));
  assert.deepEqual(await eslintRules("app/components/base/Good.vue", vue("", '<p class="page-head__main table num sr-only icon-s field-wide">{{ n }}</p>')), []);
});

test("a component that fetches, navigates or calls a brick's composable is refused: the page orchestrates", async () => {
  for (const script of ['await $fetch("/api/sessions");', 'await useRequestFetch()("/api/sessions");', 'await useServerFetch()("/api/sessions");', 'await useGateway()("/api/sessions");', 'navigateTo("/");', "const { data } = useAsyncData('k', () => Promise.resolve(1));", "usePolling(() => Promise.resolve());", "const s = useSessionCapacity();"]) {
    assert.ok((await eslintRules("layers/session/app/components/session/Bad.vue", vue(script))).includes("no-restricted-syntax"), script);
  }
  assert.ok((await eslintRules("app/components/app/Bad.vue", vue("", '<button @click="navigateTo(\'/\')">x</button>'))).includes("vue/no-restricted-syntax"));
});

test("a presenter with props and emits passes; a page may orchestrate", async () => {
  assert.deepEqual(await eslintRules("layers/session/app/components/session/Good.vue", vue("defineProps<{ name: string }>();\ndefineEmits<{ go: [] }>();", "<button @click=\"$emit('go')\">{{ name }}</button>")), []);
  assert.deepEqual(await eslintRules("layers/session/app/pages/observability/sessions/good.vue", vue("const { listing } = useSessionCapacity();\nawait navigateTo('/');", "<AppPage><p>{{ listing }}</p></AppPage>")), []);
});

test("a region may call its layer's effects; a presenter may not, and a region never reaches the gateway or binds a key", async () => {
  const region = "layers/session/app/components/session/ThingRegion.vue";
  assert.deepEqual(await eslintRules(region, vue("const props = defineProps<{ id: string }>();\nconst thing = useSessionThing(props.id);", "<p>{{ thing }}</p>")), []);
  assert.ok((await eslintRules("layers/session/app/components/session/Thing.vue", vue("const thing = useSessionThing('a');", "<p>{{ thing }}</p>"))).includes("no-restricted-syntax"), "the same call in a presenter");
  for (const script of ['await $fetch("/x");', 'await useGateway()("/x");', 'navigateTo("/");', "const { data } = useAsyncData('k', () => Promise.resolve(1));"]) {
    assert.ok((await eslintRules(region, vue(script))).includes("no-restricted-syntax"), script);
  }
  assert.ok((await eslintRules(region, vue("defineShortcuts({ c: () => undefined });"))).includes("no-restricted-syntax"));
  assert.ok((await eslintRules(region, vue("const b = useBoardList();"))).includes("debussy/layer-calls"), "another layer's composable");
});

test("a brick's page draws itself in <AppPage>, never in its own frame", async () => {
  for (const template of ['<div class="page"><p>x</p></div>', "<AppPage><BasePageHeader><template #title>x</template></BasePageHeader></AppPage>"]) {
    assert.ok((await eslintRules("layers/session/app/pages/observability/sessions/bad.vue", vue("", template))).includes("vue/no-restricted-syntax"), template);
  }
  assert.ok((await eslintRules("layers/session/app/pages/observability/sessions/bad.vue", vue("", '<AppPage v-if="a"><p>x</p></AppPage>\n  <div v-else />'))).includes("vue/no-restricted-syntax"));
  assert.deepEqual(await eslintRules("layers/session/app/pages/observability/sessions/good.vue", vue("", '<AppPage v-if="a" rail-label="X"><template #title>{{ a }}</template><p>{{ a }}</p><template #rail><p>{{ a }}</p></template></AppPage>\n  <AppPage v-else />')), []);
});

test("a fold's name is a literal: a bound `name` is refused, so that the names the console is built of can be read from its sources", async () => {
  for (const attr of [':name="x"', 'v-bind:name="`a-${x}`"']) {
    for (const path of ["app/components/base/Bad.vue", "layers/card/app/components/card/Bad.vue", "layers/card/app/pages/cards/bad.vue"]) {
      assert.ok((await eslintRules(path, vue("const x = 'a';", `<BaseFold ${attr} :title="x" icon="i-x"><p>{{ x }}</p></BaseFold>`))).includes("vue/no-restricted-syntax"), `${attr} at ${path}`);
    }
  }
  assert.deepEqual(await eslintRules("layers/card/app/components/card/Good.vue", vue("const x = 'a';", '<BaseFold name="card-rail-good" :title="x" icon="i-x"><p>{{ x }}</p></BaseFold>')), []);
  assert.deepEqual(await eslintRules("layers/card/app/components/card/Good.vue", vue("const x = 'a';", '<p :name="x">{{ x }}</p>')), [], "only a fold's name is held");
});

test("a brick binds no key of its own: it declares its commands, the layout binds the one keymap", async () => {
  const binds = "defineShortcuts({ c: () => undefined });";
  for (const path of ["layers/session/app/pages/observability/sessions/bad.vue", "layers/session/app/components/session/Bad.vue", "app/components/app/Bad.vue"]) {
    assert.ok((await eslintRules(path, vue(binds))).includes("no-restricted-syntax"), path);
  }
  assert.ok((await eslintRules("layers/session/app/composables/useBad.ts", `export const useBad = () => ${binds}\n`)).includes("no-restricted-syntax"));
  assert.deepEqual(await eslintRules("layers/session/app/pages/observability/sessions/good.vue", vue("useCommands(() => []);", "<AppPage><p>{{ a }}</p></AppPage>")), []);
});

test("the shell names no brick, except the layout, and the reads of one where the server asks them first", async () => {
  assert.ok((await eslintRules("app/composables/useBad.ts", "export const useBad = () => useSessionCapacity();\n")).includes("no-restricted-syntax"));
  assert.ok((await eslintRules("app/composables/useBad.ts", "export const useBad = () => cardReads().awaiting();\n")).includes("no-restricted-syntax"));
  const first = (call) => eslintRules("app/plugins/first.server.ts", `export default defineNuxtPlugin(() => { ${call}; });\n`);
  assert.deepEqual(await first("readAhead([boardReads().list()])"), []);
  assert.ok((await first("useSessionCapacity()")).includes("no-restricted-syntax"));
  assert.deepEqual(await eslintRules("app/layouts/default.vue", vue("const bricks = [useBoardNav()];", "<div><p>{{ bricks }}</p><slot /></div>")), []);
});

test("a layer imports nothing from another layer, the shell nothing from a layer", async () => {
  assert.ok((await eslintRules("layers/session/app/utils/bad.ts", 'import { x } from "../../../card/app/utils/cards";\nexport const y = x;\n')).includes("debussy/layer-boundary"));
  assert.ok((await eslintRules("layers/session/app/utils/bad.ts", 'import { x } from "~~/layers/board/app/utils/boards";\nexport const y = x;\n')).includes("debussy/layer-boundary"));
  assert.ok((await eslintRules("app/utils/bad.ts", 'import { x } from "../../layers/session/app/utils/sessions";\nexport const y = x;\n')).includes("debussy/layer-boundary"));
  assert.deepEqual(await eslintRules("layers/session/app/composables/good.ts", 'import type { Detail } from "../utils/sessions";\nexport type D = Detail;\n'), []);
});

test("a component's or a style's CSS takes its colours from the palette's tokens, never written out; a palette is where they are written", async () => {
  for (const css of [".x { color: #fff; }\n", ".x { color: white; }\n", ".x { box-shadow: 0 0 4px rgb(0 0 0 / .5); }\n"]) {
    assert.ok((await styleRules("app/assets/css/components/bad.css", css)).length > 0, css);
  }
  assert.deepEqual(await styleRules("app/assets/css/components/good.css", ".x { color: var(--sk-ink); background: color-mix(in oklab, var(--sk-ground) 92%, transparent); }\n"), []);
  for (const css of ['html[data-style="any"] { --sk-elevation: 3px 3px 0 0 #ff48b0; }\n', 'html[data-style="any"] { --sk-elevation: 3px 3px 0 0 rgb(255 72 176 / .55); }\n', 'html[data-style="any"] { --sk-elevation: 3px 3px 0 0 pink; }\n']) {
    assert.ok((await styleRules("app/assets/css/theme/styles/bad.css", css)).length > 0, css);
  }
  assert.deepEqual(await styleRules("app/assets/css/theme/styles/good.css", 'html[data-style="any"] { --sk-elevation: 3px 3px 0 0 color-mix(in oklab, var(--sk-cast) 55%, transparent); }\n'), []);
  assert.deepEqual(await styleRules("app/assets/css/theme/palettes/any.css", 'html[data-palette="any"] { --sk-ink: #1b2236; }\n'), []);
});

test("an animation that loops forever is refused, anywhere in the CSS; one that plays and stops is not", async () => {
  for (const [path, css] of [
    ["app/assets/css/components/bad.css", ".x { animation: spin 1s linear infinite; }\n"],
    ["app/assets/css/components/bad.css", ".x { animation-iteration-count: infinite; }\n"],
    ["app/assets/css/theme/palettes/any.css", 'html[data-palette="any"] body { animation: glow 4s ease-in-out infinite alternate; }\n'],
    ["app/assets/css/theme/styles/any.css", 'html[data-style="any"] body { animation: glow 4s ease-in-out infinite alternate; }\n'],
  ]) {
    assert.ok((await styleRules(path, css)).includes("declaration-property-value-disallowed-list"), css);
  }
  assert.deepEqual(await styleRules("app/assets/css/components/good.css", ".x { animation: pop .2s ease-out 2; }\n"), []);
});

test("a transition over .2 s is refused, its delay counted: what a gesture opens or moves is settled by then", async () => {
  for (const css of [".a { transition: opacity .2s ease .2s; }\n", ".a { transition: width 100ms steps(3) 150ms; }\n", ".a { transition-delay: 1s; }\n", ".a { transition: transform .22s; }\n", ".a { transition: opacity .1s, width 0.35s ease-out; }\n", ".a { transition-duration: 1s; }\n", ".a { transition: opacity 1.2s; }\n", ".a { transition: opacity 400ms; }\n", ".a { transition: opacity .1s, visibility 0s 210ms; }\n", ":root { --sk-move: 220ms; }\n"]) {
    assert.deepEqual(await styleRules("app/assets/css/components/board.css", css), ["declaration-property-value-disallowed-list"], css);
  }
  for (const css of [".a { transition: transform .2s cubic-bezier(.2, .8, .2, 1), visibility 0s .14s; }\n", ".a { transition: opacity 120ms, color 200ms; }\n", ".a { transition: opacity var(--sk-move); }\n", ":root { --sk-move: 140ms; }\n", ".a { animation: flash 1.4s ease-out 1; }\n"]) {
    assert.deepEqual(await styleRules("app/assets/css/components/board.css", css), [], css);
  }
});

test("a scroll lands at once: a smooth one is refused, in a sheet and in a script", async () => {
  assert.deepEqual(await styleRules("app/assets/css/components/board.css", ".a { scroll-behavior: smooth; }\n"), ["declaration-property-value-disallowed-list"]);
  assert.deepEqual(await styleRules("app/assets/css/components/board.css", ".a { scroll-behavior: auto; }\n"), []);
  assert.deepEqual(await eslintRules("app/composables/useBad.ts", 'export const useBad = (el: HTMLElement) => el.scrollTo({ top: 0, behavior: "smooth" });\n'), ["debussy/scroll-at-once"]);
  assert.ok((await eslintRules("layers/card/app/components/card/Bad.vue", vue("const el = useTemplateRef<HTMLElement>('el');", "<p ref=\"el\" @click=\"el?.scrollIntoView({ behavior: 'smooth' })\" />"))).includes("debussy/scroll-at-once"));
  assert.deepEqual(await eslintRules("app/composables/useGood.ts", "export const useGood = (el: HTMLElement) => el.scrollTo({ top: 0 });\n"), []);
});

test("a bare [data-state], which Reka writes on every trigger, is refused; scoped to a class, it is not (UX 96)", async () => {
  for (const css of ["[data-state=\"closed\"] { color: inherit; }\n", "button[data-state] { color: inherit; }\n", ".a, [data-state=\"open\"] { color: inherit; }\n"]) {
    assert.deepEqual(await styleRules("app/assets/css/components/board.css", css), ["selector-disallowed-list"], css);
  }
  for (const css of [".pill[data-state=\"closed\"] { color: inherit; }\n", ":is(.a, .b)[data-state=\"open\"] { color: inherit; }\n", ".a:is([data-state=\"up\"], [data-state=\"hub\"]) .b { color: inherit; }\n", ".a [data-state] { color: inherit; }\n"]) {
    assert.deepEqual(await styleRules("app/assets/css/components/board.css", css), [], css);
  }
});

test("a text under 11 px is refused, in font-size and in font; its line height is not read (UX 101)", async () => {
  for (const css of [".a { font-size: 10.5px; }\n", ".a { font: 700 10px var(--sk-font-mono); }\n", ".a { font: 9px/16px var(--sk-font-mono); }\n", ".a { font-size: 8px; }\n"]) {
    assert.deepEqual(await styleRules("app/assets/css/components/board.css", css), ["declaration-property-value-disallowed-list"], css);
  }
  for (const css of [".a { font-size: 11px; }\n", ".a { font-size: 12.5px; }\n", ".a { font: 600 12px/10px var(--sk-font-mono); }\n"]) {
    assert.deepEqual(await styleRules("app/assets/css/components/board.css", css), [], css);
  }
});

test("a :has() whose subject's every child or descendant is styled is refused; an attribute on the subject, or a :has() with no universal after it, is not", async () => {
  for (const css of [".a:has(.b) > * { flex: none; }\n", ".a:has(.b:not([c])) > * { flex: none; }\n", ".a:has(.b) * { flex: none; }\n", ".a:has(.b) ~ * { flex: none; }\n",
    ".a:has(.b) > :not(.c) { flex: none; }\n", ".a:has(input:checked) span { flex: none; }\n", ".a:has(.b) .c > li:last-child { flex: none; }\n",
    ".page:has(.b) .c { flex: none; }\n", ".page[data-c]:has(.b) > .c { flex: none; }\n", ".shell:has(.b) .c { flex: none; }\n"]) {
    assert.ok((await styleRules("app/assets/css/components/bad.css", css)).includes("selector-disallowed-list"), css);
  }
  for (const css of [".a[data-b] > * { flex: none; }\n", ".a:has(.b) > .c { flex: none; }\n", ".a:has(> *) { gap: 4px; }\n", ".a:has(.b), .c > * { flex: none; }\n", ".a:has(.b) :is(.c, .d) { flex: none; }\n", ".a:has(.b) li .c { flex: none; }\n", ".a > li:has(+ .b) { flex: none; }\n", ".page:has(.b) { flex: none; }\n", ".page[data-fit=\"b\"] .c { flex: none; }\n"]) {
    assert.deepEqual(await styleRules("app/assets/css/components/good.css", css), [], css);
  }
});

test("a structural pseudo-class above a subject nothing names is refused; an attribute above it, or a subject with a name, is not", async () => {
  for (const css of [".a > .b:first-child .c > :first-child { margin: 0; }\n", ".a:last-child > :last-child { margin: 0; }\n", ".a:nth-child(2) * { margin: 0; }\n", ".a:not(:last-child) > :not(.b, .c) { margin: 0; }\n", ".a:last-child > *, .b { margin: 0; }\n"]) {
    assert.ok((await styleRules("app/assets/css/components/bad.css", css)).includes("selector-disallowed-list"), css);
  }
  for (const css of [".a[data-last] > :last-child { margin: 0; }\n", ".a > :first-child :is(svg, .b) { margin: 0; }\n", ".a > li:last-child .c { margin: 0; }\n", ".a:last-child, .b > * { margin: 0; }\n"]) {
    assert.deepEqual(await styleRules("app/assets/css/components/good.css", css), [], css);
  }
});

test("under an attribute of the page or of the shell that comes and goes, a subject nothing names is refused; under one the part carries, or that never leaves the page, it is not", async () => {
  for (const css of [".page[data-compact] .a > :not(.b, :focus-within) { margin: 0; }\n", ".page[data-folded] .a > :not(.b), .c { margin: 0; }\n", ".shell[data-slim] * { margin: 0; }\n", ".page[data-rail][data-folded] > :first-child { margin: 0; }\n"]) {
    assert.ok((await styleRules("app/assets/css/components/bad.css", css)).includes("selector-disallowed-list"), css);
  }
  for (const css of [".page-head[data-tight] .a > :not(.b) { margin: 0; }\n", ".page[data-compact] .a { margin: 0; }\n", ".page[data-compact] .a:not(.b) { margin: 0; }\n", ".page[data-head=\"line\"] .a > :not(.b) { margin: 0; }\n", ".page[data-compact] .a, .b > * { margin: 0; }\n"]) {
    assert.deepEqual(await styleRules("app/assets/css/components/good.css", css), [], css);
  }
});

test("a ::highlight() of no ancestor, or of one every element has, is refused; one under the block that paints it is not", async () => {
  for (const css of ["::highlight(x) { color: red; }\n", "*::highlight(x) { color: red; }\n", ".a, ::highlight(x) { color: red; }\n",
    "html ::highlight(x) { color: red; }\n", ":root ::highlight(x) { color: red; }\n", "body > ::highlight(x) { color: red; }\n", "body *::highlight(x) { color: red; }\n"]) {
    assert.ok((await styleRules("app/assets/css/components/bad.css", css)).includes("selector-disallowed-list"), css);
  }
  for (const css of [".source ::highlight(x) { background: none; }\n", ".a ::highlight(x), .b ::highlight(x) { background: none; }\n"]) {
    assert.deepEqual(await styleRules("app/assets/css/components/good.css", css), [], css);
  }
});

test("a session's page is built by sessionPath alone: a link by its name, in a template or a script, is refused, at the new prefix and at the old", async () => {
  for (const prefix of ["/observability/sessions/", "/sessions/"]) {
    for (const [script, template] of [
      ["", `<NuxtLink :to="\`${prefix}\${encodeURIComponent(s.name)}\`">x</NuxtLink>`],
      ["", `<NuxtLink to="${prefix}demo">x</NuxtLink>`],
      [`await navigateTo("${prefix}" + name);`, "<AppPage />"],
      [`await navigateTo(\`${prefix}\${name}\`);`, "<AppPage />"],
    ]) {
      const path = template === "<AppPage />" ? "layers/card/app/pages/cards/bad.vue" : "layers/card/app/components/card/Bad.vue";
      assert.ok((await eslintRules(path, vue(script, template))).includes("debussy/session-link"), script || template);
    }
    assert.ok((await eslintRules("layers/instance/app/utils/bad.ts", `export const p = (n: string) => \`${prefix}\${n}\`;\n`)).includes("debussy/session-link"), prefix);
  }
  assert.deepEqual(await eslintRules("layers/card/app/components/card/Good.vue", vue("defineProps<{ s: { id: string } }>();", '<NuxtLink :to="sessionPath(s)">{{ s.id }}</NuxtLink>')), []);
  assert.deepEqual(await eslintRules("layers/session/app/utils/sessions.ts", "export const sessionPath = (s: { id: string }) => `/observability/sessions/${encodeURIComponent(s.id)}`;\n"), []);
  assert.deepEqual(await eslintRules("layers/session/nuxt.config.ts", "export default { to: '/sessions/:rest(.*)*', from: '/observability/sessions/' };\n"), []);
  assert.deepEqual(await eslintRules("layers/card/app/components/card/Good.vue", vue("", '<NuxtLink to="/observability/sessions">{{ name }}</NuxtLink>')), []);
});

test("a layer calls neither the composable nor the component of another layer, which Nuxt's auto-imports let through without an import", async () => {
  for (const [path, script, template] of [
    ["layers/board/app/pages/boards/bad.vue", "const journal = useCardArtifactPage();", "<AppPage />"],
    ["layers/session/app/pages/observability/sessions/bad.vue", "const boards = useBoardList();", "<AppPage />"],
    ["layers/board/app/components/board/Bad.vue", "", "<CardArtifactPage />"],
    ["layers/card/app/components/card/Bad.vue", "", '<host-chart :period="p" />'],
    ["layers/instance/app/pages/instance/bad.vue", "", "<AppPage><AccountQuota /></AppPage>"],
    ["layers/board/app/pages/boards/bad.vue", "const sessions = useSessionCapacity();", "<AppPage />"],   // the session layer's composables are not shared, only its components
    ["layers/board/app/components/board/Bad.vue", "", "<LazyCardArtifactPage />"],   // Nuxt auto-imports a lazy twin of every component
    ["layers/board/app/components/board/Bad.vue", "", "<lazy-card-artifact-page />"],
    ["layers/board/app/pages/boards/bad.vue", "const api = useCardsApi();", "<AppPage />"],   // a plural is the layer's too (« Cards » is the card layer's)
    ["layers/instance/app/pages/instance/bad.vue", "const card = useCard();", "<AppPage />"],
    ["layers/card/app/components/card/Bad.vue", "const api = useBoardsApi();", "<div />"],
  ]) {
    assert.ok((await eslintRules(path, vue(script, template))).includes("debussy/layer-calls"), `${script} ${template}`);
  }
  assert.ok((await eslintRules("layers/session/app/composables/useBad.ts", "export const useBad = () => useBoardList();\n")).includes("debussy/layer-calls"));
});

test("a layer's own composables and components, the shell's and the base's, are not another layer's", async () => {
  assert.deepEqual(await eslintRules("layers/board/app/pages/boards/good.vue", vue("const b = useBoard(ref('x'));\nconst folds = useBoardFolds();", "<AppPage><p>{{ b }}{{ folds }}</p><BoardRail /><BaseColumns /><BaseFold :title='folds' /><UButton /><NuxtLink to='/' /></AppPage>")), []);
  assert.deepEqual(await eslintRules("layers/card/app/composables/useGood.ts", "export const useGood = () => useCardsApi();\n"), []);   // « Cards… » is the card layer's own
  assert.deepEqual(await eslintRules("layers/board/app/pages/boards/good.vue", vue("const n = useCardinality();\nconst h = useHostname();", "<AppPage><p>{{ n }}{{ h }}</p><LazyBoardRail /></AppPage>")), []);
  assert.deepEqual(await eslintRules("app/layouts/default.vue", vue("const bricks = [useBoardNav(), useAgentNav()];", "<div><AccountLink /><p>{{ bricks }}</p><slot /></div>")), []);   // the rule is for layers/: the layout, the shell's composition root, composes the bricks
});

function unlisted(layer, kind) {
  const { values, components } = owners();
  const listed = declaredInterface(layer);
  const map = kind === "component" ? components : values;
  return [...map].find(([name, to]) => to === layer && !listed.includes(name) && (kind === "composable" ? /^use[A-Z]/.test(name) : kind === "component" || !/^use[A-Z]/.test(name)))[0];
}

test("a layer names of another layer only what its interface lists: a call, a reference or a tag", async () => {
  assert.deepEqual(await eslintRules("layers/board/app/components/board/Good.vue", vue("const link = cardPath;", "<p>{{ cardPath('x') }}{{ link }}</p>")), []);
  const util = unlisted("card", "util");
  assert.ok((await eslintRules("layers/board/app/components/board/Bad.vue", vue(`const a = ${util}();`))).includes("debussy/layer-calls"), `a call of ${util}`);
  assert.ok((await eslintRules("layers/board/app/components/board/Bad.vue", vue(`const a = ${util};`))).includes("debussy/layer-calls"), `a reference to ${util}`);
  assert.ok((await eslintRules("layers/board/app/components/board/Bad.vue", vue("", `<p>{{ ${util}(1) }}</p>`))).includes("debussy/layer-calls"), `${util} in a template`);
  const composable = unlisted("card", "composable");
  assert.ok((await eslintRules("layers/board/app/components/board/Bad.vue", vue(`const a = ${composable}();`))).includes("debussy/layer-calls"), composable);
  for (const tag of [`<${unlisted("card", "component")} />`, "<CardDashboard />", "<LazyCardDashboard />", "<card-dashboard />"])
    assert.ok((await eslintRules("layers/board/app/components/board/Bad.vue", vue("", tag))).includes("debussy/layer-calls"), tag);
});

test("a type of another layer is no call: its name need not be in the interface (ADR 0104 D2: the types are not listed)", async () => {
  assert.deepEqual(await eslintRules("layers/card/app/utils/goodType.ts", "export const view = (): PairView | null => null;\nexport const items: ItemView[] = [];\n"), []);
  assert.deepEqual(await eslintRules("layers/card/app/utils/goodType.ts", "export const pair: pairView[] = [];\n"), [], "not even when a value bears its name too");
  assert.ok((await eslintRules("layers/card/app/utils/badValue.ts", "export const view = pairView;\n")).includes("debussy/layer-calls"), "a value of the same file is still refused");
});

test("an export the text's reading misses is refused: neither `layer-calls` nor the dead exports' test would hold its name", async () => {
  const missed = async (code, path) => (await eslintRules(path, `${code}\n`)).filter((r) => r === "debussy/plain-export").length;
  for (const code of ["export const a = 1, b = 2;", "export const a = 1,\n  b = 2;", "export const a = {\n  c: 1,\n}, b = 2;", "export const a=1,b=2;", "export let a: number, b: number;", "export const { a } = f();", "export enum E { A }", "export const enum E { A }", "export var a = 1;",
    "export abstract class A {}", "export namespace N { export const a = 1; }", "export\nconst a = 1;", "  export const a = 1;", "f(); export const a = 1;", "export{ a };\nconst a = 1;", "export * from \"./b\";", "export const é = 1;", "export default  function a() {}"])
    for (const path of ["app/utils/bad.ts", "layers/card/app/composables/useBad.ts"]) assert.equal(await missed(code, path), 1, code);
  assert.equal(await missed("export const a = (b = 1, c = 2) => [b, c];\nexport let d: Map<string, number>;\nexport async function* e() {}\nexport class F {}\nexport { g, h as i };\nconst g = 1, h = 2;\nexport function j(a: string): void;\nexport function j() {}\n"
    + "export type T = 1;\nexport type * from \"./t\";\nexport interface U { a: 1 }\nexport declare const v: number;\nexport default function w() {}", "app/utils/good.ts"), 0);
});

test("a layer's interface is drawn by the others, whatever the name's prefix says", async () => {
  const sessions = '<SessionLink :session="s" /><SessionStatus status="running" /><LazySessionLink :session="s" /><lazy-session-status status="running" />';
  for (const path of ["layers/board/app/components/board/Good.vue", "layers/card/app/components/card/Good.vue", "layers/agent/app/components/agent/Good.vue", "layers/instance/app/pages/instance/good.vue"]) {
    assert.deepEqual(await eslintRules(path, vue("defineProps<{ s: { id: string } }>();", path.includes("/pages/") ? `<AppPage>${sessions}</AppPage>` : `<div>${sessions}</div>`)), [], path);
  }
  // A util of the session layer without its prefix is the layer's: `isOngoing` is listed, a name that is not listed is refused.
  assert.deepEqual(await eslintRules("layers/card/app/utils/good.ts", "export const f = (s: string) => isOngoing(s);\n"), []);
  const util = unlisted("session", "util");
  assert.ok((await eslintRules("layers/card/app/utils/bad.ts", `export const f = () => ${util}();\n`)).includes("debussy/layer-calls"), util);
  // The owner is read in Nuxt's maps: `useSessionHomeCrumbs` is written by the card layer, so for the session layer it is another's, whatever its prefix says.
  assert.equal(owners().values.get("useSessionHomeCrumbs"), "card");
  assert.ok((await eslintRules("layers/session/app/composables/useBad.ts", "export const useBad = () => useSessionHomeCrumbs();\n")).includes("debussy/layer-calls"));
  assert.deepEqual(await eslintRules("layers/card/app/composables/useGood.ts", "export const useGood = () => useSessionHomeCrumbs();\n"), []);
});

test("a name the script or the template declares is not the interface of another layer, whatever it is called", async () => {
  const { values } = owners();
  const [name] = [...values].find(([n, to]) => to !== "shell" && to !== "board" && /^[a-z]+$/.test(n)) ?? [];
  assert.ok(name, "a name of another layer that reads as a word");
  assert.deepEqual(await eslintRules("layers/board/app/components/board/Good.vue", vue(`const props = defineProps<{ ${name}: string }>();`, `<p>{{ ${name} }}{{ props.${name} }}</p>`)), []);
  assert.deepEqual(await eslintRules("layers/board/app/components/board/Good.vue", vue(`const ${name} = 1;\ndefineExpose({ ${name} });`, `<p>{{ ${name} }}</p>`)), []);
  assert.deepEqual(await eslintRules("layers/board/app/components/board/Good.vue", vue("", `<p v-for="${name} in [1]" :key="${name}">{{ ${name} }}</p>`)), []);
});

test("the shell's journal is for every layer: its composable and its component are no layer's", async () => {
  for (const path of ["layers/board/app/pages/boards/[id].vue", "layers/instance/app/pages/instance/index.vue", "layers/card/app/components/card/Journal.vue"]) {
    assert.deepEqual(await eslintRules(path, vue("const journal = useJournal(() => ({}));", "<AppPage><BaseJournal :lines=\"journal.lines.value\" :now=\"0\" /></AppPage>")), [], path);
  }
});

test("the CSS of an extension's console layer is held to the palettes' tokens, as the console's own", async () => {
  for (const path of ["e2e/probe/debussy_probe/console/assets/x.css", "../../extensions/some/debussy_some/console/assets/x.css"]) {
    assert.ok((await styleRules(path, ".some-thing { color: #fff; }\n")).includes("color-no-hex"), path);
    assert.deepEqual(await styleRules(path, ".some-thing { color: var(--sk-ink); }\n"), [], path);
  }
});

test("a .vue file of an extension's console layer is held to the console's look: no <style>, no utility class", async () => {
  const path = "e2e/probe/debussy_probe/console/app/components/Bad.vue";
  assert.ok((await eslintRules(path, vue("", "<p>x</p>", "<style>p { color: red; }</style>\n"))).includes("vue/no-restricted-block"));
  assert.ok((await eslintRules(path, vue("", '<p class="flex gap-2">x</p>'))).includes("vue/no-restricted-class"));
});

async function reports(path, code) {
  const [r] = await eslint.lintText(code, { filePath: resolve(ROOT, path) });
  return r.messages.map((m) => ({ rule: m.ruleId, text: m.message }));
}
const RAW = "@intlify/vue-i18n/no-raw-text";

test("a text written in a template is refused, whatever the folder", async () => {
  const bad = await reports("app/components/fresh/Bad.vue", vue("", "<p>Bonjour</p>"));
  assert.deepEqual(bad.map((r) => r.rule), [RAW]);
  assert.match(bad[0].text, /raw text/i);
  for (const template of ['<UButton label="Valider" />', '<input aria-label="Nom">', '<img alt="Logo">', '<UInput placeholder="Chercher" />', '<p title="Aide">{{ n }}</p>'])
    assert.ok((await eslintRules("app/components/fresh/Bad.vue", vue("", template))).includes(RAW), template);
  for (const path of ["layers/board/app/components/board/Definition.vue", "app/pages/observability/Bad.vue"])
    assert.ok((await eslintRules(path, vue("", "<p>Bonjour</p>"))).includes(RAW), path);
});

test("the shell's folders are migrated: a text written in a template of app/components or the layout is refused", async () => {
  for (const path of ["app/components/app/Bad.vue", "app/components/base/Bad.vue", "app/components/home/Bad.vue", "app/layouts/Bad.vue"])
    assert.ok((await eslintRules(path, vue("", "<p>Bonjour</p>"))).includes(RAW), path);
});

test("a template of a migrated folder says its text through the catalogue; a symbol or a figure alone is not text", async () => {
  assert.deepEqual(await eslintRules("app/components/fresh/Good.vue", vue("const { t } = useI18n();", '<p :title="t(\'shell.ask.optional\', 1)">{{ $t("shell.ask.required", 2) }} · → 3 (…)</p><img alt="">')), []);   // alt="": a decorative image has no text
});

test("a text written in a template of an extension's console layer is refused, in the probe's and in an installed extension's", async () => {
  const rules = async (path, code) => (await installed.lintText(code, { filePath: resolve(EXTENSIONS, path) })).flatMap((r) => r.messages.map((m) => m.ruleId ?? m.message));
  assert.ok((await eslintRules("e2e/probe/debussy_probe/console/app/components/Bad.vue", vue("", "<p>Bonjour</p>"))).includes(RAW));
  assert.deepEqual(await rules("some/debussy_some/console/app/components/Bad.vue", vue("", "<p>Bonjour</p>")), [RAW]);
  assert.deepEqual(await rules("some/debussy_some/console/app/components/Good.vue", vue("const { t } = useI18n();", "<p>{{ t('some.hello') }}</p>")), []);
  assert.deepEqual(await rules("some/debussy_some/console/app/components/Dynamic.vue", vue("const { t } = useI18n(); const k = 'a';", "<p>{{ t(k) }}</p>")), ["@intlify/vue-i18n/no-dynamic-keys"]);
});

test("a Nuxt UI component named by composition is refused, in the console and in an extension; one named whole is not", async () => {
  const U = "debussy/u-named-whole";
  for (const [script, template] of [
    ["const kind = 'Button';\nconst c = resolveComponent(`U${kind}`);", "<component :is=\"c\" />"],
    ["const kind = 'Button';", "<component :is=\"'U' + kind\" />"],
    ["const kind = 'button';", "<component :is=\"`u-${kind}`\" />"],
  ]) assert.ok((await eslintRules("layers/card/app/components/card/Bad.vue", vue(script, template))).includes(U), `${script} ${template}`);
  assert.ok((await eslintRules("app/utils/bad.ts", "export const name = (kind: string) => `UButton${kind}`;\n")).includes(U));
  assert.deepEqual((await eslintRules("layers/card/app/components/card/Good.vue", vue("const c = resolveComponent('UButton');\nconst n = 2;", "<component :is=\"c\" :title=\"`Un ${n}`\" />"))).filter((r) => r === U), []);
  const [r] = await installed.lintText(vue("const kind = 'Badge';", "<component :is=\"`U${kind}`\" />"), { filePath: resolve(EXTENSIONS, "some/debussy_some/console/app/components/Bad.vue") });
  assert.ok(r.messages.some((m) => m.ruleId === U));
});

/** How many times `lead-who-stayed` refuses `code` at `path`, linted by `engine`. */
const taken = async (code, path, engine = eslint) => (await engine.lintText(code, { filePath: resolve(ROOT, path) }))[0].messages.filter((m) => m.ruleId === "debussy/lead-who-stayed").length;

test("once a gesture was awaited, whatever the way, a bare navigateTo is refused, and so is the page noted then", async () => {
  const gesture = (body) => taken(`export function useAny(api: (x: string) => Promise<string>) {\n  const lead = useLead();\n  return async (to: string, all: string[]) => { ${body} };\n}\n`, "app/composables/useAny.ts");
  for (const body of [
    "await api(to); await navigateTo(to);", "if (await api(to)) void navigateTo(to);", "await navigateTo(await api(to));", "for (const x of all) await api(x); return navigateTo(to);",
    "try { await api(to); } catch { await navigateTo(to); }", "try { await api(to); } finally { void navigateTo(to); }", "void api(to).then(() => navigateTo(to));", "await api(to); const go = lead(); await go(to);",
  ]) assert.equal(await gesture(body), 1, body);
  for (const body of [
    "const go = lead(); await api(to); await go(to);", "await navigateTo(to); await api(to);", "if (all.length) await api(to); else await navigateTo(to);",
    "if (all.length) { await api(to); return; } await navigateTo(to);", "await api(to); return () => navigateTo(to);",
  ]) assert.equal(await gesture(body), 0, `${body}: nothing was awaited on the way there`);
  const written = (handler) => taken(vue("const api = () => Promise.resolve();", `<button @click="${handler}" />`), "app/pages/any.vue");
  for (const handler of ["async () => { await api(); navigateTo('/'); }", "await api(); navigateTo('/')", "api().then(() => navigateTo('/'))"]) assert.equal(await written(handler), 1, handler);
  assert.equal(await written("() => navigateTo('/')"), 0);
  assert.equal(await taken(vue("const open = async () => { await $fetch('/api/some'); await navigateTo('/cards/1'); };"), "../../extensions/some/debussy_some/console/app/pages/some.vue", installed), 1, "an installed extension's");
});

test("each page whose gesture leads somewhere once answered notes where it is sent from: by a bare navigateTo it would be refused", async () => {
  for (const path of ["board/app/pages/instance/boards/index.vue", "session/app/pages/observability/sessions/index.vue", "agent/app/pages/library/skills/index.vue", "agent/app/pages/library/skills/[name].vue"].map((p) => `layers/${p}`)) {
    const page = readFileSync(resolve(ROOT, path), "utf8");
    assert.match(page, /const lead = useLead\(\);[^]*const go = lead\(\)[^]*await go\(/, path);
    assert.deepEqual([await taken(page, path), await taken(page.replace("await go(", "await navigateTo("), path)], [0, 1], path);
  }
});

test("the door alone leads whoever comes, and no file is excepted that has no need of it", async () => {
  for (const path of DOOR) {
    const door = readFileSync(resolve(ROOT, path), "utf8");
    assert.equal(await taken(door, path), 0, path);
    assert.ok(await taken(door, path.replace(/[^/]+$/, "any.$&")), `${path} waits before it leads`);
  }
});

test("an unescaped @ in a catalogue is refused, an escaped one passes", async () => {
  const bad = await reports("i18n/locales/fr.json", '{ "shell": { "mention": "Écrire @agent" } }\n');
  assert.ok(bad.length > 0 && bad.every((r) => r.rule === "@intlify/vue-i18n/valid-message-syntax"), JSON.stringify(bad));   // « Invalid linked format »: @ opens a link
  assert.deepEqual(await reports("i18n/locales/fr.json", `{ "shell": { "mention": "Écrire {'@'}agent" } }\n`), []);
});

test("a key that is not a literal is refused, except in useLabel, where a key carried by data is translated", async () => {
  const dynamic = "const { t } = useI18n();\nconst name = 'x';\nconst text = t(name);\ndefineExpose({ text });";
  const bad = (await reports("app/components/fresh/Bad.vue", vue(dynamic, "<p>{{ text }}</p>"))).filter((r) => r.rule?.startsWith("@intlify"));
  assert.deepEqual(bad.map((r) => r.rule), ["@intlify/vue-i18n/no-dynamic-keys"]);
  assert.match(bad[0].text, /dynamic/i);
  assert.ok((await eslintRules("app/composables/useOther.ts", dynamic)).includes("@intlify/vue-i18n/no-dynamic-keys"));
  assert.deepEqual(await eslintRules("app/composables/useLabel.ts", `export const useLabel = () => {\n  const { t } = useI18n();\n  return (key: string) => t(key);\n};\n`), []);
});

test("a layer uses no message of another layer: its own, or the shell's", async () => {
  const foreign = ["const { t } = useI18n();\nconst a = t('session.title');", "const b = tk('session.title');"];
  for (const script of foreign) assert.ok((await eslintRules("layers/agent/app/components/agent/Bad.vue", vue(script))).includes("debussy/layer-calls"), script);
  assert.ok((await eslintRules("layers/agent/app/components/agent/Bad.vue", vue("", '<p>{{ $t("session.title") }}</p>'))).includes("debussy/layer-calls"));
  assert.ok((await eslintRules("layers/agent/app/components/agent/Bad.vue", vue("", '<i18n-t keypath="session.title" />'))).includes("debussy/layer-calls"));
  const own = await reports("layers/agent/app/components/agent/Good.vue", vue("const { t } = useI18n();\nconst a = t('agent.title');\nconst b = t('shell.ask.optional', 1);"));
  assert.ok(!own.some((r) => r.rule === "debussy/layer-calls"));
});

test("a text is written in <BaseComposer>: a bare <textarea> or <UTextarea> is refused, the common field and a marked editor are not", async () => {
  for (const [path, tag] of [["layers/card/app/components/card/Bad.vue", "<textarea v-model=\"t\" />"], ["layers/board/app/components/board/Bad.vue", "<UTextarea v-model=\"t\" />"], ["app/components/base/Bad.vue", "<u-textarea v-model=\"t\" />"], ["e2e/probe/debussy_probe/console/app/components/Bad.vue", "<textarea v-model=\"t\" />"]]) {
    assert.ok((await eslintRules(path, vue("const t = ref('');", tag))).includes("debussy/one-composer"), `${path} ${tag}`);
  }
  assert.deepEqual(await eslintRules("layers/card/app/components/card/Good.vue", vue("const t = ref('');", '<BaseComposer v-model="t" mode="form" />')), []);
  assert.deepEqual(await eslintRules("layers/agent/app/components/agent/Good.vue", vue("const t = ref('');", '<UTextarea v-model="t" data-editor :rows="20" />')), []);
  assert.deepEqual(await eslintRules("layers/agent/app/components/agent/Good.vue", vue("const t = ref('');", '<textarea v-model="t" data-editor />')), []);
  assert.deepEqual(await eslintRules("app/components/base/Composer.vue", vue("const t = ref('');", '<UTextarea v-model="t" />')), []);
});

test("a <select> says its choice by v-model: a `:value` is refused, which no server draws, an option's is not", async () => {
  const options = '<option v-for="o in options" :key="o" :value="o">{{ o }}</option>';
  assert.deepEqual(await eslintRules("app/components/base/Bad.vue", vue('defineProps<{ of: string; options: string[] }>();', `<select :value="of">${options}</select>`)), ["debussy/select-model"]);
  assert.deepEqual(await eslintRules("layers/plan/app/components/plan/Good.vue", vue('defineProps<{ options: string[] }>();\nconst of = defineModel<string>({ required: true });', `<select v-model="of">${options}</select>`)), []);
});

test("only utils/format.ts reads a time zone: Intl, timeZone, toLocale*String and the local accessors of Date are refused elsewhere", async () => {
  for (const [path, code] of [
    ["layers/card/app/utils/bad.ts", 'export const f = (at: string) => new Date(at).toLocaleString("fr-FR", { timeZone: "UTC" });\n'],
    ["layers/card/app/utils/bad.ts", 'export const f = new Intl.DateTimeFormat("fr-FR");\n'],
    ["layers/card/app/utils/bad.ts", 'export const f = { timeZone: "UTC" };\n'],
    ["app/utils/bad.ts", "export const f = (d: Date) => d.toLocaleTimeString();\n"],
    ["app/utils/bad.ts", "export const f = (d: Date) => d.getHours();\n"],
    ["app/utils/bad.ts", "export const f = (d: Date) => d.getTimezoneOffset();\n"],
  ]) assert.ok((await eslintRules(path, code)).includes("debussy/time-zone"), code);
  assert.ok((await eslintRules("layers/card/app/components/card/Bad.vue", vue("const d = new Date();", "<p>{{ d.toLocaleDateString() }}</p>"))).includes("debussy/time-zone"));
  assert.ok((await eslintRules("layers/card/app/components/card/Bad.vue", vue("const d = new Date(); const h = d.getMinutes();"))).includes("debussy/time-zone"));
  assert.deepEqual(await eslintRules("app/utils/format.ts", 'export const f = (at: string, timeZone: string) => new Intl.DateTimeFormat("fr-FR", { timeZone }).format(new Date(at));\n'), []);
  assert.deepEqual(await eslintRules("layers/card/app/utils/good.ts", "export const q = (d: Date) => [d.toISOString(), d.getUTCHours()];\n"), []);   // they do not depend on the zone
});

test("a component reads no clock: Date.now() is refused, the page's `now` taken as a prop is not", async () => {
  assert.ok((await eslintRules("layers/card/app/components/card/Bad.vue", vue("const age = computed(() => Date.now() - 1);", "<p>{{ age }}</p>"))).includes("no-restricted-syntax"));
  assert.ok((await eslintRules("app/components/base/Bad.vue", vue("", "<p>{{ Date.now() }}</p>"))).includes("vue/no-restricted-syntax"));
  assert.deepEqual(await eslintRules("layers/card/app/components/card/Good.vue", vue("const props = defineProps<{ now: number }>();\nconst age = computed(() => props.now - 1);", "<p>{{ age }}</p>")), []);
});

test("a read goes through useRead: a bare useAsyncData or useFetch is refused, useRead itself calls it", async () => {
  for (const [path, code] of [
    ["layers/instance/app/composables/useBad.ts", 'export const useBad = () => useAsyncData("instance", () => Promise.resolve(1));\n'],
    ["app/composables/useBad.ts", 'export const useBad = () => useLazyAsyncData("k", () => Promise.resolve(1));\n'],
    ["layers/card/app/composables/useBad.ts", 'export const useBad = () => useFetch("/api/cards");\n'],
  ]) assert.ok((await eslintRules(path, code)).includes("debussy/one-read"), code);
  assert.ok((await eslintRules("app/pages/bad.vue", vue('const { data } = await useAsyncData("k", () => Promise.resolve(1));', "<p>{{ data }}</p>"))).includes("debussy/one-read"));
  assert.deepEqual(await eslintRules("layers/instance/app/composables/useGood.ts", 'export const useGood = () => useRead("instance", () => Promise.resolve(1));\n'), []);
  assert.ok(!(await eslintRules("app/composables/useRead.ts", 'export const useRead = (k: string, f: () => Promise<unknown>) => useAsyncData(k, f);\n')).includes("debussy/one-read"));
});

test("633:C9 a toast goes through useNotify: a bare useToast is refused, useNotify itself calls it", async () => {
  for (const path of ["layers/card/app/composables/useBad.ts", "app/composables/useBad.ts"])
    assert.ok((await eslintRules(path, "export const useBad = () => useToast();\n")).includes("debussy/one-toast"), path);
  for (const path of ["app/pages/bad.vue", "app/layouts/bad.vue", "layers/plan/app/components/plan/BadRegion.vue"])
    assert.ok((await eslintRules(path, vue("const toast = useToast();", "<p>{{ toast }}</p>"))).includes("debussy/one-toast"), path);
  assert.ok(!(await eslintRules("app/composables/useNotify.ts", "export const useNotify = () => useToast();\n")).includes("debussy/one-toast"));
});

test("a Director is recognised by isDirectorKey: an actor, a sender or a requester compared with \"director\" is refused", async () => {
  for (const [path, code] of [
    ["app/utils/bad.ts", 'export const f = (l: { actor: string }) => l.actor === "director";\n'],
    ["layers/card/app/utils/bad.ts", 'export const f = (x: { sender: string }) => "director" !== x.sender;\n'],
    ["layers/card/app/utils/bad.ts", 'export const f = (requester: string) => requester == "director";\n'],
  ]) assert.ok((await eslintRules(path, code)).includes("debussy/director-predicate"), code);
  assert.ok((await eslintRules("layers/card/app/components/card/Bad.vue", vue("const line = { actor: 'x' };", "<p :data-director=\"line.actor === 'director'\" />"))).includes("debussy/director-predicate"));
  assert.deepEqual(await eslintRules("layers/card/app/utils/good.ts", 'export const f = (l: { actor: string }) => l.actor === "engine";\n'), []);
  assert.deepEqual(await eslintRules("layers/card/app/utils/good.ts", 'import { isDirectorKey } from "../../../../app/utils/role.ts";\nexport const f = (l: { actor: string }) => isDirectorKey(l.actor);\n'), []);
});

test("the board's layer names nothing of the plan's: not its composables, not its components, not its messages", async () => {
  for (const [path, script, template] of [
    ["layers/board/app/pages/boards/bad.vue", "const triage = usePlanFeature();", "<AppPage />"],
    ["layers/board/app/components/board/Bad.vue", "", "<PlanIntake />"],
    ["layers/board/app/components/board/Bad.vue", "", "<LazyPlanTriageRegion />"],
    ["layers/board/app/components/board/Bad.vue", "", '<p>{{ $t("plan.title") }}</p>'],
  ]) {
    assert.ok((await eslintRules(path, vue(script, template))).includes("debussy/layer-calls"), `${script} ${template}`);
  }
  assert.deepEqual(await eslintRules("layers/plan/app/pages/plan/good.vue", vue("const triage = usePlanFeature();", "<AppPage><PlanIntake /><p>{{ triage }}</p></AppPage>")), []);
});

const names = (n, from = 0) => Array.from({ length: n }, (_, i) => `p${from + i}`);
const typed = (n) => names(n).map((p) => `${p}: string;`).join(" ");
const THING = "layers/session/app/components/session/Thing.vue";
const narrow = (wide) => new ESLint({ cwd: ROOT, ruleFilter: ({ ruleId }) => ruleId === "debussy/narrow-interface",
  overrideConfig: [{ files: ["**/*.vue"], rules: { "debussy/narrow-interface": ["error", { wide }] } }] });
const debtless = narrow({});
async function narrowRules(path, script, only = debtless) {
  const [r] = await only.lintText(vue(script), { filePath: resolve(ROOT, path) });
  return r.messages.map((m) => m.message);
}

test("a component takes 20 entries at most: 21 are refused, 20 accepted, whatever the way they are declared", async () => {
  assert.equal(NARROW, 20);
  assert.deepEqual(await narrowRules(THING, `defineProps<{ ${typed(20)} }>();`), []);
  assert.equal((await narrowRules(THING, `defineProps<{ ${typed(21)} }>();`)).length, 1);
  assert.deepEqual(await narrowRules(THING, `withDefaults(defineProps<{ ${typed(20)} }>(), { p0: "a" });`), []);
  assert.equal((await narrowRules(THING, `withDefaults(defineProps<{ ${typed(21)} }>(), { p0: "a" });`)).length, 1);
  assert.deepEqual(await narrowRules(THING, `defineProps({ ${names(20).map((p) => `${p}: String`).join(", ")} });`), []);
  assert.equal((await narrowRules(THING, `defineProps({ ${names(21).map((p) => `${p}: String`).join(", ")} });`)).length, 1);
  assert.equal((await narrowRules(THING, `defineProps([${names(21).map((p) => `"${p}"`).join(", ")}]);`)).length, 1);
});

test("the entries are summed: props, each defineModel and each event", async () => {
  const mixed = (props, models, emits) => [
    `defineProps<{ ${typed(props)} }>();`,
    ...Array.from({ length: models }, (_, i) => `const m${i} = defineModel<string>("m${i}");`),
    `defineEmits<{ ${names(emits).map((e) => `${e}: []`).join("; ")} }>();`,
  ].join("\n");
  assert.deepEqual(await narrowRules(THING, mixed(15, 2, 3)), []);
  assert.equal((await narrowRules(THING, mixed(15, 3, 3))).length, 1);
  assert.equal((await narrowRules(THING, `defineProps<{ ${typed(10)} }>();\nconst a = defineModel<string>();\nconst b = defineModel<string>("b");\ndefineEmits(["x", "y", ${names(8).map((e) => `"${e}"`).join(", ")}]);`)).length, 1, "a default model, a named one, and an array of events");
  assert.equal((await narrowRules(THING, `defineProps<{ ${typed(19)} }>();\ndefineEmits<{ (e: "a"): void; (e: "b"): void }>();`)).length, 1, "call signatures of events");
});

test("a region is held as a presenter is", async () => {
  assert.equal((await narrowRules("layers/session/app/components/session/ThingRegion.vue", `defineProps<{ ${typed(21)} }>();`)).length, 1);
});

test("WIDE is a debt that only shrinks: its exact count passes, a bigger one fails, a smaller one fails and asks to lower it", async () => {
  const wide = narrow({ SessionThing: 22 });
  assert.deepEqual(await narrowRules(THING, `defineProps<{ ${typed(22)} }>();`, wide), []);
  const grown = await narrowRules(THING, `defineProps<{ ${typed(23)} }>();`, wide);
  assert.equal(grown.length, 1);
  assert.match(grown[0], /23/);
  const shrunk = await narrowRules(THING, `defineProps<{ ${typed(21)} }>();`, wide);
  assert.equal(shrunk.length, 1);
  assert.match(shrunk[0], /lower/i);
  const home = await narrowRules(THING, `defineProps<{ ${typed(20)} }>();`, wide);
  assert.match(home[0], /remove/i, "back under the bound: the debt leaves WIDE");
});

test("every debt of WIDE says why it is there", () => {
  assert.deepEqual(Object.keys(WHY).sort(), Object.keys(WIDE).sort());
  for (const [name, why] of Object.entries(WHY)) assert.ok(why.length > 20, name);
});

test("WIDE names components that exist, and neither Talk nor TalkPane", () => {
  const known = new Set(owners().components.keys());
  for (const name of Object.keys(WIDE)) assert.ok(known.has(name), `${name} is no component of the console`);
  assert.ok(!("SessionTalk" in WIDE) && !("SessionTalkPane" in WIDE), "the conversation is whole");
});

// `layer-calls` in extension mode (ADR 0104 D1): what an extension's repository takes from the console, given the .nuxt/ of the application that
// lints (here the console's own).
const extension = new ESLint({ cwd: ROOT, overrideConfig: [{ files: ["**/*.{ts,vue}"], plugins: { debussy: plugin }, rules: { "debussy/layer-calls": ["error", { extension: true }] } }] });
async function extensionReports(code) {
  const [r] = await extension.lintText(code, { filePath: resolve(ROOT, "e2e/probe/debussy_probe/console/app/pages/x.vue") });
  return r.messages.filter((m) => m.ruleId === "debussy/layer-calls").map((m) => m.message);
}

test("446:C4 an extension's layer names of the shell only what app/interface.json offers", async () => {
  assert.deepEqual(await extensionReports(vue("const { data } = usePolledRead('k', async () => 1);\nconst act = useAct();", "<AppPage><BaseFold name='x' title='t' icon='i' /><p>{{ data }}{{ act }}</p></AppPage>")), []);
  assert.equal((await extensionReports(vue("const found = useCardSearch();", "<AppPage><p>{{ found }}</p></AppPage>"))).length, 1, "a composable of the shell, not offered");
  assert.equal((await extensionReports(vue("", "<AppPage><BaseCardTile /></AppPage>"))).length, 1, "a component of the shell, not offered");
});

test("446:C4 an extension's layer names nothing of a brick's layer, even what the brick lists for the others", async () => {
  assert.ok(declaredInterface("card").includes("cardPath"));
  assert.equal((await extensionReports(vue("const p = cardPath('x');", "<AppPage><p>{{ p }}</p></AppPage>"))).length, 1);
  assert.equal((await extensionReports(vue("", "<AppPage><SessionLink :session='s' /></AppPage>"))).length, 1);
});

test("446:C4 the core's own mode does not change: a layer of the core still takes the whole shell", async () => {
  assert.deepEqual(await eslintRules("layers/board/app/components/board/Good.vue", vue("const found = useCardSearch();", "<p>{{ found }}</p>")).then((r) => r.filter((x) => x === "debussy/layer-calls")), []);
});
