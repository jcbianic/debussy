export function useSessionThread(session: () => string) {
  const { chat, persona, error } = useSessionConversation(session);
  return { chat, persona, error };
}
