// without it the message goes to the session's own
let regions = 0;
export function useSessionTalk(session: () => string, o: { send: () => ((text: string, files: File[]) => Promise<unknown>) | undefined; files: () => boolean; retitled: () => void; owner: () => string | undefined }) {
  const api = useSessionsApi();
  const conversation = useSessionConversation(session);
  const sending = useAct();
  const annotating = useAct();
  // Held in the tab's state, not in the region: a panel closed unmounts its region, and the text written must still be there when it opens again.
  // A session not yet born has no id: its draft is its owner's (`owner`), so that two conversations to begin, on one page or one tab, never share a field; with no owner, the region's own.
  const alone = `new:${++regions}`;
  const keyed = () => session() || `new:${o.owner() ?? alone}`;
  const drafts = useState<Record<string, string>>("session-drafts", () => ({}));
  const attached = useState<Record<string, File[]>>("session-draft-files", () => ({}));
  const field = (key: () => string) => ({
    text: computed({ get: () => drafts.value[key()] ?? "", set: (v: string) => { drafts.value = { ...drafts.value, [key()]: v }; } }),
    files: computed({
      get: () => (o.files() ? attached.value[key()] ?? [] : undefined),
      set: (v: File[] | undefined) => { attached.value = { ...attached.value, [key()]: v ?? [] }; },
    }),
  });
  const { text, files } = field(keyed);

  const submit = () => sending.run(async () => {
    if (!text.value.trim() && !files.value?.length) return;
    const [id, send] = [keyed(), o.send()];   // the reader may be on another session when the send is refused: the draft is this one's
    await sendSessionDraft(field(() => id), send ?? (async (said, sent) => api.tell(id, said, await Promise.all(sent.map(toUpload)))));
    await conversation.refresh();
  });
  const retitle = (title: string) => annotating.run(async () => {
    await api.annotate(session(), title);
    await conversation.refresh();
    o.retitled();
  });
  return { ...conversation, text, files, sending, annotating, submit, retitle };
}
