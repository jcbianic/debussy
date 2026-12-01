// A board put out of the Director's sidebar, or back in it, from the page of the boards (card 287): the act, then the list read again under
// both keys that show it, `boards:` (the sidebar's, which nothing searches) and `boards:<q>` (the page's, when it searches), so that the bar
// follows at once instead of waiting for the next tick. Nothing reloads.
export function useBoardHiding(query: Ref<string>) {
  const api = useBoardsApi();
  const acting = useAct();
  /** `shown`: in the bar (the hiding is lifted); otherwise out of it. */
  async function set(id: string, shown: boolean): Promise<void> {
    const done = await acting.run(() => (shown ? api.show(id) : api.hide(id)));
    if (done) await refreshNuxtData([...new Set(["boards:", `boards:${query.value.trim()}`])]);
  }
  return { set, busy: acting.busy, failure: acting.failure };
}
