import { test } from "node:test";
import assert from "node:assert/strict";
import { boardTabs, boardAgent, boardAgentQuery, boardAgentFilter, boardLot, boardLotQuery, boardTab, boardTabQuery, boardSearch, boardSearchQuery, boardStatePath, boardFilterQuery, boardClonePath, boardRoutinesPath, boardRoutineAsked } from "./boardAddress.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

test("a board's page shows its cards unless the URL asks for its journal, which alone goes into the URL", () => {
  assert.equal(boardTab({}), "cards");
  assert.equal(boardTab({ view: "journal" }), "journal");
  assert.equal(boardTab({ view: ["journal", "x"] }), "journal");
  assert.equal(boardTab({ view: "autre" }), "cards");
  assert.deepEqual(boardTabQuery("cards"), {});
  assert.deepEqual(boardTabQuery("journal"), { view: "journal" });
});

test("the delivered tab goes into the URL as ?view=delivered and an unknown value brings back the cards", () => {
  assert.equal(boardTab({ view: "delivered" }), "delivered");
  assert.deepEqual(boardTabQuery("delivered"), { view: "delivered" });
  assert.equal(boardTab({ view: "livre" }), "cards");
  assert.deepEqual(boardTabs(FR_TONGUE).map((t) => t.id), ["cards", "delivered", "journal"]);
});

test("the journal tab says what it holds: what happened to the board and to its cards", () => {
  assert.equal(boardTabs(FR_TONGUE).find((t) => t.id === "journal")!.hint, "ce qui est arrivé au board et à ses cartes");
});

test("the search among a board's cards is read from the URL and written there only when it says something", () => {
  assert.equal(boardSearch({}), "");
  assert.equal(boardSearch({ q: "garde" }), "garde");
  assert.equal(boardSearch({ q: ["a", "b"] }), "a");
  assert.deepEqual(boardSearchQuery("garde"), { q: "garde" });
  assert.deepEqual(boardSearchQuery("  "), {});
});

test("the agent whose cards are shown is read from the URL and written there only when there is one, beside the search", () => {
  assert.equal(boardAgent({}), "");
  assert.equal(boardAgent({ agent: "farrenc" }), "farrenc");
  assert.equal(boardAgent({ agent: ["a", "b"] }), "a");
  assert.deepEqual(boardAgentQuery("farrenc"), { agent: "farrenc" });
  assert.deepEqual(boardAgentQuery(""), {});
});

test("a click on a number sets the filter, a second click on the same one or the cross removes it, another number replaces it", () => {
  assert.equal(boardAgentFilter("", "farrenc"), "farrenc");
  assert.equal(boardAgentFilter("farrenc", "farrenc"), "");
  assert.equal(boardAgentFilter("farrenc", "ravel"), "ravel");
});

test("the page of an end state keeps the state, the search and the agent, and leaves the empty ones out", () => {
  assert.equal(boardStatePath("flux", "done"), "/boards/flux/cards?state=done");
  assert.equal(boardStatePath("flux", "done", "  carte  ", "ab12cd"), "/boards/flux/cards?state=done&q=carte&agent=ab12cd");
  assert.equal(boardStatePath("le flux", "done", "", "ab12cd"), "/boards/le%20flux/cards?state=done&agent=ab12cd");
});

test("the board's page under a filter: the search and the agent it had, none when there is none", () => {
  assert.equal(boardFilterQuery(), "");
  assert.equal(boardFilterQuery(" carte ", "ab12cd"), "?q=carte&agent=ab12cd");
});

test("the page of a board's clone is under the board, on a repository only when one is asked", () => {
  assert.equal(boardClonePath("flux"), "/boards/flux?view=clone");
  assert.equal(boardClonePath("flux", "api"), "/boards/flux?view=clone&repository=api");
  assert.equal(boardClonePath("a b"), "/boards/a%20b?view=clone");
});

test("476:C3 the clone tab is asked by ?view=clone, and a board with no repository shows its cards instead", () => {
  assert.equal(boardTab({ view: "clone" }, true), "clone");
  assert.equal(boardTab({ view: "clone" }, false), "cards");
  assert.equal(boardTab({ view: "journal" }, false), "journal");
  assert.deepEqual(boardTabQuery("clone"), { view: "clone" });
});

test("476:C1 the clone tab comes last and only for a board that has a repository, with its hint", () => {
  assert.deepEqual(boardTabs(FR_TONGUE).map((t) => t.id), ["cards", "delivered", "journal"]);
  assert.deepEqual(boardTabs(FR_TONGUE, false).map((t) => t.id), ["cards", "delivered", "journal"]);
  const four = boardTabs(FR_TONGUE, true);
  assert.deepEqual(four.map((t) => t.id), ["cards", "delivered", "journal", "clone"]);
  assert.deepEqual([four[3]!.label, four[3]!.hint], ["Clone", "les branches de son dépôt, sur cet hôte"]);
});

test("476:C4 only the Clone option carries the alert it is given", () => {
  const tabs = boardTabs(FR_TONGUE, { alert: "le clone demande un regard" });
  assert.deepEqual(tabs.filter((t) => t.alert).map((t) => [t.id, t.alert]), [["clone", "le clone demande un regard"]]);
  assert.equal(boardTabs(FR_TONGUE, { alert: "" }).some((t) => t.alert), false);
  assert.equal(boardTabs(FR_TONGUE, true).some((t) => t.alert), false);
});

test("470:C6 boardRoutinesPath names the section and the routine; boardRoutineAsked reads them back, nothing for another rail", () => {
  assert.equal(boardRoutinesPath("flux"), "/boards/flux?rail=routines");
  assert.equal(boardRoutinesPath("flux", "veille"), "/boards/flux?rail=routines&routine=veille");
  assert.equal(boardRoutinesPath("le flux", "a b"), "/boards/le%20flux?rail=routines&routine=a+b");
  assert.equal(boardRoutineAsked({ rail: "routines", routine: "veille" }), "veille");
  assert.equal(boardRoutineAsked({ rail: "routines" }), "");
  assert.equal(boardRoutineAsked({ rail: ["routines", "x"], routine: ["veille"] }), "veille");
  assert.equal(boardRoutineAsked({ rail: "stewards", routine: "veille" }), null);
  assert.equal(boardRoutineAsked({}), null);
});

test("584:C4 the lot whose cards are shown is read from the URL and written there only when there is one; the state page and the board's page carry it", () => {
  assert.equal(boardLot({}), "");
  assert.equal(boardLot({ lot: "1.9.0" }), "1.9.0");
  assert.equal(boardLot({ lot: ["1.9.0", "b"] }), "1.9.0");
  assert.deepEqual(boardLotQuery("1.9.0"), { lot: "1.9.0" });
  assert.deepEqual(boardLotQuery(""), {});
  assert.equal(boardStatePath("flux", "done", "", "", "1.9.0"), "/boards/flux/cards?state=done&lot=1.9.0");
  assert.equal(boardStatePath("flux", "done"), "/boards/flux/cards?state=done");
  assert.equal(boardFilterQuery("", "", "1.9.0"), "?lot=1.9.0");
  assert.equal(boardFilterQuery(" carte ", "ab12cd", "1.9.0"), "?q=carte&agent=ab12cd&lot=1.9.0");
});
