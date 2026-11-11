// What the chosen job wrote, read by its offset so that only what is new is read: when the job is chosen, when its state changes (its end
// brings the last lines), and while it runs, every few seconds. A job that does not run is not read on a tick: the console rests.
import type { QueueJob } from "../utils/queue.ts";

export function useQueueOutput(job: Ref<QueueJob | undefined>) {
  const api = useQueueApi();
  const text = ref("");
  const failed = ref(false);
  let offset = 0;

  async function read() {
    const id = job.value?.id;
    if (id === undefined) return;
    try {
      const said = await api.output(id, offset);
      if (job.value?.id !== id) return;  // another job was chosen meanwhile
      text.value += said.text;
      offset = said.offset;
      failed.value = false;
    } catch { failed.value = true; }
  }
  watch(() => job.value?.id, () => { text.value = ""; offset = 0; failed.value = false; void read(); }, { immediate: true });
  watch(() => job.value?.state, () => { void read(); });
  usePolling(() => (job.value?.state === "running" ? read() : Promise.resolve()), { key: () => `queue-output-${job.value?.id}`, ms: 5_000 });
  return { text, failed, read };
}
