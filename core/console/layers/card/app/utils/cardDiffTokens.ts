// A hunk opens at any line of the file, so each starts from a fresh state; inside it the old side (context and removed rows) and the new side (context and added rows) are read apart. The head of a hunk stays raw. Pure.
import { highlight } from "../../../../app/utils/highlight.ts";
import type { CardChange } from "./cards.ts";

type Token = { text: string; kind?: string };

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
