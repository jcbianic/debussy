import type { Schemas } from "~/utils/gateway.gen";
import { lasting, type Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

export type BoardAwaiting = Schemas["AwaitingCards"];
export type BoardAwaitingTally = Schemas["AwaitingBoard"];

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
export const boardAwaitingLabel = (n: number, { t }: Tongue) => t("board.awaiting.label", { n });

export const boardWaitSince = (since: string, now: number, tongue: Tongue) => {
  const { t } = tongue;
  return since ? t("board.awaiting.since", { span: lasting((now - Date.parse(since)) / 1000, tongue) }) : "";
};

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
/** The cards that wait for another Director, by Director. */
export type BoardWaitingOthers = { director: string; label: string; cards: BoardWaiting[] };
export type BoardWaitingFold = { read: "loading" | "failed" | "ok"; paused: boolean; yours: BoardWaitingGroup[]; others: BoardWaitingOthers[]; held: BoardWaitingGroup[]; count: number; heldCount: number };

/** What waits on a board as its fold draws it: the cards that wait for its reader by gesture (`yours`), those that wait for another Director by their name (`others`), then those the machine holds by reason (`held`), the
 * brick's order kept in each group and a group with none left out; `count` is what waits for the reader and nothing else, the number of the board's « À vous ». `read`: still read, failed to be (the last list
 * stays, it never says nothing waits), or read; `paused` is the brick's word that the board is paused. */
export function boardWaitingFold(read: Schemas["WaitingCards"] | null | undefined, failed: boolean, { t, label }: Tongue): BoardWaitingFold {
  const waits = (c: BoardWaiting) => "yours" in BOARD_WAIT_REASONS[c.reason];
  const theirs = (read?.cards ?? []).filter((c) => waits(c) && !c.for_reader);
  const cards = (read?.cards ?? []).filter((c) => !theirs.includes(c));
  const others = [...new Set(theirs.map((c) => c.director))].map((director) => {
    const own = theirs.filter((c) => c.director === director);
    return { director, label: t("board.awaiting.others", { name: own[0]!.director_name, n: own.length }), cards: own };
  });
  const groups = (yours: boolean) =>
    (Object.entries(BOARD_WAIT_REASONS) as [BoardWaiting["reason"], (typeof BOARD_WAIT_REASONS)[BoardWaiting["reason"]]][])
      .filter(([, r]) => ("yours" in r) === yours)
      .map(([reason, r]) => ({ reason, label: label(r.label), ...("icon" in r && { icon: r.icon }), cards: cards.filter((c) => c.reason === reason) }))
      .filter((g) => g.cards.length);
  const [yours, held] = [groups(true), groups(false)];
  const total = (gs: BoardWaitingGroup[]) => gs.reduce((n, g) => n + g.cards.length, 0);
  return { read: failed ? "failed" : read ? "ok" : "loading", paused: !!read?.paused, yours, others, held, count: total(yours), heldCount: total(held) };
}
