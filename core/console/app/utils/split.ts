// A split on the board, without Vue or Nuxt (ADR 0069): the rows its bands take above the columns, and the kind of each box of its bar.
// The brick computes the split and its counts (`CardsOnBoard.splits`); the console only places and colours them. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";

/** A card cut into sub-cards, as a board's page reads it: the parent card, her sub-cards in order, the counts and the columns it spans. */
export type CardSplit = Schemas["CardSplit"];
type SubCard = CardSplit["cards"][number];
/** The sub-cards of one split that a column shows together, and her parent card when she stands there too (first among its cards). */
export type SplitGroup = Schemas["SplitGroup"];

/** A split placed above the columns: its `row`, the position (in the board's order) of its first and last column, and its colour,
 * the first of the palette (`--sk-family`) on even rows and the second (`--sk-family-2`) on odd ones. */
export type SplitRow = { split: CardSplit; row: number; from: number; to: number; tone: "family" | "family-2" };

/** The bands' rows: the widest split on top (then the one starting first, then the lower number), each on the first row where no band
 * overlaps its columns. A band spans from its first to its last column, so overlapping is of spans, not only of shared columns. A split
 * that names no column of the board (`order`: their ids, in order) has nothing to span and is left out. */
export function splitRows(splits: CardSplit[], order: string[]): SplitRow[] {
  const placed = splits.flatMap((split) => {
    const at = split.columns.map((id) => order.indexOf(id)).filter((i) => i >= 0);
    return at.length ? [{ split, from: Math.min(...at), to: Math.max(...at) }] : [];
  }).sort((a, b) => (b.to - b.from) - (a.to - a.from) || a.from - b.from || a.split.parent - b.split.parent);
  const rows: { from: number; to: number }[][] = [];
  return placed.map((p) => {
    let row = 0;
    while (rows[row]?.some((q) => p.from <= q.to && p.to >= q.from)) row++;
    (rows[row] ??= []).push(p);
    return { ...p, row, tone: row % 2 ? "family-2" : "family" };
  });
}

/** What a box of the bar says of a sub-card: ended well (`done`), ended otherwise (`closed`), waiting for the Director (`you`), failed (`bad`), or `rest`. */
export function subCardKind(card: SubCard): "done" | "closed" | "you" | "bad" | "rest" {
  if (card.outcome === "success") return "done";
  if (card.outcome === "failure") return "closed";
  if (card.word === "asks" || card.word === "awaits") return "you";
  return card.word === "failed" ? "bad" : "rest";
}
