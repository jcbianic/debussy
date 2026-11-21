// The job the panel is open on, kept in the address (`?job=N`, as `?decide=N` is for a card's verdict): it survives a reload, and choosing
// it again or closing takes it out. The job is the list's own when it is there (the list is read every few seconds); a job older than the
// list (the last 20 that ended) is read once by its number and never polled: it cannot change.
import type { QueueJob } from "../utils/queue.ts";

export function useQueueChosen(jobs: Ref<readonly QueueJob[] | undefined>) {
  const api = useQueueApi();
  const route = useRoute();
  const router = useRouter();
  const id = computed(() => { const n = Number(route.query.job); return Number.isInteger(n) && n > 0 ? n : null; });
  const go = (n: number | null) => {
    const { job: _, ...rest } = route.query;
    return router.replace({ query: n === null ? rest : { ...rest, job: String(n) } });
  };
  const listed = computed(() => jobs.value?.find((j) => j.id === id.value));
  const older = useAsyncData(
    () => `queue-job-${id.value}`,
    async (): Promise<{ job: QueueJob | null; missing: boolean }> => {
      if (id.value === null || listed.value) return { job: null, missing: false };
      try { return { job: await api.job(id.value), missing: false }; } catch { return { job: null, missing: true }; }
    },
    { watch: [id] },
  );
  const job = computed(() => listed.value ?? (older.data.value?.job?.id === id.value ? older.data.value.job : undefined));
  /** The address names a job that does not exist (any more). */
  const missing = computed(() => id.value !== null && !listed.value && older.data.value?.missing === true);
  /** Chooses the job `n`, or, if it is the one open, closes the panel. */
  const choose = (n: number) => go(id.value === n ? null : n);
  const close = () => go(null);
  return { id, job, missing, choose, close };
}
