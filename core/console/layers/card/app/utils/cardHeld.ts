// Without Vue or Nuxt; the core judged, this only counts.
import type { CardHeldDecision, CardHeldReason } from "./cards.ts";

const CARD_HELD_KINDS = ["missing", "stale", "question", "talk"] as const;
export type CardHeldKind = (typeof CARD_HELD_KINDS)[number];

export type CardHeldModel = { reasons: CardHeldReason[]; tally: { kind: CardHeldKind; n: number }[]; hands: ("handler" | "director")[]; you: boolean };

export function cardHeldModel(held: readonly CardHeldDecision[]): CardHeldModel | null {
  // What suspends every decision (a question, a discussion) is on each of them: it counts once.
  const reasons = held.flatMap((x) => x.reasons).filter((r, i, all) => all.findIndex((o) => o.kind === r.kind && o.who === r.who && o.type === r.type && o.line === r.line && o.what === r.what) === i);
  if (!reasons.length) return null;
  const tally = CARD_HELD_KINDS.map((kind) => ({ kind, n: reasons.filter((r) => r.kind === kind).length })).filter((x) => x.n);
  const hands = (["handler", "director"] as const).filter((who) => reasons.some((r) => r.who === who));
  return { reasons, tally, hands, you: hands.includes("director") };
}
