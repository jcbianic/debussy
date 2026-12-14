import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { inLanguage } from "../../../test/i18n.ts";
import Appearance from "./Appearance.vue";

const props = {
  palette: "strip", style: "strip", mode: "dark", language: "fr", collapsed: false,
  palettes: [{ id: "strip", label: "Strip" }], styles: [{ id: "strip", label: "Strip" }], modes: [{ id: "dark", label: "Sombre" }],
  curtain: "animated", populated: false, curtains: [{ id: "animated", label: "Animé" }, { id: "still", label: "Fixe" }, { id: "bare", label: "Sans décor" }],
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

test("the waiting screen is a fifth choice: Animated, Still, Bare, and choosing one emits it", async () => {
  const { find, findAll, emitted } = await mount(Appearance, props);
  assert.equal(find("[data-test=appearance-curtain]")!.getAttribute("aria-label"), "Écran d'attente");
  assert.deepEqual(findAll("[data-test=appearance-curtain] button").map((b) => [b.textContent, b.getAttribute("aria-pressed")]), [["Animé", "true"], ["Fixe", "false"], ["Sans décor", "false"]]);
  (findAll("[data-test=appearance-curtain] button")[2] as HTMLElement).click();
  assert.deepEqual(emitted["update:curtain"], [["bare"]]);
});

test("the sentence on reduced motion appears only when the system asks for less motion", async () => {
  assert.equal((await mount(Appearance, props)).find("[data-test=appearance-reduced]"), null);
  const reduced = await mount(Appearance, { ...props, reduced: true });
  assert.match(reduced.find("[data-test=appearance-reduced]")!.textContent!, /moins de mouvement/);
});

test("under the waiting-screen choice, the button keeps its word, « Voir l'écran de chargement »; it toggles the hub: aria-pressed says whether it is open, a click emits « toggle »", async () => {
  const closed = await mount(Appearance, { ...props, populated: false });
  const button = closed.find("[data-test=appearance-curtain-preview]")!;
  assert.equal(button.textContent!.trim(), "Voir l'écran de chargement");
  assert.equal(button.getAttribute("aria-pressed"), "false");
  (button as HTMLElement).click();
  assert.equal(closed.emitted.toggle?.length, 1);
  const open = await mount(Appearance, { ...props, populated: true });
  assert.equal(open.find("[data-test=appearance-curtain-preview]")!.textContent!.trim(), "Voir l'écran de chargement");
  assert.equal(open.find("[data-test=appearance-curtain-preview]")!.getAttribute("aria-pressed"), "true");
});
