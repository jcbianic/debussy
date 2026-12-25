import { test } from "node:test";
import assert from "node:assert/strict";
import type { Tongue } from "./format.ts";
import { libraryElsewhere, libraryFilterOf, libraryFits, libraryFound, libraryFrom, libraryLink, libraryMatches, libraryFilterQuery, librarySourceOptions, tabCounts, tallyAdd, tallyBy, tallyTotal } from "./libraryFilter.ts";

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
  assert.deepEqual(libraryFilterOf({ source: "acme/s", x: "1" }), { source: "acme/s", q: "" });
  assert.deepEqual(libraryFilterOf({}), { source: "", q: "" });
  assert.deepEqual(libraryFilterOf({ source: ["a", "b"] }), { source: "a", q: "" });
});

test("the address is written with the source, the rest of it kept, and without it when none is chosen", () => {
  assert.deepEqual(libraryFilterQuery({ x: "1", q: "tdd" }, { source: "acme/s", q: "tdd" }), { x: "1", q: "tdd", source: "acme/s" });
  assert.deepEqual(libraryFilterQuery({ x: "1", source: "acme/s" }, { source: "", q: "" }), { x: "1" });
  assert.deepEqual(libraryFilterQuery({ source: "old" }, { source: "new", q: "" }), { source: "new" });
});

test("a source of the selector counts what the shelves hold from it, the views apart left out, and says no count until every shelf is read", () => {
  const tallies = { Skills: { a: 3, b: 1 }, Boards: { a: 1 }, Sources: { a: 1, b: 1 } };
  assert.deepEqual(librarySourceOptions(tallies, ["Sources"], ["a", "b", "c"]), [{ source: "a", n: 4 }, { source: "b", n: 1 }, { source: "c", n: 0 }]);
  assert.deepEqual(librarySourceOptions({ ...tallies, Skins: null }, ["Sources"], ["a", "c"]), [{ source: "a", n: null }, { source: "c", n: null }]);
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

test("the term is read from the address, the first of it when given twice, and written with the rest kept, none when it is empty", () => {
  assert.deepEqual(libraryFilterOf({ q: "justesse", source: "a/s" }), { source: "a/s", q: "justesse" });
  assert.deepEqual(libraryFilterOf({ q: ["x", "y"] }), { source: "", q: "x" });
  assert.deepEqual(libraryFilterQuery({ x: "1" }, { source: "", q: "tdd" }), { x: "1", q: "tdd" });
  assert.deepEqual(libraryFilterQuery({ q: "old", x: "1" }, { source: "", q: "" }), { x: "1" });
  assert.deepEqual(libraryFilterQuery({}, { source: "a/s", q: "tdd" }), { source: "a/s", q: "tdd" });
});

test("the link of a tab carries the term as well as the source", () => {
  assert.equal(libraryLink("/library/personas", { source: "", q: "justesse" }), "/library/personas?q=justesse");
  assert.equal(libraryLink("/library/personas", { source: "a/s", q: "deux mots" }), "/library/personas?source=a%2Fs&q=deux%20mots");
});

test("a term matches without regard to case or accents, every word of it in some field; an empty term matches all", () => {
  assert.equal(libraryMatches("JUSTÉSSE", "Intraitable sur la justesse"), true);
  assert.equal(libraryMatches("justesse", "Intraitable sur la Justèsse"), true);
  assert.equal(libraryMatches("intraitable justesse", "Farrenc", "intraitable sur la justesse"), true, "its words may be in two fields");
  assert.equal(libraryMatches("intraitable tempo", "intraitable sur la justesse"), false);
  assert.equal(libraryMatches("", "anything"), true);
  assert.equal(libraryMatches("   ", "anything"), true);
  assert.equal(libraryMatches("x"), false);
});

test("a term in an empty field matches nothing, and the fields may lack", () => {
  assert.equal(libraryMatches("a", undefined, "", "abc"), true);
  assert.equal(libraryMatches("a", undefined, ""), false);
});

test("an item fits the filter when its source is the one chosen and the term is in its fields", () => {
  assert.equal(libraryFits({ source: "a/s", q: "tdd" }, "a/s", "tdd skill"), true);
  assert.equal(libraryFits({ source: "a/s", q: "tdd" }, "b/t", "tdd skill"), false);
  assert.equal(libraryFits({ source: "a/s", q: "tdd" }, "a/s", "other"), false);
  assert.equal(libraryFits({ source: "", q: "" }, "a/s"), true, "no filter fits all, whatever the fields");
});

test("the views elsewhere are the other tabs that hold something, with their figure, in the order of the tabs", () => {
  const tabs = [{ to: "/library/skills", label: "Skills" }, { to: "/library/personas", label: "Personas" }, { to: "/library/boards", label: "Boards" }, { to: "/library/sources", label: "Sources", apart: true }];
  const counts = { Skills: 0, Personas: 1, Boards: 3, Sources: null };
  assert.deepEqual(libraryElsewhere(counts, tabs, "/library/skills"), [{ to: "/library/personas", label: "Personas", n: 1 }, { to: "/library/boards", label: "Boards", n: 3 }]);
  assert.deepEqual(libraryElsewhere(counts, tabs, "/library/boards"), [{ to: "/library/personas", label: "Personas", n: 1 }]);
  assert.equal(libraryElsewhere(counts, [{ to: "/library/skills?q=x", label: "Skills" }, { to: "/library/boards?q=x", label: "Boards" }], "/library/skills").length, 1, "the query of a link is not part of its view");
  assert.deepEqual(libraryElsewhere({}, tabs, "/library/skills"), []);
});

test("what answers is the sum of the tabs, not said while nothing read does and one is not read yet", () => {
  assert.equal(libraryFound({ Skills: 2, Boards: null, Personas: 1 }), 3);
  assert.equal(libraryFound({ Skills: 0, Boards: null }), null);
  assert.equal(libraryFound({ Skills: 0, Boards: 0 }), 0);
});
