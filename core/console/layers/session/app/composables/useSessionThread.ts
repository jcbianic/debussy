// The panel that reads a thread (the Home's threads): the session a conversation runs on, shown beside the page it was chosen on, in reading. Held by the layout: `show` opens it
// on a session and its title, `close` lets go. Read while it is open only, through `useSessionConversation`. It writes nothing: replying is T6's.
/** `session`: the id of the session to read; `title`: what the panel is called. */
export function useSessionThread() {
  const open = ref(false);
  const session = ref("");
  const title = ref("");
  const { chat, persona, error } = useSessionConversation(() => (open.value ? session.value : ""));
  const show = (thread: { session: string; title: string }) => { session.value = thread.session; title.value = thread.title; open.value = true; };
  const close = () => { open.value = false; };
  return { open, session, title, chat, persona, error, show, close };
}
