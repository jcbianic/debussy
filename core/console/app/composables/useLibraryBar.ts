import type { InjectionKey } from "vue";
import type { Schemas } from "../utils/gateway.gen";
import { countsByLabel } from "../utils/observability";
import { libraryElsewhere, libraryFound, libraryLink, librarySourceOptions, tabCounts, tallyTotal, type Tally } from "../utils/libraryFilter";

type Tallies = Readonly<Record<string, MaybeRefOrGetter<Tally | null | undefined>>>;
interface Reads { tallies: Tallies; said?: Readonly<Record<string, MaybeRefOrGetter<string | null>>>; refused?: () => unknown; sources: () => readonly string[] | null | undefined; changed: () => Promise<unknown> }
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
  const filtered = computed(() => !!(filter.value.source || filter.value.q));
  // What each tab says, and, in a cookie named after the instance (a browser does not tell two of them on one machine apart), what they said when the reader last saw them all: the server reads the lists the view draws, and draws the other tabs with it until the browser has read theirs. A page hydrates on what its server read there, which its payload says: the page left may have written the cookie since.
  const told = computed<Record<string, number | string | null>>(() => ({ ...counts.value, ...said.value }));
  const name = `debussy-library-${useState<Schemas["Director"] | null>("director", () => null).value?.instance ?? ""}`;
  const kept = usePref<Record<string, number | string> | null>(name, null), last = useState(name, () => kept.value);
  if (!import.meta.server) watch(told, (now) => { if (!filtered.value && Object.values(now).every((n) => n !== null)) last.value = kept.value = now as Record<string, number | string>; }, { immediate: true });
  const drawn = computed(() => (filtered.value ? told.value : Object.fromEntries(Object.entries(told.value).map(([label, n]) => [label, n ?? last.value?.[label] ?? null]))));
  const sources = computed(() => {
    const known = [...(reads.sources() ?? [])];
    if (filter.value.source && !known.includes(filter.value.source)) known.push(filter.value.source);   // chosen in the address, not read yet: the selector says it all the same
    return librarySourceOptions(countsByLabel(tallies.value, tongue.value), links.value.filter((l) => l.apart).map((l) => l.label), known);
  });
  const tabs = computed(() => links.value.map(({ to, label, apart }) => ({ to: libraryLink(to, filter.value), label, apart })));
  const failure = computed(() => { const why = reads.refused?.(); return why ? errorText(why, tongue.value) : ""; });
  const props = computed(() => ({ tabs: tabs.value, counts: drawn.value, sources: sources.value, source: filter.value.source, term: term.value, found: libraryFound(counts.value), failure: failure.value }));
  const elsewhere = computed(() => libraryElsewhere(counts.value, tabs.value, route.path));
  const here = computed(() => links.value.find((l) => l.to === route.path)?.label ?? "");
  const empty = computed(() => ({ view: here.value, elsewhere: elsewhere.value, source: filter.value.source, q: filter.value.q, all: tallyTotal(countsByLabel(tallies.value, tongue.value)[here.value], "") ?? 0 }));
  const enter = () => { const first = elsewhere.value[0]; if (first) void navigateTo(first.to); };
  const on = { source: setSource, term: setTerm, enter };
  return { props, on, filter, setSource, empty, filtered, failure, changed: reads.changed };
}
