// La liste des sessions et la capacité de la passerelle, relues en continu. Une seule donnée partagée (clé "sessions") : la page des
// sessions et l'entrée de navigation de la brique la lisent toutes deux, et un seul minuteur la relit.
export function useSessionList() {
  const api = useSessionsApi();
  const asyncData = useAsyncData("sessions", () => api.list());
  const { data: listing, error, refresh } = asyncData;
  usePolling(refresh, { key: "sessions" });

  const sessions = computed(() => listing.value?.sessions);
  const capacity = computed(() => listing.value?.capacity);
  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = asyncData.then(() => undefined);

  return { ready, listing, sessions, capacity, error, refresh };
}
