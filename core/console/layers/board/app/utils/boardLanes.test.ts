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
/** The page's board: its columns, its cards not at an end by lot, and whether it is searched or filtered on a lot. */
const on = (columns: CardColumn[], openByLot: Record<string, number> = {}, sought = false) => ({ columns, openByLot, sought });
const LOTS = [{ name: "1.0", state: "open" as const }, { name: "2.0", state: "open" as const }, { name: "0.9", state: "landed" as const }, { name: "0.8", state: "landed" as const }];

test("597:C3 the lanes: open lots in the bandeau's order, then the landed, then none; a lane counts its cards read outside the end states and the end states' lots", () => {
  const { state, group } = kit({ 1: "1.0", 11: "1.0", 2: "2.0", 5: "0.9", 6: "0.9" });
  const board = on([
    col("work", [state("a", [1, 2, 3, 4, 6])], [group(10, [10, 11])]),
    col("end", [state("z", [5], { end: "done", total: 7, lots: { "2.0": 3, "0.9": 2, "": 2 } })]),
  ], { "0.9": 1 });
  const lanes = boardLanes(board, LOTS, [2, 4]);
  assert.deepEqual(lanes.map((l) => [l.lot, l.state, l.count, l.owed]), [["1.0", "open", 2, 0], ["2.0", "open", 4, 1], ["0.9", "landed", 3, 0], ["", "open", 5, 1]]);   // the mother (10) has no lot
});

test("an open lot whose cards are all beyond the cut has a lane", () => {
  const { state } = kit({ 1: "1.0" });
  const board = on([col("work", [state("a", [1])]), col("end", [state("z", [], { end: "done", total: 3, lots: { "2.0": 3 } })])]);
  assert.deepEqual(boardLanes(board, LOTS, []).map((l) => l.lot), ["1.0", "2.0"]);
});

test("657:C1 a landed or abandoned lot whose cards are all at an end has no lane, though one is drawn", () => {
  const { state } = kit({ 1: "1.0", 5: "0.9", 6: "0.8" });
  const lots = [LOTS[0]!, LOTS[2]!, { name: "0.8", state: "abandoned" as const }];
  const board = on([col("work", [state("a", [1])]), col("end", [state("z", [5, 6], { end: "done", total: 2, lots: { "0.9": 1, "0.8": 1 } })])]);
  assert.deepEqual(boardLanes(board, lots, []).map((l) => l.lot), ["1.0"]);
});

test("657:C2 a landed lot with a card not at an end keeps its lane, marked, counting all its cards", () => {
  const { state } = kit({ 2: "0.9" });
  const board = on([col("work", [state("a", [2])]), col("end", [state("z", [], { end: "done", total: 3, lots: { "0.9": 3 } })])], { "0.9": 1 });
  assert.deepEqual(boardLanes(board, LOTS, []).map((l) => [l.lot, l.state, l.count]), [["0.9", "landed", 4]]);
});

test("657:C4 a lot sought has its lane back, even when the card found is beyond those drawn", () => {
  const { state } = kit({});
  const board = on([col("end", [state("z", [], { end: "done", total: 1, lots: { "0.9": 1 } })])], {}, true);
  assert.deepEqual(boardLanes(board, LOTS, []).map((l) => [l.lot, l.count]), [["0.9", 1]]);
});

test("657:C5 a filter that leaves only finished cards on the page does not take an unfinished lot for finished", () => {
  const { state } = kit({ 5: "0.9" });
  const board = on([col("end", [state("z", [5], { end: "done", total: 1, lots: { "0.9": 1 } })])], { "0.9": 1 });
  assert.deepEqual(boardLanes(board, LOTS, []).map((l) => l.lot), ["0.9"]);
});

test("636:C2 the lanes keep the order the lots are given in, never sorted again, no lot last", () => {
  const { state } = kit({ 1: "1.10", 2: "Zed", 3: "2.0", 4: "0.9", 5: "0.8" });
  const board = on([col("work", [state("a", [1, 2, 3, 4, 5, 6])])], { "0.9": 1, "0.8": 1 });
  const given = [...["2.0", "Zed", "1.10"].map((name) => ({ name, state: "open" as const })), ...["0.9", "0.8"].map((name) => ({ name, state: "landed" as const }))];
  assert.deepEqual(boardLanes(board, given, []).map((l) => l.lot), ["2.0", "Zed", "1.10", "0.9", "0.8", ""]);
});

test("647:C7 the lane of an abandoned lot carries its state, and exists only with a card not at an end", () => {
  const { state } = kit({ 1: "0.7" });
  const lots = [{ name: "0.7", state: "abandoned" as const }, { name: "0.6", state: "abandoned" as const }];
  const board = on([col("work", [state("a", [1])]), col("end", [state("z", [], { end: "done", total: 2, lots: { "0.6": 2 } })])], { "0.7": 1 });
  assert.deepEqual(boardLanes(board, lots, []).map((l) => [l.lot, l.state]), [["0.7", "abandoned"]]);
});
