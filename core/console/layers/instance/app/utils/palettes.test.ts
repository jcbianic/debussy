import { test } from "node:test";
import assert from "node:assert/strict";
import { paletteTitle, palettesOrdered, type PaletteOffer } from "./palettes.ts";

const offer = (word: string, state: PaletteOffer["state"], name = "") => ({ word, state, name }) as PaletteOffer;

test("the palettes to pull come before the pulled, by word", () => {
  assert.deepEqual(palettesOrdered([offer("b", "pulled"), offer("z", "to_pull"), offer("a", "to_pull")]).map((o) => o.word), ["a", "z", "b"]);
});

test("a palette is read by its name, else its word", () => {
  assert.equal(paletteTitle(offer("aurore", "pulled", "Aurore boréale")), "Aurore boréale");
  assert.equal(paletteTitle(offer("aurore", "pulled")), "aurore");
});
