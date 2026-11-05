// Le détail d'un superviseur (SUP-16) : GET /api/supervision/instances/{id}, relu toutes les 30 s tant que le composant qui l'appelle est
// monté (l'onglet Actions de sa fiche, ouverte) et l'onglet du navigateur visible (usePoll) ; relu tout de suite quand le superviseur change.
// Il lit tout le registre des gestes à chaque fois : jamais en fond. Rien n'est simulé : sans cœur, l'erreur le dit.
import type { SupervisorDetailView } from "../../contract-guildery/supervision";

export function useSupervisorDetail(id: Ref<string>) {
  const gw = useGateway();
  const detail = ref<SupervisorDetailView | null>(null);
  const error = ref("");
  async function read() {
    if (!gw.live.value) return;
    const want = id.value;
    try {
      const d = await gw.get<SupervisorDetailView>(`/api/supervision/instances/${encodeURIComponent(want)}`);
      if (want === id.value) { detail.value = d; error.value = ""; }
    } catch (e) {
      if (want === id.value) error.value = httpMessage(e);
    }
  }
  watch(id, () => { detail.value = null; void read(); });
  usePoll(read, SUPERVISION_POLL_MS);
  return { detail, error, read };
}
