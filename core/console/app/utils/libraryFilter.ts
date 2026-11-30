// What the Library counts in a view, without Vue or Nuxt: the tally of what a view holds, by source. Each layer builds the tally of its own views
// from the lists the layout reads (`skillsTally`, `boardsTally`…); the shell adds them up, naming no brick. Tested by `pnpm test`.
import type { Tongue } from "./format.ts";
import { countsByLabel } from "./observability.ts";

/** What a view holds, by source: `{ [source]: n }`. */
export type Tally = Readonly<Record<string, number>>;

/** The tally of `items`, each counted under the source `sourceOf` says. */
export function tallyBy<T>(items: readonly T[], sourceOf: (item: T) => string): Tally {
  const out: Record<string, number> = {};
  for (const item of items) out[sourceOf(item)] = (out[sourceOf(item)] ?? 0) + 1;
  return out;
}

/** The number a tab wears for a tally: all of it, or what one `source` holds; `null` while the view's list is not read yet (the badge says "–"). */
export const tallyTotal = (tally: Tally | null | undefined, source = ""): number | null =>
  !tally ? null : source ? (tally[source] ?? 0) : Object.values(tally).reduce((sum, n) => sum + n, 0);

/** Two tallies as one (a view made of two lists: palettes and styles). */
export function tallyAdd(a: Tally, b: Tally): Tally {
  const out: Record<string, number> = { ...a };
  for (const [source, n] of Object.entries(b)) out[source] = (out[source] ?? 0) + n;
  return out;
}

/** The counts `BaseTabs` wears: the total of each view's tally (of the `source` chosen, if one is), by the view's label in the reader's language (a tally is given by the message key of its label). */
export function tabCounts(tallies: Readonly<Record<string, Tally | null | undefined>>, tongue: Tongue, source = ""): Record<string, number | null> {
  return countsByLabel(Object.fromEntries(Object.entries(tallies).map(([key, tally]) => [key, tallyTotal(tally, source)])), tongue);
}

/** What the Library is filtered by, read from the address (`?source=&q=`): the source chosen, "" for all of them, and the term searched, "" for none. */
export interface LibraryFilter { source: string; q?: string }

const first = (value: unknown): string => { const v = [value].flat()[0]; return typeof v === "string" ? v : ""; };

export const libraryFilterOf = (query: Readonly<Record<string, unknown>>): { source: string; q: string } => ({ source: first(query.source), q: first(query.q) });

/** The address with the filter written in it: the rest of the query kept, and neither `source` nor `q` when it is empty. */
export function libraryFilterQuery<Q extends Readonly<Record<string, unknown>>>(query: Q, { source, q }: LibraryFilter): Record<string, unknown> {
  const { source: _source, q: _q, ...rest } = query;
  return { ...rest, ...(source ? { source } : {}), ...(q ? { q } : {}) };
}

/** The options of the selector: each source with what the shelves hold from it (the views `apart` and those not read yet left out). `tallies` by view label. */
export function librarySourceOptions(tallies: Readonly<Record<string, Tally | null | undefined>>, apart: readonly string[], sources: readonly string[]): { source: string; n: number }[] {
  const shelves = Object.entries(tallies).filter(([label]) => !apart.includes(label)).map(([, tally]) => tally);
  return sources.map((source) => ({ source, n: shelves.reduce((sum, tally) => sum + (tally?.[source] ?? 0), 0) }));
}

/** Whether something offered by `source` shows under the filter: the rule each layer's `xMatch` builds on, so that a view and its tally agree. */
export const libraryFrom = (source: string, filter: LibraryFilter): boolean => !filter.source || source === filter.source;

/** The address of a view with the filter carried to it, so that a tab's click keeps the source and the term. */
export function libraryLink(to: string, { source, q }: LibraryFilter): string {
  const parts = [source ? `source=${encodeURIComponent(source)}` : "", q ? `q=${encodeURIComponent(q)}` : ""].filter(Boolean);
  return parts.length ? `${to}?${parts.join("&")}` : to;
}

const fold = (text: string): string => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

/** Whether every word of the term is in the fields, whatever the case and the accents; an empty term matches all (fields that lack are skipped). */
export function libraryMatches(q: string | undefined, ...fields: readonly (string | undefined)[]): boolean {
  const words = fold(q ?? "").split(/\s+/).filter(Boolean);
  if (!words.length) return true;
  const text = fields.map((f) => fold(f ?? "")).join("\n");
  return words.every((w) => text.includes(w));
}

/** Whether an item of `source` with these `fields` shows under the filter: the rule each layer's `xMatch` is built on, so that a view and its tally agree. */
export const libraryFits = (filter: LibraryFilter, source: string, ...fields: readonly (string | undefined)[]): boolean =>
  libraryFrom(source, filter) && libraryMatches(filter.q, ...fields);

/** The other views of the bar that hold something under the filter (`counts`, by tab label), each with its figure: where an empty view says to look. */
export const libraryElsewhere = (counts: Readonly<Record<string, number | null>>, tabs: readonly { to: string; label: string }[], current: string): { to: string; label: string; n: number }[] =>
  tabs.filter((t) => t.to.split("?")[0] !== current && (counts[t.label] ?? 0) > 0).map((t) => ({ to: t.to, label: t.label, n: counts[t.label]! }));

/** How many items answer in all the views: the sum of the figures of the tabs. */
export const libraryFound = (counts: Readonly<Record<string, number | null>>): number => Object.values(counts).reduce<number>((sum, n) => sum + (n ?? 0), 0);
