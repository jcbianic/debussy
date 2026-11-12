// What the chosen job wrote, read by its offset so that only what is new is read: when the job is chosen, when its state changes (its end
// brings the last lines), and while it runs, every few seconds. A job that does not run is not read on a tick: the console rests.
// Two reads may be in flight at once (a new job changes the id and the state together: two watchers), each from the offset held when it
// began: only the last one begun is applied, or what they both read would be added twice.
import type { QueueJob } from "../utils/queue.ts";

export function useQueueOutput(job: Ref<QueueJob | undefined>) {
  const api = useQueueApi();
  const text = ref("");
  const failed = ref(false);
  let offset = 0;
  let latest = 0;  // the read begun last: the only one whose answer is applied

  async function read() {
    const id = job.value?.id;
    if (id === undefined) return;
    const mine = ++latest;
    try {
      const said = await api.output(id, offset);
      if (mine !== latest || job.value?.id !== id) return;  // a later read was begun, or another job was chosen meanwhile
      text.value += said.text;
      offset = said.offset;
      failed.value = false;
    } catch { if (mine === latest) failed.value = true; }
  }
  watch(() => job.value?.id, () => { text.value = ""; offset = 0; failed.value = false; void read(); }, { immediate: true });
  watch(() => job.value?.state, () => { void read(); });
  usePolling(() => (job.value?.state === "running" ? read() : Promise.resolve()), { key: () => `queue-output-${job.value?.id}`, ms: 5_000 });
  return { text, failed, read };
}
