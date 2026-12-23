// The badges of Observabilité's tabs follow one rule: a badge counts what asks for attention now (the sessions running, the cards blocked, the jobs
// waiting), never a total, and a tab with nothing of the kind has none (`undefined`). Each says what it counts (`title`). The layout gives them all.
import type { InjectionKey } from "vue";
import { countsByLabel } from "../utils/observability";

/** `title`: what the number counts, in a sentence; `mark`: a pause to show, said whole. */
export type TabMark = { count?: number; title?: string; mark?: string };
export type TabCount = number | string | TabMark | null | undefined;
type Counts = Readonly<Record<string, MaybeRefOrGetter<TabCount>>>;
const COUNTS: InjectionKey<Counts> = Symbol("observability-counts");

export function provideObservabilityCounts(counts: Counts): void {
  provide(COUNTS, counts);
}

export function useObservabilityCounts(): ComputedRef<Record<string, TabCount>> {
  const counts = inject(COUNTS, {});
  const tongue = useTongue();
  return computed(() => countsByLabel(Object.fromEntries(Object.entries(counts).map(([key, n]) => [key, toValue(n)])), tongue.value));
}
