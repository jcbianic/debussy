// The open session's tree (flat when it has no sub-session): its read, read again while a run of the tree goes. The detail page reads
// the tree only through here; SessionTreeView draws it.
export function useSessionTree(key: Ref<string>) {
  const api = useSessionsApi();
  const { ready, data: tree, refresh } = usePolledRead(() => `session-tree-${key.value}`, () => api.tree(key.value), {
    watch: [key],
    when: (t) => !!t && t.sessions.some((s) => isRunning(s.status)),
  });
  return { ready, tree, refresh };
}
