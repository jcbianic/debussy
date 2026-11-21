import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, nuxt, startEach } from "../../test/composable.ts";
import { i18n } from "../../test/i18n.ts";
import { useLanguage } from "./useLanguage.ts";

startEach(import.meta.url);

// @nuxtjs/i18n's `setLocale` is not vue-i18n's: the test lends it, and records what it was asked.
const asked: string[] = [];
const composer = i18n.global as unknown as { setLocale: (l: string) => Promise<void> };
composer.setLocale = async (l) => { asked.push(l); i18n.global.locale.value = l as "fr"; };
const known = (instance: string | null) => { nuxt.states.set("director", ref(instance ? { instance } : null)); };

test("it says the language now, and choosing one sets the locale and writes the cookie named after the instance", async () => {
  asked.length = 0; known("demo");
  const { result, unmount } = await mountComposable(() => useLanguage());
  assert.equal(result.language.value, "fr");
  result.language.value = "en";
  assert.deepEqual(asked, ["en"]);
  assert.equal(result.language.value, "en");
  assert.equal(nuxt.states.get("cookie:debussy-lang-demo")!.value, "en");
  result.language.value = "fr";
  assert.equal(nuxt.states.get("cookie:debussy-lang-demo")!.value, "fr");
  await unmount();
});

test("the cookie of another instance is not written, and an instance not known yet writes none", async () => {
  asked.length = 0; known("demo");
  const { result, unmount } = await mountComposable(() => useLanguage());
  result.language.value = "en";
  assert.equal(nuxt.states.has("cookie:debussy-lang-other"), false);
  await unmount();
  known(null); nuxt.states.delete("cookie:debussy-lang-demo");
  const again = await mountComposable(() => useLanguage());
  again.result.language.value = "fr";
  assert.deepEqual(asked.at(-1), "fr");   // the page still changes
  assert.equal([...nuxt.states.keys()].some((k) => k.startsWith("cookie:")), false);
  await again.unmount();
});

test("the languages offered are both, each in its own name", async () => {
  const { result, unmount } = await mountComposable(() => useLanguage());
  assert.deepEqual(result.languages.value, [{ id: "fr", label: "Français" }, { id: "en", label: "English" }]);
  await unmount();
});
