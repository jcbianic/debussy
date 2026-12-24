// the ledger alone is read (no history, cheap); the pause comes from the ceilings, under the key the page's switch writes, so it shows at once
// `undefined` is no badge: nothing waits and the line is not paused
export function useQueueWaiting(during?: () => boolean): ComputedRef<{ count?: number; title?: string; mark?: string } | undefined> {
  const { t } = useI18n();
  const api = useQueueApi();
  const { data: jobs } = usePolledRead("queue:running", () => api.jobs(0), { ms: 5_000, during });
  const { ceilings } = useQueueCeilings(during);
  return computed(() => {
    const n = jobs.value?.filter((j) => j.state === "queued").length ?? 0;
    const mark = ceilings.value?.paused_at ? { mark: t("queue.pausedMark") } : undefined;
    return n ? { count: n, title: t("queue.waitingCount", { n }), ...mark } : mark;
  });
}
