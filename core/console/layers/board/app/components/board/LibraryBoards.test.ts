import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardOffer } from "../../utils/boardLibrary.ts";
import LibraryBoards from "./LibraryBoards.vue";

const offers = [
  { word: "release", state: "pulled", board: "a1b2c3", source: "acme/s", update: "def5678" },
  { word: "audit", state: "to_pull", board: "", source: "acme/s", update: "" },
  { word: "bugfix", state: "pulled", board: "d4e5f6", source: "acme/s", update: "" },
] as BoardOffer[];

test("each board a source offers shows its word, its source and its state, the boards to pull first", async () => {
  const { findAll } = await mount(LibraryBoards, { offers });
  const rows = findAll("[data-test=library-board]");
  assert.equal(rows.length, 3);
  assert.match(rows[0]!.textContent!, /audit[\s\S]*À tirer[\s\S]*acme\/s/);
  assert.match(rows[1]!.textContent!, /bugfix[\s\S]*Tiré/);
});

test("a pulled board leads to its page; an offered one is seen then pulled; a moved source is a pill, nothing to choose", async () => {
  const { findAll, emitted } = await mount(LibraryBoards, { offers });
  const rows = findAll("[data-test=library-board]");
  assert.equal(rows[0]!.querySelector("a"), null);
  assert.equal(rows[2]!.querySelector("a")!.getAttribute("href"), "/instance/boards/a1b2c3");
  assert.ok(rows[2]!.querySelector("[data-test=library-board-update]"));
  assert.equal(rows[1]!.querySelector("[data-test=library-board-update]"), null);
  assert.equal(findAll("[data-test=library-board-open]").length, 1);
  (findAll("[data-test=library-board-open]")[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["audit", "acme/s"]]);
});

test("no board says how to get some", async () => {
  const { find } = await mount(LibraryBoards, { offers: [] });
  assert.match(find("[data-test=library-boards]")!.textContent!, /Aucun board/);
});

test("a click on the name of a source asks to filter by it", async () => {
  const { findAll, emitted } = await mount(LibraryBoards, { offers });
  const by = findAll("[data-test=library-by]");
  assert.ok(by.length, "the name of a source is a button");
  by[0]!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.source, [["acme/s"]]);
});
