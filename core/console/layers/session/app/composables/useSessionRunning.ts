// The runs going (the capacity's, one light read kept fresh), as the badge of the tab Sessions of the Observabilité page, on every tab of it
// and whatever the page shown: a badge only while a run goes. `undefined` is no badge: no run going, and the first read not yet done.
export function useSessionRunning(): ComputedRef<number | undefined> {
  const { capacity } = useSessionCapacity();
  return computed(() => capacity.value?.running || undefined);
}
