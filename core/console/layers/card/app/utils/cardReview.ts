// A card's review, without Vue or Nuxt: the spots of a diff a comment is set on, the comments kept until they are sent, and which forms
// are commented by line or as a whole. Tested by `pnpm test`.
import { type CardArtifact, type CardChange, type CardDiffRow, type CardReviewComment, cardArtifactIsImage, cardArtifactIsVideo } from "./cards.ts";

/** What tells a changed file from another: its path, unique in a branch's diff. */
export const cardChangeKey = (c: CardChange) => c.path;

/** Where a row is commented: its line on the `new` side, or on the `old` one for a line removed; a hunk's header is not commented. */
export function cardRowSpot(r: CardDiffRow): { line: number; side: "new" | "old" } | null {
  if (r.new != null) return { line: r.new, side: "new" };
  return r.old != null ? { line: r.old, side: "old" } : null;
}

/**
 * The range from `a` to `b` on one side, the two ends put in order: `null` when they are not on the same side or a number is missing between
 * them in the diff (a hole, or a line that is not on that side). The brick's rule (`locate`), which stays the judge: it serves the shift-click,
 * the drag and the check that a range queued is still whole in the diff read again. One line is a range of one.
 */
export function cardSpotRange(rows: readonly CardDiffRow[], a: { line: number; side: string }, b: { line: number; side: string }): { line: number; end_line: number; side: "new" | "old" } | null {
  if (a.side !== b.side || (a.side !== "new" && a.side !== "old")) return null;
  const side = a.side;
  const [line, end_line] = a.line <= b.line ? [a.line, b.line] : [b.line, a.line];
  const have = new Set(rows.flatMap((r) => (r[side] == null ? [] : [r[side]!])));
  for (let n = line; n <= end_line; n++) if (!have.has(n)) return null;
  return { line, end_line, side };
}

/** The lines a comment covers, as a person reads them: `10`, or `10–14` (`sep` changes the dash). */
export const cardSpanText = (c: { line: number; end_line?: number | null }, sep = "–") => (c.end_line && c.end_line > c.line ? `${c.line}${sep}${c.end_line}` : `${c.line}`);

/** What tells a line of a file from another: `new:5`, `old:5`. */
export const cardSpotKey = (c: { line: number; side: string }) => `${c.side}:${c.line}`;

/** Where a card's queue of comments is kept in the browser (`sessionStorage`), one per card. */
export const cardReviewStore = (card: string) => `debussy:card:${card}:review`;

/** The queue read back from what was kept: the comments that are whole, each with the pull it was written on (0: the default read) (a queue from before ranges has no `end_line`; one that is not a whole number from `line` up is left out), none if it is not a list. */
export function cardReviewQueue(raw: string | null): CardReviewComment[] {
  try {
    const list: unknown = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(list)) return [];
    return list
      .filter((c): c is CardReviewComment => !!c && typeof c.path === "string" && typeof c.text === "string" && Number.isInteger(c.line) && (c.side === "new" || c.side === "old") && (c.end_line == null || (Number.isInteger(c.end_line) && c.end_line >= c.line)))
      .map((c) => ({ ...c, pull: Number.isInteger(c.pull) && c.pull! > 0 ? c.pull : 0 }));  // a queue from before card 319 is on the default read
  } catch {
    return [];
  }
}

/** The forms whose files have a margin: a text read line by line. A capture is commented as a whole; a prototype, a questionnaire and a link have no line. */
export const cardLineCommentable = (form: string) => form === "file";

/** Whether an artifact takes a comment on the whole of it (`line` 0): a link, a prototype, a server, an image or a video of a file's type; a questionnaire is answered, a text has its lines, captures and a dag their own ways. */
export const cardWholeCommentable = (form: string, deposit?: Pick<CardArtifact, "name">): boolean =>
  form === "link" || form === "prototype" || form === "server" || (form === "file" && !!deposit && (cardArtifactIsImage(deposit) || cardArtifactIsVideo(deposit)));
