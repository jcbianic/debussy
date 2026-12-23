import type { InjectionKey } from "vue";
import { countsByLabel } from "../utils/observability";
import { libraryElsewhere, libraryFound, libraryLink, librarySourceOptions, tabCounts, tallyTotal, type Tally } from "../utils/libraryFilter";

type Tallies = Readonly<Record<string, MaybeRefOrGetter<Tally | null | undefined>>>;
interface Reads { tallies: Tallies; said?: Readonly<Record<string, MaybeRefOrGetter<string | null>>>; sources: () => readonly string[] | null | undefined; changed: () => Promise<unknown> }
const READS: InjectionKey<Reads> = Symbol("library-reads");

export function provideLibraryBar(reads: Reads): void {
  provide(READS, reads);
}

export function useLibraryBar() {
  const links = useLibraryKinds();
  const reads = inject(READS, { tallies: {}, sources: () => null, changed: async () => undefined });
  const tongue = useTongue();
  const route = useRoute();
  const { filter, setSource, term, setTerm } = useLibraryFilter(reads.sources);
  const tallies = computed(() => Object.fromEntries(Object.entries(reads.tallies).map(([key, tally]) => [key, toValue(tally)])));
  const counts = computed(() => tabCounts(tallies.value, tongue.value, filter.value.source));
  const said = computed(() => countsByLabel(Object.fromEntries(Object.entries(reads.said ?? {}).flatMap(([key, text]) => { const v = toValue(text); return v === null ? [] : [[key, v]]; })), tongue.value));
  const sources = computed(() => {
    const known = [...(reads.sources() ?? [])];
    if (filter.value.source && !known.includes(filter.value.source)) known.push(filter.value.source);   // chosen in the address, not read yet: the selector says it all the same
    return librarySourceOptions(countsByLabel(tallies.value, tongue.value), links.value.filter((l) => l.apart).map((l) => l.label), known);
  });
  const tabs = computed(() => links.value.map(({ to, label, apart }) => ({ to: libraryLink(to, filter.value), label, apart })));
  const props = computed(() => ({ tabs: tabs.value, counts: { ...counts.value, ...said.value }, sources: sources.value, source: filter.value.source, term: term.value, found: libraryFound(counts.value) }));
  const elsewhere = computed(() => libraryElsewhere(counts.value, tabs.value, route.path));
  const here = computed(() => links.value.find((l) => l.to === route.path)?.label ?? "");
  const empty = computed(() => ({ view: here.value, elsewhere: elsewhere.value, source: filter.value.source, q: filter.value.q, all: tallyTotal(countsByLabel(tallies.value, tongue.value)[here.value], "") ?? 0 }));
  const filtered = computed(() => !!(filter.value.source || filter.value.q));
  const enter = () => { const first = elsewhere.value[0]; if (first) void navigateTo(first.to); };
  const on = { source: setSource, term: setTerm, enter };
  return { props, on, filter, setSource, empty, filtered, changed: reads.changed };
}
