// Debussy's updates, as the gateway knows them: read as soon as the console opens and read again every 5 min, shared under the key
// "instance-update" (the header's pill, the navigation entry and the Instance page all three read them, one timer), and a check now,
// when the Director asks. An unreachable repository shows nothing.
export function useInstanceUpdate() {
  const api = useInstanceApi();
  const { data: update, refresh } = useAsyncData("instance-update", () => api.update().catch(() => null), { default: () => null });
  usePolling(refresh, { key: "instance-update", ms: 300_000 });

  const act = useAct();
  async function checkInstanceUpdate() {
    await act.run(async () => { update.value = await api.update(true); });
  }

  return { update, check: checkInstanceUpdate, checking: act.busy, failure: act.failure };
}
