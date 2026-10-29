// Le dock de conversation est global : ouvert depuis l'en-tête, une carte ou une session.
export const useChatDock = () => ({
  open: useState("chat-open", () => false),
  threadId: useState<string | null>("chat-thread", () => null),
  show(threadId?: string) { this.open.value = true; if (threadId) this.threadId.value = threadId; },
});
