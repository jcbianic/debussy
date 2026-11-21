// The jobs running, as the badge of the tab File of the Observabilité page, on every tab of it and whatever the page shown. The ledger alone
// is read (no history, cheap, every few seconds, `during` what the caller says); the pause comes from the ceilings, under the key the page's switch writes, so it shows at once.
// `undefined` is no badge: nothing runs and the line is not paused. Paused, the mark stays, with the number when jobs still run.
const PAUSED = "file en pause";

export function useQueueRunning(during?: () => boolean): ComputedRef<number | { count?: number; mark: string } | undefined> {
  const api = useQueueApi();
  const { data: jobs } = usePolledRead("queue:running", () => api.jobs(0), { ms: 5_000, during });
  const { ceilings } = useQueueCeilings();
  return computed(() => {
    const count = jobs.value?.filter((j) => j.state === "running").length || undefined;
    if (ceilings.value?.paused_at) return count ? { count, mark: PAUSED } : { mark: PAUSED };
    return count;
  });
}
