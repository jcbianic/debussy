// The console's architecture rules bite: each known fault is reported by ESLint or stylelint, a compliant file is not. The files are
// given in memory, under a path that says where they would live (the rules' scope depends on it).
import { test } from "node:test";
import assert from "node:assert/strict";
import { resolve } from "node:path";
import { ESLint } from "eslint";
import stylelint from "stylelint";
import { ROOT } from "./debussy.mjs";

const eslint = new ESLint({ cwd: ROOT });

/** The rules that complain about `code` placed at `path`. */
async function eslintRules(path, code) {
  const [r] = await eslint.lintText(code, { filePath: resolve(ROOT, path) });
  return r.messages.map((m) => m.ruleId ?? m.message);
}

async function styleRules(path, code) {
  const { results } = await stylelint.lint({ code, codeFilename: resolve(ROOT, path), cwd: ROOT });
  return results[0].warnings.map((w) => w.rule);
}

const vue = (script, template = "<p>ok</p>", extra = "") => `<script setup lang="ts">\n${script}\n</script>\n\n<template>\n  ${template}\n</template>\n${extra}`;

test("a .vue file with a <style> block is refused", async () => {
  assert.ok((await eslintRules("app/components/base/Bad.vue", vue("", "<p>x</p>", "<style>p { color: red; }</style>\n"))).includes("vue/no-restricted-block"));
});

test("a Tailwind utility class in a template is refused, the project's own classes are not", async () => {
  assert.ok((await eslintRules("app/components/base/Bad.vue", vue("", '<p class="flex gap-2">x</p>'))).includes("vue/no-restricted-class"));
  assert.ok((await eslintRules("app/components/base/Bad.vue", vue("", '<p class="md:hidden">x</p>'))).includes("vue/no-restricted-class"));
  assert.deepEqual(await eslintRules("app/components/base/Good.vue", vue("", '<p class="page-head__main table num sr-only icon-s field-wide">x</p>')), []);
});

test("a component that fetches, navigates or calls a brick's composable is refused: the page orchestrates", async () => {
  for (const script of ['await $fetch("/api/sessions");', 'await useRequestFetch()("/api/sessions");', 'await useGateway()("/api/sessions");', 'navigateTo("/");', "const { data } = useAsyncData('k', () => Promise.resolve(1));", "usePolling(() => Promise.resolve());", "const s = useSessionList();"]) {
    assert.ok((await eslintRules("layers/session/app/components/session/Bad.vue", vue(script))).includes("no-restricted-syntax"), script);
  }
  assert.ok((await eslintRules("app/components/app/Bad.vue", vue("", '<button @click="navigateTo(\'/\')">x</button>'))).includes("vue/no-restricted-syntax"));
});

test("a presenter with props and emits passes; a page may orchestrate", async () => {
  assert.deepEqual(await eslintRules("layers/session/app/components/session/Good.vue", vue("defineProps<{ name: string }>();\ndefineEmits<{ go: [] }>();", "<button @click=\"$emit('go')\">{{ name }}</button>")), []);
  assert.deepEqual(await eslintRules("layers/session/app/pages/sessions/good.vue", vue("const { listing } = useSessionList();\nawait navigateTo('/');", "<AppPage><p>{{ listing }}</p></AppPage>")), []);
});

test("a brick's page draws itself in <AppPage>, never in its own frame", async () => {
  for (const template of ['<div class="page"><p>x</p></div>', "<AppPage><BasePageHeader><template #title>x</template></BasePageHeader></AppPage>"]) {
    assert.ok((await eslintRules("layers/session/app/pages/sessions/bad.vue", vue("", template))).includes("vue/no-restricted-syntax"), template);
  }
  assert.ok((await eslintRules("layers/session/app/pages/sessions/bad.vue", vue("", '<AppPage v-if="a"><p>x</p></AppPage>\n  <div v-else />'))).includes("vue/no-restricted-syntax"));
  assert.deepEqual(await eslintRules("layers/session/app/pages/sessions/good.vue", vue("", '<AppPage v-if="a" rail-label="X"><template #title>x</template><p>y</p><template #rail><p>z</p></template></AppPage>\n  <AppPage v-else />')), []);
});

