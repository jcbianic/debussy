import { test } from "node:test";
import assert from "node:assert/strict";
import type { PlacedCard, CardColumn } from "../../../../app/utils/tile.ts";
import { columnOrder } from "../../../../app/utils/columnOrder.ts";
import { cardColumnPlace, cardColumns, cardColumnShown, cardColumnSuite } from "./cardColumn.ts";

const placed = (id: number): PlacedCard => ({ card: { id, title: `Carte ${id}`, state: "s", board: "flux" }, activity: {}, blockers: [] as PlacedCard["blockers"], unblocks: [] as PlacedCard["unblocks"] } as PlacedCard);
const state = (id: string, ids: number[]) => ({ state: id, label: id, start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: ids.map(placed) });
const col = (id: string, label: string, states: ReturnType<typeof state>[]): CardColumn => ({ id, label, count: 0, groups: [], drain: false, states } as CardColumn);
const read = (columns: CardColumn[]) => cardColumns({ board: "flux", columns, splits: [] });
const COLUMNS = [col("todo", "À faire", [state("todo", [1])]), col("review", "En revue", [state("a", [5, 6]), state("b", [7, 8, 9])])];

test("497:C1 the second card of a column is « 2 / N · X »", () => {
  const suite = cardColumnSuite(read(COLUMNS), [], 6)!;
  assert.deepEqual(cardColumnPlace(suite, 6), { at: 2, of: 5, label: "En revue", prev: { id: 5, title: "Carte 5" }, next: { id: 7, title: "Carte 7" } });
});

test("497:C5 two states of a column follow one another without a break", () => {
  const suite = cardColumnSuite(read(COLUMNS), [], 6)!;
  assert.deepEqual(suite.rows.map((r) => r.id), [5, 6, 7, 8, 9]);
});

test("497:C3 the first card has no previous and the last no next", () => {
  const suite = cardColumnSuite(read(COLUMNS), [], 5)!;
  assert.equal(cardColumnPlace(suite, 5)!.prev, null);
  assert.equal(cardColumnPlace(cardColumnSuite(read(COLUMNS), [], 9)!, 9)!.next, null);
  assert.equal(cardColumnPlace(suite, 5)!.at, 1);
});

test("a card the board does not draw in a column has no suite, nor place", () => {
  assert.equal(cardColumnSuite(read(COLUMNS), [], 99), null);
  assert.equal(cardColumnPlace(cardColumnSuite(read(COLUMNS), [], 5)!, 99), null);
});

test("the suite follows the board's order: the owed cards first", () => {
  const suite = cardColumnSuite(read(COLUMNS), [9], 5)!;
  assert.deepEqual(suite.rows.map((r) => r.id), [9, 5, 6, 7, 8]);
});

test("the suite pins as the board does: the owed cards in the column's order, or in the order he owes them where one frees others (card 641)", () => {
  const freeing = [col("work", "En cours", [{ ...state("a", [5, 6, 7]), cards: [placed(5), { ...placed(6), unblocks: [{ card: 1 }] } as unknown as PlacedCard, placed(7)] }])];
  for (const owed of [[7, 5], [7, 6, 5], [6]]) {
    const board = columnOrder({ columns: freeing, splits: [] }, "work", owed).map((p) => p.card.id);
    assert.deepEqual(cardColumnSuite(read(freeing), owed, 5)!.rows.map((r) => r.id), board, `owed ${owed.join(" ")}`);
  }
  assert.deepEqual(cardColumnSuite(read(freeing), [7, 6, 5], 5)!.rows.map((r) => r.id), [7, 6, 5]);
});

test("497:C4 a frozen suite that holds the card wins over the live read: the same rank and total after a card changed state", () => {
  const frozen = cardColumnSuite(read(COLUMNS), [], 6)!;
  const moved = [col("todo", "À faire", [state("todo", [1, 7])]), col("review", "En revue", [state("a", [5, 6]), state("b", [8, 9])])];
  const live = cardColumnSuite(read(moved), [], 6);
  const shown = cardColumnShown(frozen, live, 6)!;
  assert.equal(cardColumnPlace(shown, 6)!.of, 5);
  assert.equal(cardColumnPlace(shown, 6)!.next!.id, 7, "the card that left keeps its place and its name");
  assert.equal(cardColumnPlace(live!, 6)!.of, 4);
});

test("a card the frozen suite does not hold falls back to the live read", () => {
  const frozen = cardColumnSuite(read(COLUMNS), [], 6)!;
  const live = cardColumnSuite(read(COLUMNS), [], 1)!;
  assert.equal(cardColumnShown(frozen, live, 1), live);
  assert.equal(cardColumnShown(null, live, 1), live);
  assert.equal(cardColumnShown(frozen, null, 99), null);
});
