// The bar of the Library, for a page that is one of its views: its tabs, read from the router (the views declare themselves in their meta, naming no
// brick) in the reader's language, each wearing the count of what its view holds, as `<BaseLibraryBar v-bind="bar.props.value" v-on="bar.on" />` takes them;
// `on` is what the bar emits, wired here once for the eight views (the slices that follow add to it, never to the pages). The layout reads the lists once
// on each arrival on a view and provides their tallies and `changed` (`provideLibraryBar`); a page tells `changed` after an act that went through.
import type { InjectionKey } from "vue";
import { tabCounts, type Tally } from "../utils/libraryFilter";

type Tallies = Readonly<Record<string, MaybeRefOrGetter<Tally | null | undefined>>>;
interface Reads { tallies: Tallies; changed: () => Promise<unknown> }
const READS: InjectionKey<Reads> = Symbol("library-reads");

/** The layout's: the tally of each view, by the message key of its label, and what reads the lists again. */
export function provideLibraryBar(reads: Reads): void {
  provide(READS, reads);
}

export function useLibraryBar() {
  const links = useLibraryKinds();
  const reads = inject(READS, { tallies: {}, changed: async () => undefined });
  const tongue = useTongue();
  const counts = computed(() => tabCounts(Object.fromEntries(Object.entries(reads.tallies).map(([key, tally]) => [key, toValue(tally)])), tongue.value));
  const props = computed(() => ({ tabs: links.value.map(({ to, label, apart }) => ({ to, label, apart })), counts: counts.value }));
  const on: Record<string, (...args: never[]) => void> = {};
  return { props, on, /** Reads the lists of the Library again: to tell after an act that went through. */ changed: reads.changed };
}
