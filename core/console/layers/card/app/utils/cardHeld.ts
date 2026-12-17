// What keeps a decision from being receivable, counted for the foot of a card (card 544): a pill per kind, in the fixed order, who
// holds the card, and whether the Director does. Without Vue or Nuxt; the core judged, this only counts. Tested by `pnpm test`.
import type { CardHeldDecision, CardHeldReason } from "./cards.ts";

/** The kinds of reason, in the order the foot and the rail draw them. */
const CARD_HELD_KINDS = ["missing", "stale", "question", "talk"] as const;
export type CardHeldKind = (typeof CARD_HELD_KINDS)[number];

/** What the foot of a card draws: the pills (a kind and how many), the hands holding it, each once, and whether the Director holds it (« à toi »). */
export type CardHeldModel = { reasons: CardHeldReason[]; tally: { kind: CardHeldKind; n: number }[]; hands: ("handler" | "director")[]; you: boolean };

/** The foot's model from the decisions asked and not receivable; `null` when none is held. */
export function cardHeldModel(held: readonly CardHeldDecision[]): CardHeldModel | null {
  // What suspends every decision (a question, a discussion) is on each of them: it counts once.
  const reasons = held.flatMap((x) => x.reasons).filter((r, i, all) => all.findIndex((o) => o.kind === r.kind && o.who === r.who && o.type === r.type && o.line === r.line && o.what === r.what) === i);
  if (!reasons.length) return null;
  const tally = CARD_HELD_KINDS.map((kind) => ({ kind, n: reasons.filter((r) => r.kind === kind).length })).filter((x) => x.n);
  const hands = (["handler", "director"] as const).filter((who) => reasons.some((r) => r.who === who));
  return { reasons, tally, hands, you: hands.includes("director") };
}
