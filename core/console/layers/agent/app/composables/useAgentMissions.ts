// read when the tab is shown (on the server too: it is what an address without `?view=` shows), never on a tick
export function useAgentMissions(id: Ref<string>, shown: Ref<boolean>, version?: Ref<number | null>) {
  const reads = agentReads(useAssignmentsApi());
  const list = useListPage();
  const { at } = list;
  const asked = computed(() => reads.missions(id.value, at.value, version?.value));
  const wanted = computed(() => shown.value && (!version || !!version.value));
  const read = shallowRef(asked.value);   // what the tab asked last: while it is hidden, the address's page is another list's
  watch([wanted, asked], () => { if (wanted.value) read.value = asked.value; }, { flush: "sync" });
  let stale = false;
  const asyncData = useRead(() => read.value.key, () => { stale = false; return read.value.fetch(); }, { immediate: wanted.value, fresh: true });   // its total brings the address's page back (useListPage): never a kept one's
  watch(wanted, (on) => { if (on && (stale || ["idle", "error"].includes(asyncData.status.value))) void asyncData.refresh(); });
  const bounds = list.bound(() => (shown.value && asyncData.data.value ? asyncData.data.value.total : undefined));
  async function reload() {
    stale = true;
    if (wanted.value) await asyncData.refresh();
  }
  const ready = asyncData.then(() => undefined);
  return { ready, data: asyncData.data, error: asyncData.error, at, bounds, show: list.show, resize: list.resize, reload };
}
