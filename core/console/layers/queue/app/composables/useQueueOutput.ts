// What the chosen job wrote: the first read takes its end (the gateway bounds it to 1 MiB; `start` above 0 says the beginning is cut), the
// next ones only what is new, by offset. Read when the job is chosen, when its state changes (its end brings the last lines), and while it
// runs, every 2 s. A job that does not run is not read on a tick: the console rests.
// What is kept is a window over the end (`max`, 1 MiB): what is added past it pushes the head out on a line and `truncated` says so, for good.
// A read that shows the reader more than a window behind (`size - offset`) is dropped and the end is read again: no catching up by chunks.
// Two reads may be in flight at once (a new job changes the id and the state together: two watchers), each from the offset held when it
// began: only the last one begun is applied, or what they both read would be added twice.
import { QUEUE_WINDOW, queueWindow, type QueueJob } from "../utils/queue.ts";

export function useQueueOutput(job: Ref<QueueJob | undefined>, max = QUEUE_WINDOW) {
  const api = useQueueApi();
  const text = ref("");
  const failed = ref(false);
  const start = ref(0);  // the first byte shown: more than 0, the beginning of the file is not
  const cut = ref(false);  // the head was pushed out of the window
  let offset: number | undefined;  // none until the first read, which takes the end
  let latest = 0;  // the read begun last: the only one whose answer is applied

  async function read() {
    const id = job.value?.id;
    if (id === undefined) return;
    const mine = ++latest;
    try {
      const said = await api.output(id, offset);
      if (mine !== latest || job.value?.id !== id) return;  // a later read was begun, or another job was chosen meanwhile
      if (offset !== undefined && said.size - said.offset > max) {  // far behind: the end again, not these chunks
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
  usePolling(() => (job.value?.state === "running" ? read() : Promise.resolve()), { key: () => `queue-output-${job.value?.id}`, ms: 2_000, outside: true });   // what the job writes, a file
  const truncated = computed(() => start.value > 0 || cut.value);  // the beginning of the file is not shown
  return { text, start, truncated, failed, read };
}
