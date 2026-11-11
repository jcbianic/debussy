// A board paused in the sidebar resumed from there (ADR 0048): the board's own pause lifted, its capacity as it was, the list read again
// so that its entry comes back whole. The id is the entry's (`board-<id>`).
export function useBoardResume(): (entry: string) => Promise<void> {
  const api = useBoardsApi();
  const { refresh } = useBoardList();
  return async (entry) => {
    await api.pause(entry.replace(/^board-/, ""), "", false);
    await refresh();
  };
}
