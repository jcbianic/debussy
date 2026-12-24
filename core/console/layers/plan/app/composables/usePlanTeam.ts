// read once when the page opens and again after a message or when a conversation closes, never polled
export function usePlanTeam() {
  const api = usePlanApi();
  const read = useRead(...readOf(planReads(api).team()), { default: () => [] });
  const chosen = ref<boolean | null>(null);
  const open = computed({ get: () => chosen.value ?? read.data.value.length > 0, set: (to: boolean) => { chosen.value = to; } });   // with nobody in it its section takes one line, until it is asked for
  return { recruits: read.data, open, refresh: read.refresh, ready: read.then(() => undefined) };
}
