import type { InjectionKey } from "vue";
import { countsByLabel } from "../utils/observability";

export type TabMark = { count?: number; mark: string };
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
