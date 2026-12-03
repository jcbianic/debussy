// An open session: its conversation (`useSessionConversation`: the read, the trace, the chat), its message draft and its acts (send, stop, archive, retitle). The detail page
// speaks to the gateway only through here.
export function useSession(key: Ref<string>) {
  const api = useSessionsApi();
  const { ready, data, chat, persona, live, trace, error, refresh } = useSessionConversation(key, { first: false });

  const now = useNow();
  const draft = ref("");
  const files = ref<File[]>([]);
  const sending = useAct();
  const stopping = useAct();
  const archiving = useAct();
  const annotating = useAct();

  // One act, one state: each has its own busy and failure, shown by the presenter of that act.
  const send = () => sending.run(async () => {
    await api.tell(key.value, draft.value, await Promise.all(files.value.map(toUpload)));
    draft.value = ""; files.value = [];
    await refresh();
  });
  const stop = () => stopping.run(async () => { await api.stop(key.value, "arrêtée depuis la console"); await refresh(); });
  const archive = () => archiving.run(async () => { await api.archive(key.value, "archivée depuis la console"); await navigateTo("/observability/sessions"); });

  /** Returns true when the title is changed (the page then reads the tree again, which shows it too). */
  const annotate = (title: string) => annotating.run(async () => { await api.annotate(key.value, title); await refresh(); });

  return { ready, data, trace, error, refresh, now, draft, files, live, chat, persona, sending, stopping, archiving, annotating, send, stop, archive, annotate };
}
