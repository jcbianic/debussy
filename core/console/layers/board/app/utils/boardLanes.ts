// Which lanes a board drawn by lot has, in which order and with what count (card 597): a rule of the board, since it reads its lots, and `useBoardLanes`'s alone. The
// shell's `columnDrawing` cuts a column by one lot; this says which lots have a lane.
import type { Lane } from "../../../../app/utils/columnOrder";
import type { CardColumn } from "../../../../app/utils/tile";

/** The lanes of a board drawn by lot (card 597): its `lots` in the order the page has them (open, then the others), then no lot. A lane counts its
 * cards read outside the end states (a halo's and a mother's included) plus the end states' `lots[lot]`, so it follows every filter of the page;
 * it exists if that is above 0 and, for a lot not open, if the page is `sought` (searched, or filtered on a lot) or the lot still has a card not at
 * an end (card 657): `openByLot`, counted on the whole board, so that no filter takes an unfinished lot for finished. */
export function boardLanes(board: { columns: CardColumn[]; openByLot: Record<string, number>; sought: boolean }, lots: readonly { name: string; state: Lane["state"] }[], owed: readonly number[]): Omit<Lane, "folded">[] {
  const ends = new Set(board.columns.flatMap((c) => c.states.filter((s) => s.end).map((s) => s.state)));
  const drawn = board.columns.flatMap((c) => [...c.groups.flatMap((g) => g.cards), ...c.states.flatMap((s) => s.cards)]);
  const seen = new Map(drawn.map((p) => [p.card.id, p]));
  const open = [...seen.values()].filter((p) => !ends.has(p.card.state));
  const owedIn = (lot: string) => [...seen.values()].filter((p) => p.card.lot === lot && owed.includes(p.card.id)).length;
  const atEnds = (lot: string) => board.columns.flatMap((c) => c.states).reduce((n, s) => n + (s.end ? s.lots[lot] ?? 0 : 0), 0);
  return [...lots.map((l) => ({ lot: l.name, state: l.state })), { lot: "", state: "open" as const }].flatMap(({ lot, state }) => {
    const count = open.filter((p) => p.card.lot === lot).length + atEnds(lot);
    const shown = state === "open" || board.sought || (board.openByLot[lot] ?? 0) > 0;
    return count > 0 && shown ? [{ lot, state, count, owed: owedIn(lot) }] : [];
  });
}
