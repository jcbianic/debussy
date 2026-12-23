import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { boardLotNamed, boardLotRefusal, boardLotWord, toBoardAbandonRequest } from "./boardLots.ts";

const LOTS = [
  { name: "1.9.0", goal: "", state: "open" as const, cards: 2 },
  { name: "été 1", goal: "", state: "landed" as const, cards: 0 },
];

test("584:C3 boardLotNamed finds the lot a name folds to (case, accents, blanks), and nothing for another name", () => {
  assert.equal(boardLotNamed(LOTS, "1.9.0")?.name, "1.9.0");
  assert.equal(boardLotNamed(LOTS, "ÉTÉ  1")?.name, "été 1");
  assert.equal(boardLotNamed(LOTS, "Ete 1")?.name, "été 1");
  assert.equal(boardLotNamed(LOTS, "1.9.1"), undefined);
  assert.equal(boardLotNamed(LOTS, "  "), undefined);
});

test("647:C7 a state has its word in the reader's language", () => {
  const words = (language: "fr" | "en") => (["open", "landed", "abandoned"] as const).map((state) => boardLotWord(state, tongueOf(language)));
  assert.deepEqual(words("fr"), ["ouvert", "atterri", "abandonné"]);
  assert.deepEqual(words("en"), ["open", "landed", "abandoned"]);
});

test("647:C5 abandoning sends the name and the state alone", () => {
  assert.deepEqual(toBoardAbandonRequest("1.9.0"), { name: "1.9.0", state: "abandoned" });
});

const RENAMED = [...LOTS, { name: "1.10.0", goal: "", state: "open" as const, cards: 3 }, { name: "Vieux", goal: "", state: "abandoned" as const, cards: 1 }];
const why = (text: string, language: "fr" | "en" = "fr") => boardLotRefusal(text, RENAMED, "1.9.0", tongueOf(language));

test("663:C5 a new name is refused as it is typed: blank, « / », more than 40 characters, or taken by another lot, with its state and its cards", () => {
  assert.equal(why("   "), "Un lot porte un nom");
  assert.equal(why("1.9/beta"), "Pas de « / » : le nom est un mot de l'adresse");
  assert.equal(why("1.10.0"), "1.10.0 existe déjà (ouvert, 3 cartes)");
  assert.equal(why("  VIEUX "), "Vieux existe déjà (abandonné, 1 carte)");
  assert.equal(why("Ete 1"), "été 1 existe déjà (atterri, 0 carte)");
  assert.equal(why("x".repeat(41)), "40 caractères au plus");
  assert.equal(why("1.10.0", "en"), "1.10.0 already exists (open, 3 cards)");
});

test("663:C5 a free name passes, the lot's own in another case too; 40 characters do, counted as whole ones with blanks folded", () => {
  assert.equal(why("2.0.0"), "");
  assert.equal(boardLotRefusal("ÉTÉ 1", RENAMED, "été 1", tongueOf("fr")), "");
  assert.equal(why("x".repeat(40)), "");
  assert.equal(why("𝕏".repeat(40)), "");
  assert.equal(why(`  ${"x".repeat(19)}     ${"y".repeat(20)}  `), "");
});
