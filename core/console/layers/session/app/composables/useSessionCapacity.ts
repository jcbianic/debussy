export function useSessionCapacity() {
  const { data, error, refresh } = usePolledRead(...readOf(sessionReads().capacity()), { ms: SHELL_MS });
  const capacity = computed(() => data.value?.capacity);
  return { capacity, error, refresh };
}
