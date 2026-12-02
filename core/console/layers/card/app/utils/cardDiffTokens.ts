// The colours of a file's diff, row by row (card 304): each row of a `CardChange` cut into tokens as its language reads it. A hunk opens at any
// line of the file, so each starts from a fresh state; inside it the old side (context and removed rows, in order) and the new side (context and
// added rows) are read apart, and each row takes its line from its own side. The head of a hunk stays raw. Pure.
import { highlight } from "../../../../app/utils/highlight.ts";
import type { CardChange } from "./cards.ts";

type Token = { text: string; kind?: string };

/** The tokens of each row, in the order of `rows`; the texts of a row's tokens, end to end, are its text. */
export function cardDiffTokens(rows: CardChange["rows"], path: string): Token[][] {
  const out: Token[][] = rows.map((r) => (r.text ? [{ text: r.text }] : []));
  let start = 0;
  const read = (from: number, to: number) => {
    const slice = rows.slice(from, to);
    const old = slice.map((r, i) => ({ r, i })).filter(({ r }) => r.kind === "ctx" || r.kind === "del");
    const added = slice.map((r, i) => ({ r, i })).filter(({ r }) => r.kind === "ctx" || r.kind === "add");
    for (const side of [old, added]) {
      const lexed = highlight(side.map(({ r }) => r.text), path);
      side.forEach(({ r, i }, n) => { if (r.kind !== "ctx" || side === added) out[from + i] = lexed[n]!; });
    }
  };
  rows.forEach((r, i) => { if (r.kind === "hunk") { read(start, i); start = i + 1; } });
  read(start, rows.length);
  return out;
}
