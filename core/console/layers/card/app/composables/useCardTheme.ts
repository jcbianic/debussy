// The rules are the brick's; here only the gesture and its refusal's why (ADR 0111). The board's delivered themes are read once per board, when the field is entered (`suggest`), never polled; a board that does not answer suggests nothing.
export function useCardTheme(id: Ref<string>, refresh: () => Promise<unknown>, board: () => string) {
  const api = useCardsApi();
  const { busy, failure, run } = useAct();
  const suggestions = ref<string[]>([]);
  let asked = "";
  watch(board, () => { suggestions.value = []; asked = ""; });
  const suggest = async () => {
    const b = board();
    if (!b || asked === b) return;
    asked = b;
    try { const found = await api.boardThemes(b); if (b === board()) suggestions.value = found; } catch { asked = ""; /* the field works without suggestions */ }
  };
  const set = (theme: string) => run(async () => { await api.setTheme(id.value, theme.trim()); await refresh(); });
  return { busy, failure, set, suggestions, suggest };
}
