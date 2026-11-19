// The harness of the i18n (test/i18n.ts) under `node --test`: the real vue-i18n, in a presenter (template and script), in a composable,
// in <i18n-t>, with the plural rules of the console, in English on demand, and failing on a key that does not exist.
import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage, i18n } from "./i18n.ts";
import { mount } from "./mount.ts";
import { mountComposable, startEach } from "./composable.ts";
import GreetingFixture from "./fixtures/GreetingFixture.vue";
import MissingKeyFixture from "./fixtures/MissingKeyFixture.vue";
import { useCount } from "./composables/useCount.ts";

startEach(import.meta.url);

const text = (find: (s: string) => Element | null, test: string) => find(`[data-test=${test}]`)!.textContent;

test("a presenter shows French, through $t in its template and through useI18n().t in its script", async () => {
  const { find } = await mount(GreetingFixture, { n: 2 });
  assert.equal(text(find, "template"), "2 facultatifs");
  assert.equal(text(find, "script"), "2 obligatoires");
});

test("a composable that calls useI18n is loaded with its auto-imports", async () => {
  const { result, unmount } = await mountComposable(() => useCount(2));
  assert.equal(result.text.value, "2 facultatifs");
  await unmount();
});

test("<i18n-t> draws its slot in the message", async () => {
  const { find } = await mount(GreetingFixture, { n: 2 });
  assert.equal(find("[data-test=slot] b")!.textContent, "2");
  assert.equal(text(find, "slot"), "2 facultatifs");
});

// A message of the tests' own: English has a plural that differs from the singular only in the words, which the catalogues have not yet.
const probe = { en: "{n} run | {n} runs", fr: "{n} attente | {n} attentes" };
const counts = (language: "fr" | "en") => inLanguage(language, () => [0, 1, 2].map((n) => i18n.global.t("probe.plural", { n }, n)));

test("French gives the singular at 0 and 1 and the plural at 2; English the plural at 0, the singular at 1 and the plural at 2", async () => {
  for (const language of ["fr", "en"] as const) i18n.global.mergeLocaleMessage(language, { probe: { plural: probe[language] } });
  assert.deepEqual(await counts("fr"), ["0 attente", "1 attente", "2 attentes"]);
  assert.deepEqual(await counts("en"), ["0 runs", "1 run", "2 runs"]);
});

test("under inLanguage('en') a presenter shows English, and French again after it", async () => {
  const english = await inLanguage("en", async () => { const { find } = await mount(GreetingFixture, { n: 2 }); return text(find, "template"); });
  assert.equal(english, "2 optional");
  const { find } = await mount(GreetingFixture, { n: 2 });
  assert.equal(text(find, "template"), "2 facultatifs");
});

test("a key that is not in the catalogues fails the test", async () => {
  await assert.rejects(() => mount(MissingKeyFixture), /i18n key\(s\) missing from the catalogues: shell\.nope/);
});
