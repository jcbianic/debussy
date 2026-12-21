import type { CardColumn, PlacedCard } from "../../../../app/utils/tile.ts";

export const BOARD_GATE_KINDS = ["missing", "stale", "question", "talk"] as const;
export type BoardGateKind = (typeof BOARD_GATE_KINDS)[number];

export type BoardGateRow = { id: number; title: string; kinds: BoardGateKind[]; talk: boolean; hands: ("handler" | "director")[]; you: boolean };
export type BoardGates = { total: number; ok: number[]; tally: { kind: BoardGateKind; n: number }[]; rows: BoardGateRow[] };

export const boardGateCards = (columns: readonly CardColumn[], strays: readonly PlacedCard[]): PlacedCard[] => [...columns.flatMap((c) => c.states.flatMap((s) => s.cards)), ...strays];

export function boardGates(cards: readonly PlacedCard[]): BoardGates {
  const ok = cards.filter((c) => c.awaited.length > 0).map((c) => c.card.id);
  const rows = cards.filter((c) => !c.awaited.length && c.held.length > 0).map((c): BoardGateRow => {
    const reasons = c.held.flatMap((x) => x.reasons);
    const hands = (["handler", "director"] as const).filter((who) => reasons.some((r) => r.who === who));
    return { id: c.card.id, title: c.card.title, kinds: BOARD_GATE_KINDS.filter((k) => reasons.some((r) => r.kind === k)), talk: reasons.some((r) => r.kind === "talk"), hands, you: hands.includes("director") };
  });
  const tally = BOARD_GATE_KINDS.map((kind) => ({ kind, n: rows.filter((r) => r.kinds.includes(kind)).length })).filter((x) => x.n);
  return { total: rows.length + ok.length, ok, tally, rows };
}
