// How many runs are going (the capacity's, one light read kept fresh): the badge of the tab Sessions of the Observabilité page, on every
// tab of it and whatever the page shown. `null` until it is read.
export function useSessionRunning(): ComputedRef<number | null> {
  const { capacity } = useSessionCapacity();
  return computed(() => capacity.value?.running ?? null);
}
