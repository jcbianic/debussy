import { test } from "node:test";
import assert from "node:assert/strict";
import { boardStewardDoes, boardStewardFor, boardStewardNext, boardMinutesText, boardOffBanner, boardOffText, type BoardStewardState } from "./boardStewards.ts";

const steward = (more: Partial<BoardStewardState> = {}): BoardStewardState => ({
  id: "watch", kind: "task", state: "", post: { function: "board-steward", agents: [] }, brief: "", after: 0, archiving: false, stalled: 15, pool: 5,
  agents: [], status: "idle", in_charge: 0, cards: [], next_card: 0, next_at: "", ...more,
} as unknown as BoardStewardState);
const NOW = Date.parse("2026-11-19T10:00:00Z");

test("a duration is said in minutes under an hour, then in hours and minutes", () => {
  assert.deepEqual([5, 60, 90, 240].map(boardMinutesText), ["5 min", "1 h", "1 h 30", "4 h"]);
});

test("an entry is found by its key, the post of a state being « stage:<state> »", () => {
  const all = [steward(), steward({ id: "stage:landing", kind: "stage", state: "landing" })];
  assert.equal(boardStewardFor(all, "landing")?.id, "stage:landing");
  assert.equal(boardStewardFor(all, "build"), undefined);
  assert.equal(boardStewardFor(undefined, "landing"), undefined);
});

test("what a task steward does is turned from its threshold and its pool, without a word from the core", () => {
  assert.equal(boardStewardDoes(steward(), ""), "Prévenu de chaque carte arrêtée sans un mot depuis plus de 15 min ; il demande à son handler de dire pourquoi. 5 cartes au plus par agent.");
  assert.match(boardStewardDoes(steward({ pool: 1 }), ""), /1 carte au plus par agent/);
});

test("what a stage steward does is turned from its state, and from its delay when it has one", () => {
  const stage = steward({ id: "stage:landing", kind: "stage", state: "landing", stalled: 0, pool: 0 });
  assert.equal(boardStewardDoes(stage, "Atterrissage"), "Prévenu de chaque carte qui entre en Atterrissage, à son entrée, une fois par entrée.");
  assert.equal(boardStewardDoes({ ...stage, after: 240 }, "Construction"), "Prévenu de chaque carte qui entre en Construction, une fois qu'elle y est restée 4 h, une fois par entrée.");
});

test("the archivist says what it is for, at the final state it serves", () => {
  const archivist = steward({ id: "stage:delivered", kind: "stage", state: "delivered", archiving: true });
  assert.match(boardStewardDoes(archivist, "Livrée"), /^Archiviste : prévenu de chaque carte qui atteint l'état de fin Livrée/);
});

test("the next card is said with its delay, as due, or as the next entry when none is known", () => {
  assert.equal(boardStewardNext(steward({ next_card: 57, next_at: "2026-11-19T10:04:00Z" }), NOW), "n° 57 dans 4 min");
  assert.equal(boardStewardNext(steward({ next_card: 57, next_at: "2026-11-19T09:59:00Z" }), NOW), "n° 57 · due");
  assert.equal(boardStewardNext(steward({ next_card: 0 }), NOW), "à la prochaine entrée");
});

test("a steward switched off says since when, to the minute", () => {
  assert.equal(boardOffText(steward({ status: "off", off_since: "2026-11-19T09:05:30Z" })), "suspendu depuis 09:05");
});

test("the banner of a switched-off steward says its two effects; the guard's adds that new task stewards may be born, one per slice of the pool", () => {
  const stage = boardOffBanner(steward({ id: "stage:landing", kind: "stage", status: "off", off_since: "2026-11-19T09:05:00Z" }));
  assert.equal(stage, "Suspendu sur cette machine depuis 09:05 : rien ne lui est dit. Une session déjà au travail continue. À la reprise, tout ce qui est dû part d'un coup.");
  const guard = boardOffBanner(steward({ status: "off", off_since: "2026-11-19T09:05:00Z", pool: 5 }));
  assert.match(guard, /part d'un coup, et de nouveaux task stewards peuvent naître, un par tranche de 5 cartes\.$/);
});

test("a steward's agent is the first holder of its post, else the post's function", async () => {
  const { boardStewardAgent } = await import("./boardStewards.ts");
  assert.equal(boardStewardAgent({ post: { function: "f", agents: [{ agent: "lander", weight: 1, share: 100 }] } } as never), "lander");
  assert.equal(boardStewardAgent({ post: { function: "lander", agents: [] } } as never), "lander");
});
