// the page is read again after the write (`done`) so that every surface shows it at once
export function useAgentTitle(id: Ref<string>, done: () => Promise<unknown>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();

  async function save(title: string, description: string): Promise<boolean> {
    if (!(await run(() => api.edit(id.value, { title: title.trim(), description: description.trim() })))) return false;
    await done();
    return true;
  }

  return { busy, failure, save };
}
