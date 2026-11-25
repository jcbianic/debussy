// The drain of a board's columns (card 175, ADR 0078 D11), read from its stays: once when a column of the board asks for it, and again only when the
// board changes, never polled and never on a change of the ledger: the stays replay the journal of every card. A board with no column that drains
// reads nothing. A failed read says why and keeps nothing.
import type { Ref } from "vue";

export function useBoardDrains(id: Ref<string>, wanted: () => boolean) {
  const api = useBoardsApi();
  const drains = ref<BoardDrain[]>([]);
  const reading = useAct();
  const read = ref("");   // the board whose drains were read (or are being read)
  watch([id, wanted], ([board, asked]) => {
    if (board !== read.value) { drains.value = []; read.value = ""; }
    if (!asked || read.value === board) return;
    read.value = board;
    void reading.run(async () => {
      const stays = await api.stays(board);
      if (board === id.value) drains.value = stays.drains;
    });
  }, { immediate: true });
  return { drains, reading };
}
