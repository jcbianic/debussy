// The Director writes an agent's role and description from its page: its file is written, then the page reads the agent
// again (`done`) so that every surface shows it at once; a refusal of the brick stays in `failure`, as it said it.
export function useAgentTitle(id: Ref<string>, done: () => Promise<unknown>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();

  /** Returns true when the file is written; an empty value removes its key. */
  async function save(title: string, description: string): Promise<boolean> {
    if (!(await run(() => api.edit(id.value, { title: title.trim(), description: description.trim() })))) return false;
    await done();
    return true;
  }

  return { busy, failure, save };
}
