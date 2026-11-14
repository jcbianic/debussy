// The Director's talk with the author of a version of an artifact, as its page draws it: the author's session read through `useCardTalk`
// while the panel is open, and a message the Director writes to it, started from `prefill` (it cites the artifact) and sent only by
// them: nothing is told before their send. The Session brick's route wakes an archived session, which is told by its id.
/** `author`: the author's session id ("": none); `open`: whether the panel is open; `prefill`: how the message begins. */
export function useCardArtifactTalk(author: () => string, open: () => boolean, prefill: () => string) {
  const api = useCardsApi();
  const talk = useCardTalk(author, open);
  const telling = useAct();
  const message = ref("");
  const files = ref<File[]>([]);
  // Opened with nothing written: the message begins with the artifact it is about; what the Director has written is kept.
  watch(open, (now) => { if (now && !message.value) message.value = prefill(); }, { immediate: true });
  const tell = () => telling.run(async () => {
    await api.tellSession(author(), message.value, await Promise.all(files.value.map(toUpload)));
    message.value = ""; files.value = [];
    await talk.refresh();
  });
  return { chat: talk.chat, session: talk.session, message, files, telling, tell };
}
