// the first read takes the end, the next ones only what is new, by offset; a job that does not run is not read on a tick
// a read more than a window behind is dropped and the end read again: no catching up by chunks
// only the last read begun is applied (a new job changes the id and the state together: two watchers), or what both read would be added twice
import { QUEUE_WINDOW, queueWindow, type QueueJob } from "../utils/queue.ts";

export function useQueueOutput(job: Ref<QueueJob | undefined>, max = QUEUE_WINDOW) {
  const api = useQueueApi();
  const text = ref("");
  const failed = ref(false);
  const start = ref(0);
  const cut = ref(false);
  let offset: number | undefined;
  let latest = 0;

  async function read() {
    const id = job.value?.id;
    if (id === undefined) return;
    const mine = ++latest;
    try {
      const said = await api.output(id, offset);
      if (mine !== latest || job.value?.id !== id) return;
      if (offset !== undefined && said.size - said.offset > max) {
        text.value = ""; offset = undefined; cut.value = true;
        void read();
        return;
      }
      if (offset === undefined) start.value = said.start;
      const kept = queueWindow(text.value, said.text, max, cut.value);
      text.value = kept.text; cut.value = kept.cut;
      offset = said.offset;
      failed.value = false;
    } catch { if (mine === latest) failed.value = true; }
  }
  watch(() => job.value?.id, () => { text.value = ""; start.value = 0; cut.value = false; offset = undefined; failed.value = false; void read(); }, { immediate: true });
  watch(() => job.value?.state, () => { void read(); });
  usePolling(() => (job.value?.state === "running" ? read() : Promise.resolve()), { key: () => `queue-output-${job.value?.id}`, ms: 2_000, outside: true });
  const truncated = computed(() => start.value > 0 || cut.value);
  return { text, start, truncated, failed, read };
}
