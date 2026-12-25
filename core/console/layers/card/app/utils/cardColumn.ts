// Without Vue or Nuxt.
import type { Schemas } from "~/utils/gateway.gen";
import { columnOrder, pinnedOf } from "../../../../app/utils/columnOrder.ts";

type CardsOnBoard = Schemas["CardsOnBoard"];
type Row = { id: number; title: string };

/** The columns of a board as the page of one of its cards walks them: the cards of each, in the order the board draws them but for those it pins at its head, by their number, their title and whether they free others. */
export interface CardColumns { board: string; columns: readonly { id: string; label: string; rows: readonly (Row & { frees: boolean })[] }[] }

/** Each card keeps the title it had then (a card that leaves the column keeps its name). */
export interface CardColumnSuite { board: string; column: string; label: string; rows: readonly Row[] }
export interface CardColumnPlace { at: number; of: number; label: string; prev: Row | null; next: Row | null }

export const cardColumns = (read: Pick<CardsOnBoard, "board" | "columns" | "splits">): CardColumns => ({
  board: read.board,
  columns: read.columns.map(({ id, label }) => ({ id, label, rows: columnOrder(read, id, []).map((p) => ({ id: p.card.id, title: p.card.title, frees: p.unblocks.length > 0 })) })),
});

/** The column that holds the card, those owed to the Director at its head as the board draws them. */
export function cardColumnSuite({ board, columns }: CardColumns, owed: readonly number[], id: number): CardColumnSuite | null {
  const at = columns.find((c) => c.rows.some((r) => r.id === id));
  if (!at) return null;
  const rows = [...pinnedOf(at.rows, owed, (r) => r.id, (r) => r.frees), ...at.rows.filter((r) => !owed.includes(r.id))];
  return { board, column: at.id, label: at.label, rows: rows.map(({ id, title }) => ({ id, title })) };
}

export function cardColumnPlace(suite: CardColumnSuite, id: number): CardColumnPlace | null {
  const i = suite.rows.findIndex((r) => r.id === id);
  if (i < 0) return null;
  return { at: i + 1, of: suite.rows.length, label: suite.label, prev: suite.rows[i - 1] ?? null, next: suite.rows[i + 1] ?? null };
}

/** The one frozen at the first step while it still holds the card (a card that changed state keeps its place and the total stays), else the live one. */
export function cardColumnShown(frozen: CardColumnSuite | null, live: CardColumnSuite | null, id: number): CardColumnSuite | null {
  return frozen?.rows.some((r) => r.id === id) ? frozen : live;
}
