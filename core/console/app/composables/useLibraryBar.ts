// The bar of the Library, for a page that is one of its views: its tabs, read from the router (the views declare themselves in their meta, naming no
// brick) in the reader's language, each wearing the count of what its view holds (from the source chosen alone, if one is), and the selector of the
// source, as `<BaseLibraryBar v-bind="bar.props.value" v-on="bar.on" />` takes them; `on` is what the bar emits, wired here once for the eight views (the
// slices that follow add to it, never to the pages). The layout reads the lists once on each arrival on a view and provides their tallies, the sources
// plugged and `changed` (`provideLibraryBar`); a page tells `changed` after an act that went through, and draws what `filter` lets through.
import type { InjectionKey } from "vue";
import { countsByLabel } from "../utils/observability";
import { libraryLink, librarySourceOptions, tabCounts, type Tally } from "../utils/libraryFilter";

type Tallies = Readonly<Record<string, MaybeRefOrGetter<Tally | null | undefined>>>;
interface Reads { tallies: Tallies; sources: () => readonly string[] | null | undefined; changed: () => Promise<unknown> }
const READS: InjectionKey<Reads> = Symbol("library-reads");

/** The layout's: the tally of each view, by the message key of its label; the sources plugged (`null` while not read); and what reads the lists again. */
export function provideLibraryBar(reads: Reads): void {
  provide(READS, reads);
}

export function useLibraryBar() {
  const links = useLibraryKinds();
  const reads = inject(READS, { tallies: {}, sources: () => null, changed: async () => undefined });
  const tongue = useTongue();
  const { filter, setSource } = useLibraryFilter(reads.sources);
  const tallies = computed(() => Object.fromEntries(Object.entries(reads.tallies).map(([key, tally]) => [key, toValue(tally)])));
  const counts = computed(() => tabCounts(tallies.value, tongue.value, filter.value.source));
  const sources = computed(() => {
    const known = [...(reads.sources() ?? [])];
    if (filter.value.source && !known.includes(filter.value.source)) known.push(filter.value.source);   // chosen in the address, not read yet: the selector says it all the same
    return librarySourceOptions(countsByLabel(tallies.value, tongue.value), links.value.filter((l) => l.apart).map((l) => l.label), known);
  });
  const props = computed(() => ({ tabs: links.value.map(({ to, label, apart }) => ({ to: libraryLink(to, filter.value), label, apart })), counts: counts.value, sources: sources.value, source: filter.value.source }));
  const on = { source: setSource };
  return { props, on, filter, setSource, /** Reads the lists of the Library again: to tell after an act that went through. */ changed: reads.changed };
}
