// L'état des filtres de la liste des sessions et ce qu'il laisse voir (les règles sont dans utils/sessions.ts).
import type { SessionView, StatusFilter } from "../utils/sessions";

export function useSessionFilters(sessions: Ref<SessionView[] | undefined>) {
  const query = ref("");
  const status = ref<StatusFilter>("all");
  const showClosed = ref(false);
  const all = computed(() => sessions.value ?? []);
  const options = computed(() => ({ query: query.value, status: status.value, showClosed: showClosed.value }));
  const rows = computed(() => filterSessions(all.value, options.value));
  const narrowed = computed(() => isNarrowed(all.value, options.value));
  const closedCount = computed(() => all.value.filter((s) => s.closed).length);
  return { query, status, showClosed, rows, narrowed, closedCount };
}
