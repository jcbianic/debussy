// The Director's conversation with an agent, as far as the agent's pages own it (ADR 0050): which of its conversations is shown (each an assignment: the one picked, a
// new one begun), whether its panel is open, and how a message reaches the agent (`tell`, the agent's route). What is said and done in the conversation, its draft and its
// renaming are the Session layer's region (`SessionConversationRegion`): the panel gives it the session shown and `tell` as its `send`. Which conversation a message reaches
// by default is the brick's (`AgentDetail.conversation`): nothing is picked until the Director picks one.
// With `about = "steward"` it is the discussion about the agent with the instance's steward: its threads (`AgentDetail.discussions`, `discussion` by default), told through
// its own route; the agent's own conversations are left alone.
/** `detail`: the agent as read; `reload`: reads it again (after a conversation is born); `about`: who is spoken to, the agent or the steward. */
export function useAgentConversation(detail: Ref<AgentDetail | null | undefined>, reload: () => Promise<unknown>, about: "agent" | "steward" = "agent") {
  const api = useAssignmentsApi();
  const open = ref(false);
  // The agent's page lists every conversation, with its place; the panel holds the Director's own (ADR 0050), the only ones a message by name reaches here.
  const conversations = computed(() => (about === "steward" ? detail.value?.discussions : detail.value?.conversations.filter((c) => c.owner === "director")) ?? []);
  const byDefault = computed(() => (about === "steward" ? detail.value?.discussion : detail.value?.conversation) ?? null);
  const { fresh, session, selected, target, pick, begin, born } = useSessionChoice(conversations, byDefault);

  /** Open the panel on one of the agent's threads, by name (the page's tables lead here). */
  const show = (name: string) => { pick(name); open.value = true; };
  /** Say `text` and `files` to the conversation aimed at (`doc`: a document the agent keeps, which it is about, ADR 0068), then read the agent again: a conversation born by it is the one shown. A refusal is thrown to the sender (the region), which keeps the draft. */
  const tell = async (id: string, text: string, files: File[], doc = ""): Promise<void> => {
    await (about === "steward" ? api.discuss : api.talk)(id, text, doc ? { ...target.value, document: doc } : target.value, await Promise.all(files.map(toUpload)));
    await reload();
    born();
  };
  return { open, fresh, conversations, selected, session, target, pick, show, begin, tell, reload };
}
