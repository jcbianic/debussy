// read once when the page opens and again after a message or when a conversation closes, never polled
export function usePlanTeam() {
  const api = usePlanApi();
  const tongue = useTongue();
  const read = useRead(...readOf(planReads(api).team()));
  const recruits = computed(() => read.data.value ?? []);
  const count = computed(() => read.data.value?.length);   // none of a team that does not read: it is not nobody
  const failure = computed(() => (read.error.value ? errorText(read.error.value, tongue.value) : ""));
  const chosen = ref<boolean | null>(null);
  const open = computed({ get: () => chosen.value ?? (recruits.value.length > 0 || !!failure.value), set: (to: boolean) => { chosen.value = to; } });   // with nobody in it its section takes one line, until it is asked for
  return { recruits, count, failure, open, refresh: read.refresh, ready: read.then(() => undefined) };
}
