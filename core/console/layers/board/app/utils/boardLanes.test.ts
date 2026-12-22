import { test } from "node:test";
import assert from "node:assert/strict";
import type { CardColumn, PlacedCard } from "../../../../app/utils/tile.ts";
import type { SplitGroup } from "../../../../app/utils/split.ts";
import { boardLanes } from "./boardLanes.ts";

/** Cards carrying the lots given (card number → lot), each test its own. */
const kit = (lots: Record<number, string>) => {
  const placed = (id: number, st: string): PlacedCard => ({ card: { id, title: `Carte ${id}`, state: st, board: "b", lot: lots[id] ?? "" } } as PlacedCard);
  return {
    state: (id: string, ids: number[], extra = {}) => ({ state: id, label: id, start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: ids.map((i) => placed(i, id)), ...extra }),
    group: (parent: number, ids: number[]): SplitGroup => ({ parent, here: ids.length, cards: ids.map((i) => placed(i, "a")) } as SplitGroup),
  };
};
const col = (id: string, states: ReturnType<ReturnType<typeof kit>["state"]>[], groups: SplitGroup[] = []): CardColumn => ({ id, label: id, count: 0, groups, drain: false, states } as CardColumn);
const LOTS = [{ name: "1.0", state: "open" }, { name: "2.0", state: "open" }, { name: "0.9", state: "landed" }, { name: "0.8", state: "landed" }];

test("597:C3 the lanes: open lots in the bandeau's order, then the landed, then none; a lane counts its cards read outside the end states and the end states' lots", () => {
  const { state, group } = kit({ 1: "1.0", 11: "1.0", 2: "2.0", 5: "0.9" });
  const board = {
    columns: [
      col("work", [state("a", [1, 2, 3, 4])], [group(10, [10, 11])]),
      col("end", [state("z", [5], { end: "done", total: 7, lots: { "2.0": 3, "0.9": 2, "": 2 } })]),
    ],
  };
  const lanes = boardLanes(board, LOTS, [2, 4]);
  assert.deepEqual(lanes.map((l) => [l.lot, l.landed, l.count, l.owed]), [["1.0", false, 2, 0], ["2.0", false, 4, 1], ["0.9", true, 2, 0], ["", false, 5, 1]]);   // the mother (10) has no lot
});

test("a landed lot with no tile on the page has no lane; an open lot whose cards are all beyond the cut has one", () => {
  const { state } = kit({ 1: "1.0" });
  const board = { columns: [col("work", [state("a", [1])]), col("end", [state("z", [], { end: "done", total: 5, lots: { "2.0": 3, "0.9": 2 } })])] };
  assert.deepEqual(boardLanes(board, LOTS, []).map((l) => l.lot), ["1.0", "2.0"]);
});

test("636:C2 the lanes keep the order the lots are given in, never sorted again, no lot last", () => {
  const { state } = kit({ 1: "1.10", 2: "Zed", 3: "2.0", 4: "0.9", 5: "0.8" });
  const board = { columns: [col("work", [state("a", [1, 2, 3, 4, 5, 6])])] };
  const given = [...["2.0", "Zed", "1.10"].map((name) => ({ name, state: "open" })), ...["0.9", "0.8"].map((name) => ({ name, state: "landed" }))];
  assert.deepEqual(boardLanes(board, given, []).map((l) => l.lot), ["2.0", "Zed", "1.10", "0.9", "0.8", ""]);
});
