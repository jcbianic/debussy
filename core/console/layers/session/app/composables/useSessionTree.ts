export function useSessionTree(key: Ref<string>) {
  const api = useSessionsApi();
  const { ready, data: tree, refresh } = usePolledRead(...readOf(() => sessionReads(api).tree(key.value)), {
    when: (t) => !!t && t.sessions.some((s) => isRunning(s.status)),
  });
  return { ready, tree, refresh };
}