test("a brick binds no key of its own: it declares its commands, the layout binds the one keymap", async () => {
  const binds = "defineShortcuts({ c: () => undefined });";
  for (const path of ["layers/session/app/pages/sessions/bad.vue", "layers/session/app/components/session/Bad.vue", "app/components/app/Bad.vue"]) {
    assert.ok((await eslintRules(path, vue(binds))).includes("no-restricted-syntax"), path);
  }
  assert.ok((await eslintRules("layers/session/app/composables/useBad.ts", `export const useBad = () => ${binds}\n`)).includes("no-restricted-syntax"));
  assert.deepEqual(await eslintRules("layers/session/app/pages/sessions/good.vue", vue("useCommands(() => []);", "<AppPage><p>x</p></AppPage>")), []);
});

test("the shell names no brick, except the layout", async () => {
  assert.ok((await eslintRules("app/composables/useBad.ts", "export const useBad = () => useSessionList();\n")).includes("no-restricted-syntax"));
  assert.deepEqual(await eslintRules("app/layouts/default.vue", vue("const bricks = [useSessionNav()];", "<div><p>{{ bricks }}</p><slot /></div>")), []);
});

test("a layer imports nothing from another layer, the shell nothing from a layer", async () => {
  assert.ok((await eslintRules("layers/session/app/utils/bad.ts", 'import { x } from "../../../card/app/utils/cards";\nexport const y = x;\n')).includes("debussy/layer-boundary"));
  assert.ok((await eslintRules("layers/session/app/utils/bad.ts", 'import { x } from "~~/layers/board/app/utils/boards";\nexport const y = x;\n')).includes("debussy/layer-boundary"));
  assert.ok((await eslintRules("app/utils/bad.ts", 'import { x } from "../../layers/session/app/utils/sessions";\nexport const y = x;\n')).includes("debussy/layer-boundary"));
  assert.deepEqual(await eslintRules("layers/session/app/composables/good.ts", 'import type { Detail } from "../utils/sessions";\nexport type D = Detail;\n'), []);
});

test("a component's CSS takes its colours from the skin's tokens, never written out", async () => {
  for (const css of [".x { color: #fff; }\n", ".x { color: white; }\n", ".x { box-shadow: 0 0 4px rgb(0 0 0 / .5); }\n"]) {
    assert.ok((await styleRules("app/assets/css/components/bad.css", css)).length > 0, css);
  }
  assert.deepEqual(await styleRules("app/assets/css/components/good.css", ".x { color: var(--sk-ink); background: color-mix(in oklab, var(--sk-ground) 92%, transparent); }\n"), []);
  assert.deepEqual(await styleRules("app/assets/css/theme/skins/any.css", 'html[data-skin="any"] { --sk-ink: #1b2236; }\n'), []);   // a skin is where colours are written
});

test("a session's page is built by sessionPath alone: a link by its name, in a template or a script, is refused", async () => {
  for (const [script, template] of [
    ["", '<NuxtLink :to="`/sessions/${encodeURIComponent(s.name)}`">x</NuxtLink>'],
    ["", '<NuxtLink to="/sessions/demo">x</NuxtLink>'],
    ['await navigateTo("/sessions/" + name);', "<AppPage />"],
    ["await navigateTo(`/sessions/${name}`);", "<AppPage />"],
  ]) {
    const path = template === "<AppPage />" ? "layers/card/app/pages/cards/bad.vue" : "layers/card/app/components/card/Bad.vue";
    assert.ok((await eslintRules(path, vue(script, template))).includes("debussy/session-link"), script || template);
  }
  assert.ok((await eslintRules("layers/instance/app/utils/bad.ts", "export const p = (n: string) => `/sessions/${n}`;\n")).includes("debussy/session-link"));
  assert.deepEqual(await eslintRules("layers/card/app/components/card/Good.vue", vue("defineProps<{ s: { id: string } }>();", '<NuxtLink :to="sessionPath(s)">x</NuxtLink>')), []);
  assert.deepEqual(await eslintRules("layers/session/app/utils/sessions.ts", "export const sessionPath = (s: { id: string }) => `/sessions/${encodeURIComponent(s.id)}`;\n"), []);
});
