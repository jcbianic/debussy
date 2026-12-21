// The rules are the brick's; here only the gesture and its refusal's why (ADR 0111). The board's delivered themes are read once per board, never polled; a board that does not answer suggests nothing.
export function useCardTheme(id: Ref<string>, refresh: () => Promise<unknown>, board: () => string) {
  const api = useCardsApi();
  const { busy, failure, run } = useAct();
  const suggestions = ref<string[]>([]);
  watch(board, async (b) => {
    suggestions.value = [];
    if (!b) return;
    try { const found = await api.boardThemes(b); if (b === board()) suggestions.value = found; } catch { /* the field works without suggestions */ }
  }, { immediate: true });
  const set = (theme: string) => run(async () => { await api.setTheme(id.value, theme.trim()); await refresh(); });
  return { busy, failure, set, suggestions };
}
