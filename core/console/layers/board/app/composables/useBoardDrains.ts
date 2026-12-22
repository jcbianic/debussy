// read once when a column asks for it, and again only when the board changes: never polled, never on a change of the ledger;
// asked once `after` (what the page reads) has answered, and not at all if the page or the board was left meanwhile
import type { Ref } from "vue";

export function useBoardDrains(id: Ref<string>, wanted: () => boolean, after: Promise<unknown>) {
  const api = useBoardsApi();
  const drains = ref<BoardDrain[]>([]);
  const reading = useAct();
  const read = ref("");
  let left = false;
  onScopeDispose(() => { left = true; });
  watch([id, wanted], ([board, asked]) => {
    if (board !== read.value) { drains.value = []; read.value = ""; }
    if (!asked || read.value === board) return;
    read.value = board;
    void reading.run(async () => {
      await after;
      if (left || board !== id.value) return;
      const stays = await api.stays(board);
      if (board === id.value) drains.value = stays.drains;
    });
  }, { immediate: true });
  return { drains, reading };
}
