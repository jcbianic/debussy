export function useAgentConversation(detail: Ref<AgentDetail | null | undefined>, reload: () => Promise<unknown>, about: "agent" | "steward" = "agent") {
  const api = useAssignmentsApi();
  const open = ref(false);
  // the page lists every conversation with its place; the panel holds the Director's own (ADR 0050), the only ones a message by name reaches here
  const conversations = computed(() => (about === "steward" ? detail.value?.discussions : detail.value?.conversations.filter((c) => c.owner === "director")) ?? []);
  const byDefault = computed(() => (about === "steward" ? detail.value?.discussion : detail.value?.conversation) ?? null);
  const { fresh, session, selected, target, pick, begin, born } = useSessionChoice(conversations, byDefault);

  const show = (name: string) => { pick(name); open.value = true; };
  /** Say `text` and `files` to the conversation aimed at (`doc`: a document the agent keeps, which it is about, ADR 0068), then read the agent again: a conversation born by it is the one shown. A refusal is thrown to the sender (the region), which keeps the draft. */
  const tell = async (id: string, text: string, files: File[], doc = ""): Promise<void> => {
    await (about === "steward" ? api.discuss : api.talk)(id, text, doc ? { ...target.value, document: doc } : target.value, await Promise.all(files.map(toUpload)));
    await reload();
    born();
  };
  return { open, fresh, conversations, selected, session, target, pick, show, begin, tell, reload };
}
