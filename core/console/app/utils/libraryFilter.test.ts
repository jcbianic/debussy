import { test } from "node:test";
import assert from "node:assert/strict";
import type { Tongue } from "./format.ts";
import { libraryFilterOf, libraryFrom, libraryLink, libraryFilterQuery, librarySourceOptions, tabCounts, tallyAdd, tallyBy, tallyTotal } from "./libraryFilter.ts";

test("a tally counts what a view holds, by source", () => {
  const held = [{ source: "acme/s" }, { source: "acme/s" }, { source: "acme/t" }];
  assert.deepEqual(tallyBy(held, (i) => i.source), { "acme/s": 2, "acme/t": 1 });
  assert.deepEqual(tallyBy([], (i: { source: string }) => i.source), {});
});

test("its total is what the tab wears; nothing read yet is no total", () => {
  assert.equal(tallyTotal({ "acme/s": 2, "acme/t": 1 }), 3);
  assert.equal(tallyTotal({}), 0);
  assert.equal(tallyTotal(undefined), null);
});

test("two tallies add up source by source", () => {
  assert.deepEqual(tallyAdd({ a: 1, b: 2 }, { b: 3, c: 1 }), { a: 1, b: 5, c: 1 });
});

test("the tabs wear the total of their tally, by their label; a view not read yet wears none, a dash", () => {
  const tongue = { label: (key: string) => ({ "views.boards": "Boards", "views.skills": "Skills" })[key] } as unknown as Tongue;
  assert.deepEqual(tabCounts({ "views.boards": { a: 1, b: 1 }, "views.skills": null }, tongue), { Boards: 2, Skills: null });
});

test("a source chosen makes a tab wear what its view holds from that source alone, none when it holds nothing from it", () => {
  const tongue = { label: (key: string) => key } as unknown as Tongue;
  const tallies = { Boards: { a: 1, b: 2 }, Skills: { b: 4 }, Updates: null };
  assert.deepEqual(tabCounts(tallies, tongue, "a"), { Boards: 1, Skills: 0, Updates: null });
  assert.equal(tallyTotal({ a: 1, b: 2 }, "b"), 2);
  assert.equal(tallyTotal(undefined, "b"), null);
});

test("the source is read from the address, whatever else it holds; none or twice is none or the first", () => {
  assert.deepEqual(libraryFilterOf({ source: "acme/s", x: "1" }), { source: "acme/s" });
  assert.deepEqual(libraryFilterOf({}), { source: "" });
  assert.deepEqual(libraryFilterOf({ source: ["a", "b"] }), { source: "a" });
});

test("the address is written with the source, the rest of it kept, and without it when none is chosen", () => {
  assert.deepEqual(libraryFilterQuery({ x: "1", q: "tdd" }, { source: "acme/s" }), { x: "1", q: "tdd", source: "acme/s" });
  assert.deepEqual(libraryFilterQuery({ x: "1", source: "acme/s" }, { source: "" }), { x: "1" });
  assert.deepEqual(libraryFilterQuery({ source: "old" }, { source: "new" }), { source: "new" });
});

test("a source of the selector counts what the shelves hold from it, the views apart and those not read left out", () => {
  const tallies = { Skills: { a: 3, b: 1 }, Boards: { a: 1 }, Sources: { a: 1, b: 1 }, Skins: null };
  assert.deepEqual(librarySourceOptions(tallies, ["Sources"], ["a", "b", "c"]), [{ source: "a", n: 4 }, { source: "b", n: 1 }, { source: "c", n: 0 }]);
});

test("an item is from the source chosen, or from any when none is", () => {
  assert.equal(libraryFrom("acme/s", { source: "" }), true);
  assert.equal(libraryFrom("acme/s", { source: "acme/s" }), true);
  assert.equal(libraryFrom("acme/t", { source: "acme/s" }), false);
  assert.equal(libraryFrom("", { source: "acme/s" }), false);
});

test("the link of a tab carries the source chosen, and none when none is", () => {
  assert.equal(libraryLink("/library/boards", { source: "acme/s" }), "/library/boards?source=acme%2Fs");
  assert.equal(libraryLink("/library/boards", { source: "" }), "/library/boards");
});
