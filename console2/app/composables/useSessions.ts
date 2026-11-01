// Les sessions réelles du cœur (ADR 0007), en lecture seule. La liste est relue quand `sessionsRunning` change dans le snapshot
// (une session démarre ou se termine), et à l'ouverture de la page : pas de minuterie. Seul le fil d'une session qui tourne a la sienne.
import type { SessionDetailView, SessionThreadView, SessionView } from "@contract";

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

// Le fil d'une session (écart local n° 2) : lu à l'ouverture, puis relu toutes les 5 s tant que le cœur le dit `live` (la session tourne)
// et que l'onglet est visible ; la lecture qui le trouve fini est la dernière. Un onglet qui revient relit tout de suite un fil vivant.
export const SESSION_THREAD_POLL_MS = 5_000;
const httpStatus = (e: unknown): number | undefined => {
  if (typeof e !== "object" || e === null) return undefined;
  if ("statusCode" in e && typeof e.statusCode === "number") return e.statusCode;
  return "status" in e && typeof e.status === "number" ? e.status : undefined;
};
export function useSessionThread(id: Ref<string>) {
  const thread = ref<SessionThreadView | null>(null);
  const status = ref<"loading" | "ready" | "missing" | "error">("loading");
  const error = ref<string | null>(null);
  let timer: number | undefined;
  let inflight: string | null = null;   // l'id en cours de lecture : une relecture du même id est sautée, un autre id part tout de suite
  let mounted = false;
  const sync = () => {
    const want = mounted && thread.value?.live === true && !document.hidden;
    if (want && timer === undefined) timer = window.setInterval(() => void load(), SESSION_THREAD_POLL_MS);
    else if (!want && timer !== undefined) { window.clearInterval(timer); timer = undefined; }
  };
  async function load() {
    const asked = id.value;
    if (inflight === asked) return;
    inflight = asked;
    try {
      const t = await $fetch<SessionThreadView>(`/api/session/${encodeURIComponent(asked)}/thread`);
      if (asked !== id.value) return;
      thread.value = t;
      status.value = "ready";
      error.value = null;
    } catch (e) {
      if (asked !== id.value) return;
      if (httpStatus(e) === 404) { thread.value = null; status.value = "missing"; }
      else { error.value = message(e); if (!thread.value) status.value = "error"; }
    } finally {
      if (inflight === asked) inflight = null;
      if (import.meta.client) sync();
    }
  }
  if (import.meta.client) {
    const onVisibility = () => { if (!document.hidden && thread.value?.live) void load(); sync(); };
    onMounted(() => { mounted = true; document.addEventListener("visibilitychange", onVisibility); sync(); });
    onBeforeUnmount(() => { mounted = false; document.removeEventListener("visibilitychange", onVisibility); sync(); });
    watch(id, () => { status.value = "loading"; thread.value = null; void load(); }, { immediate: true });
  }
  return { thread, status, error, reload: load };
}
