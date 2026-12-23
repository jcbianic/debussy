// read once when the page opens and again after a message or when a conversation closes, never polled
export function usePlanTeam() {
  const api = usePlanApi();
  const read = useRead(...readOf(planReads(api).team()), { default: () => [] });
  return { recruits: read.data, refresh: read.refresh, ready: read.then(() => undefined) };
}
