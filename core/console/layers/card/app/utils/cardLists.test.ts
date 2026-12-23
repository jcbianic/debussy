import { test } from "node:test";
import assert from "node:assert/strict";
import { cardsListQuery, cardsShown, cardsShownQuery, cardStateList, cardStateListQuery } from "./cardLists.ts";
test("the list shows the cards not archived, or the archived ones alone, as the URL says", () => {
  assert.equal(cardsShown({}), "current");
  assert.equal(cardsShown({ archived: "1" }), "archived");
  assert.equal(cardsShown({ archived: ["true"] }), "archived");
  assert.equal(cardsShown({ archived: "non" }), "current");
  assert.equal(cardsShown({ mine: "1" }), "mine");
  assert.equal(cardsShown({ mine: "1", archived: "1" }), "archived");
  assert.deepEqual(cardsShownQuery("mine"), { mine: "1" });
  assert.deepEqual(cardsShownQuery("current"), {});
  assert.deepEqual(cardsShownQuery("archived"), { archived: "1" });
  assert.deepEqual(cardsListQuery("current", 50), { limit: 50 });
  assert.deepEqual(cardsListQuery("archived", 100), { limit: 100, archived: "true" });
});

test("« Gelées » is the cards put aside, which the brick lists; the archive wins over it", () => {
  assert.equal(cardsShown({ frozen: "1" }), "frozen");
  assert.equal(cardsShown({ frozen: "1", archived: "1" }), "archived");
  assert.equal(cardsShown({ frozen: "1", mine: "1" }), "mine");
  assert.deepEqual(cardsShownQuery("frozen"), { frozen: "1" });
  assert.deepEqual(cardsListQuery("frozen", 50), { limit: 50, paused: "true" });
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
