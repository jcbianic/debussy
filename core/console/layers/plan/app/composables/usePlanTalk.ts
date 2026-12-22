export function usePlanTalk(recruit: MaybeRefOrGetter<string>, place: MaybeRefOrGetter<string>) {
  const tongue = useTongue();
  const api = usePlanApi();
  const team = usePlanTeam();
  const { data: detail, refresh: reload } = useRead(() => `plan-talk-${toValue(recruit)}`, () => (toValue(recruit) ? api.talks(toValue(recruit)) : Promise.resolve(null)), { watch: [() => toValue(recruit)] });
  const conversations = computed(() => detail.value?.conversations ?? []);
  const { fresh, session, selected, target, pick, begin, reset, born } = useSessionChoice(conversations);
  watch(() => toValue(recruit), () => reset());
  const spoken = computed(() => team.recruits.value.find((r) => r.agent === toValue(recruit))?.agent_name || toValue(recruit));
  const title = computed(() => planTalkTitle(spoken.value, toValue(place)));
  /** What the panel says of the rights: the brick's word (`read_only`), not decided here; "" until it is read. */
  const context = computed(() => (detail.value ? planTalkContext(detail.value.read_only, tongue.value) : ""));
  const tell = async (text: string): Promise<void> => {
    if (!toValue(recruit)) throw new Error("nobody is shown: nothing to tell");
    await api.tell(toValue(recruit), text, target.value);
    await Promise.all([reload(), team.refresh()]);
    born();
  };
  return { conversations, fresh, session, selected, title, context, pick, begin, tell, reload };
}
