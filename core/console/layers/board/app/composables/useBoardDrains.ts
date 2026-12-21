// read once when a column asks for it, and again only when the board changes: never polled, never on a change of the ledger
import type { Ref } from "vue";

export function useBoardDrains(id: Ref<string>, wanted: () => boolean) {
  const api = useBoardsApi();
  const drains = ref<BoardDrain[]>([]);
  const reading = useAct();
  const read = ref("");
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
