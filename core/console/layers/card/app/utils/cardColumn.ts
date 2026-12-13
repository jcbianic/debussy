// The suite of a card's column, without Vue or Nuxt (card 497): the cards of the column the Director sees the card in, in the order the board
// draws them (`columnOrder`), and the place of the card in it. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { columnOrder } from "../../../../app/utils/columnOrder.ts";

type CardsOnBoard = Schemas["CardsOnBoard"];
type Row = { id: number; title: string };

/** The cards of a column as the board draws them, each with the title it had then (a card that leaves the column keeps its name). */
export interface CardColumnSuite { board: string; column: string; label: string; rows: readonly Row[] }
/** Where a card stands in its suite: its rank, the total, the column's name, and its neighbours (null at an end). */
export interface CardColumnPlace { at: number; of: number; label: string; prev: Row | null; next: Row | null }

/** The live suite: that of the column whose drawing holds the card; null when none does (a stray, an archived card, a card past the cut of an end state). */
export function cardColumnSuite(read: Pick<CardsOnBoard, "board" | "columns" | "splits">, owed: readonly number[], id: number): CardColumnSuite | null {
  for (const c of read.columns) {
    const rows = columnOrder(read, c.id, owed).map((p) => ({ id: p.card.id, title: p.card.title }));
    if (rows.some((r) => r.id === id)) return { board: read.board, column: c.id, label: c.label, rows };
  }
  return null;
}

export function cardColumnPlace(suite: CardColumnSuite, id: number): CardColumnPlace | null {
  const i = suite.rows.findIndex((r) => r.id === id);
  if (i < 0) return null;
  return { at: i + 1, of: suite.rows.length, label: suite.label, prev: suite.rows[i - 1] ?? null, next: suite.rows[i + 1] ?? null };
}

/** The suite to draw: the one frozen at the first step while it still holds the card (a card that changed state keeps its place and the total stays), else the live one. */
export function cardColumnShown(frozen: CardColumnSuite | null, live: CardColumnSuite | null, id: number): CardColumnSuite | null {
  return frozen?.rows.some((r) => r.id === id) ? frozen : live;
}
