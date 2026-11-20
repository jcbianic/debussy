// A board's quality trend for its rail (ADR 0070): read when the section opens (and again each time it opens, or the board changes while
// it is open), never polled, and never for a hidden tab: a read asked then waits for the page to be shown.
import type { Ref } from "vue";

export function useBoardQuality(id: Ref<string>, open: Ref<boolean>) {
  const api = useBoardsApi();
  const trend = ref<BoardQuality | null>(null);
  const reading = useAct();
  let waiting: (() => void) | null = null;
  const stopWaiting = () => { if (waiting) { document.removeEventListener("visibilitychange", waiting); waiting = null; } };
  const read = () => {
    stopWaiting();
    const board = id.value;
    trend.value = null;
    void reading.run(async () => { const found = await api.quality(board); if (board === id.value) trend.value = found; });
  };
  watch([open, id], () => {
    stopWaiting();
    if (!open.value) return;
    if (!document.hidden) return read();
    waiting = () => { if (!document.hidden) read(); };
    document.addEventListener("visibilitychange", waiting);
  }, { immediate: true });
  onScopeDispose(stopWaiting);
  return { trend, reading };
}
