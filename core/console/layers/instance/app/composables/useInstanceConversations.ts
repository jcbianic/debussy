export function useInstanceConversations(during?: () => boolean) {
  const api = useInstanceApi();
  const { ready, data, error, refresh } = usePolledRead("instance-conversations", () => api.conversations(), { during });
  const conversations = computed(() => data.value?.conversations);
  return { ready, data, conversations, error, refresh };
}
