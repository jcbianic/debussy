import { test } from "node:test";
import assert from "node:assert/strict";
import { copiedKey, paletteMatch, paletteTitle, palettesOrdered, palettesTally, paletteSwatch, SWATCH_TOKENS, type PaletteOffer } from "./palettes.ts";

const offer = (word: string, state: PaletteOffer["state"], name = "") => ({ word, state, name }) as PaletteOffer;

test("the palettes to pull come before the pulled, by word", () => {
  assert.deepEqual(palettesOrdered([offer("b", "pulled"), offer("z", "to_pull"), offer("a", "to_pull")]).map((o) => o.word), ["a", "z", "b"]);
});

test("a palette is read by its name, else its word", () => {
  assert.equal(paletteTitle(offer("aurore", "pulled", "Aurore boréale")), "Aurore boréale");
  assert.equal(paletteTitle(offer("aurore", "pulled")), "aurore");
});

test("the palettes are tallied by source, and read under the name of their folder", () => {
  assert.deepEqual(palettesTally([{ source: "a" }, { source: "a" }, { source: "b" }]), { a: 2, b: 1 });
  assert.equal(copiedKey("palettes"), "library-palettes");
});

test("a palette offered shows under the source chosen alone, and the tally of the view says as many", () => {
  const offers = [{ word: "a", source: "x/s" }, { word: "c", source: "y/t" }] as PaletteOffer[];
  for (const source of ["x/s", "y/t", "z/u"]) assert.equal(palettesTally(offers)[source] ?? 0, offers.filter((o) => paletteMatch(o, { source })).length);
});

test("a palette offered answers a term in its word, its name and its source, and the tally says as many", () => {
  const offers = [{ word: "dusk", name: "Crépuscule", source: "x/s" }, { word: "dawn", name: "", source: "y/t" }] as PaletteOffer[];
  assert.deepEqual(palettesTally(offers, "CREPUSCULE"), { "x/s": 1 });
  assert.deepEqual(palettesTally(offers, "dawn"), { "y/t": 1 });
  for (const q of ["", "crepuscule", "y/t", "zzz"]) for (const source of ["x/s", "y/t", "z/u"])
    assert.equal(palettesTally(offers, q)[source] ?? 0, offers.filter((o) => paletteMatch(o, { source, q })).length);
});

test("a palette's swatch is one chip per token and per mode, the ground first, a missing colour left out", () => {
  const p = { light: { ground: "#fff", ink: "#111", accent: "#c30" }, dark: { ground: "#000", ink: "#eee", accent: "#f96", ok: "#6c9", warn: "#fc6" } } as unknown as PaletteOffer;
  assert.equal(SWATCH_TOKENS[0], "ground");
  assert.deepEqual(paletteSwatch(p, "light"), [["ground", "#fff"], ["ink", "#111"], ["accent", "#c30"]]);
  assert.deepEqual(paletteSwatch(p, "dark").map(([k]) => k), [...SWATCH_TOKENS]);
});
