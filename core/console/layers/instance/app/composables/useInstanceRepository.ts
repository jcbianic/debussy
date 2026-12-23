// the read touches git, so it is outside the ledger (`outside`)
import type { InstanceAligned } from "../utils/instance";
export function useInstanceRepository() {
  const api = useInstanceApi();
  const { data: repository, refresh } = useRead("instance-repository", () => api.repository().catch(() => null), { default: () => null });
  usePolling(refresh, { key: "instance-repository", ms: 60_000, outside: true });

  const act = useAct();
  const check = () => act.run(async () => { repository.value = await api.repository(true); });

  const align = useAct();
  const pulled = ref<InstanceAligned | null>(null);
  const pull = () => {
    pulled.value = null;
    return align.run(async () => {
      try { pulled.value = await api.align(); }
      // the position is read again whatever happened; a read that fails keeps the one drawn, and what was said with it
      finally { repository.value = await api.repository().catch(() => repository.value); }
    });
  };
  const clear = () => { pulled.value = null; align.failure.value = ""; };
  return { repository, check, checking: act.busy, failure: act.failure, pull, pulling: align.busy, pulled, refusal: align.failure, clear };
}
