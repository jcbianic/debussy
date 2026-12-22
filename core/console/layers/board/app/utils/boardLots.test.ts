import { test } from "node:test";
import assert from "node:assert/strict";
import { boardLotNamed } from "./boardLots.ts";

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
