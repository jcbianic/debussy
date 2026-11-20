import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { inLanguage } from "../../../test/i18n.ts";
import Appearance from "./Appearance.vue";

const props = {
  palette: "strip", style: "strip", mode: "dark", language: "fr", collapsed: false,
  palettes: [{ id: "strip", label: "Strip" }], styles: [{ id: "strip", label: "Strip" }], modes: [{ id: "dark", label: "Sombre" }],
  languages: [{ id: "fr", label: "Français" }, { id: "en", label: "English" }],
};

test("a fourth choice, the language, offers both languages in their own names, and says which is chosen", async () => {
  const { find, findAll } = await mount(Appearance, props);
  const group = find("[data-test=appearance-language]")!;
  assert.equal(group.getAttribute("aria-label"), "Langue");
  assert.deepEqual(findAll("[data-test=appearance-language] button").map((b) => [b.textContent, b.getAttribute("aria-pressed")]), [["Français", "true"], ["English", "false"]]);
});

test("choosing a language emits it, and the group is named in the reader's language", async () => {
  const { find, findAll, emitted } = await mount(Appearance, props);
  (findAll("[data-test=appearance-language] button")[1] as HTMLElement).click();
  assert.deepEqual(emitted["update:language"], [["en"]]);
  await inLanguage("en", async () => {
    const en = await mount(Appearance, { ...props, language: "en" });
    assert.equal(en.find("[data-test=appearance-language]")!.getAttribute("aria-label"), "Language");
  });
  assert.ok(find("[data-test=appearance-palette]"));
});
