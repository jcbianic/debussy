import { test } from "node:test";
import assert from "node:assert/strict";
import { cardsListQuery, cardsShown, cardsShownQuery, cardStateList, cardStateListQuery, cardsFrozen } from "./cardLists.ts";
test("the list shows the cards not archived, or the archived ones alone, as the URL says", () => {
  assert.equal(cardsShown({}), "current");
  assert.equal(cardsShown({ archived: "1" }), "archived");
  assert.equal(cardsShown({ archived: ["true"] }), "archived");
  assert.equal(cardsShown({ archived: "non" }), "current");
  assert.equal(cardsShown({ mine: "1" }), "mine");   // « À vous »: the cards that await the Director
  assert.equal(cardsShown({ mine: "1", archived: "1" }), "archived");
  assert.deepEqual(cardsShownQuery("mine"), { mine: "1" });
  assert.deepEqual(cardsListQuery("mine"), { limit: 200 });
  assert.deepEqual(cardsShownQuery("current"), {});
  assert.deepEqual(cardsShownQuery("archived"), { archived: "1" });
  assert.deepEqual(cardsListQuery("current"), { limit: 200 });
  assert.deepEqual(cardsListQuery("archived"), { limit: 200, archived: "true" });
});

test("« Gelées » is the cards put aside, read from the same word of activity as the pill; the archive wins over it", () => {
  assert.equal(cardsShown({ frozen: "1" }), "frozen");
  assert.equal(cardsShown({ frozen: "1", archived: "1" }), "archived");
  assert.equal(cardsShown({ frozen: "1", mine: "1" }), "mine");
  assert.deepEqual(cardsShownQuery("frozen"), { frozen: "1" });
  assert.deepEqual(cardsListQuery("frozen"), { limit: 200 });   // frozen cards are not archived: the same list, filtered by activity
  const cards = [{ id: 1 }, { id: 2 }, { id: 3 }] as { id: number }[];
  assert.deepEqual(cardsFrozen(cards, { 1: { word: "paused" }, 2: { word: "working" } }).map((c) => c.id), [1]);
});

test("the page of a state: the address gives its state, search, agent, page and size; the gateway reads the board, the filters and an offset", () => {
  const l = cardStateList({ state: "done", q: "carte", agent: "ab12cd", page: "3", size: "25" });
  assert.deepEqual(l, { state: "done", q: "carte", agent: "ab12cd", lot: "", page: 3, size: 25 });
  assert.deepEqual(cardStateListQuery("flux", l), { board: "flux", state: "done", q: "carte", agent: "ab12cd", limit: 25, offset: 50 });
  assert.deepEqual(cardStateList({ state: "done", page: "-2", size: "7" }), { state: "done", q: "", agent: "", lot: "", page: 1, size: 50 });
  assert.deepEqual(cardStateListQuery("flux", cardStateList({ state: "done" })), { board: "flux", state: "done", limit: 50, offset: 0 });
});

test("584:C4 the page of a state keeps the lot of the address and asks the gateway for it", () => {
  const l = cardStateList({ state: "done", lot: "1.9.0" });
  assert.equal(l.lot, "1.9.0");
  assert.equal(cardStateListQuery("flux", l).lot, "1.9.0");
  assert.equal("lot" in cardStateListQuery("flux", cardStateList({ state: "done" })), false);
});
