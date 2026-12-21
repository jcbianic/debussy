// the read touches git, so it is outside the ledger (`outside`)
export function useInstanceRepository() {
  const api = useInstanceApi();
  const { data: repository, refresh } = useRead("instance-repository", () => api.repository().catch(() => null), { default: () => null });
  usePolling(refresh, { key: "instance-repository", ms: 60_000, outside: true });

  const act = useAct();
  const check = () => act.run(async () => { repository.value = await api.repository(true); });
  return { repository, check, checking: act.busy, failure: act.failure };
}
