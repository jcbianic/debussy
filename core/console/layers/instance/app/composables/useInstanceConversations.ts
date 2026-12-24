/** `near`: the page shown is made of them (the Home); elsewhere they are a count of the shell, read at its pace. */
export function useInstanceConversations(near?: () => boolean) {
  const api = useInstanceApi();
  const read = instanceReads(api).conversations();
  const { ready, data, error, refresh } = usePolledRead(...readOf(read), { ms: SHELL_MS });
  if (near) usePolling(refresh, { key: read.key, during: near });
  const conversations = computed(() => data.value?.conversations);
  const direct = computed(() => data.value?.direct);
  return { ready, data, conversations, direct, error, refresh };
}
