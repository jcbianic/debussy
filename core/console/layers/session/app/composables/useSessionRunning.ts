export function useSessionRunning(): ComputedRef<number | undefined> {
  const { capacity } = useSessionCapacity();
  return computed(() => capacity.value?.running || undefined);
}
