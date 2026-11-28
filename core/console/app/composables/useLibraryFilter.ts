// What the Library is filtered by, kept in the address (`?source=`, so that it is shared, survives a reload and follows the back button): read from the
// route, written by `replace` (a choice is no step of the history), and a source that is no longer plugged taken out of it. `known` is the sources the
// layout read: `null` or `undefined` while they are not (or could not be): nothing is taken out then, only a list read that lacks the source does.
import { libraryFilterOf, libraryFilterQuery } from "../utils/libraryFilter";

export function useLibraryFilter(known: () => readonly string[] | null | undefined) {
  const route = useRoute();
  const router = useRouter();
  const filter = computed(() => libraryFilterOf(route.query));
  const setSource = (source: string) => router.replace({ query: libraryFilterQuery(route.query, { source }) as never, hash: route.hash });
  watch([filter, known], ([{ source }, sources]) => { if (source && sources && !sources.includes(source)) void setSource(""); }, { immediate: true });
  return { filter, setSource };
}
