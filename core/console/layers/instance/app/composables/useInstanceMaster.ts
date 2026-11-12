// The instance's master, for the header's pill on every page: the subjects (the upkeep's sessions, shared with the page Instance: one
// read, one timer) and, once a subject has made the master born, the persona on duty, read from its assignment. Before that, no
// persona: the agent is drawn at birth, so none is promised. The act: a new subject, whose page then opens. The master is read after the
// subjects, and `ready` waits for it: the server has no watcher to read it again once the subjects are known, and what it serialised
// as « no master » is what the browser hydrates onto and never asks again.
export function useInstanceMaster() {
  const { upkeep, ready: subjectsRead, draft, start, starting, startFailure } = useInstanceUpkeep();
  const api = useInstanceApi();
  const sessions = computed(() => upkeep.value?.sessions ?? []);
  const born = computed(() => sessions.value.length > 0);
  const read = useAsyncData("instance-master", async () => { await subjectsRead; return born.value ? api.master().catch(() => null) : null; }, { watch: [born] });
  const { data: master } = read;
  const ready = read.then(() => undefined);
  const { persona } = usePersona(() => master.value?.assignment.key ?? "");
  return { ready, sessions, born, persona, draft, start, starting, startFailure };
}
