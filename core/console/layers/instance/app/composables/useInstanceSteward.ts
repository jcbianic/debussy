// The steward and its persona are one read, after the subjects, and `ready` waits for it: a persona read apart, on a key known only then, would reach the browser before it hydrates and draw other text than the server's.
export function useInstanceSteward() {
  const { upkeep, error, ready: subjectsRead, draft, files, start, starting, startFailure } = useInstanceUpkeep();
  const api = useInstanceApi();
  const sessions = computed(() => upkeep.value?.sessions ?? []);
  const born = computed(() => sessions.value.length > 0);
  const speaker = computed(() => sessions.value[0]?.owner ?? "");   // the newest subject's agent: the one the Director speaks to, not the steward's
  const agent = computed(() => upkeep.value?.steward ?? null);   // who holds the post, born or not
  const read = useRead("instance-steward", async () => {
    await subjectsRead;
    const owner = speaker.value;
    return { persona: owner ? await api.assignmentPersona(owner).catch(() => null) : null };
  }, { watch: [speaker] });
  const ready = read.then(() => undefined);
  const persona = computed(() => read.data.value?.persona ?? null);
  return { ready, upkeep, error, sessions, born, persona, agent, draft, files, start, starting, startFailure };
}
