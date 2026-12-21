// The conversation of a lot's steward (card 598, T3): read by the lot's route (the conversation not archived, the post's agent, whether the lot landed: all said by the brick, none deduced) and said to by
// the route that reaches the steward from this board. The conversation itself is the Session layer's region (it reads the session, keeps the draft). A refusal is thrown to the sender, which keeps the draft.
export function useBoardLotTalk(board: MaybeRefOrGetter<string>, lot: MaybeRefOrGetter<string>) {
  const api = useBoardsApi();
  const read = useRead(() => `board-lot-talk-${toValue(board)}-${toValue(lot)}`, () => api.lotTalk(toValue(board), toValue(lot)), { watch: [() => toValue(board), () => toValue(lot)] });
  const talk = read.data;
  /** The agent of the post (empty: the board declares none). */
  const steward = computed(() => talk.value?.steward ?? "");
  const stewardName = computed(() => talk.value?.steward_name || steward.value);
  const landed = computed(() => talk.value?.landed ?? false);
  /** The session of the conversation shown: the newest not archived (the brick lists them newest first); null until the first message. */
  const session = computed(() => talk.value?.conversations.find((c) => !c.archived)?.current ?? null);
  const tell = async (text: string): Promise<void> => {
    await api.lotTell(toValue(board), toValue(lot), text);
    await read.refresh();
  };
  return { read: read.refresh, loaded: computed(() => !!talk.value), steward, stewardName, landed, session, tell };
}
