import type { Learning } from "../utils/assignments";

// Ask an agent to learn from its assignments (ADR 0042, D8), from its page: the dialog open or not, the Director's choice, the sending.
// Once a learning is born, the page reads the agent again (`done`) to show it. A refusal of the brick stays in `failure`.
export function useAgentLearning(id: Ref<string>, done: () => Promise<unknown>) {
  const api = useAssignmentsApi();
  const form = ref<Required<Learning>>(emptyLearning());
  const open = ref(false);
  const { busy, failure, run } = useAct();

  /** Returns true when the learning is born. */
  async function submit(): Promise<boolean> {
    if (!(await run(() => api.learn(id.value, toLearningRequest(form.value))))) return false;
    open.value = false;
    form.value = emptyLearning();
    await done();
    return true;
  }

  return { form, open, busy, failure, submit };
}
