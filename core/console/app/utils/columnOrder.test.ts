import { test } from "node:test";
import assert from "node:assert/strict";
import type { CardColumn, PlacedCard } from "./tile.ts";
import type { CardSplit, SplitGroup } from "./split.ts";
import { columnOrder, columnDrawing, boardLanes } from "./columnOrder.ts";

const placed = (id: number, lot = "", st = "s"): PlacedCard => ({ card: { id, title: `Carte ${id}`, state: st, board: "b", lot } } as PlacedCard);
const lotOf: Record<number, string> = {};
const inLot = (lot: string, ...ids: number[]) => ids.forEach((i) => (lotOf[i] = lot));
const forget = () => { for (const k of Object.keys(lotOf)) Reflect.deleteProperty(lotOf, k); };
const state = (id: string, ids: number[], extra = {}) => ({ state: id, label: id, start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: ids.map((i) => placed(i, lotOf[i] ?? "", id)), ...extra });
const group = (parent: number, ids: number[]): SplitGroup => ({ parent, here: ids.length, cards: ids.map((i) => placed(i, lotOf[i] ?? "")) } as SplitGroup);
const split = (parent: number, columns: string[]): CardSplit => ({ parent, columns, cards: [] } as unknown as CardSplit);
const col = (id: string, states: ReturnType<typeof state>[], groups: SplitGroup[] = []): CardColumn => ({ id, label: id, count: 0, groups, drain: false, states } as CardColumn);
const ids = (cs: PlacedCard[]) => cs.map((p) => p.card.id);

test("the states' cards come in the order of the column, each state in its own order", () => {
  const board = { columns: [col("work", [state("a", [3, 1]), state("b", [2])])], splits: [] };
  assert.deepEqual(ids(columnOrder(board, "work", [])), [3, 1, 2]);
});

test("the cards owed to the Director come first, once: the halos', then the states'", () => {
  const board = { columns: [col("work", [state("a", [1, 2]), state("b", [3])], [group(10, [11, 12])])], splits: [] };
  assert.deepEqual(ids(columnOrder(board, "work", [3, 12])), [12, 3, 11, 1, 2]);
});

test("the halos follow the rows of the bands, not the numbers", () => {
  const board = {
    columns: [col("c1", [state("a", [])], [group(5, [51]), group(9, [91])]), col("c2", [state("a", [])])],
    splits: [split(5, ["c1"]), split(9, ["c1", "c2"])],
  };
  assert.deepEqual(ids(columnOrder(board, "c1", [])), [91, 51]);
  assert.deepEqual(columnDrawing(board, "c1", []).halos.map((g) => g.parent), [9, 5]);
});

test("an unknown column has no order", () => {
  assert.deepEqual(columnOrder({ columns: [], splits: [] }, "x", []), []);
});

test("without a lot a column is drawn whole, its states as they are", () => {
  const board = { columns: [col("work", [state("a", [1, 2])])], splits: [] };
  assert.deepEqual(columnDrawing(board, "work", []).states, board.columns[0]!.states);
  assert.deepEqual(columnDrawing(board, "work", [], undefined).states, board.columns[0]!.states);
});

test("with a lot a column keeps its cards, its pinned ones, its halos and its end state's total", () => {
  inLot("1.0", 1, 3, 11, 12); inLot("2.0", 2, 10, 13);
  const board = {
    columns: [col("work", [state("a", [1, 2, 3]), state("z", [4], { end: "done", total: 9, lots: { "1.0": 4, "2.0": 5 } })], [group(10, [10, 11, 12, 13]), group(20, [13])])],
    splits: [],
  };
  const d = columnDrawing(board, "work", [3, 13], "1.0");
  assert.deepEqual(ids(d.states[0]!.cards), [1, 3]);
  assert.deepEqual(d.states[1], { ...board.columns[0]!.states[1], total: 4, cards: d.states[1]!.cards });
  assert.deepEqual(d.halos.map((g) => [g.parent, ids(g.cards), g.here]), [[10, [11, 12], 2]]);   // the mother (10) is of another lot; the empty halo goes
  assert.deepEqual(ids(d.pinned), [3]);
  assert.equal(columnDrawing(board, "work", [], "none").states[1]!.total, 0);
  const lone = columnDrawing(board, "work", [], "2.0").halos[0]!;
  assert.equal(lone.here, 1);   // the mother stands in her own lot's halo, and is not a sub-card
});

test("the order of the board does not depend on a lane", () => {
  inLot("1.0", 1);
  const board = { columns: [col("work", [state("a", [1, 2])])], splits: [] };
  assert.deepEqual(ids(columnOrder(board, "work", [])), [1, 2]);
});

const lots = [{ name: "1.0", state: "open" }, { name: "2.0", state: "open" }, { name: "0.9", state: "landed" }, { name: "0.8", state: "landed" }];

test("597:C3 the lanes: open lots in the bandeau's order, then the landed, then none; a lane counts its cards read outside the end states and the end states' lots", () => {
  forget();
  inLot("1.0", 1, 11); inLot("2.0", 2); inLot("0.9", 5);
  const board = {
    columns: [
      col("work", [state("a", [1, 2, 3, 4])], [group(10, [10, 11])]),
      col("end", [state("z", [5], { end: "done", total: 7, lots: { "2.0": 3, "0.9": 2, "": 2 } })]),
    ],
    splits: [],
  };
  const lanes = boardLanes(board, lots, [2, 4]);
  assert.deepEqual(lanes.map((l) => [l.lot, l.landed, l.count, l.owed]), [["1.0", false, 2, 0], ["2.0", false, 4, 1], ["0.9", true, 2, 0], ["", false, 5, 1]]);   // the mother (10) has no lot
});

test("a landed lot with no tile on the page has no lane; an open lot whose cards are all beyond the cut has one", () => {
  forget();
  inLot("1.0", 1);
  const board = { columns: [col("work", [state("a", [1])]), col("end", [state("z", [], { end: "done", total: 5, lots: { "2.0": 3, "0.9": 2 } })])], splits: [] };
  assert.deepEqual(boardLanes(board, lots, []).map((l) => l.lot), ["1.0", "2.0"]);
});
