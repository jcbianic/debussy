/** The Home's threads. `during`: when this caller polls them. */
export function useInstanceConversations(during?: () => boolean) {
  const api = useInstanceApi();
  const { ready, data, error, refresh } = usePolledRead(...readOf(instanceReads(api).conversations()), { during });
  const conversations = computed(() => data.value?.conversations);
  const direct = computed(() => data.value?.direct);
  return { ready, data, conversations, direct, error, refresh };
}

/** How many of them wait for the Director, undefined until it is read: what the sidebar and the tab's title say on every page. */
export function useInstanceConversationsAwaiting(): ComputedRef<number | undefined> {
  const { data: counts } = usePolledRead(...readOf(instanceReads().conversationCounts()), { ms: SHELL_MS });
  return computed(() => counts.value?.director);
}
