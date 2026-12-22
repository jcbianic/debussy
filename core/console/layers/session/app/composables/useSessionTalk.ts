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
  const text = computed({ get: () => drafts.value[keyed()] ?? "", set: (v: string) => { drafts.value = { ...drafts.value, [keyed()]: v }; } });
  const files = computed({
    get: () => (o.files() ? attached.value[keyed()] ?? [] : undefined),
    set: (v: File[] | undefined) => { attached.value = { ...attached.value, [keyed()]: v ?? [] }; },
  });

  const submit = () => sending.run(async () => {
    const [id, sent, send] = [keyed(), files.value ?? [], o.send()];
    if (!text.value.trim() && !sent.length) return;
    if (send) await send(text.value, sent);
    else await api.tell(id, text.value, await Promise.all(sent.map(toUpload)));
    drafts.value = { ...drafts.value, [id]: "" };
    attached.value = { ...attached.value, [id]: [] };
    await conversation.refresh();
  });
  const retitle = (title: string) => annotating.run(async () => {
    await api.annotate(session(), title);
    await conversation.refresh();
    o.retitled();
  });
  return { ...conversation, text, files, sending, annotating, submit, retitle };
}
