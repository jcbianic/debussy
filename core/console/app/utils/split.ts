import type { Schemas } from "~/utils/gateway.gen";

export type CardSplit = Schemas["CardSplit"];
type SubCard = CardSplit["cards"][number];
export type SplitGroup = Schemas["SplitGroup"];

export type SplitRow = { split: CardSplit; row: number; from: number; to: number; tone: "family" | "family-2" };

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

export function subCardKind(card: SubCard): "done" | "closed" | "you" | "bad" | "rest" {
  if (card.outcome === "success") return "done";
  if (card.outcome === "failure") return "closed";
  if (card.word === "asks" || card.word === "awaits") return "you";
  return card.word === "failed" ? "bad" : "rest";
}
