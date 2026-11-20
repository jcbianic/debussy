import { test } from "node:test";
import assert from "node:assert/strict";
import { boardMasterDoes, boardMasterFor, boardMasterNext, boardMinutesText, type BoardMasterState } from "./boardMasters.ts";

const master = (more: Partial<BoardMasterState> = {}): BoardMasterState => ({
  id: "watch", kind: "task", state: "", post: { function: "board-master", agents: [] }, brief: "", after: 0, archiving: false, stalled: 15, pool: 5,
  agents: [], status: "idle", in_charge: 0, cards: [], next_card: 0, next_at: "", ...more,
} as unknown as BoardMasterState);
const NOW = Date.parse("2026-11-19T10:00:00Z");

test("a duration is said in minutes under an hour, then in hours and minutes", () => {
  assert.deepEqual([5, 60, 90, 240].map(boardMinutesText), ["5 min", "1 h", "1 h 30", "4 h"]);
});

test("an entry is found by its key, the post of a state being « stage:<state> »", () => {
  const all = [master(), master({ id: "stage:landing", kind: "stage", state: "landing" })];
  assert.equal(boardMasterFor(all, "landing")?.id, "stage:landing");
  assert.equal(boardMasterFor(all, "build"), undefined);
  assert.equal(boardMasterFor(undefined, "landing"), undefined);
});

test("what a task master does is turned from its threshold and its pool, without a word from the core", () => {
  assert.equal(boardMasterDoes(master(), ""), "Prévenu de chaque carte arrêtée sans un mot depuis plus de 15 min ; il demande à son orchestrateur de dire pourquoi. 5 cartes au plus par agent.");
  assert.match(boardMasterDoes(master({ pool: 1 }), ""), /1 carte au plus par agent/);
});

test("what a stage master does is turned from its state, and from its delay when it has one", () => {
  const stage = master({ id: "stage:landing", kind: "stage", state: "landing", stalled: 0, pool: 0 });
  assert.equal(boardMasterDoes(stage, "Atterrissage"), "Prévenu de chaque carte qui entre en Atterrissage, à son entrée, une fois par entrée.");
  assert.equal(boardMasterDoes({ ...stage, after: 240 }, "Construction"), "Prévenu de chaque carte qui entre en Construction, une fois qu'elle y est restée 4 h, une fois par entrée.");
});

test("the archivist says what it is for, at the final state it serves", () => {
  const archivist = master({ id: "stage:delivered", kind: "stage", state: "delivered", archiving: true });
  assert.match(boardMasterDoes(archivist, "Livrée"), /^Archiviste : prévenu de chaque carte qui atteint l'état de fin Livrée/);
});

test("the next card is said with its delay, as due, or as the next entry when none is known", () => {
  assert.equal(boardMasterNext(master({ next_card: 57, next_at: "2026-11-19T10:04:00Z" }), NOW), "n° 57 dans 4 min");
  assert.equal(boardMasterNext(master({ next_card: 57, next_at: "2026-11-19T09:59:00Z" }), NOW), "n° 57 · due");
  assert.equal(boardMasterNext(master({ next_card: 0 }), NOW), "à la prochaine entrée");
});
