// A board's routines, read apart from its cards (the quota is read for them) and only when the board declares some. The board's cards page and its
// configuration page both call it: one key, `board-routines-<id>`, and one way of reading it (two readers under a key with two ways would disagree).
import type { BoardDetail } from "../utils/boards";

export function useBoardRoutines(id: Ref<string>, detail: Ref<BoardDetail | null | undefined>, ready: Promise<unknown> = Promise.resolve()) {
  const api = useBoardsApi();
  const declared = () => (detail.value?.board.routines.length ?? 0) > 0;
  const read = usePolledRead(
    () => `board-routines-${id.value}`,
    async () => { await ready; return declared() ? api.routines(id.value) : null; },
    { watch: [id], ms: 30_000, when: declared },
  );
  const routines = computed(() => read.data.value?.routines ?? []);
  return { routines, refresh: read.refresh, ready: read.ready };
}
