// What the panel that reads a thread (the Home's threads) reads: the conversation of the session the layout names, through `useSessionConversation`; nothing while the name is empty.
// The panel's own state (open, which thread, its title) is the layout's. It writes nothing: replying is T6's.
/** `session`: the id of the session to read ("" reads nothing). */
export function useSessionThread(session: () => string) {
  const { chat, persona, error } = useSessionConversation(session);
  return { chat, persona, error };
}
