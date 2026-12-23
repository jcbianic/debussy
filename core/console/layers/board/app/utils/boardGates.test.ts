import { test } from "node:test";
import assert from "node:assert/strict";
import { boardGates, boardGateCards } from "./boardGates.ts";
import type { PlacedCard } from "../../../../app/utils/tile.ts";

const reason = (kind: string, who: string) => ({ kind, who, what: "", type: "", label: "", count: 0, line: 0 });
const card = (id: number, held: string[][] = [], awaited = false): PlacedCard =>
  ({ card: { id, title: `Carte ${id}` }, awaited: awaited ? [{ id: "d" }] : [], held: held.length ? [{ id: "d", label: "V", on: [], options: [], reasons: held.map(([k, w]) => reason(k!, w!)) }] : [] }) as unknown as PlacedCard;

test("544:C1 a card is receivable when a decision is awaited, held when one is asked and not receivable, and the others are not in the rail", () => {
  const g = boardGates([card(1, [], true), card(2, [["missing", "handler"]]), card(3)]);
  assert.deepEqual([g.ok, g.rows.map((r) => r.id), g.total], [[1], [2], 2]);
});

test("544:C1 the tally counts cards, not reasons: a card with two reasons of a kind is counted once, with two kinds, under both", () => {
  const g = boardGates([card(1, [["missing", "handler"], ["missing", "handler"], ["stale", "handler"]]), card(2, [["missing", "handler"]])]);
  assert.deepEqual(g.tally, [{ kind: "missing", n: 2 }, { kind: "stale", n: 1 }]);
  assert.deepEqual(g.rows[0]!.kinds, ["missing", "stale"]);
});

test("544:C9 a card in discussion says so, the hand is the handler's, and « à vous » only when a question is the Director's", () => {
  const g = boardGates([card(1, [["talk", "handler"]]), card(2, [["question", "director"], ["missing", "handler"]])]);
  assert.deepEqual([g.rows[0]!.talk, g.rows[0]!.hands, g.rows[0]!.you], [true, ["handler"], false]);
  assert.deepEqual([g.rows[1]!.talk, g.rows[1]!.hands, g.rows[1]!.you], [false, ["handler", "director"], true]);
});

test("544:C1 the cards of the columns and the strays are one list", () => {
  const columns = [{ states: [{ cards: [card(1)] }, { cards: [card(2)] }] }] as never;
  assert.deepEqual(boardGateCards(columns, [card(3)]).map((c) => c.card.id), [1, 2, 3]);
});
