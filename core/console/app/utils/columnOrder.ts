// How a column of the board is drawn, without Vue: the cards owed to the Director pinned at its head, its halos in the rows of the bands, then its
// states. BaseColumns draws from it and the card page walks it, so the order the Director sees is one.
import type { CardColumn, PlacedCard } from "./tile";
import type { Schemas } from "./gateway.gen";
import type { CardSplit, SplitGroup } from "./split";
import { splitRows } from "./split.ts";

type CardsAtState = Schemas["CardsAtState"];
type Drawn = { columns: CardColumn[]; splits: CardSplit[] };

/** A lane of the board drawn by lot (card 597): `lot` "" is no lot; `count` is the lane's cards (`boardLanes`), `owed` those pinned in it. */
export type Lane = { lot: string; landed: boolean; count: number; owed: number; folded: boolean };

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
  const states = lot === undefined ? col.states : col.states.map((s) => {
    const cards = s.cards.filter(mine);
    const grouped = halos.reduce((n, g) => n + g.cards.filter((p) => p.card.state === s.state && p.card.id !== g.parent).length, 0);
    return { ...s, cards, grouped: s.grouped ? grouped : 0, total: s.end ? s.lots[lot] ?? 0 : s.total };
  });
  const isOwed = (p: PlacedCard) => owed.includes(p.card.id);
  return { pinned: [...halos.flatMap((g) => g.cards), ...states.flatMap((s) => s.cards)].filter(isOwed), halos, states };
}

/** The lanes of a board drawn by lot (card 597): its `lots` in the order the page has them (open, then landed), then no lot. A lane counts its
 * cards read outside the end states (a halo's and a mother's included) plus the end states' `lots[lot]`, so it follows every filter of the page;
 * it exists if that is above 0 and, for a landed lot, if the page also draws one of its cards. */
export function boardLanes(board: Drawn, lots: readonly { name: string; state: string }[], owed: readonly number[]): Omit<Lane, "folded">[] {
  const ends = new Set(board.columns.flatMap((c) => c.states.filter((s) => s.end).map((s) => s.state)));
  const drawn = board.columns.flatMap((c) => [...c.groups.flatMap((g) => g.cards), ...c.states.flatMap((s) => s.cards)]);
  const seen = new Map(drawn.map((p) => [p.card.id, p]));
  const open = [...seen.values()].filter((p) => !ends.has(p.card.state));
  const owedIn = (lot: string) => [...seen.values()].filter((p) => p.card.lot === lot && owed.includes(p.card.id)).length;
  const atEnds = (lot: string) => board.columns.flatMap((c) => c.states).reduce((n, s) => n + (s.end ? s.lots[lot] ?? 0 : 0), 0);
  return [...lots.map((l) => ({ lot: l.name, landed: l.state === "landed" })), { lot: "", landed: false }].flatMap(({ lot, landed }) => {
    const count = open.filter((p) => p.card.lot === lot).length + atEnds(lot);
    const shown = !landed || [...seen.values()].some((p) => p.card.lot === lot);
    return count > 0 && shown ? [{ lot, landed, count, owed: owedIn(lot) }] : [];
  });
}

export function columnOrder(board: Drawn, column: string, owed: readonly number[]): PlacedCard[] {
  const col = board.columns.find((c) => c.id === column);
  if (!col) return [];
  const { pinned, halos } = columnDrawing(board, column, owed);
  const rest = (cards: PlacedCard[]) => cards.filter((p) => !owed.includes(p.card.id));
  return [...pinned, ...halos.flatMap((g) => rest(g.cards)), ...col.states.flatMap((s) => rest(s.cards))];
}
