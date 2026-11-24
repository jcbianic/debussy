// The Director's talk with a party of the card, joined from the star: the party's session read through `useCardTalk` while the panel is
// open, and the message the Director writes to it, kept as a draft per session (closing the panel or going to another agent loses nothing),
// sent only by them. The Session brick's route wakes an archived session, which is told by its id.
/** `session`: the party's session id ("": none); `open`: whether the panel is open. */
export function useCardJoin(session: () => string, open: () => boolean) {
  const api = useCardsApi();
  const talk = useCardTalk(session, open);
  const telling = useAct();
  const drafts = ref<Record<string, { text: string; files: File[] }>>({});
  const draft = () => drafts.value[session()] ?? { text: "", files: [] };
  const message = computed({ get: () => draft().text, set: (text: string) => { drafts.value = { ...drafts.value, [session()]: { ...draft(), text } }; } });
  const files = computed({ get: () => draft().files, set: (f: File[]) => { drafts.value = { ...drafts.value, [session()]: { ...draft(), files: f } }; } });
  const tell = () => telling.run(async () => {
    const to = session();
    await api.tellSession(to, message.value, await Promise.all(files.value.map(toUpload)));
    const { [to]: _, ...rest } = drafts.value;
    drafts.value = rest;
    await talk.refresh();
  });
  return { chat: talk.chat, session: talk.session, message, files, telling, tell };
}
