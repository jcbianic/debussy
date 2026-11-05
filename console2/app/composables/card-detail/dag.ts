// Le DAG de session d'une carte orchestrée : lu au cœur (`GET /api/card/<tâche>/dag`), jamais simulé. Tant que la session tourne (`live`), relu toutes
// les 10 s ; sinon une seule lecture, relue quand la carte change (son `rev` au snapshot). Aucune écriture ici.
import type { ComputedRef } from "vue";
import type { CardDagView } from "../../../contract-guildery/orchestrated";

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
