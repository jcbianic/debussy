// Pure: given the contents the summary shows, where the reader is and a move, the place they arrive at and what to tell them if the move could not go on.
import { tk } from "../../../../app/utils/i18n.ts";
import type { Tongue } from "../../../../app/utils/format.ts";
import type { CardDiffBy, CardDiffContents } from "./cardDiffContents.ts";
import { cardReviewOnFile, cardRowSpot, cardSpotRange } from "./cardReview.ts";
import type { CardChange } from "./cards.ts";

export type CardDiffHere = { hunk: number; past: boolean; end: boolean };
/** `k` is the comment's number in the walk, which tells apart two comments of the one line. */
export type CardDiffPlace = { open: CardChange | null; here?: CardDiffHere; note?: { path: string; row: number; k?: number } | null };
export type CardDiffMove = { file: 1 | -1 } | { unseen: true } | { hunk: 1 | -1 } | { note: 1 | -1 } | { queued: number };
export type CardDiffSaid = "first" | "last" | "allSeen" | "noneLeft" | "firstHunk" | "lastHunk" | "noNote" | { note: number; of: number };
export type CardDiffAct = { by: CardDiffBy } | { filter: string } | { fold: string } | { move: CardDiffMove } | { seen: string; on: boolean } | { here: CardDiffHere };
/** A new `seq` tells again even for the same row; `flash` is a range to light. */
export type CardDiffFocus = { path: string; row: number | null; seq: number; flash: { line: number; end_line: number; side: "new" | "old" } | null };
export type CardDiffArrival = { to: CardChange | null; row: number | null; said: CardDiffSaid | null; flash?: CardDiffFocus["flash"] };

/** From a file that is not in the order shown (hidden by the filter, folded away), the step restarts from the file's place among every file: the next shown one after it, the last shown one before it. */
export function cardDiffMove(contents: CardDiffContents, place: CardDiffPlace, move: CardDiffMove): CardDiffArrival {
  const { order, every } = contents;
  if ("hunk" in move) return cardDiffHunk(contents, place, move.hunk);
  if ("note" in move) return cardDiffNote(contents, place, move.note);
  if ("queued" in move) return cardDiffQueued(contents, move.queued);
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

/** `J`: the next hunk of the open file, the next file's first one from its last hunk or when its end is on screen. `K`: the head of the hunk being read once it is past, else the previous hunk, else the previous file's last one. A file with no hunk opens at its top (`row` null). */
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

type Range = { line: number; end_line: number; side: "new" | "old" };
type Note = { path: string; row: number; flash: Range };
type Spanned = { line: number; end_line?: number | null; side: string };

/** null when its range is no longer whole in the diff read. */
function noteAt(c: CardChange, k: Spanned): Note | null {
  const range = cardSpotRange(c.rows, k, { line: k.end_line ?? k.line, side: k.side });
  const row = range ? c.rows.findIndex((r) => { const s = cardRowSpot(r); return !!s && s.side === range.side && s.line >= range.line && s.line <= range.end_line; }) : -1;
  return range && row >= 0 ? { path: c.path, row, flash: range } : null;
}

/** On one line, sent first. */
function notesOf(contents: CardDiffContents): Note[] {
  return contents.every.flatMap((e) => [...e.change.comments.filter((c) => !c.outdated), ...e.queued].flatMap((c) => noteAt(e.change, c) ?? []).sort((a, b) => a.row - b.row));
}

function cardDiffNote(contents: CardDiffContents, { open, here, note }: CardDiffPlace, d: 1 | -1): CardDiffArrival {
  const notes = notesOf(contents);
  if (!notes.length) return { to: null, row: null, said: "noNote" };
  const rank = (path: string) => contents.every.findIndex((e) => e.change.path === path);
  const at = (n: { path: string; row: number }) => rank(n.path) * 1e6 + n.row;
  let k = note?.k !== undefined && notes[note.k - 1]?.path === note.path && notes[note.k - 1]?.row === note.row ? note.k - 1 : -1;
  if (k < 0) {
    const from = note && rank(note.path) >= 0 ? at(note) : open ? rank(open.path) * 1e6 + (hunkRows(open)[here?.hunk ?? 0] ?? 0) : -1;
    k = d > 0 ? notes.findIndex((n) => at(n) > from) : notes.findLastIndex((n) => at(n) < from);
    if (k < 0) k = d > 0 ? 0 : notes.length - 1;
  } else k = (k + d + notes.length) % notes.length;
  const to = contents.every.find((e) => e.change.path === notes[k]!.path)!.change;
  return { to, row: notes[k]!.row, said: { note: k + 1, of: notes.length }, flash: notes[k]!.flash };
}

function cardDiffQueued(contents: CardDiffContents, index: number): CardDiffArrival {
  const c = contents.queue[index];
  const to = c && contents.every.find((e) => e.change.path === c.path)?.change;
  if (!c || !to) return { to: null, row: null, said: null };
  const n = cardReviewOnFile(c) ? null : noteAt(to, c);   // a file's comment has no row: the file's top
  return n ? { to, row: n.row, said: null, flash: n.flash } : { to, row: null, said: null };
}

export function cardDiffSaidText(said: CardDiffSaid, { label }: Tongue): string {
  if (typeof said === "object") return label(tk("card.changes.said.note"), said);
  if (said === "noNote") return label(tk("card.changes.said.noNote"));
  if (said === "first") return label(tk("card.changes.said.first"));
  if (said === "last") return label(tk("card.changes.said.last"));
  if (said === "lastHunk") return label(tk("card.changes.said.lastHunk"));
  if (said === "firstHunk") return label(tk("card.changes.said.firstHunk"));
  return label(said === "allSeen" ? tk("card.changes.said.allSeen") : tk("card.changes.said.noneLeft"));
}
