// The Director's decision on what a learning proposed (ADR 0042, D8), from the agent's page: accepted, its file is written in the
// instance's repository; refused, nothing is. Once decided, the page reads the agent again (`done`); a refusal of the brick stays in
// `failure`.
export function useAgentDecision(id: Ref<string>, done: () => Promise<unknown>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();

  /** Returns true when the decision is taken. */
  async function decide(proposal: number, accept: boolean): Promise<boolean> {
    if (!(await run(() => api.decide(id.value, proposal, accept)))) return false;
    await done();
    return true;
  }

  return { busy, failure, decide };
}
