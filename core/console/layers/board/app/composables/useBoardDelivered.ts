// What a board delivered, for its Delivered tab (ADR 0111): the cards at a successful end in clusters by theme, as the brick says them
// (GET /cards/board/{id}/delivered, the ledger alone), narrowed by the board's search. Read only while the tab is shown (`shown`: none
// otherwise, no call), again when the ledger moves (/changes, ADR 0087), under one key per board and search.
import type { BoardDelivered } from "../utils/boardDelivered";

export function useBoardDelivered(id: MaybeRefOrGetter<string>, search: MaybeRefOrGetter<string>, shown: () => boolean) {
  const api = useBoardsApi();
  const tongue = useTongue();
  const read = usePolledRead<BoardDelivered | null>(
    () => `board-delivered:${toValue(id)}:${toValue(search)}`,
    () => (shown() ? api.delivered(toValue(id), toValue(search)) : Promise.resolve(null)),
    { watch: [() => toValue(id), () => toValue(search), shown], during: shown },
  );
  const delivered = computed(() => read.data.value ?? null);
  const failure = computed(() => (read.error.value ? errorText(read.error.value, tongue.value) : ""));
  const ready = computed(() => delivered.value !== null);
  return { delivered, failure, ready, refresh: read.refresh, settled: read.ready };
}
