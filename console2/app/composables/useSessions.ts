// Les sessions réelles du cœur (ADR 0007), en lecture seule. La liste est relue quand `sessionsRunning` change dans le snapshot
// (une session démarre ou se termine), et à l'ouverture de la page : pas de minuterie.
import type { SessionDetailView, SessionView } from "@contract";

const message = (e: unknown) => (e as { data?: { message?: string } }).data?.message ?? (e as Error).message;

export function useSessions() {
  const gw = useGateway();
  const list = useState<SessionView[] | null>("core-sessions", () => null);
  const error = useState<string | null>("core-sessions-error", () => null);
  const loading = useState("core-sessions-loading", () => false);
  const active = computed(() => gw.live.value && gw.has("sessions"));

  async function reload() {
    if (!active.value || loading.value) return;
    loading.value = true;
    try {
      list.value = (await $fetch<{ sessions: SessionView[] }>("/api/sessions")).sessions;
      error.value = null;
    } catch (e) {
      error.value = message(e);
    } finally {
      loading.value = false;
    }
  }
  if (import.meta.client) {
    onMounted(reload);
    watch(() => gw.snapshot.value?.sessionsRunning, reload);
  }
  return { list, error, loading, reload };
}

// Le détail d'une session : relu quand `sessionsRunning` change (la sienne a pu se terminer).
export function useSessionDetail(id: Ref<string>) {
  const gw = useGateway();
  const detail = ref<SessionDetailView | null>(null);
  const status = ref<"loading" | "ready" | "missing" | "error">("loading");
  const error = ref<string | null>(null);
  async function load() {
    try {
      detail.value = await $fetch<SessionDetailView>(`/api/session/${encodeURIComponent(id.value)}`);
      status.value = "ready";
      error.value = null;
    } catch (e) {
      const code = (e as { statusCode?: number; status?: number }).statusCode ?? (e as { status?: number }).status;
      if (code === 404) { detail.value = null; status.value = "missing"; }
      else { error.value = message(e); if (!detail.value) status.value = "error"; }
    }
  }
  if (import.meta.client) {
    watch(id, () => { status.value = "loading"; detail.value = null; void load(); }, { immediate: true });
    watch(() => gw.snapshot.value?.sessionsRunning, load);
  }
  return { detail, status, error, reload: load };
}
