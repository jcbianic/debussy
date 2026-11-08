// La capacité de la passerelle (les runs en cours sur le plafond), relue en continu : de quoi montrer le badge de la barre latérale sur toutes
// les pages. Une page d'une seule session suffit : la capacité ne dépend pas de la page demandée.
export function useSessionCapacity() {
  const api = useSessionsApi();
  const { data, error, refresh } = useAsyncData("sessions-capacity", () => api.list({ limit: 1 }));
  usePolling(refresh, { key: "sessions-capacity" });
  const capacity = computed(() => data.value?.capacity);
  return { capacity, error, refresh };
}
