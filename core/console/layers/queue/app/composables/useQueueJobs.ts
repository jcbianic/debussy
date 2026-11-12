// The line of jobs, read again every few seconds (cheap: the ledger alone; an answer that says the same is not drawn again), and the act
// the Director has on it: cancelling a job, read again at once. The history is bounded by the gateway (the last 20 that ended).
const HISTORY = 20;

export function useQueueJobs() {
  const api = useQueueApi();
  const { ready, data, error, refresh } = usePolledRead("queue-jobs", () => api.jobs(HISTORY), { ms: 5_000 });
  const { busy, failure, run } = useAct();
  /** True when the job is cancelled; otherwise the gateway's refusal is in `failure`. */
  const cancel = (id: number) => run(async () => { await api.cancel(id); await refresh(); });
  return { ready, jobs: data, error, refresh, cancel, cancelling: busy, failure };
}
