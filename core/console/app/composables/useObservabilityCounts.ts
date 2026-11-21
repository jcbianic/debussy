// The counts the Observabilité page's tabs wear (a badge each), by tab label. The layout reads them once, whichever page is shown, and
// provides them; each page's tab bar draws them. A count not read yet is `null`: the badge says "–", so that tab does not jump when it is read.
// `undefined` is no badge, by the rule of the tab's own count (the Sessions': only while a run goes): that tab has none until then, and its row may move once.
import type { InjectionKey } from "vue";

/** What a tab wears: a number, `null` (not read yet), nothing, or a mark (an icon named by `mark`, even with no `count`). */
export type TabMark = { count?: number; mark: string };
export type TabCount = number | TabMark | null | undefined;
type Counts = Readonly<Record<string, MaybeRefOrGetter<TabCount>>>;
const COUNTS: InjectionKey<Counts> = Symbol("observability-counts");

/** The layout's: the count each tab wears, by its label, to the pages below it. */
export function provideObservabilityCounts(counts: Counts): void {
  provide(COUNTS, counts);
}

/** The counts to give a page's `BaseTabs`. */
export function useObservabilityCounts(): ComputedRef<Record<string, TabCount>> {
  const counts = inject(COUNTS, {});
  return computed(() => Object.fromEntries(Object.entries(counts).map(([label, n]) => [label, toValue(n)])));
}
