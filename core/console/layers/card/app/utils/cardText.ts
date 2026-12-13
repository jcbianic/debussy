// The units of a text a comment is set on, without Vue or Nuxt: a paragraph of a formatted text, a line of another. Tested by `pnpm test`.
import { markdownUnits, parseMarkdown } from "../../../../app/utils/markdown.ts";
import { cardArtifactIsMarkdown, cardArtifactIsText } from "./cards.ts";
import { cardLineCommentable } from "./cardReview.ts";

/** What a comment on a text is made on: the lines of the source it takes, numbered from 1 as the brick numbers them (`from` to `to`, both included). A line in the Source view, a block or a list item in the Formatted view. */
export type CardUnit = { from: number; to: number };

/** The units of a text read from the brick's `lines`: one per line (Source), or those of the markdown made from `lines.join("\n")` (Formatted: the same lines, so a block falls on the lines the brick counts). */
export const cardTextUnits = (lines: readonly string[], formatted: boolean): CardUnit[] =>
  formatted ? markdownUnits(parseMarkdown(lines.join("\n"))).map(({ from, to }) => ({ from, to })) : lines.map((_, i) => ({ from: i + 1, to: i + 1 }));

/** Whether the markdown made from `lines` has a list item: the Formatted view then offers ✓ ✗ 💬 on its bullets. */
export const cardTextHasItems = (lines: readonly string[]): boolean => parseMarkdown(lines.join("\n")).some((b) => b.kind === "list");

/** The unit a line belongs to: the first one that ends at or after it (a blank line goes to the next one; past the last, the last one); -1 with no unit. */
export const cardUnitAt = (units: readonly CardUnit[], line: number): number => {
  const i = units.findIndex((u) => u.to >= line);
  return i < 0 ? units.length - 1 : i;
};

/** The lines from one unit to another, the two put in order. */
export const cardUnitRange = (a: CardUnit, b: CardUnit): { line: number; end_line: number } => ({ line: Math.min(a.from, b.from), end_line: Math.max(a.to, b.to) });

/** A range one unit longer (`by` 1) or shorter (`by` -1) at its end, the first unit staying: the touch screen's − and +. Unchanged when it cannot move. */
export function cardUnitStep(units: readonly CardUnit[], r: { line: number; end_line: number }, by: 1 | -1): { line: number; end_line: number } {
  const next = units[cardUnitAt(units, r.end_line) + by];
  if (!next || (by < 0 && next.to < r.line)) return r;
  return { line: r.line, end_line: next.to };
}

/** The notes of a text by the unit they sit under: the first of the unit that holds a note's last line (`end_line`, else `line`). */
export function cardNotesByUnit<T extends { line: number; end_line?: number | null }>(units: readonly CardUnit[], notes: readonly T[]): Map<number, T[]> {
  const out = new Map<number, T[]>();
  for (const n of notes) {
    const u = units[cardUnitAt(units, n.end_line || n.line)];
    if (u) out.set(u.from, [...(out.get(u.from) ?? []), n]);
  }
  return out;
}

/** The views of a text: Formaté, Source, or Changements (`?view=`, not `?vue=`, the card's tab). The type is not `CardView`, which is the brick's view of a card. */
export type CardTextView = "formatted" | "source" | "changes";

/** The views a text offers: a markdown, Formaté and Source; a text that has a version before it (`revision`) also Changements, which a text that is no markdown offers beside Source alone. None for a text that is neither. */
export const cardViews = (markdown: boolean, revision: boolean): CardTextView[] => {
  const out: CardTextView[] = markdown ? ["formatted", "source"] : revision ? ["source"] : [];
  return revision ? [...out, "changes"] : out;
};

/** The view shown: the one asked for when the version offers it, else the first it offers (Formaté when it offers none). */
export const cardViewShown = (asked: CardTextView, offered: readonly CardTextView[]): CardTextView => (offered.includes(asked) ? asked : offered[0] ?? "formatted");

/** The forms read as a whole, not file by file: they have no views. */
export const CARD_WHOLE_FORMS: readonly string[] = ["questionnaire", "captures", "dag"];

/** The views the page of a file offers (`cardViewsOf`): none for a form read as a whole (a questionnaire, captures, a dag) or a link, and none without a file. */
export const cardArtifactViews = (form: string, deposit: { id: number; name: string; pruned?: boolean } | undefined, read: { lines?: readonly string[]; revision?: unknown } | null | undefined): CardTextView[] =>
  (deposit && !CARD_WHOLE_FORMS.includes(form) && form !== "link" ? cardViewsOf([deposit], read ? form : "", read ? { [deposit.id]: read } : {}) ?? [] : []);

/** The views a version offers, from its deposits and the sources read of them (`sources`, by deposit): those of its texts put together, in the order Formaté, Source, Changements. Null while the source of a text that has a margin is not read, since Changements is known from it alone. */
export function cardViewsOf(deposits: readonly { id: number; name: string; pruned?: boolean }[], form: string, sources: Readonly<Record<number, { lines?: readonly string[]; revision?: unknown }>>): CardTextView[] | null {
  const found = new Set<CardTextView>();
  for (const d of deposits.filter((d) => !d.pruned && cardArtifactIsText(d))) {
    const read = sources[d.id];
    if (!read && cardLineCommentable(form)) return null;
    for (const v of cardViews(cardArtifactIsMarkdown(d), !!read?.revision)) found.add(v);
  }
  return (["formatted", "source", "changes"] as const).filter((v) => found.has(v));
}
