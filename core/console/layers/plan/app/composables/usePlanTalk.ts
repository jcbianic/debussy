// The conversation with a recruit of the plan: its conversations as the Agent brick says them, read while one is shown, each an assignment (the one shown, a new one begun), and `tell`, the
// plan's route to the agent. The choice of the thread is the session layer's (useSessionChoice); the conversation itself is its region's (SessionTalkPane): it keeps the draft and renames.
/** `recruit`: the agent shown ("": none); `place`: the plan's name in the reader's language, which says where the conversation is held. */
export function usePlanTalk(recruit: MaybeRefOrGetter<string>, place: MaybeRefOrGetter<string>) {
  const tongue = useTongue();
  const api = usePlanApi();
  const team = usePlanTeam();
  const { data: detail, refresh: reload } = useRead(() => `plan-talk-${toValue(recruit)}`, () => (toValue(recruit) ? api.talks(toValue(recruit)) : Promise.resolve(null)), { watch: [() => toValue(recruit)] });
  const conversations = computed(() => detail.value?.conversations ?? []);
  const { fresh, session, selected, target, pick, begin, reset, born } = useSessionChoice(conversations);
  // Another recruit is another thread: the choice goes back to the default.
  watch(() => toValue(recruit), () => reset());
  const spoken = computed(() => team.recruits.value.find((r) => r.agent === toValue(recruit))?.agent_name || toValue(recruit));
  const title = computed(() => planTalkTitle(spoken.value, toValue(place)));
  /** What the panel says of the rights: the brick's word (`read_only`), not decided here; "" until it is read. */
  const context = computed(() => (detail.value ? planTalkContext(detail.value.read_only, tongue.value) : ""));
  /** Say `text` to the conversation aimed at, then read it and the team again: a conversation born is the one shown. A refusal is thrown to the sender (the region), which keeps the draft. */
  const tell = async (text: string): Promise<void> => {
    if (!toValue(recruit)) throw new Error("nobody is shown: nothing to tell");
    await api.tell(toValue(recruit), text, target.value);
    await Promise.all([reload(), team.refresh()]);
    born();
  };
  return { conversations, fresh, session, selected, title, context, pick, begin, tell, reload };
}
