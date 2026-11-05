import assert from "node:assert/strict";
import { test } from "node:test";
import { ContractError, parseCommand } from "../../contract/contract.ts";

// Patch local n° 8 : `board-cards` règle comment naissent les nouvelles cartes d'un board.
const refused = (raw: unknown, field: string) =>
  assert.throws(() => parseCommand(raw), (e: unknown) => e instanceof ContractError && e.field === field);

test("problem : cardMode classic ou orchestrated, orchestrée sans contexte de production", () => {
  assert.deepEqual(parseCommand({ kind: "problem", description: " x ", cardMode: "orchestrated" }), { kind: "problem", description: "x", cardMode: "orchestrated" });
  assert.deepEqual(parseCommand({ kind: "problem", description: "x", context: "tempo", cardMode: "classic" }), { kind: "problem", description: "x", context: "tempo", cardMode: "classic" });
  refused({ kind: "problem", description: "x", cardMode: "fancy" }, "cardMode");
  refused({ kind: "problem", description: "x", context: "tempo", cardMode: "orchestrated" }, "cardMode");
});

test("board-cards : le mode des cartes est accepté tel quel", () => {
  assert.deepEqual(parseCommand({ kind: "board-cards", context: "self", cards: "orchestrated" }), { kind: "board-cards", context: "self", cards: "orchestrated" });
  assert.deepEqual(parseCommand({ kind: "board-cards", context: "self", cards: "classic" }), { kind: "board-cards", context: "self", cards: "classic" });
});

test("board-cards : un mode inconnu, un champ en trop, un contexte vide ou absent sont refusés", () => {
  refused({ kind: "board-cards", context: "self", cards: "auto" }, "cards");
  refused({ kind: "board-cards", context: "self" }, "cards");
  refused({ kind: "board-cards", context: "self", cards: "classic", extra: 1 }, "extra");
  refused({ kind: "board-cards", context: "", cards: "classic" }, "context");
  refused({ kind: "board-cards", cards: "classic" }, "context");
});
