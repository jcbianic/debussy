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

/** The number a tab wears for a tally; `null` while the view's list is not read yet (the badge says "–"). */
export const tallyTotal = (tally: Tally | null | undefined): number | null =>
  tally ? Object.values(tally).reduce((sum, n) => sum + n, 0) : null;

/** Two tallies as one (a view made of two lists: palettes and styles). */
export function tallyAdd(a: Tally, b: Tally): Tally {
  const out: Record<string, number> = { ...a };
  for (const [source, n] of Object.entries(b)) out[source] = (out[source] ?? 0) + n;
  return out;
}

/** The counts `BaseTabs` wears: the total of each view's tally, by the view's label in the reader's language (a tally is given by the message key of its label). */
export function tabCounts(tallies: Readonly<Record<string, Tally | null | undefined>>, tongue: Tongue): Record<string, number | null> {
  return countsByLabel(Object.fromEntries(Object.entries(tallies).map(([key, tally]) => [key, tallyTotal(tally)])), tongue);
}
