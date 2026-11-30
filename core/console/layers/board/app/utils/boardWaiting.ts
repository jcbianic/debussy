// What waits on a board, without Vue or Nuxt: the cards that wait for the Director, and those that wait whatever the reason, folded by
// reason. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { lasting, type Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

/** What waits for the Director on a board (`GET /cards/awaiting?board=`): its cards, those that ask an answer first, and its tally (`boards[id]`),
 * the same figure the sidebar's badge counts. The brick computes it all, whatever the page searches or filters. */
export type BoardAwaiting = Schemas["AwaitingCards"];
export type BoardAwaitingTally = Schemas["AwaitingBoard"];

/** What a board's header says of what waits for the Director: « À vous : 4 · 2 à trancher · 1 réponse · 1 outil manquant » (a part at zero left
 * out); empty when nothing waits. The brick counted every part. */
export function boardAwaitingText(tally: BoardAwaitingTally | null | undefined, { t }: Tongue): string {
  if (!tally?.total) return "";
  const parts = [
    tally.awaits ? t("board.toDecide.verdicts", { n: tally.awaits }) : "",
    tally.asks ? t("board.toDecide.answers", { n: tally.asks }) : "",
    tally.failed ? t("board.toDecide.tools", { n: tally.failed }) : "",
  ];
  return [t("board.toDecide.total", { n: tally.total }), ...parts].filter(Boolean).join(" · ");
}

export type BoardWaiting = Schemas["WaitingCard"];
/** How many cards wait for the Director, as the sidebar's badge and the board's fold say it. */
export const boardAwaitingLabel = (n: number, { t }: Tongue) => t("board.awaiting.label", { n });

/** « depuis 3 h 05 »: since when a card waits, a duration like the Accueil's (not an hour); nothing when the brick gave no stamp. */
export const boardWaitSince = (since: string, now: number, tongue: Tongue) => {
  const { t } = tongue;
  return since ? t("board.awaiting.since", { span: lasting((now - Date.parse(since)) / 1000, tongue) }) : "";
};

// The reasons a card waits for, in the order the Director reads them: what waits for him first (`yours`), then what the machine holds.
const BOARD_WAIT_REASONS = {
  asks: { label: tk("board.awaiting.asks"), icon: "i-lucide-message-circle-reply", yours: true },
  awaits: { label: tk("board.awaiting.awaits"), icon: "i-lucide-gavel", yours: true },
  capacity: { label: tk("board.line.reasons.capacity") },
  start: { label: tk("board.line.reasons.start") },
  state: { label: tk("board.line.reasons.state") },
  paused: { label: tk("board.line.reasons.paused") },
  barrier: { label: tk("board.line.reasons.barrier") },
} satisfies Record<BoardWaiting["reason"], { label: MessageKey; icon?: string; yours?: true }>;

export type BoardWaitingGroup = { reason: BoardWaiting["reason"]; label: string; icon?: string; cards: BoardWaiting[] };
export type BoardWaitingFold = { read: "loading" | "failed" | "ok"; paused: boolean; yours: BoardWaitingGroup[]; held: BoardWaitingGroup[]; count: number; heldCount: number };

/** What waits on a board as its fold draws it: the cards that wait for the Director by gesture (`yours`), then those the machine holds by reason (`held`), the
 * brick's order kept in each group and a group with none left out; `count` is what waits for him and nothing else. `read`: still read, failed to be (the last list
 * stays, it never says nothing waits), or read; `paused` is the brick's word that the board is paused. */
export function boardWaitingFold(read: Schemas["WaitingCards"] | null | undefined, failed: boolean, { label }: Tongue): BoardWaitingFold {
  const cards = read?.cards ?? [];
  const groups = (yours: boolean) =>
    (Object.entries(BOARD_WAIT_REASONS) as [BoardWaiting["reason"], (typeof BOARD_WAIT_REASONS)[BoardWaiting["reason"]]][])
      .filter(([, r]) => ("yours" in r) === yours)
      .map(([reason, r]) => ({ reason, label: label(r.label), ...("icon" in r && { icon: r.icon }), cards: cards.filter((c) => c.reason === reason) }))
      .filter((g) => g.cards.length);
  const [yours, held] = [groups(true), groups(false)];
  const total = (gs: BoardWaitingGroup[]) => gs.reduce((n, g) => n + g.cards.length, 0);
  return { read: failed ? "failed" : read ? "ok" : "loading", paused: !!read?.paused, yours, held, count: total(yours), heldCount: total(held) };
}
