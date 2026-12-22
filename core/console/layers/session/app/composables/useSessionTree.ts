export function useSessionTree(key: Ref<string>) {
  const api = useSessionsApi();
  const { ready, data: tree, refresh } = usePolledRead(() => `session-tree-${key.value}`, () => api.tree(key.value), {
    watch: [key],
    when: (t) => !!t && t.sessions.some((s) => isRunning(s.status)),
  });
  return { ready, tree, refresh };
}
