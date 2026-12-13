// How a column of the board is drawn, without Vue (card 497): the cards owed to the Director pinned at its head, its halos in the rows of
// the bands, then its states. BaseColumns draws from it and the card page walks it, so the order the Director sees is one.
import type { CardColumn, PlacedCard } from "./tile";
import type { CardSplit, SplitGroup } from "./split";
import { splitRows } from "./split.ts";

type Drawn = { columns: CardColumn[]; splits: CardSplit[] };

/** How BaseColumns draws a column: the cards owed to the Director pinned at its head (its halos', in the bands' rows, then its states'), and its halos in the bands' rows. */
export function columnDrawing(board: Drawn, column: string, owed: readonly number[]): { pinned: PlacedCard[]; halos: SplitGroup[] } {
  const col = board.columns.find((c) => c.id === column);
  if (!col) return { pinned: [], halos: [] };
  const rows = splitRows(board.splits, board.columns.map((c) => c.id));
  const row = (parent: number) => rows.find((b) => b.split.parent === parent)?.row ?? Infinity;
  const halos = [...col.groups].sort((a, b) => row(a.parent) - row(b.parent) || a.parent - b.parent);
  const isOwed = (p: PlacedCard) => owed.includes(p.card.id);
  return { pinned: [...halos.flatMap((g) => g.cards), ...col.states.flatMap((s) => s.cards)].filter(isOwed), halos };
}

/** The cards of a column in the order the Director sees them, each once: the pinned, then each halo's others, then each state's others. */
export function columnOrder(board: Drawn, column: string, owed: readonly number[]): PlacedCard[] {
  const col = board.columns.find((c) => c.id === column);
  if (!col) return [];
  const { pinned, halos } = columnDrawing(board, column, owed);
  const rest = (cards: PlacedCard[]) => cards.filter((p) => !owed.includes(p.card.id));
  return [...pinned, ...halos.flatMap((g) => rest(g.cards)), ...col.states.flatMap((s) => rest(s.cards))];
}
