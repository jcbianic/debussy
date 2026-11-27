// Where the Diff's keys go (card 201), pure: given the contents the summary shows, where the reader is and a move, the place they arrive at and
// what to tell them if the move could not go on. It grows ticket by ticket; for now a step from file to file, in the order shown.
import { tk } from "../../../../app/utils/i18n.ts";
import type { Tongue } from "../../../../app/utils/format.ts";
import type { CardDiffBy, CardDiffContents } from "./cardDiffContents.ts";
import type { CardChange } from "./cards.ts";

export type CardDiffPlace = { open: CardChange | null };
export type CardDiffMove = { file: 1 | -1 } | { unseen: true };
export type CardDiffSaid = "first" | "last" | "allSeen" | "noneLeft";
/** What the summary asks of the reading: a grouping, a filter, a group folded or unfolded (its `fold` key), a move (`{ unseen }` is `v`: the open file read, then the next unseen one), a file's path marked seen or not. */
export type CardDiffAct = { by: CardDiffBy } | { filter: string } | { fold: string } | { move: CardDiffMove } | { seen: string; on: boolean };
/** `to` null: stay where you are, and `said` says why when there is something to say. */
export type CardDiffArrival = { to: CardChange | null; row: number | null; said: CardDiffSaid | null };

/** The next file (1) or the previous one (−1) in the order shown. From a file that is not in it (hidden by the filter, folded away), the step restarts
 * from the file's place among every file: the next shown one after it, the last shown one before it. */
export function cardDiffMove(contents: CardDiffContents, place: CardDiffPlace, move: CardDiffMove): CardDiffArrival {
  const { order, every } = contents;
  if (!order.length) return { to: null, row: null, said: null };
  const rank = (c: CardChange | null) => every.findIndex((e) => e.change === c);
  const from = rank(place.open);
  if ("unseen" in move) {
    const left = order.filter((e) => !e.seen && e.change !== place.open);
    const to = left.find((e) => rank(e.change) > from) ?? left[0];   // after the open file, else round to the start
    return to ? { to: to.change, row: null, said: null } : { to: null, row: null, said: contents.seen === every.length ? "allSeen" : "noneLeft" };
  }
  const shown = order.map((e) => rank(e.change));
  const to = from < 0 ? (move.file === 1 ? order[0] : order.at(-1)) : move.file === 1 ? order[shown.findIndex((r) => r > from)] : order[shown.findLastIndex((r) => r < from)];
  return to ? { to: to.change, row: null, said: null } : { to: null, row: null, said: move.file === 1 ? "last" : "first" };
}

/** What a move that could not go on says, in the reader's words. */
export function cardDiffSaidText(said: CardDiffSaid, { label }: Tongue): string {
  if (said === "first") return label(tk("card.changes.said.first"));
  if (said === "last") return label(tk("card.changes.said.last"));
  return label(said === "allSeen" ? tk("card.changes.said.allSeen") : tk("card.changes.said.noneLeft"));
}
