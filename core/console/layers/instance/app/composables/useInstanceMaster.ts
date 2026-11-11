// The instance's master, for the header's pill on every page: the subjects (the upkeep's sessions, shared with the page Instance: one
// read, one timer) and, once a subject has made the master born, the persona on duty, read from its assignment. Before that, no
// persona: the agent is drawn at birth, so none is promised. The act: a new subject, whose page then opens.
export function useInstanceMaster() {
  const { upkeep, ready, draft, start, starting, startFailure } = useInstanceUpkeep();
  const api = useInstanceApi();
  const sessions = computed(() => upkeep.value?.sessions ?? []);
  const born = computed(() => sessions.value.length > 0);
  const { data: master } = useAsyncData("instance-master", () => (born.value ? api.master().catch(() => null) : Promise.resolve(null)), { watch: [born] });
  const { persona } = usePersona(() => master.value?.assignment.key ?? "");
  return { ready, sessions, born, persona, draft, start, starting, startFailure };
}
