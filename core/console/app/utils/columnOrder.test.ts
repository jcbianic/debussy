import { test } from "node:test";
import assert from "node:assert/strict";
import type { CardColumn, PlacedCard } from "./tile.ts";
import type { CardSplit, SplitGroup } from "./split.ts";
import { columnOrder, columnDrawing } from "./columnOrder.ts";

const placed = (id: number, lot = "", st = "s"): PlacedCard => ({ card: { id, title: `Carte ${id}`, state: st, board: "b", lot }, activity: {}, blockers: [] as PlacedCard["blockers"], unblocks: [] as PlacedCard["unblocks"] } as PlacedCard);
/** States and groups whose cards carry the lots given (card number → lot); no lot by default. Each test builds its own. */
const lotted = (lots: Record<number, string> = {}) => ({
  state: (id: string, ids: number[], extra = {}) => ({ state: id, label: id, start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: ids.map((i) => placed(i, lots[i] ?? "", id)), ...extra }),
  group: (parent: number, ids: number[]): SplitGroup => ({ parent, here: ids.length, cards: ids.map((i) => placed(i, lots[i] ?? "")) } as SplitGroup),
});
const { state, group } = lotted();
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
  const { state, group } = lotted({ 1: "1.0", 3: "1.0", 11: "1.0", 12: "1.0", 2: "2.0", 10: "2.0", 13: "2.0" });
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
  const { state } = lotted({ 1: "1.0" });
  const board = { columns: [col("work", [state("a", [1, 2])])], splits: [] };
  assert.deepEqual(ids(columnOrder(board, "work", [])), [1, 2]);
});


test("641:C9 the card page walks a state as the board draws it: the cards whose blockers all wait too come last", () => {
  const board = { columns: [col("work", [state("a", [1, 2])])], splits: [] };
  Object.assign(board.columns[0]!.states[0]!.cards[0]!, { activity: { word: "blocked" }, blockers: [{ id: 9, state: "a", tone: "blocked" }] });
  assert.deepEqual(ids(columnOrder(board, "work", [])), [2, 1]);
});
