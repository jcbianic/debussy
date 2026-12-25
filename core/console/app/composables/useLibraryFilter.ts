// What the Library is filtered by, kept in the address (`?source=&q=`, so that it is shared, survives a reload and follows the back button): written by `replace` (a choice is no step of the history).
// The term filters as it is typed; the address, a change of route, follows once the typing pauses.
// A source that is no longer plugged is taken out of it; `known` is the sources the layout read, and while it is `null` or `undefined` nothing is taken out,
// only a list read that lacks the source does.
import { libraryFilterOf, libraryFilterQuery } from "../utils/libraryFilter";

const WAIT = 150;

export function useLibraryFilter(known: () => readonly string[] | null | undefined) {
  const route = useRoute();
  const router = useRouter();
  const addressed = computed(() => libraryFilterOf(route.query));
  const term = ref(addressed.value.q);
  const filter = computed(() => ({ source: addressed.value.source, q: term.value.trim() }));
  const write = (patch: Partial<{ source: string; q: string }>) => router.replace({ query: libraryFilterQuery(route.query, { ...filter.value, ...patch }) as never, hash: route.hash });
  const setSource = (source: string) => write({ source });
  let timer: ReturnType<typeof setTimeout> | undefined;
  const setTerm = (q: string) => {
    term.value = q;
    clearTimeout(timer);
    timer = setTimeout(() => { timer = undefined; void write({ q: term.value.trim() }); }, WAIT);
  };
  watch(() => addressed.value.q, (q) => { if (timer === undefined && q !== term.value.trim()) term.value = q; });   // our own write coming back leaves the field as typed (a trailing space stays)
  watch([() => addressed.value.source, known], ([source, sources]) => { if (source && sources && !sources.includes(source)) void setSource(""); }, { immediate: true });
  onScopeDispose(() => clearTimeout(timer));
  return { filter, setSource, term, setTerm };
}
