export function useSessionCapacity() {
  const api = useSessionsApi();
  const { data, error, refresh } = usePolledRead("sessions-capacity", () => api.list({ limit: 1 }));
  const capacity = computed(() => data.value?.capacity);
  return { capacity, error, refresh };
}
