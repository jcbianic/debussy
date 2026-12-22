// the gateway bounds the history to the last 20 that ended
const HISTORY = 20;

export function useQueueJobs() {
  const api = useQueueApi();
  const { ready, data, error, refresh } = usePolledRead("queue-jobs", () => api.jobs(HISTORY), { ms: 5_000 });
  const { busy, failure, run } = useAct();
  const cancel = (id: number) => run(async () => { await api.cancel(id); await refresh(); });
  return { ready, jobs: data, error, refresh, cancel, cancelling: busy, failure };
}
