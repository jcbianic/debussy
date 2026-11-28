import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { PaletteOffer } from "../../utils/palettes.ts";
import LibraryPalettes from "./LibraryPalettes.vue";

const offers = [
  { word: "aurore", state: "pulled", name: "Aurore", source: "acme/looks", update: "def5678", problem: "" },
  { word: "brume", state: "to_pull", name: "", source: "acme/looks", update: "", problem: "" },
  { word: "cassee", state: "pulled", name: "", source: "acme/looks", update: "", problem: "le fichier manque" },
] as PaletteOffer[];

test("each palette shows its name, its source and its state, those to pull first", async () => {
  const { findAll } = await mount(LibraryPalettes, { offers });
  const rows = findAll("[data-test=library-palette]");
  assert.equal(rows.length, 3);
  assert.match(rows[0]!.textContent!, /brume[\s\S]*À tirer[\s\S]*acme\/looks/);
  assert.match(rows[1]!.textContent!, /Aurore[\s\S]*Tirée/);
});

test("an offered palette is seen then pulled, a moved source is a pill, a file that no longer reads says why", async () => {
  const { findAll, find, emitted } = await mount(LibraryPalettes, { offers });
  assert.equal(findAll("[data-test=library-palette-open]").length, 1);
  (find("[data-test=library-palette-open]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["brume", "acme/looks"]]);
  assert.equal(findAll("[data-test=library-palette-update]").length, 1);
  assert.match(find("[data-test=library-palette-problem]")!.textContent!, /le fichier manque/);
});

test("no palette says how to get some", async () => {
  const { find } = await mount(LibraryPalettes, { offers: [] });
  assert.match(find("[data-test=library-palettes]")!.textContent!, /Aucune palette/);
});

test("a click on the name of a source asks to filter by it", async () => {
  const { findAll, emitted } = await mount(LibraryPalettes, { offers });
  const by = findAll("[data-test=library-by]");
  assert.ok(by.length, "the name of a source is a button");
  by[0]!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.source, [["acme/looks"]]);
});
