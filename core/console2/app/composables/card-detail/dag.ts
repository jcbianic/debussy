// Le DAG de session d'une carte orchestrée : lu au cœur (`GET /api/card/<tâche>/dag`), jamais simulé. Tant que la session tourne (`live`), relu toutes
// les 10 s ; sinon une seule lecture, relue quand la carte change (son `rev` au snapshot). Aucune écriture ici.
// Le fil d'un sous-agent (`useAgentThread`) : lu une fois à son choix, relu toutes les 5 s tant qu'il est `live` et l'onglet visible.
import type { ComputedRef } from "vue";
import type { AgentThreadView, CardDagView } from "../../../contract-guildery/orchestrated";

export const DAG_POLL_MS = 10_000;
export type DagState = "loading" | "error" | "ready";

export function useCardDag(id: ComputedRef<string>, rev: ComputedRef<string | undefined>, gw: ReturnType<typeof useGateway>) {
  const dag = ref<CardDagView>();
  const error = ref("");
  const loaded = ref(false);
  let seq = 0;
  async function load() {
    const task = id.value, mine = ++seq;
    try {
      const view = await gw.get<CardDagView>(`/api/card/${encodeURIComponent(task)}/dag`);
      if (mine === seq) { dag.value = view; error.value = ""; }
    } catch (e) {
      const err = e as { data?: { message?: string }; statusMessage?: string; message?: string };
      if (mine === seq) error.value = err.data?.message ?? err.statusMessage ?? err.message ?? "DAG indisponible";
    } finally {
      if (mine === seq) loaded.value = true;
    }
  }
  const state = computed<DagState>(() => (dag.value ? "ready" : loaded.value && error.value ? "error" : "loading"));
  // Une autre carte : on repart de rien ; la même carte qui change (rev) : une relecture, l'ancien DAG reste affiché.
  watch(id, () => { dag.value = undefined; error.value = ""; loaded.value = false; });
  if (import.meta.client) watch([id, rev], load, { immediate: true });
  usePoll(() => (dag.value?.live ? load() : undefined), DAG_POLL_MS);
  return { dag, state, error, reload: load };
}

// Le fil d'un sous-agent du DAG (`GET /api/card/<tâche>/agent/<agent>/thread`), en lecture seule. Comme useSessionThread : une garde de séquence (une
// réponse d'un autre agent est jetée), un minuteur seulement tant que le fil est `live` et l'onglet visible, coupé au démontage et au changement
// d'agent ; un agent fini est lu une fois. Un 404 (ou toute erreur sans fil déjà lu) vaut un fil vide : le cœur ne sait pas toujours le lire.
export const AGENT_THREAD_POLL_MS = 5_000;
const EMPTY_THREAD: AgentThreadView = { live: false, steps: [] };
export function useAgentThread(task: ComputedRef<string>, agentId: ComputedRef<string | undefined>, gw: ReturnType<typeof useGateway>) {
  const thread = ref<AgentThreadView | null>(null);
  let seq = 0;
  let timer: ReturnType<typeof setInterval> | undefined;
  let mounted = false;
  const stop = () => { clearInterval(timer); timer = undefined; };
  const sync = () => {
    const want = mounted && thread.value?.live === true && !document.hidden;
    if (want && timer === undefined) timer = setInterval(() => void load(), AGENT_THREAD_POLL_MS);
    else if (!want) stop();
  };
  async function load() {
    const agent = agentId.value, mine = ++seq;
    if (!agent) return;
    try {
      const view = await gw.get<AgentThreadView>(`/api/card/${encodeURIComponent(task.value)}/agent/${encodeURIComponent(agent)}/thread`);
      if (mine === seq) thread.value = view;
    } catch {
      if (mine === seq) thread.value = thread.value ?? EMPTY_THREAD;
    } finally {
      if (mine === seq && import.meta.client) sync();
    }
  }
  if (import.meta.client) {
    const onVisibility = () => { if (!document.hidden && thread.value?.live) void load(); sync(); };
    onMounted(() => { mounted = true; document.addEventListener("visibilitychange", onVisibility); sync(); });
    onBeforeUnmount(() => { mounted = false; seq++; document.removeEventListener("visibilitychange", onVisibility); stop(); });
    watch([task, agentId], () => { seq++; thread.value = null; stop(); void load(); }, { immediate: true });
  }
  return { thread };
}
