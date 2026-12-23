// the boards' files: read again when the gateway's mark moves; under the key of the shell's own list, so that one read serves both
export function usePlanBoards() {
  const api = usePlanApi();
  const { ready, data: listing } = usePolledRead("boards:", () => api.boards());
  const looks = computed(() => planLooks(listing.value));
  return { ready, listing, looks };
}
