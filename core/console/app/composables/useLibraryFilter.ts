// What the Library is filtered by, kept in the address (`?source=&q=`, so that it is shared, survives a reload and follows the back button): read from the
// route, written by `replace` (a choice is no step of the history), and a source that is no longer plugged taken out of it. `known` is the sources the
// layout read: `null` or `undefined` while they are not (or could not be): nothing is taken out then, only a list read that lacks the source does.
// The term is typed in a field that must not lag: `term` follows the keys at once and the address follows 150 ms after the last one; an address that
// changes while nothing is typed (the back button, a link) gives the field its term back, and one that lags behind a typing in progress never overwrites it.
import { libraryFilterOf, libraryFilterQuery } from "../utils/libraryFilter";

const WAIT = 150;

export function useLibraryFilter(known: () => readonly string[] | null | undefined) {
  const route = useRoute();
  const router = useRouter();
  const filter = computed(() => libraryFilterOf(route.query));
  const write = (patch: Partial<{ source: string; q: string }>) => router.replace({ query: libraryFilterQuery(route.query, { ...filter.value, ...patch }) as never, hash: route.hash });
  const setSource = (source: string) => write({ source });
  const term = ref(filter.value.q);
  let timer: ReturnType<typeof setTimeout> | undefined;
  const setTerm = (q: string) => {
    term.value = q;
    clearTimeout(timer);
    timer = setTimeout(() => { timer = undefined; void write({ q: term.value.trim() }); }, WAIT);
  };
  watch(() => filter.value.q, (q) => { if (timer === undefined && q !== term.value.trim()) term.value = q; });   // our own write coming back leaves the field as typed (a trailing space stays)
  watch([filter, known], ([{ source }, sources]) => { if (source && sources && !sources.includes(source)) void setSource(""); }, { immediate: true });
  onScopeDispose(() => clearTimeout(timer));
  return { filter, setSource, term, setTerm };
}
