// The read starts git: it is outside the ledger (`outside`), and a server's render waits for it a moment only (`soon`).
// `repository`: nothing until it is read, null when the gateway does not say it.
import type { InstanceAligned } from "../utils/instance";
export function useInstanceRepository() {
  const api = useInstanceApi();
  const { data: repository, refresh } = useRead(...readOf(instanceReads(api).repository()));
  usePolling(refresh, { key: "instance-repository", ms: 60_000, outside: true });

  const act = useAct();
  const check = () => act.run(async () => { repository.value = await api.repository(true); });

  const align = useAct();
  const pulled = ref<InstanceAligned | null>(null);
  const pull = () => {
    pulled.value = null;
    return align.run(async () => {
      try { pulled.value = await api.align(); }
      // the position is read again whatever happened; a read that fails keeps the one drawn, and what was said with it, but a
      // pull that succeeded has nothing left to pull
      finally {
        repository.value = await api.repository().catch(() => {
          const drawn = repository.value;
          return pulled.value && drawn ? { ...drawn, behind: 0, gap: "" as const, incoming: [], command: "" } : drawn;
        });
      }
    });
  };
  const clear = () => { pulled.value = null; align.failure.value = ""; };
  return { repository, check, checking: act.busy, failure: act.failure, pull, pulling: align.busy, pulled, refusal: align.failure, clear };
}
