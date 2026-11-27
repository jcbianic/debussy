// The Director sets an agent's model and effort from its page: one click writes its file (`PATCH /agents/{id}`), then the page reads the
// agent again (`done`) so that every surface shows it at once. A refusal of the brick stays in `failure`, as it said it. `saved` counts the
// successes: the note under the groups keys its « Enregistré. » on it, which a CSS animation then fades (no timer here).
export function useAgentSettings(id: Ref<string>, done: () => Promise<unknown>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const saved = ref(0);

  /** Returns true when the file is written. A field left out is not touched; an empty one is « the default » and removes its key. */
  async function save(body: { model?: string; effort?: string }): Promise<boolean> {
    if (!(await run(() => api.edit(id.value, body)))) return false;
    await done();
    saved.value += 1;
    return true;
  }

  return { busy, failure, saved, save };
}
