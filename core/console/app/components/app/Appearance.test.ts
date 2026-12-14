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

test("under the waiting-screen choice, one toggle populates the lake or empties it, says which in its word and aria-pressed, and emits « toggle »", async () => {
  const empty = await mount(Appearance, { ...props, populated: false });
  const button = empty.find("[data-test=appearance-lake]")!;
  assert.equal(button.textContent!.trim(), "Peupler le lac");
  assert.equal(button.getAttribute("aria-pressed"), "false");
  (button as HTMLElement).click();
  assert.equal(empty.emitted.toggle?.length, 1);
  const full = await mount(Appearance, { ...props, populated: true });
  assert.equal(full.find("[data-test=appearance-lake]")!.textContent!.trim(), "Vider le lac");
  assert.equal(full.find("[data-test=appearance-lake]")!.getAttribute("aria-pressed"), "true");
});
