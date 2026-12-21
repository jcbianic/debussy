import { test } from "node:test";
import assert from "node:assert/strict";
import type { CardColumn, PlacedCard } from "./tile.ts";
import type { CardSplit, SplitGroup } from "./split.ts";
import { columnOrder, columnDrawing } from "./columnOrder.ts";

const placed = (id: number): PlacedCard => ({ card: { id, title: `Carte ${id}`, state: "s", board: "b" } } as PlacedCard);
const state = (id: string, ids: number[], extra = {}) => ({ state: id, label: id, start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: ids.map(placed), ...extra });
const group = (parent: number, ids: number[]): SplitGroup => ({ parent, cards: ids.map(placed) } as SplitGroup);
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
    splits: [split(5, ["c1"]), split(9, ["c1", "c2"])],   // the widest band (9) is on top
  };
  assert.deepEqual(ids(columnOrder(board, "c1", [])), [91, 51]);
  assert.deepEqual(columnDrawing(board, "c1", []).halos.map((g) => g.parent), [9, 5]);
});

test("an unknown column has no order", () => {
  assert.deepEqual(columnOrder({ columns: [], splits: [] }, "x", []), []);
});
