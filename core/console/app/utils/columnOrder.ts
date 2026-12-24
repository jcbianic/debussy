// How a column of the board is drawn, without Vue: the cards owed to the Director pinned at its head, its halos in the rows of the bands, then its
// states. BaseColumns draws from it and the card page walks it, so the order the Director sees is one.
import type { CardColumn, PlacedCard } from "./tile";
import { tileFar } from "./tile.ts";
import type { Schemas } from "./gateway.gen";
import type { CardSplit, SplitGroup } from "./split";
import { splitRows } from "./split.ts";

type CardsAtState = Schemas["CardsAtState"];
type Drawn = { columns: CardColumn[]; splits: CardSplit[] };

/** A lane of the board drawn by lot (card 597): `lot` "" is no lot; `count` is the lane's cards (`boardLanes`), `owed` those pinned in it. */
export type Lane = { lot: string; state: Schemas["LotView"]["state"]; count: number; owed: number; folded: boolean };

/** How BaseColumns draws a column: the cards owed to the Director pinned at its head (its halos', in the bands' rows, then its states'), its halos in the bands' rows, and its states.
 * With a `lot` (a lane, card 597) only that lot's cards stay: a halo left empty goes, its `here` counted again, and an end state's `total` is the lot's. */
export function columnDrawing(board: Drawn, column: string, owed: readonly number[], lot?: string): { pinned: PlacedCard[]; halos: SplitGroup[]; states: CardsAtState[] } {
  const col = board.columns.find((c) => c.id === column);
  if (!col) return { pinned: [], halos: [], states: [] };
  const rows = splitRows(board.splits, board.columns.map((c) => c.id));
  const row = (parent: number) => rows.find((b) => b.split.parent === parent)?.row ?? Infinity;
  const mine = (p: PlacedCard) => lot === undefined || p.card.lot === lot;
  const sorted = [...col.groups].sort((a, b) => row(a.parent) - row(b.parent) || a.parent - b.parent);
  const halos = lot === undefined ? sorted : sorted.flatMap((g) => {
    const cards = g.cards.filter(mine);
    return cards.length ? [{ ...g, cards, here: cards.filter((p) => p.card.id !== g.parent).length }] : [];
  });
  // In a state, the cards whose blockers all wait too come after the others (card 641).
  const near = col.states.map((s) => ({ ...s, cards: [...s.cards].sort((a, b) => Number(tileFar(a)) - Number(tileFar(b))) }));
  const states = lot === undefined ? near : near.map((s) => {
    const cards = s.cards.filter(mine);
    const grouped = halos.reduce((n, g) => n + g.cards.filter((p) => p.card.state === s.state && p.card.id !== g.parent).length, 0);
    return { ...s, cards, grouped: s.grouped ? grouped : 0, total: s.end ? s.lots[lot] ?? 0 : s.total };
  });
  const pinned = pinnedOf([...halos.flatMap((g) => g.cards), ...states.flatMap((s) => s.cards)], owed, (p) => p.card.id, (p) => p.unblocks.length > 0);
  return { pinned, halos, states };
}

/** Those of a column's `cards` owed to the Director, as they are pinned at its head: in its order, unless one `frees` others. A verdict that frees cards is read first then: `owed` comes in the brick's order (card 641). */
export function pinnedOf<T>(cards: readonly T[], owed: readonly number[], idOf: (card: T) => number, frees: (card: T) => boolean): T[] {
  const pinned = cards.filter((c) => owed.includes(idOf(c)));
  return pinned.some(frees) ? pinned.sort((a, b) => owed.indexOf(idOf(a)) - owed.indexOf(idOf(b))) : pinned;
}

/** The cards of a cell as they are drawn, from its head down. */
export function cellOrder({ pinned, halos, states }: ReturnType<typeof columnDrawing>, owed: readonly number[]): PlacedCard[] {
  const rest = (cards: PlacedCard[]) => cards.filter((p) => !owed.includes(p.card.id));
  return [...pinned, ...halos.flatMap((g) => rest(g.cards)), ...states.flatMap((s) => rest(s.cards))];
}

export const columnOrder = (board: Drawn, column: string, owed: readonly number[]): PlacedCard[] => cellOrder(columnDrawing(board, column, owed), owed);
