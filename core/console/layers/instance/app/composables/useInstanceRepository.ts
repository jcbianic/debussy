// The instance's repository, as the gateway reads it (its folder against the branch it follows): read as the console opens and every
// 60 s, shared under the key "instance-repository" (the header's pill and the Instance page's rail, one timer), and the act: a check now
// (a fetch first). The read touches git, so it is outside the ledger (`outside`). Unreachable: nothing shown.
export function useInstanceRepository() {
  const api = useInstanceApi();
  const { data: repository, refresh } = useRead("instance-repository", () => api.repository().catch(() => null), { default: () => null });
  usePolling(refresh, { key: "instance-repository", ms: 60_000, outside: true });

  const act = useAct();
  const check = () => act.run(async () => { repository.value = await api.repository(true); });
  return { repository, check, checking: act.busy, failure: act.failure };
}
