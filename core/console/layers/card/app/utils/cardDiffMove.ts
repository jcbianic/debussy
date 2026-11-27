// Where the Diff's keys go (card 201), pure: given the contents the summary shows, where the reader is and a move, the place they arrive at and
// what to tell them if the move could not go on. It grows ticket by ticket; for now a step from file to file, in the order shown.
import { tk } from "../../../../app/utils/i18n.ts";
import type { Tongue } from "../../../../app/utils/format.ts";
import type { CardDiffBy, CardDiffContents } from "./cardDiffContents.ts";
import type { CardChange } from "./cards.ts";

/** Where the reader is in the open file: the hunk being read (`hunk`, from 0), whether its head has gone above the line (`past`) and whether the end of the file is on screen (`end`). */
export type CardDiffHere = { hunk: number; past: boolean; end: boolean };
export type CardDiffPlace = { open: CardChange | null; here?: CardDiffHere };
export type CardDiffMove = { file: 1 | -1 } | { unseen: true } | { hunk: 1 | -1 };
export type CardDiffSaid = "first" | "last" | "allSeen" | "noneLeft" | "firstHunk" | "lastHunk";
/** What the summary asks of the reading: a grouping, a filter, a group folded or unfolded (its `fold` key), a move (`{ unseen }` is `v`: the open file read, then the next unseen one), a file's path marked seen or not, where the reader is in the open file (`here`, told by its diff). */
export type CardDiffAct = { by: CardDiffBy } | { filter: string } | { fold: string } | { move: CardDiffMove } | { seen: string; on: boolean } | { here: CardDiffHere };
/** What the open file's diff is asked to bring under its head: a row (a hunk's head, null for the file's top), told again by a new `seq` even for the same row; `flash`, a range to light (a comment's, ticket after ticket). */
export type CardDiffFocus = { path: string; row: number | null; seq: number; flash: { line: number; end_line: number; side: "new" | "old" } | null };
/** `to` null: stay where you are, and `said` says why when there is something to say. `row`: the row of the file to bring under its head (a hunk's), null for its top. */
export type CardDiffArrival = { to: CardChange | null; row: number | null; said: CardDiffSaid | null };

/** The next file (1) or the previous one (−1) in the order shown. From a file that is not in it (hidden by the filter, folded away), the step restarts
 * from the file's place among every file: the next shown one after it, the last shown one before it. */
export function cardDiffMove(contents: CardDiffContents, place: CardDiffPlace, move: CardDiffMove): CardDiffArrival {
  const { order, every } = contents;
  if ("hunk" in move) return cardDiffHunk(contents, place, move.hunk);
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

const hunkRows = (c: CardChange) => c.rows.flatMap((r, i) => (r.kind === "hunk" ? [i] : []));

/** `J` (1) and `K` (−1). `J`: the next hunk of the open file, the next file's first one from its last hunk or when its end is on screen. `K`: the head of the hunk
 * being read once it is past, else the previous hunk, else the previous file's last one. A file with no hunk opens at its top (`row` null). */
function cardDiffHunk(contents: CardDiffContents, { open, here = { hunk: 0, past: false, end: false } }: CardDiffPlace, d: 1 | -1): CardDiffArrival {
  if (!contents.order.length || !open) return { to: null, row: null, said: null };
  const rows = hunkRows(open);
  const inside = d === 1 ? (!here.end && here.hunk < rows.length - 1 ? here.hunk + 1 : -1) : here.past && rows.length ? here.hunk : here.hunk > 0 ? here.hunk - 1 : -1;
  if (inside >= 0 && rows[inside] !== undefined) return { to: open, row: rows[inside]!, said: null };
  const other = cardDiffMove(contents, { open }, { file: d });
  if (!other.to) return { to: null, row: null, said: d === 1 ? "lastHunk" : "firstHunk" };
  const there = hunkRows(other.to);
  return { to: other.to, row: (d === 1 ? there[0] : there.at(-1)) ?? null, said: null };
}

/** What a move that could not go on says, in the reader's words. */
export function cardDiffSaidText(said: CardDiffSaid, { label }: Tongue): string {
  if (said === "first") return label(tk("card.changes.said.first"));
  if (said === "last") return label(tk("card.changes.said.last"));
  if (said === "lastHunk") return label(tk("card.changes.said.lastHunk"));
  if (said === "firstHunk") return label(tk("card.changes.said.firstHunk"));
  return label(said === "allSeen" ? tk("card.changes.said.allSeen") : tk("card.changes.said.noneLeft"));
}
