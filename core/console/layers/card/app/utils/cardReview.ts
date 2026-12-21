// Without Vue or Nuxt.
import { type CardArtifact, type CardChange, type CardDiffRow, type CardReviewComment, cardArtifactIsImage, cardArtifactIsVideo } from "./cards.ts";

export const cardChangeKey = (c: CardChange) => c.path;

export function cardRowSpot(r: CardDiffRow): { line: number; side: "new" | "old" } | null {
  if (r.new != null) return { line: r.new, side: "new" };
  return r.old != null ? { line: r.old, side: "old" } : null;
}

/** `null` when they are not on the same side or a number is missing between them in the diff (a hole, or a line that is not on that side). The brick's rule (`locate`) stays the judge: it serves the shift-click, the drag and the check that a queued range is still whole. */
export function cardSpotRange(rows: readonly CardDiffRow[], a: { line: number; side: string }, b: { line: number; side: string }): { line: number; end_line: number; side: "new" | "old" } | null {
  if (a.side !== b.side || (a.side !== "new" && a.side !== "old")) return null;
  const side = a.side;
  const [line, end_line] = a.line <= b.line ? [a.line, b.line] : [b.line, a.line];
  const have = new Set(rows.flatMap((r) => (r[side] == null ? [] : [r[side]!])));
  for (let n = line; n <= end_line; n++) if (!have.has(n)) return null;
  return { line, end_line, side };
}

export function cardSpotStep(rows: readonly CardDiffRow[], r: { line: number; end_line: number; side: string }, by: 1 | -1): ReturnType<typeof cardSpotRange> {
  const end = r.end_line + by;
  return end < r.line ? null : cardSpotRange(rows, { line: r.line, side: r.side }, { line: end, side: r.side });
}

export type CardRangeEdge = "first" | "inside" | "last" | "only";

export function cardRangeEdges(rows: readonly CardDiffRow[], r: { line: number; end_line: number; side: string }): (CardRangeEdge | null)[] {
  const on = rows.flatMap((x, i) => { const n = r.side === "new" ? x.new : r.side === "old" ? x.old : null; return n != null && n >= r.line && n <= r.end_line ? [i] : []; });
  const [first, last] = [on[0] ?? -1, on[on.length - 1] ?? -1];
  return rows.map((_, i) => (i < first || i > last || first < 0 ? null : first === last ? "only" : i === first ? "first" : i === last ? "last" : "inside"));
}

/** `line` 0: the one convention of the brick and of the artifacts' review. */
export const cardReviewOnFile = (c: { line: number }) => c.line === 0;

export const cardSpanText = (c: { line: number; end_line?: number | null }, sep = "–") => (c.end_line && c.end_line > c.line ? `${c.line}${sep}${c.end_line}` : `${c.line}`);

export const cardSpotKey = (c: { line: number; side: string }) => `${c.side}:${c.line}`;

export const cardReviewStore = (card: string) => `debussy:card:${card}:review`;

/** A queue from before ranges has no `end_line`; one that is not a whole number from `line` up is left out. Each comment keeps the pull it was written on (0: the default read). */
export function cardReviewQueue(raw: string | null): CardReviewComment[] {
  try {
    const list: unknown = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(list)) return [];
    return list
      .filter((c): c is CardReviewComment => !!c && typeof c.path === "string" && typeof c.text === "string" && Number.isInteger(c.line) && (c.side === "new" || c.side === "old") && (c.end_line == null || (Number.isInteger(c.end_line) && c.end_line >= c.line)))
      .map((c) => ({ ...c, pull: Number.isInteger(c.pull) && c.pull! > 0 ? c.pull : 0 }));  // a queue from before pull requests is on the default read
  } catch {
    return [];
  }
}

export const cardLineCommentable = (form: string) => form === "file";

/** A questionnaire is answered, a text has its lines, captures and a dag their own ways. */
export const cardWholeCommentable = (form: string, deposit?: Pick<CardArtifact, "name">): boolean =>
  form === "link" || form === "prototype" || form === "server" || (form === "file" && !!deposit && (cardArtifactIsImage(deposit) || cardArtifactIsVideo(deposit)));
