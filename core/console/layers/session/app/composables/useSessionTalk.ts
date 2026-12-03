// What the conversation's region does with a session (ADR 0104 D3): the conversation read (`useSessionConversation`), the draft kept for each session (and one for a session not yet
// born, `""`), for the life of the tab, what is written said and the session read again, and the session retitled. `send(text, files)` is the owner's route; without it the message goes to the session's own.
// `files` says whether the field offers files (without, the draft has none). `retitled` tells the owner to read its own list again.
/** `session`: the id shown (`""`: none yet); `o.send`, `o.files`, `o.retitled`: read when the act goes, so they follow the region's props. */
export function useSessionTalk(session: () => string, o: { send: () => ((text: string, files: File[]) => Promise<unknown>) | undefined; files: () => boolean; retitled: () => void }) {
  const api = useSessionsApi();
  const conversation = useSessionConversation(session);
  const sending = useAct();
  const annotating = useAct();
  // Kept in the tab's state, not in the region: a panel closed unmounts its region, and the text written must still be there when it opens again.
  const drafts = useState<Record<string, string>>("session-drafts", () => ({}));
  const attached = useState<Record<string, File[]>>("session-draft-files", () => ({}));
  const text = computed({ get: () => drafts.value[session()] ?? "", set: (v: string) => { drafts.value = { ...drafts.value, [session()]: v }; } });
  const files = computed({
    get: () => (o.files() ? attached.value[session()] ?? [] : undefined),
    set: (v: File[] | undefined) => { attached.value = { ...attached.value, [session()]: v ?? [] }; },
  });

  const submit = () => sending.run(async () => {
    const [id, sent, send] = [session(), files.value ?? [], o.send()];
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
