// Read once when the page opens, on the server too (the page is these figures and nothing else), and again only when the board changes, never polled: the stays replay every journal.
import type { Ref } from "vue";

export function useBoardStays(id: Ref<string>) {
  const api = useBoardsApi();
  const tongue = useTongue();
  const read = useRead(
    () => `board-stays-${id.value}`,
    async (): Promise<{ stays: BoardStays; stats: BoardStats }> => {
      const [stays, stats] = await Promise.all([api.stays(id.value), api.stats(id.value)]);
      return { stays, stats };
    },
    { watch: [id] },
  );
  const failure = computed(() => (read.error.value ? errorText(read.error.value, tongue.value) : ""));
  const found = computed(() => (failure.value ? null : read.data.value ?? null));
  return { stays: computed(() => found.value?.stays ?? null), stats: computed(() => found.value?.stats ?? null), failure };
}
