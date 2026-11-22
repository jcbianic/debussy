// A board's stays for its stats page (ADR 0078, D11) and the stats beside them (« Par type »): read once when the page opens, and again only when the
// board changes, never polled: the stays replay the journal of every card of the board. A failed read says why and keeps nothing.
import type { Ref } from "vue";

export function useBoardStays(id: Ref<string>) {
  const api = useBoardsApi();
  const stays = ref<BoardStays | null>(null);
  const stats = ref<BoardStats | null>(null);
  const reading = useAct();
  watch(id, (board) => {
    stays.value = null;
    stats.value = null;
    void reading.run(async () => {
      const [s, t] = await Promise.all([api.stays(board), api.stats(board)]);
      if (board === id.value) { stays.value = s; stats.value = t; }
    });
  }, { immediate: true });
  return { stays, stats, reading };
}
