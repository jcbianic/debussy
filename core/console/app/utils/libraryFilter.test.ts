import { test } from "node:test";
import assert from "node:assert/strict";
import type { Tongue } from "./format.ts";
import { tabCounts, tallyAdd, tallyBy, tallyTotal } from "./libraryFilter.ts";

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
