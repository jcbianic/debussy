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

/** What the Library is filtered by, read from the address (`?source=`): the source chosen, "" for all of them. */
export interface LibraryFilter { source: string }

export function libraryFilterOf(query: Readonly<Record<string, unknown>>): LibraryFilter {
  const source = [query.source].flat()[0];
  return { source: typeof source === "string" ? source : "" };
}

/** The address with the filter written in it: the rest of the query kept, and no `source` when none is chosen. */
export function libraryFilterQuery<Q extends Readonly<Record<string, unknown>>>(query: Q, { source }: LibraryFilter): Record<string, unknown> {
  const { source: _old, ...rest } = query;
  return source ? { ...rest, source } : rest;
}

/** The options of the selector: each source with what the shelves hold from it (the views `apart` and those not read yet left out). `tallies` by view label. */
export function librarySourceOptions(tallies: Readonly<Record<string, Tally | null | undefined>>, apart: readonly string[], sources: readonly string[]): { source: string; n: number }[] {
  const shelves = Object.entries(tallies).filter(([label]) => !apart.includes(label)).map(([, tally]) => tally);
  return sources.map((source) => ({ source, n: shelves.reduce((sum, tally) => sum + (tally?.[source] ?? 0), 0) }));
}

/** Whether something offered by `source` shows under the filter: the rule each layer's `xMatch` builds on, so that a view and its tally agree. */
export const libraryFrom = (source: string, filter: LibraryFilter): boolean => !filter.source || source === filter.source;

/** The address of a view with the filter carried to it, so that a tab's click keeps the source. */
export const libraryLink = (to: string, { source }: LibraryFilter): string => (source ? `${to}?source=${encodeURIComponent(source)}` : to);
