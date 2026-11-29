import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { StyleOffer } from "../../utils/styles.ts";
import LibraryStyles from "./LibraryStyles.vue";

const offers = [
  { word: "sobre", state: "pulled", name: "Sobre", source: "acme/looks", update: "def5678", problem: "", base: "partition", values: { radius: 4, "panel-radius": 12 } },
  { word: "brut", state: "to_pull", name: "", source: "acme/looks", update: "", problem: "", base: "contraste", values: {} },
  { word: "casse", state: "pulled", name: "", source: "acme/looks", update: "", problem: "radius : un entier de 0 à 24", base: "", values: {} },
] as StyleOffer[];

test("each style shows its name, its base, its source and its state, those to pull first", async () => {
  const { findAll } = await mount(LibraryStyles, { offers });
  const rows = findAll("[data-test=library-style]");
  assert.equal(rows.length, 3);
  assert.match(rows[0]!.textContent!, /brut[\s\S]*À tirer[\s\S]*contraste[\s\S]*acme\/looks/);
  assert.match(rows[2]!.textContent!, /Sobre[\s\S]*Tiré[\s\S]*sur partition/);
});

test("an offered style is seen then pulled, a moved source is a pill, a file that no longer reads says why", async () => {
  const { findAll, find, emitted } = await mount(LibraryStyles, { offers });
  assert.equal(findAll("[data-test=library-style-open]").length, 1);
  (find("[data-test=library-style-open]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["brut", "acme/looks"]]);
  assert.equal(findAll("[data-test=library-style-update]").length, 1);
  assert.match(find("[data-test=library-style-problem]")!.textContent!, /radius/);
});

test("no style says how to get some", async () => {
  const { find } = await mount(LibraryStyles, { offers: [] });
  assert.match(find("[data-test=library-styles]")!.textContent!, /Aucun style/);
});

test("a click on the name of a source asks to filter by it", async () => {
  const { findAll, emitted } = await mount(LibraryStyles, { offers });
  const by = findAll("[data-test=library-by]");
  assert.ok(by.length, "the name of a source is a button");
  by[0]!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.source, [["acme/looks"]]);
});

test("each style shows a sample of its shape, drawn with the radii it sets", async () => {
  const { findAll } = await mount(LibraryStyles, { offers });
  const samples = findAll("[data-test=library-style-sample]") as HTMLElement[];
  assert.equal(samples.length, 3);
  const sobre = samples[2]!;
  assert.equal(sobre.style.getPropertyValue("--sk-sample-radius"), "4px");
  assert.equal(sobre.style.getPropertyValue("--sk-sample-panel-radius"), "12px");
  assert.equal(samples[0]!.style.getPropertyValue("--sk-sample-radius"), "");
});
