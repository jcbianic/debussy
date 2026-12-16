// The Gates of a board (card 544), without Vue or Nuxt: of its cards, those whose decision is receivable (the Director is asked) and those
// that are held, each with why. The core judged (`PlacedCard.held`, `awaited`); this counts cards, never reasons. Tested by `pnpm test`.
import type { CardColumn, PlacedCard } from "../../../../app/utils/tile.ts";

/** The kinds of reason, in the order the rail draws them (the card's foot draws them in the same). */
export const BOARD_GATE_KINDS = ["missing", "stale", "question", "talk"] as const;
export type BoardGateKind = (typeof BOARD_GATE_KINDS)[number];

/** A card held: its number, its title, the kinds that hold it (each once), whether it is in discussion, who has the hand, and whether that is the Director. */
export type BoardGateRow = { id: number; title: string; kinds: BoardGateKind[]; talk: boolean; hands: ("handler" | "director")[]; you: boolean };
/** What the rail draws: the cards held (one row each), how many cards each kind holds (a card with two kinds is counted under both), and the numbers of the receivable ones. */
export type BoardGates = { total: number; ok: number[]; tally: { kind: BoardGateKind; n: number }[]; rows: BoardGateRow[] };

/** The cards of a board, flat: those of its columns and the strays. */
export const boardGateCards = (columns: readonly CardColumn[], strays: readonly PlacedCard[]): PlacedCard[] => [...columns.flatMap((c) => c.states.flatMap((s) => s.cards)), ...strays];

/** A card is receivable when the core says a decision is awaited (`awaited`); held when a decision is asked and not receivable (`held`). Others (no decision asked) are not in the rail. */
export function boardGates(cards: readonly PlacedCard[]): BoardGates {
  const ok = cards.filter((c) => c.awaited.length > 0).map((c) => c.card.id);
  const rows = cards.filter((c) => !c.awaited.length && c.held.length > 0).map((c): BoardGateRow => {
    const reasons = c.held.flatMap((x) => x.reasons);   // kinds and hands are sets: a reason on two decisions changes neither
    const hands = (["handler", "director"] as const).filter((who) => reasons.some((r) => r.who === who));
    return { id: c.card.id, title: c.card.title, kinds: BOARD_GATE_KINDS.filter((k) => reasons.some((r) => r.kind === k)), talk: reasons.some((r) => r.kind === "talk"), hands, you: hands.includes("director") };
  });
  const tally = BOARD_GATE_KINDS.map((kind) => ({ kind, n: rows.filter((r) => r.kinds.includes(kind)).length })).filter((x) => x.n);
  return { total: rows.length + ok.length, ok, tally, rows };
}
