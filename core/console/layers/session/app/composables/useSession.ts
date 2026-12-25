export function useSession(key: Ref<string>) {
  const api = useSessionsApi();
  const { ready, data, chat, persona, live, trace, error, refresh } = useSessionConversation(key);

  const now = useNow();
  const draft = ref("");
  const files = ref<File[]>([]);
  const sending = useAct();
  const stopping = useAct();
  const archiving = useAct();
  const annotating = useAct();

  const send = () => sending.run(async () => {
    await sendDraft({ text: draft, files }, async (said, sent) => api.tell(key.value, said, await Promise.all(sent.map(toUpload))));
    await refresh();
  });
  const stop = () => stopping.run(async () => { await api.stop(key.value, "arrêtée depuis la console"); await refresh(); });
  const lead = useLead();
  const archive = () => archiving.run(async () => { const go = lead(); await api.archive(key.value, "archivée depuis la console"); await go("/observability/sessions"); });

  const annotate = (title: string) => annotating.run(async () => { await api.annotate(key.value, title); await refresh(); });

  return { ready, data, trace, error, refresh, now, draft, files, live, chat, persona, sending, stopping, archiving, annotating, send, stop, archive, annotate };
}
