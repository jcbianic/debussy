// The instance's conversations in one read (`GET /instance/conversations`: the Director's with any agent, those of the working boards' stewards and recruits, the instance
// steward's subjects and discussions, the ledger alone), shared under « instance-conversations » and read again when the ledger moves (usePolledRead). `error` is set
// when the last read failed: no conversation is then no proof that there is none. `during`: when this caller polls it (the layout: while the Home is shown).
export function useInstanceConversations(during?: () => boolean) {
  const api = useInstanceApi();
  const { ready, data, error, refresh } = usePolledRead("instance-conversations", () => api.conversations(), { during });
  const conversations = computed(() => data.value?.conversations);
  return { ready, data, conversations, error, refresh };
}
