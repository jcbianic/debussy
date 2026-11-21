// The instance's steward, for the header's pill on every page: the subjects (the upkeep's sessions, shared with the page Instance: one
// read, one timer) and the persona of the agent behind the pill: the owner of the newest subject, the one the Director speaks to
// (not the steward's: a subject is its own agent, with its own persona). Before a first subject, no persona: the agent is drawn at birth, so none is promised. The act: a new subject, whose page then opens. The steward and its persona
// are one read, after the subjects, and `ready` waits for it: the server has no watcher to read them once the subjects are known, and
// what it serialised as « no steward » is what the browser hydrates onto and never asks again; a persona read apart, on a key known only
// then, would reach the browser before it hydrates and draw other text than the server's.
export function useInstanceSteward() {
  const { upkeep, ready: subjectsRead, draft, files, start, starting, startFailure } = useInstanceUpkeep();
  const api = useInstanceApi();
  const sessions = computed(() => upkeep.value?.sessions ?? []);
  const born = computed(() => sessions.value.length > 0);
  const speaker = computed(() => sessions.value[0]?.owner ?? "");   // the newest subject's agent: the one the Director speaks to
  const read = useAsyncData("instance-steward", async () => {
    await subjectsRead;
    const owner = speaker.value;
    return { persona: owner ? await api.assignmentPersona(owner).catch(() => null) : null };
  }, { watch: [speaker] });
  const ready = read.then(() => undefined);
  const persona = computed(() => read.data.value?.persona ?? null);
  return { ready, upkeep, sessions, born, persona, draft, files, start, starting, startFailure };
}
