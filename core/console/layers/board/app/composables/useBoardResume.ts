export function useBoardResume(): (entry: string) => Promise<void> {
  const api = useBoardsApi();
  const { refresh } = useBoardList();
  return async (entry) => {
    await api.pause(entry.replace(/^board-/, ""), "", false);
    await refresh();
  };
}
