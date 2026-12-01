// A card's theme, the subject of the product it moved forward (ADR 0111): the one act through the gateway, then the card read again. The
// rules are the brick's (one line of 40 characters, the Director's theme his alone, an archived card takes one); here only the gesture and
// its refusal's why.
export function useCardTheme(id: Ref<string>, refresh: () => Promise<unknown>) {
  const api = useCardsApi();
  const { busy, failure, run } = useAct();
  /** Returns true when the theme is set (empty takes it away); otherwise the domain's why is in `failure`. */
  const set = (theme: string) => run(async () => { await api.setTheme(id.value, theme.trim()); await refresh(); });
  return { busy, failure, set };
}
