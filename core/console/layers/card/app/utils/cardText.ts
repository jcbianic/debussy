// Without Vue or Nuxt.
import { markdownUnits, parseMarkdown } from "../../../../app/utils/markdown.ts";
import { cardArtifactIsMarkdown, cardArtifactIsText } from "./cards.ts";
import { cardLineCommentable } from "./cardReview.ts";

/** Numbered from 1 as the brick numbers them: a line in the Source view, a block or a list item in the Formatted view. */
export type CardUnit = { from: number; to: number };

/** The Formatted view's units are made from `lines.join("\n")`, the same lines, so a block falls on the lines the brick counts. */
export const cardTextUnits = (lines: readonly string[], formatted: boolean): CardUnit[] =>
  formatted ? markdownUnits(parseMarkdown(lines.join("\n"))).map(({ from, to }) => ({ from, to })) : lines.map((_, i) => ({ from: i + 1, to: i + 1 }));

export const cardTextHasItems = (lines: readonly string[]): boolean => parseMarkdown(lines.join("\n")).some((b) => b.kind === "list");

/** A blank line goes to the next unit; past the last, the last one. */
export const cardUnitAt = (units: readonly CardUnit[], line: number): number => {
  const i = units.findIndex((u) => u.to >= line);
  return i < 0 ? units.length - 1 : i;
};

export const cardUnitRange = (a: CardUnit, b: CardUnit): { line: number; end_line: number } => ({ line: Math.min(a.from, b.from), end_line: Math.max(a.to, b.to) });

export function cardUnitStep(units: readonly CardUnit[], r: { line: number; end_line: number }, by: 1 | -1): { line: number; end_line: number } {
  const next = units[cardUnitAt(units, r.end_line) + by];
  if (!next || (by < 0 && next.to < r.line)) return r;
  return { line: r.line, end_line: next.to };
}

export function cardNotesByUnit<T extends { line: number; end_line?: number | null }>(units: readonly CardUnit[], notes: readonly T[]): Map<number, T[]> {
  const out = new Map<number, T[]>();
  for (const n of notes) {
    const u = units[cardUnitAt(units, n.end_line || n.line)];
    if (u) out.set(u.from, [...(out.get(u.from) ?? []), n]);
  }
  return out;
}

/** The type is not `CardView`, which is the brick's view of a card; `?view=`, not `?vue=`, the card's tab. */
export type CardTextView = "formatted" | "source" | "changes";

/** Changements is offered by a text that is no markdown beside Source alone. */
export const cardViews = (markdown: boolean, revision: boolean): CardTextView[] => {
  const out: CardTextView[] = markdown ? ["formatted", "source"] : revision ? ["source"] : [];
  return revision ? [...out, "changes"] : out;
};

export const cardViewShown = (asked: CardTextView, offered: readonly CardTextView[]): CardTextView => (offered.includes(asked) ? asked : offered[0] ?? "formatted");

export const CARD_WHOLE_FORMS: readonly string[] = ["questionnaire", "captures", "dag"];

export const cardArtifactViews = (form: string, deposit: { id: number; name: string; pruned?: boolean } | undefined, read: { lines?: readonly string[]; revision?: unknown } | null | undefined): CardTextView[] =>
  (deposit && !CARD_WHOLE_FORMS.includes(form) && form !== "link" ? cardViewsOf([deposit], read ? form : "", read ? { [deposit.id]: read } : {}) ?? [] : []);

/** Null while the source of a text that has a margin is not read, since Changements is known from it alone. */
export function cardViewsOf(deposits: readonly { id: number; name: string; pruned?: boolean }[], form: string, sources: Readonly<Record<number, { lines?: readonly string[]; revision?: unknown }>>): CardTextView[] | null {
  const found = new Set<CardTextView>();
  for (const d of deposits.filter((d) => !d.pruned && cardArtifactIsText(d))) {
    const read = sources[d.id];
    if (!read && cardLineCommentable(form)) return null;
    for (const v of cardViews(cardArtifactIsMarkdown(d), !!read?.revision)) found.add(v);
  }
  return (["formatted", "source", "changes"] as const).filter((v) => found.has(v));
}
