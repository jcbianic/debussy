// Debussy's updates, as the gateway knows them: read as soon as the console opens and read again every 5 min, shared under the key
// "instance-update" (the header's pill, the navigation entry and the Instance page all three read them, one timer), and the acts the
// header's pill offers on every page: a check now, and an update, which the Instance page then follows (its transition: the gateway
// and the console go down, then come back on the new code). An unreachable repository shows nothing.
export function useInstanceUpdate() {
  const api = useInstanceApi();
  const { data: update, refresh } = useAsyncData("instance-update", () => api.update().catch(() => null), { default: () => null });
  usePolling(refresh, { key: "instance-update", ms: 300_000 });

  const act = useAct();
  async function checkInstanceUpdate() {
    await act.run(async () => { update.value = await api.update(true); });
  }
  const asking = useAct();
  async function applyInstanceUpdate() {
    await asking.run(async () => { await api.apply(); await navigateTo("/instance"); });
  }

  return {
    update, check: checkInstanceUpdate, checking: act.busy, failure: act.failure,
    apply: applyInstanceUpdate, applying: asking.busy, applyFailure: asking.failure,
  };
}
